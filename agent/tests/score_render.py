"""Audit matched graph outputs and join the same rubric as the eligibility study."""

import argparse
import csv
import json
from pathlib import Path

from comparison import RETRYABLE, snapshot
from explain import EXPECTED
from render import (
    CROSS_QUESTION,
    MODELS,
    QUESTION,
    SYSTEM,
    composed_template,
    crossed_template,
    fixture,
    lookup,
    template,
)
from score_explanations import LABELS, answer_id, write_csv

CROSS_LABELS = (
    "eligibility",
    "availability",
    "move",
    "minimum",
    "remaining",
    "consistent",
)


def review_id(item):
    if "target_open" in item:
        return answer_id(
            dict(hours=f"{item['hours']}|{item['target_open']}", answer=item["answer"])
        )
    return answer_id(item)


def pairs(folder, crossed=False, composed=False):
    crossed = crossed or composed
    question = CROSS_QUESTION if crossed else QUESTION
    formatter = (
        composed_template if composed else crossed_template if crossed else template
    )
    targets = (True, False) if crossed else (True,)
    for provider, model in MODELS.items():
        seen = {}
        for line, raw in enumerate(
            (folder / f"{provider}.jsonl").read_text().splitlines(), 1
        ):
            row = json.loads(raw)
            opened = row["facts"]["target_open"]
            key = row["round"], row["hours"], opened
            prev = seen.get(key)
            if (
                row["provider"] != provider
                or row["model"] != model
                or row["system"] != SYSTEM
                or row["question"] != question
                or row["attempt"] != (prev["attempt"] + 1 if prev else 1)
                or row["attempt"] > 3
                or prev
                and prev["status"] not in RETRYABLE
            ):
                raise ValueError(f"Unexpected run at {provider} {line}")
            c = fixture(row["hours"], opened)
            try:
                f = lookup(c, composed)
                if (
                    f.eligible != EXPECTED[row["hours"]]
                    or f.hours_until_original != row["hours"]
                    or f.minimum_hours != 48
                    or f.target_open is not opened
                    or row["facts"] != f.model_dump(mode="json")
                    or row["template"] != formatter(f)
                    or row["before"] != snapshot(c)
                    or row["after"] != row["before"]
                ):
                    raise ValueError(f"Invalid pair at {provider} {line}")
            finally:
                c.engine.dispose()
            seen[key] = dict(row, line=line)
        if set(seen) != {
            (i, h, o) for i in range(1, 4) for h in EXPECTED for o in targets
        }:
            raise ValueError("Missing or unexpected cases")
        yield from seen.values()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--crossed", action="store_true")
    parser.add_argument("--composed", action="store_true")
    args = parser.parse_args()
    args.crossed = args.crossed or args.composed
    criteria = CROSS_LABELS if args.crossed else LABELS
    path = args.folder / "review.csv"
    unique = {}
    rows = []
    for trial in pairs(args.folder, args.crossed, args.composed):
        for kind in ("free", "template"):
            item = dict(hours=trial["hours"], answer=trial[kind])
            extra = (
                {"target_open": trial["facts"]["target_open"]} if args.crossed else {}
            )
            item.update(extra)
            key = review_id(item)
            status = trial["status"] if kind == "free" else "complete"
            if status == "complete":
                unique[key] = dict(
                    answer_id=key, **item, **dict.fromkeys(criteria, ""), notes=""
                )
            rows.append(
                dict(
                    provider=trial["provider"],
                    line=trial["line"],
                    round=trial["round"],
                    hours=trial["hours"],
                    renderer=kind,
                    **extra,
                    status=status,
                    answer_id=key,
                )
            )
    if args.export:
        write_csv(path, [unique[k] for k in sorted(unique)], "x")
        return
    with path.open() as stream:
        labels = {r["answer_id"]: r for r in csv.DictReader(stream)}
    if set(labels) != set(unique) or any(
        k != review_id(r) or any(r[lbl] not in ("0", "1") for lbl in criteria)
        for k, r in labels.items()
    ):
        raise ValueError("Missing or altered review")
    for row in rows:
        for label in criteria:
            row[label] = (
                int(labels[row["answer_id"]][label])
                if row["status"] == "complete"
                else 0
            )
        row["pass"] = int(all(row[label] for label in criteria))
    write_csv(args.folder / "scores.csv", rows)
    for provider in MODELS:
        for kind in ("free", "template"):
            print(
                provider,
                kind,
                sum(
                    r["pass"]
                    for r in rows
                    if r["provider"] == provider and r["renderer"] == kind
                ),
                "/ 24" if args.crossed else "/ 12",
            )


if __name__ == "__main__":
    main()
