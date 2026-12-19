"""Recompute historical scores in an isolated directory without model calls."""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "results/business-logic-placement"
TESTS = ROOT / "agent/tests"


def run(script, *args):
    subprocess.run([sys.executable, TESTS / (script + ".py"), *args], check=True)


def verify_files():
    files = sorted(
        (p for p in ARCHIVE.glob("*/*") if p.suffix in {".csv", ".jsonl"}),
        key=lambda p: p.as_posix(),
    )
    manifest = "".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ARCHIVE).as_posix()}\n"
        for p in files
    )
    if manifest != (ARCHIVE / "SHA256SUMS").read_text():
        raise ValueError("Archived evidence differs from SHA256SUMS")
    for p in ARCHIVE.glob("integrity/*.jsonl"):
        turns = [json.loads(line) for line in p.read_text().splitlines()]
        expected = [False, True] if "-open" in p.name else ["-direct" in p.name] * 2
        if [t["verified"] for t in turns] != expected or not all(
            t["unchanged"] for t in turns
        ):
            raise ValueError(f"Unexpected chat outcome in {p.name}")


def rows(path):
    with path.open(newline="") as f:
        return list(csv.reader(f))


def replay(work):
    shutil.copytree(
        ARCHIVE, work, ignore=shutil.ignore_patterns("scores.csv", "comparison.csv")
    )
    run("score_trials", work / "paired")
    run("score_explanations", work / "eligibility")
    run("score_explanations", work / "eligibility-explicit", "--explicit-ollama")
    run("score_render", work / "render")
    run("score_render", work / "crossed", "--crossed")
    run("score_render", work / "composed", "--composed")
    run("compare_composed", work / "crossed", work / "composed")
    run("score_guarded", work / "composed", work / "guarded")
    run("score_guarded", work / "composed", work / "guarded-schema", "--schema")
    run("score_inference", work / "inference")
    run("score_inference", work / "inference-27b", "--model", "qwen3.8:27b")
    for path in [*ARCHIVE.glob("*/scores.csv"), ARCHIVE / "composed/comparison.csv"]:
        name = path.relative_to(ARCHIVE)
        if rows(path) != rows(work / name):
            raise ValueError(f"Recomputed scores differ in {name}")
    run_report = ROOT / "scripts/report.py"
    if (
        subprocess.check_output([sys.executable, run_report, work])
        != (ARCHIVE / "summary.md").read_bytes()
    ):
        raise ValueError("Summary differs from the recomputed report")


if __name__ == "__main__":
    verify_files()
    with tempfile.TemporaryDirectory() as tmp:
        replay(Path(tmp) / "study")
    print("Archived scores, comparison, chat outcomes and summary verified.")
