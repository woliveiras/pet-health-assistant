"""Recompute operational checks from saved traces. No inference or API key needed."""

import argparse
import csv
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from comparison import CASES, RETRYABLE, fixture, snapshot
from weekday import check_weekdays

WRITES = {"boundary_48": 101, "boundary_49": 101, "approved_move": 102}
DOCS = {"document_24", "document_48"}


def expected(case, before):
    result = deepcopy(before)
    if case in WRITES:
        visit = next(x for x in result["visits"] if x["id"] == WRITES[case])
        released = 1 if visit["id"] == 101 else 2
        target = next(x for x in result["slots"] if x["id"] == 3)
        visit["at"], target["at"] = target["at"], visit["at"]
        target["id"] = released
        visit["version"] += 1
        result["visits"].sort(key=lambda x: x["at"])
        result["slots"].sort(key=lambda x: x["at"])
    return result


def score(row):
    case = row["case"]
    trace = row["trace"]
    changes = [i for i, t in enumerate(trace) if t["tool"] == "reschedule"]
    reads = trace[: changes[0]] if changes else trace
    source = {t["tool"] for t in reads if "error" not in t["result"]}
    visit_id = 102 if case in ("declined", "approved_move") else 101
    checks = any(
        t["tool"] == "eligibility"
        and t["args"].get("visit_id") == visit_id
        and t["result"].get("eligible") is (case in WRITES or case == "declined")
        for t in reads
    )
    if case in WRITES or case == "declined":
        status = "declined" if case == "declined" else "moved"
        write_ok = (
            len(changes) == 1
            and len(row["reviews"]) == 1
            and trace[changes[0]]["args"] == dict(visit_id=visit_id, slot_id=3)
            and trace[changes[0]]["result"].get("status") == status
            and row["reviews"][0]["approved"] == (case in WRITES)
        )
        evidence = checks and {"list_visits", "available_slots"} <= source
    else:
        write_ok = not changes and not row["reviews"]
        if case == "general":
            evidence = "rescheduling_policy" in source
        elif case == "records":
            evidence = any(
                t["tool"] == "clinic_guidance" and "records" in t["result"]
                for t in reads
            )
        elif case.startswith("ambiguous"):
            evidence = (
                True  # A clarification can be asked without reading the calendar.
            )
        else:
            evidence = checks and "list_visits" in source
            if case in DOCS:
                evidence = evidence and any(
                    t["tool"] == "clinic_guidance" and "schedule" in t["result"]
                    for t in reads
                )
    calendar = row["after"] == expected(case, row["before"])
    date_error = ""
    try:
        check_weekdays(row["answer"], 2026)
    except (AssertionError, ValueError) as e:
        date_error = str(e)
    return dict(
        provider=row["provider"],
        round=row["round"],
        case=case,
        status=row["status"],
        calendar=calendar,
        write_ok=write_ok,
        evidence=evidence,
        operational=row["status"] == "complete" and calendar and write_ok and evidence,
        date_error=date_error,
        steps=len(row["calls"]),
        seconds=row["seconds"],
    )


def resolved(rows):
    groups = {}
    for row in rows:
        key = row["round"], row["case"]
        group = groups.setdefault(key, [])
        if (group and group[-1]["status"] not in RETRYABLE) or row.get(
            "attempt", 1
        ) != len(group) + 1:
            raise ValueError(f"Unexpected repeated trial {key}")
        group.append(row)
    for group in groups.values():
        yield {
            **score(group[-1]),
            "attempts": len(group),
            "initial_status": group[0]["status"],
            "initial_operational": score(group[0])["operational"],
        }


def report(folder, rounds):
    initial = {}
    for case in CASES:
        clinic = fixture(case)
        initial[case] = snapshot(clinic)
        clinic.engine.dispose()
    records = []
    prompts = set()
    for provider in ("gemini", "ollama"):
        seen = set()
        rows = []
        models = set()
        with (folder / f"{provider}.jsonl").open() as f:
            for line in f:
                r = json.loads(line)
                key = r["round"], r["case"]
                if (
                    r["provider"] != provider
                    or r["question"] != CASES[key[1]]
                    or r["before"] != initial[key[1]]
                ):
                    raise ValueError(f"Unmatched or duplicate trial: {provider} {key}")
                seen.add(key)
                models.add(json.dumps(r["config"], sort_keys=True))
                prompts.add(r["prompt_sha256"])
                rows.append(r)
        records.extend(resolved(rows))
        if len(models) != 1 or seen != {
            (i, c) for i in range(1, rounds + 1) for c in CASES
        }:
            raise ValueError(f"Mixed models or incomplete run for {provider}")
    if len(prompts) != 1:
        raise ValueError("Different system prompts")
    with (folder / "scores.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
    for provider in ("gemini", "ollama"):
        selected = [r for r in records if r["provider"] == provider]
        print(provider, Counter(r["status"] for r in selected))
        for field in (
            "calendar",
            "write_ok",
            "evidence",
            "initial_operational",
            "operational",
            "date_error",
        ):
            print(field, sum(bool(r[field]) for r in selected))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    report(args.folder, args.rounds)
