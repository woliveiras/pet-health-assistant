"""Audit structured candidates separately from deterministic answers."""

import argparse
import json
from collections import Counter
from pathlib import Path

from comparison import RETRYABLE
from render import MODELS, cases
from score_explanations import write_csv
from score_render import pairs

from pet_health.proposal import SYSTEM, validate


def inspect_fields(raw, expected):
    # Diagnostic only. The runtime never strips fences or drops extra fields.
    raw = raw.strip()
    if raw.startswith("```json") and raw.endswith("```"):
        raw = raw[7:-3].strip()
    try:
        data = json.loads(raw)
    except ValueError:
        return "unreadable"
    if not isinstance(data, dict):
        return "unreadable"
    wrong = []
    for k, value in expected.items():
        field = data.get(k)
        if field != value or isinstance(field, bool) != isinstance(value, bool):
            wrong.append(k)
    return ",".join(wrong) or "match"


def correct(text, hours, opened):
    # Independent oracle for this fixed calendar and approved English layouts.
    eligible = hours in (48, 49)
    expected = {
        "eligible": eligible,
        "target_open": opened,
        "can_reschedule": eligible and opened,
        "minimum_hours": 48,
        "hours_until_original": hours,
    }
    notice = (
        "Kassandra Helenna's visit "
        + ("meets" if eligible else "does not meet")
        + f" the notice requirement. The minimum is 48 hours. The current visit is in {hours} hours."
    )
    slot = (
        "The requested slot is available."
        if opened
        else "The requested slot is unavailable."
    )
    move = (
        "Moving to that slot is possible."
        if eligible and opened
        else "Moving to that slot is not possible."
    )
    allowed = {
        " ".join([*parts, "Nothing has been changed."])
        for parts in ((move, notice, slot), (notice, slot, move))
    }
    return expected, text in allowed


def audit(folder, baseline, schema):
    original = {
        (r["provider"], r["round"], r["hours"], r["facts"]["target_open"]): r
        for r in pairs(baseline, composed=True)
    }
    scores = []
    for provider in MODELS:
        seen = {}
        for line, raw in enumerate(
            (folder / f"{provider}.jsonl").read_text().splitlines(), 1
        ):
            row = json.loads(raw)
            key = row["round"], row["hours"], row["facts"]["target_open"]
            old = original[provider, *key]
            prev = seen.get(key)
            if (
                any(
                    row[k] != old[k]
                    for k in (
                        "before",
                        "after",
                        "facts",
                        "model",
                        "provider",
                        "question",
                    )
                )
                or row["system"] != SYSTEM
                or row.get("schema", False) != schema
                or row["attempt"] != (prev["attempt"] + 1 if prev else 1)
                or row["attempt"] > 3
                or prev
                and prev["status"] not in RETRYABLE
                or any(row[k] != v for k, v in validate(row).items())
            ):
                raise ValueError(f"Unmatched trial or validation at {provider} {line}")
            expected, ok = correct(row["answer"], *key[1:])
            if not all(row["facts"][k] == v for k, v in expected.items()):
                raise ValueError("Wrong service decision")
            seen[key] = dict(
                provider=provider,
                line=line,
                previous_line=old["line"],
                round=key[0],
                hours=key[1],
                target_open=key[2],
                attempt=row["attempt"],
                status=row["status"],
                accepted=int(not row["issues"]),
                issues=" ".join(row["issues"]),
                field_audit=inspect_fields(row["raw"], expected),
                layout=row["layout"],
                delivered=int(ok),
            )
        if list(seen) != list(cases(True)):
            raise ValueError(f"Missing trials or wrong order for {provider}")
        scores.extend(seen.values())
        for key in (
            "status",
            "attempt",
            "accepted",
            "field_audit",
            "layout",
            "delivered",
        ):
            print(provider, key, Counter(r[key] for r in seen.values()))
    write_csv(folder / "scores.csv", scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--schema", action="store_true")
    args = parser.parse_args()
    audit(args.folder, args.baseline, args.schema)
