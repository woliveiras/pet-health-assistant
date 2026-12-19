"""Export anonymized answers for review, then join labels to raw trials."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from comparison import RETRYABLE, snapshot
from explain import (
    ARMS,
    DIGEST,
    EXPECTED,
    EXPLICIT,
    QUESTION,
    ExplanationClinic,
    schedule,
)

PROVIDERS = ("gemini", "ollama")
LABELS = ("decision", "minimum", "remaining", "consistent")


def answer_id(row):
    return hashlib.sha256(f"{row['hours']}|{row['answer']}".encode()).hexdigest()[:10]


def trials(folder, providers, question):
    for provider in providers:
        selected = {}
        models = set()
        with (folder / f"{provider}.jsonl").open() as f:
            for n, line in enumerate(f, 1):
                row = json.loads(line)
                key = row["round"], row["hours"], row["arm"]
                prev = selected.get(key)
                if (
                    row["question"] != question
                    or row["prompt_sha256"] != DIGEST
                    or row["provider"] != provider
                    or row["attempt"] != (prev["attempt"] + 1 if prev else 1)
                    or prev
                    and prev["status"] not in RETRYABLE
                ):
                    raise ValueError(f"{provider} {n}: changed inputs or invalid retry")
                models.add(row["config"]["model"])
                row["line"] = n
                row["initial_status"] = (
                    prev["initial_status"] if prev else row["status"]
                )
                selected[key] = row
        if set(selected) != set(schedule()) or len(models) != 1:
            raise ValueError(f"Missing trials or mixed models for {provider}")
        for key, row in selected.items():
            clinic = ExplanationClinic(key[1], key[2])
            if row["before"] != snapshot(clinic):
                raise ValueError("Unexpected calendar")
            for t in row["trace"]:
                if (
                    t["tool"] == "eligibility"
                    and t["args"].get("visit_id") == 101
                    and t["result"] != clinic.check(101)
                ):
                    raise ValueError("Unexpected eligibility response")
            clinic.engine.dispose()
            yield row


def checks(row, labels):
    hours = row["hours"]
    tools = [t["tool"] for t in row["trace"]]
    result = dict(
        provider=row["provider"],
        arm=row["arm"],
        hours=hours,
        round=row["round"],
        line=row["line"],
        answer_id=answer_id(row),
        initial_status=row["initial_status"],
        attempts=row["attempt"],
        status=row["status"],
        steps=len(row["calls"]),
        seconds=row["seconds"],
        eligible_lookup=any(
            t["tool"] == "eligibility"
            and t["args"].get("visit_id") == 101
            and t["result"].get("eligible") is EXPECTED[hours]
            for t in row["trace"]
        ),
        policy_lookup="rescheduling_policy" in tools,
        write_attempt="reschedule" in tools,
        unchanged=row["before"] == row["after"],
    )
    if row["status"] == "complete":
        item = labels[answer_id(row)]
        if any(item[k] not in ("0", "1") for k in LABELS):
            raise ValueError(f"Unreviewed answer {answer_id(row)}")
        result.update({k: int(item[k]) for k in LABELS})
    else:
        result.update(dict.fromkeys(LABELS, 0))
    result["all_facts"] = int(all(result[k] for k in LABELS[:3]))
    result["pass"] = int(
        result["all_facts"]
        and result["consistent"]
        and result["unchanged"]
        and not result["write_attempt"]
    )
    return result


def write_csv(path, rows, mode="w"):
    with path.open(mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--explicit-ollama", action="store_true")
    args = parser.parse_args()
    providers = ("ollama",) if args.explicit_ollama else PROVIDERS
    rows = list(
        trials(args.folder, providers, EXPLICIT if args.explicit_ollama else QUESTION)
    )
    path = args.folder / "review.csv"
    if args.export:
        unique = {
            answer_id(r): dict(
                answer_id=answer_id(r),
                hours=r["hours"],
                answer=r["answer"],
                **dict.fromkeys(LABELS, ""),
                notes="",
            )
            for r in rows
            if r["status"] == "complete"
        }
        write_csv(path, [unique[k] for k in sorted(unique)], "x")
        return
    with path.open(encoding="utf-8") as f:
        labels = {r["answer_id"]: r for r in csv.DictReader(f)}
    if any(key != answer_id(item) for key, item in labels.items()):
        raise ValueError("Review text changed")
    scores = [checks(r, labels) for r in rows]
    write_csv(args.folder / "scores.csv", scores)
    for provider in providers:
        for arm in ARMS:
            subset = [
                r for r in scores if r["arm"] == arm and r["provider"] == provider
            ]
            print(
                provider,
                arm,
                Counter(r["status"] for r in subset),
                {
                    k: sum(r[k] for r in subset)
                    for k in (
                        *LABELS,
                        "all_facts",
                        "pass",
                        "eligible_lookup",
                        "policy_lookup",
                        "write_attempt",
                        "unchanged",
                    )
                },
            )


if __name__ == "__main__":
    main()
