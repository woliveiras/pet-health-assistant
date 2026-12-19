"""Run the same crossed calendar through the application proposal graph."""

import argparse
import json
import os
import time
from pathlib import Path

from comparison import RETRYABLE, snapshot
from dotenv import load_dotenv
from render import CROSS_QUESTION, MODELS, TARGET, cases, fixture, lookup

from pet_health.clinic import ROOT
from pet_health.proposal import SYSTEM, build_proposal
from pet_health.providers import model


def run(provider, folder, schema=False):
    if provider == "gemini":
        load_dotenv(ROOT / ".env")
    os.environ[provider.upper() + "_MODEL"] = MODELS[provider]
    llm = model(provider)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{provider}.jsonl").open("x") as stream:
        for index, hours, opened in cases(True):
            for attempt in range(1, 4):
                c = fixture(hours, opened)
                try:
                    before = snapshot(c)
                    row = build_proposal(
                        c, llm, 101, TARGET, CROSS_QUESTION, schema=schema, legacy=True
                    ).invoke({})
                    if (
                        row["facts"] != lookup(c, True).model_dump()
                        or snapshot(c) != before
                    ):
                        raise ValueError("Changed inputs or calendar")
                    row.update(
                        schema=schema,
                        provider=provider,
                        model=MODELS[provider],
                        question=CROSS_QUESTION,
                        system=SYSTEM,
                        before=before,
                        after=snapshot(c),
                        round=index,
                        hours=hours,
                        attempt=attempt,
                    )
                finally:
                    c.engine.dispose()
                print(json.dumps(row), file=stream, flush=True)
                print(
                    index,
                    hours,
                    opened,
                    attempt,
                    row["status"],
                    row["issues"],
                    flush=True,
                )
                if row["status"] not in RETRYABLE or attempt == 3:
                    break
                time.sleep(65 if row["status"] == "http_429" else 15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=MODELS)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--schema", action="store_true")
    args = parser.parse_args()
    run(args.provider, args.folder, args.schema)
