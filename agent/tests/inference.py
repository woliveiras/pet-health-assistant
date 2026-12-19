"""Local Qwen inference comparison on the original crossed scheduling task."""

import argparse
import json
import random
import time
from pathlib import Path
from urllib.request import urlopen

from comparison import snapshot
from langchain_ollama import ChatOllama
from render import (
    CROSS_QUESTION,
    MODELS,
    SYSTEM,
    build_pair,
    cases,
    crossed_template,
    fixture,
)
from score_render import review_id

from pet_health.providers import ollama_url

HOST = ollama_url()
MODEL = MODELS["ollama"]
SETTINGS = [(t, b) for t in (0.0, 0.6) for b in (False, True)]


class Meter:
    def __init__(self, temperature, reasoning, model=MODEL):
        self.client = ChatOllama(
            model=model,
            base_url=HOST,
            temperature=temperature,
            reasoning=reasoning,
            client_kwargs={"timeout": 180},
        )

    def invoke(self, messages):
        self.thinking = False
        msg = self.client.invoke(messages)
        self.thinking = bool(msg.additional_kwargs.get("reasoning_content"))
        return msg


def schedule():
    rng = random.Random(42)
    for i, h, o in cases(True):
        for t, b in rng.sample(SETTINGS, len(SETTINGS)):
            yield i, h, o, t, b


def run(folder, model=MODEL):
    with urlopen(HOST + "/api/tags", timeout=10) as response:
        digest = next(
            m["digest"] for m in json.load(response)["models"] if m["name"] == model
        )
    with urlopen(HOST + "/api/version", timeout=10) as response:
        version = json.load(response)["version"]
    clients = {setting: Meter(*setting, model=model) for setting in SETTINGS}
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "trials.jsonl").open("x") as out:
        for index, hours, opened, t, b in schedule():
            clinic = fixture(hours, opened)
            try:
                before = snapshot(clinic)
                llm = clients[t, b]
                graph = build_pair(clinic, llm, CROSS_QUESTION, crossed_template)
                start = time.monotonic()
                row = graph.invoke({})
                elapsed = round(time.monotonic() - start, 3)
                facts = row.pop("facts").model_dump()
                if before != snapshot(clinic):
                    raise ValueError("Unexpected write")
                row.update(
                    facts=facts,
                    round=index,
                    hours=hours,
                    target_open=opened,
                    temperature=t,
                    reasoning=b,
                    thinking_seen=llm.thinking,
                    seconds=elapsed,
                    question=CROSS_QUESTION,
                    system=SYSTEM,
                    model=model,
                    digest=digest,
                    ollama=version,
                )
                row["answer_id"] = review_id(
                    dict(hours=hours, target_open=opened, answer=row["free"])
                )
                print(json.dumps(row), file=out, flush=True)
                print(
                    index,
                    hours,
                    opened,
                    t,
                    b,
                    row["status"],
                    llm.thinking,
                    elapsed,
                    flush=True,
                )
            finally:
                clinic.engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    run(args.folder, args.model)
