"""Render the study summary from scored trials using only the standard library."""

import csv
import sys
from pathlib import Path
from statistics import median


def read(root, study, name="scores.csv"):
    with (root / study / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def table(headers, data):
    print()
    for row in (headers, ["---"] * len(headers), *data):
        print("| " + " | ".join(map(str, row)) + " |")


def count(rows, key):
    return sum(int(r[key]) for r in rows)


def summary(root):
    print("# Scheduling study results")
    print("\n## Tool choice")
    lookups = []
    for study in ("eligibility", "eligibility-explicit"):
        rows = read(root, study)
        for provider in sorted({r["provider"] for r in rows}):
            group = [r for r in rows if r["provider"] == provider]
            lookups.append(
                [
                    study,
                    provider,
                    count(group, "attempts"),
                    len(group),
                    sum(r["eligible_lookup"] == "True" for r in group),
                ]
            )
    table(["Request", "Provider", "Attempts", "Trials", "Eligibility lookups"], lookups)
    print("\n## Free responses after a required lookup")
    print(
        "\nEach cell counts correct answers out of 24 replies across eight scenarios. Only 12 visits met the notice requirement and only six moves were possible. The decision columns include both the service decision and its reasons."
    )
    pairs = [
        r for r in read(root, "composed", "comparison.csv") if r["renderer"] == "free"
    ]
    labels = {
        "eligibility": "Notice eligibility",
        "availability": "Availability",
        "move": "Decision on the requested move",
        "minimum": "Minimum notice",
        "remaining": "Hours left",
        "consistent": "Consistent",
        "pass": "All six",
    }
    parts = [
        (provider, stage)
        for provider in ("ollama", "gemini")
        for stage in ("before", "after")
    ]
    table(
        [
            "What the answer got right",
            "Qwen facts",
            "Qwen decision",
            "Gemini facts",
            "Gemini decision",
        ],
        [
            [
                label,
                *[
                    count(
                        [r for r in pairs if r["provider"] == provider],
                        stage + "_" + key,
                    )
                    for provider, stage in parts
                ],
            ]
            for key, label in labels.items()
        ],
    )
    print("\n### Qwen by scenario")
    print(
        "\nEach cell covers three repetitions. A complete answer passes all six checks."
    )
    qwen = [r for r in pairs if r["provider"] == "ollama"]
    matrix = []
    for h in sorted({r["hours"] for r in qwen}, key=int):
        line = [h]
        for stage in ("before", "after"):
            for opened in ("True", "False"):
                group = [
                    r for r in qwen if r["hours"] == h and r["target_open"] == opened
                ]
                if len(group) != 3:
                    raise ValueError("Expected three matched repetitions")
                if count(group, stage + "_pass") == 3:
                    line.append("✓ Complete")
                elif count(group, stage + "_move") == 0:
                    line.append("× Wrong decision")
                elif count(group, stage + "_remaining") == 0:
                    line.append("− Missing interval")
                else:
                    line.append("Inspect individual replies")
        matrix.append(line)
    table(
        [
            "Hours",
            "Facts · open",
            "Facts · taken",
            "Decision · open",
            "Decision · taken",
        ],
        matrix,
    )
    both = sum(r["before_pass"] == r["after_pass"] == "1" for r in qwen)
    print(f"\n{both} matched pairs passed in both runs.")
    print("\n## Direct proposals")
    print(
        "\nThe renderer can use verified service facts even if the application rejects the candidate."
    )
    data = []
    for study in ("guarded", "guarded-schema"):
        rows = read(root, study)
        data.append(
            [study, len(rows), count(rows, "accepted"), count(rows, "delivered")]
        )
    table(["Mode", "Trials", "Candidates accepted", "Expected answers delivered"], data)
    print("\n## Inference settings")
    print(
        "\nThe model received separate facts. Times include the graph and the model call."
    )
    data = []
    for study, model in [
        ("inference", "Qwen 3.5 9B"),
        ("inference-27b", "Qwen 3.8 27B"),
    ]:
        rows = read(root, study)
        for t, b in sorted({(r["temperature"], r["reasoning"]) for r in rows}):
            group = [r for r in rows if (r["temperature"], r["reasoning"]) == (t, b)]
            seconds = median(float(r["seconds"]) for r in group)
            data.append(
                [
                    model,
                    t,
                    b,
                    len(group),
                    count(group, "move"),
                    count(group, "pass"),
                    f"{seconds:.2f}",
                ]
            )
    table(
        [
            "Model",
            "Temperature",
            "Reasoning",
            "Trials",
            "Correct move",
            "All six",
            "Median seconds",
        ],
        data,
    )


if __name__ == "__main__":
    summary(
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1] / "results/business-logic-placement"
    )
