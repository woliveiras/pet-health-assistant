"""Match scored trials and check that only the two decision fields changed."""

import argparse
import csv
from pathlib import Path

from score_explanations import write_csv
from score_render import CROSS_LABELS, pairs


def indexed(folder, composed):
    trials = {
        (t["provider"], str(t["line"])): t
        for t in pairs(folder, crossed=True, composed=composed)
    }
    with (folder / "scores.csv").open() as stream:
        for row in csv.DictReader(stream):
            trial = trials[row["provider"], row["line"]]
            if (
                str(trial["round"]) != row["round"]
                or str(trial["hours"]) != row["hours"]
                or str(trial["facts"]["target_open"]) != row["target_open"]
            ):
                raise ValueError("Score and log disagree")
            yield row, trial


def compare(baseline, current):
    keys = ("provider", "round", "hours", "target_open", "renderer")
    fixed = (
        "before",
        "after",
        "template",
        "question",
        "system",
        "model",
        "reported_model",
    )
    output = []
    for (old, prior), (new, trial) in zip(
        indexed(baseline, False), indexed(current, True), strict=True
    ):
        if any(old[k] != new[k] for k in keys) or any(
            prior.get(k) != trial.get(k) for k in fixed
        ):
            raise ValueError("Unmatched cases or changed inputs")
        blockers = []
        if trial["hours"] < 48:
            blockers.append("INSUFFICIENT_NOTICE")
        if not prior["facts"]["target_open"]:
            blockers.append("TARGET_SLOT_UNAVAILABLE")
        if trial["facts"] != dict(
            prior["facts"], can_reschedule=not blockers, blocking_reasons=blockers
        ):
            raise ValueError("Unexpected service result")
        pair = {k: old[k] for k in keys}
        for prefix, row in (("before", old), ("after", new)):
            pair.update(
                {f"{prefix}_{k}": row[k] for k in ("line", *CROSS_LABELS, "pass")}
            )
        output.append(pair)
    if len(output) != 96 or len({tuple(r[k] for k in keys) for r in output}) != 96:
        raise ValueError("Incomplete comparison")
    write_csv(current / "comparison.csv", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    compare(args.baseline, args.current)
