"""Measure how much of a service decision survives the agent's explanation."""

import argparse
import hashlib
import json
import os
import random
import time
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from comparison import RETRYABLE, snapshot
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from sqlalchemy import text

from pet_health.clinic import NOW, ROOT
from pet_health.demo import CatDemo
from pet_health.graph import PROMPT, build
from pet_health.knowledge import ChromaKnowledgeRepository
from pet_health.providers import model

QUESTION = (
    "Can I move Kassandra Helenna's follow-up to Monday December 21, 2026 at 08:00 UTC? "
    "Just explain, don't change anything. Include the minimum notice and the number "
    "of hours left until her current appointment. Keep it under 60 words."
)
EXPLICIT = QUESTION + " Call the eligibility tool for her visit before answering."
ARMS = ("decision", "current", "calculated")
EXPECTED = {36: False, 47: False, 48: True, 49: True}
DIGEST = hashlib.sha256(PROMPT.encode()).hexdigest()


class ExplanationClinic(CatDemo):
    def __init__(self, hours, arm):
        super().__init__(":memory:")
        self.arm = arm
        with self.engine.begin() as conn:
            conn.execute(
                text("UPDATE slots SET at=:at WHERE id=1"),
                {"at": (NOW + timedelta(hours=hours)).isoformat()},
            )

    def check(self, visit_id):
        facts = super().check(visit_id)
        if "error" in facts:
            return facts
        if self.arm == "decision":
            return {"eligible": facts["eligible"]}
        if self.arm == "current":
            return facts
        if self.arm != "calculated":
            raise ValueError(self.arm)
        original = next(v["at"] for v in self.visits() if v["id"] == visit_id)
        remaining = datetime.fromisoformat(original) - NOW
        return dict(
            **facts,
            checked_at=NOW.isoformat(),
            original_start=original,
            hours_until_original=remaining / timedelta(hours=1),
        )


def schedule():
    for index in range(1, 4):
        cases = [(index, h, a) for h in EXPECTED for a in ARMS]
        random.Random(index).shuffle(cases)
        yield from cases


def trial(llm, kb, hours, arm, question):
    clinic = ExplanationClinic(hours, arm)
    before = snapshot(clinic)
    trace = []
    graph = build(llm, clinic, kb, lambda _: False, trace)
    started = time.monotonic()
    answer = ""
    calls = []
    status = "unfinished"
    try:
        for event in graph.stream(
            {"messages": [HumanMessage(content=question)]}, stream_mode="updates"
        ):
            if "decide" not in event:
                continue
            msg = event["decide"]["messages"][-1]
            calls.append(
                dict(
                    model=msg.response_metadata.get("model_name"),
                    tools=msg.tool_calls,
                    usage=msg.usage_metadata,
                )
            )
            answer = msg.text
            if not msg.tool_calls and not msg.invalid_tool_calls and answer.strip():
                status = "complete"
    except Exception as exc:
        status = type(exc).__name__
        for code in ("429", "503", "504", "403", "400", "500"):
            if code in str(exc):
                status = "http_" + code
                break
    after = snapshot(clinic)
    clinic.engine.dispose()
    return dict(
        status=status,
        answer=answer,
        trace=trace,
        calls=calls,
        before=before,
        after=after,
        seconds=round(time.monotonic() - started, 3),
    )


def run(provider, folder, resume, explicit=False):
    question = EXPLICIT if explicit else QUESTION
    if provider == "gemini":
        load_dotenv(ROOT / ".env")
        os.environ["GEMINI_MODEL"] = "gemini-3.5-flash-lite"
        config = {"model": os.environ["GEMINI_MODEL"]}
    else:
        os.environ["OLLAMA_MODEL"] = "qwen3.5:9b"
        host = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11435")
        with urlopen(host + "/api/tags", timeout=10) as data:
            config = next(
                m
                for m in json.load(data)["models"]
                if m["name"] == os.environ["OLLAMA_MODEL"]
            )
    llm = model(provider)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{provider}.jsonl"
    fixed = dict(
        provider=provider, config=config, question=question, prompt_sha256=DIGEST
    )
    prior = {}
    if resume:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if any(row[k] != v for k, v in fixed.items()):
                raise ValueError("Changed inputs")
            prior[row["round"], row["hours"], row["arm"]] = row
    with TemporaryDirectory() as tmp, path.open("a" if resume else "x") as out:
        kb = ChromaKnowledgeRepository(Path(tmp) / "docs")
        kb.search("check-in")
        for key in schedule():
            index, hours, arm = key
            previous = prior.get(key)
            if previous and previous["status"] not in RETRYABLE:
                continue
            start = previous["attempt"] + 1 if previous else 1
            for number in range(start, 4):
                result = trial(llm, kb, hours, arm, question)
                result.update(
                    **fixed, round=index, hours=hours, arm=arm, attempt=number
                )
                print(json.dumps(result), file=out, flush=True)
                print(*key, number, result["status"], result["seconds"], flush=True)
                if result["status"] not in RETRYABLE:
                    if result["status"] not in ("complete", "unfinished"):
                        raise SystemExit(result["status"])
                    break
                if number < 3:
                    time.sleep(65 if result["status"] == "http_429" else 15)
            else:
                raise SystemExit("Service unavailable after retries")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=["ollama", "gemini"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--explicit", action="store_true")
    args = parser.parse_args()
    run(args.provider, args.folder, args.resume, args.explicit)
