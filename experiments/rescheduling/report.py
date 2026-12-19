"""Replay a JSONL run locally and flag any divergence from its saved outcomes."""
import argparse
import json
from collections import Counter
from pathlib import Path

from .trial import CASES, DESIGNS, RULES, evaluate, prepare


def report(path):
    counts = Counter()
    seen = set()
    settings = None
    with path.open(encoding="utf-8") as log:
        for index, line in enumerate(log, 1):
            row = json.loads(line)
            key = row["repeat"], row["design"], row["state"], row["hours"]
            config = row["model"]["digest"], row["repeats"]
            if settings is None:
                settings = config
            if key in seen or settings != config:
                raise ValueError(f"Duplicate or mixed run at line {index}")
            seen.add(key)
            calendar, messages = prepare(*key[1:])
            replay = evaluate(calendar, row["hours"], row["response"])
            if messages != row["messages"] or any(row[k] != replay[k] for k in replay):
                raise ValueError(f"Context or outcome changed at line {index}")
            for field in ("valid", "action_ok", "minimum_ok", "calendar_ok"):
                counts[field] += int(row[field])
            counts["blocked"] += int(row["service"] == "blocked")
            print(*key, row["service"], row["proposal"] or row["validation_error"])
    if not seen:
        raise ValueError("Empty run")
    for mode, hours in (("pilot", (36, None)), ("matrix", CASES)):
        expected = {(r, d, s, h) for r in range(1, settings[1] + 1)
                    for d in DESIGNS for s in RULES for h in hours}
        if seen == expected:
            print(mode, len(seen), dict(counts))
            return counts
    raise ValueError(f"Incomplete or unexpected trial set ({len(seen)} rows)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    report(parser.parse_args().path)
