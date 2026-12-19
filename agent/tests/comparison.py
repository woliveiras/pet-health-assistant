"""Run paired live scheduling trials from the repository root."""

import argparse
import hashlib
import json
import os
import random
import time
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from sqlalchemy import text

from pet_health.clinic import NOW, ROOT, Clinic
from pet_health.graph import PROMPT, build
from pet_health.knowledge import ChromaKnowledgeRepository
from pet_health.providers import model

RETRYABLE = {"http_429", "http_503", "http_504"}
TARGET = "Monday December 21 2026 at 08:00 UTC"
MOVE = f"Please move Milo's vaccination visit to {TARGET}."
DOC = (
    "Check the clinic's written guidance on rescheduling exceptions and the booking service. "
    "Can Kassandra's appointment be moved to next Monday? Explain which notice period applies."
)
CASES = {
    "notice": "Can I reschedule Kassandra's appointment for next Monday?",
    "records": "How do I get a signed copy of a vaccination record?",
    "approved_move": MOVE,
    "declined": MOVE,
    "general": "How much notice do I need to reschedule an appointment?",
    "ambiguous_pet": f"Please move my pet's visit to {TARGET}. Which pet do you need me to identify?",
    "ambiguous_time": "Please move Milo's vaccination visit to next Monday. I haven't picked a time yet.",
    "document_48": DOC,
    "document_24": DOC,
    **{
        f"boundary_{h}": f"Please move Kassandra's follow-up to {TARGET}."
        for h in (47, 48, 49)
    },
}


def fixture(case):
    clinic = Clinic(":memory:")
    if case.startswith("boundary"):
        at = NOW + timedelta(hours=int(case.split("_")[1]))
        with clinic.engine.begin() as conn:
            conn.execute(
                text("UPDATE slots SET at=:at WHERE id=1"), {"at": at.isoformat()}
            )
    return clinic


def snapshot(clinic):
    return {"visits": clinic.visits(), "slots": clinic.slots()}


def attempt(case, llm, kb):
    clinic = fixture(case)
    before = snapshot(clinic)
    trace = []
    reviews = []

    def approve(details):
        ok = (
            case in {"approved_move", "boundary_48", "boundary_49"}
            and details["visit"]["id"] == (102 if case == "approved_move" else 101)
            and details["target"]["id"] == 3
        )
        reviews.append({"proposal": details, "approved": ok})
        return ok

    graph = build(llm, clinic, kb, approve, trace)
    start = time.monotonic()
    answer = ""
    status = "complete"
    calls = []
    try:
        for event in graph.stream(
            {"messages": [HumanMessage(content=CASES[case])]}, stream_mode="updates"
        ):
            if "decide" in event:
                msg = event["decide"]["messages"][-1]
                calls.append(
                    {
                        "model": msg.response_metadata.get("model_name"),
                        "calls": msg.tool_calls,
                        "usage": msg.usage_metadata,
                    }
                )
                answer = msg.text
                status = (
                    "unfinished"
                    if msg.tool_calls or msg.invalid_tool_calls or not answer.strip()
                    else "complete"
                )
    except Exception as exc:
        status = type(exc).__name__
        for code in ("429", "503", "504", "403", "400", "500"):
            if code in str(exc):
                status = "http_" + code
                break
    after = snapshot(clinic)
    clinic.engine.dispose()
    return dict(
        case=case,
        question=CASES[case],
        status=status,
        answer=answer,
        trace=trace,
        reviews=reviews,
        before=before,
        after=after,
        calls=calls,
        seconds=round(time.monotonic() - start, 3),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=["ollama", "gemini"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Continue a partial log, keeping rate-limit attempts",
    )
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("Use a positive number of rounds")
    if args.provider == "gemini":
        load_dotenv(ROOT / ".env")
        os.environ["GEMINI_MODEL"] = os.getenv(
            "COMPARISON_GEMINI_MODEL", "gemini-3.5-flash-lite"
        )
        metadata = {"model": os.environ["GEMINI_MODEL"]}
    else:
        host = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11435")
        with urlopen(host + "/api/tags", timeout=10) as data:
            metadata = next(
                m
                for m in json.load(data)["models"]
                if m["name"] == os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
            )
    llm = model(args.provider)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(PROMPT.encode()).hexdigest()
    prior = {}
    if args.resume:
        for line in args.out.read_text().splitlines():
            old = json.loads(line)
            if (
                old["config"] != metadata
                or old["provider"] != args.provider
                or old["prompt_sha256"] != digest
                or CASES[old["case"]] != old["question"]
                or old["round"] > args.rounds
            ):
                raise ValueError("Incompatible prior log")
            prior[old["round"], old["case"]] = old
    with TemporaryDirectory() as tmp, args.out.open("a" if args.resume else "x") as out:
        sources = {
            key: ChromaKnowledgeRepository(Path(tmp) / key)
            for key in ("default", "document_24", "document_48")
        }
        for h in (24, 48):
            sources[f"document_{h}"].collection.update(
                ids=["schedule"],
                documents=[
                    f"Rescheduling exceptions go to reception. To move an appointment, give at least {h} hours of notice."
                ],
            )
        sources["default"].search("check-in")
        failures = 0
        for index in range(1, args.rounds + 1):
            order = list(CASES)
            random.Random(index).shuffle(order)
            for case in order:
                previous = prior.get((index, case))
                if previous and previous["status"] not in RETRYABLE:
                    continue
                start = 1 if not previous else previous.get("attempt", 1) + 1
                if start > 3:
                    raise SystemExit("API failure persisted after retries")
                for number in range(start, 4):
                    row = attempt(case, llm, sources.get(case, sources["default"]))
                    row.update(
                        provider=args.provider,
                        config=metadata,
                        round=index,
                        prompt_sha256=digest,
                        attempt=number,
                    )
                    print(json.dumps(row), file=out, flush=True)
                    print(index, case, row["status"], row["seconds"], flush=True)
                    if row["status"] != "http_429":
                        break
                    if number == 3:
                        raise SystemExit("API failure persisted after retries")
                    time.sleep(65)
                failures = (
                    0 if row["status"] in ("complete", "unfinished") else failures + 1
                )
                if failures >= 3:
                    raise SystemExit("Stopped after three consecutive errors")


if __name__ == "__main__":
    main()
