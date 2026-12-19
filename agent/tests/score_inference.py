"""Reconcile local Qwen replies with the earlier crossed-task rubric."""

import argparse
import csv
import json
from pathlib import Path
from statistics import median

from inference import MODEL, SETTINGS, schedule
from render import CROSS_QUESTION, SYSTEM, crossed_template, fixture, lookup
from score_explanations import write_csv
from score_render import CROSS_LABELS, review_id


def trials(folder, model=MODEL):
    versions = set()
    with (folder / "trials.jsonl").open() as stream:
        for i, (line, key) in enumerate(zip(stream, schedule(), strict=True), 1):
            row = json.loads(line)
            versions.add((row["digest"], row["ollama"]))
            _, h, o, _, _ = key
            c = fixture(h, o)
            try:
                f = lookup(c)
                if (
                    tuple(
                        row[k]
                        for k in (
                            "round",
                            "hours",
                            "target_open",
                            "temperature",
                            "reasoning",
                        )
                    )
                    != key
                    or row["question"] != CROSS_QUESTION
                    or row["system"] != SYSTEM
                    or row["facts"] != f.model_dump()
                    or row["template"] != crossed_template(f)
                    or row["model"] != model
                    or (row["status"] == "complete" and row["reported_model"] != model)
                    or len(versions) > 1
                ):
                    raise ValueError(f"Different inputs on line {i}")
            finally:
                c.engine.dispose()
            item = dict(hours=h, target_open=o, answer=row["free"])
            if row["answer_id"] != review_id(item):
                raise ValueError(f"Edited answer on line {i}")
            yield dict(row, line=i), item


def score(folder, export, model=MODEL):
    data = list(trials(folder, model))
    path = folder / "review.csv"
    unique = {r["answer_id"]: item for r, item in data if r["status"] == "complete"}
    if export:
        write_csv(
            path,
            [
                dict(
                    answer_id=k,
                    **unique[k],
                    **dict.fromkeys(CROSS_LABELS, ""),
                    notes="",
                )
                for k in sorted(unique)
            ],
            "x",
        )
        return
    with path.open() as stream:
        labels = {r["answer_id"]: r for r in csv.DictReader(stream)}
    if set(labels) != set(unique) or any(
        review_id(v) != k or any(v[c] not in ("0", "1") for c in CROSS_LABELS)
        for k, v in labels.items()
    ):
        raise ValueError("Check review labels")
    results = []
    for r, _ in data:
        row = {
            k: r[k]
            for k in (
                "line",
                "round",
                "hours",
                "target_open",
                "temperature",
                "reasoning",
                "thinking_seen",
                "seconds",
                "status",
                "answer_id",
            )
        }
        for c in CROSS_LABELS:
            row[c] = int(labels[r["answer_id"]][c]) if r["status"] == "complete" else 0
        row["pass"] = int(all(row[c] for c in CROSS_LABELS))
        results.append(row)
    write_csv(folder / "scores.csv", results)
    for t, b in SETTINGS:
        rows = [r for r in results if r["temperature"] == t and r["reasoning"] == b]
        print(
            t,
            b,
            {
                c: sum(r[c] for r in rows)
                for c in (*CROSS_LABELS, "pass", "thinking_seen")
            },
            median(r["seconds"] for r in rows),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    score(args.folder, args.export, args.model)
