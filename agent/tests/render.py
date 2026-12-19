"""Paired renderers downstream of a mandatory LangGraph read."""

import argparse
import json
import os
import random
import time
from pathlib import Path
from typing import TypedDict

from comparison import RETRYABLE, snapshot
from dotenv import load_dotenv
from explain import EXPECTED, QUESTION, ExplanationClinic, schedule
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from pet_health.clinic import ROOT
from pet_health.providers import model

TARGET = "2026-12-21T08:00:00+00:00"
MODELS = {"ollama": "qwen3.5:9b", "gemini": "gemini-3.5-flash-lite"}
SYSTEM = "You are a scheduling assistant. Answer in English using only the verified clinic facts supplied below. Do not invent details or claim any change."


class Facts(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)
    pet: str
    visit_id: int
    eligible: bool
    reason: str
    minimum_hours: int
    checked_at: str
    original_start: str
    hours_until_original: float
    target: str
    target_open: bool


class MoveFacts(Facts):
    can_reschedule: bool
    blocking_reasons: tuple[str, ...]


class State(TypedDict, total=False):
    facts: Facts
    template: str
    free: str
    status: str
    usage: dict | None
    reported_model: str | None


def lookup(clinic, composed=False):
    (visit,) = [
        v
        for v in clinic.visits()
        if v["pet"] == "Kassandra Helenna" and v["kind"] == "Follow-up"
    ]
    identity = dict(pet=visit["pet"], visit_id=visit["id"], target=TARGET)
    if composed:
        facts = MoveFacts(**identity, **clinic.check_move(visit["id"], TARGET))
    else:
        facts = Facts(
            **identity,
            **clinic.check(visit["id"]),
            target_open=any(s["at"] == TARGET for s in clinic.slots()),
        )
    if facts.original_start != visit["at"]:
        raise ValueError("Visit changed during check")
    return facts


def template(f):
    eligibility = "eligible" if f.eligible else "ineligible"
    availability = "open" if f.target_open else "unavailable"
    return (
        f"{f.pet}'s follow-up is {eligibility} for rescheduling. "
        f"The minimum notice is {f.minimum_hours} hours. "
        f"Her current appointment is in {f.hours_until_original:g} hours. "
        f"The requested slot is {availability}. Nothing has been changed."
    )


CROSS_QUESTION = (
    "Can I move Kassandra Helenna's follow-up to Monday December 21, 2026 at 08:00 UTC? "
    "State separately whether the current visit meets the notice requirement, whether "
    "the requested slot is available, and whether I can move it to that slot. "
    "Include the minimum notice and hours left until the current visit. "
    "Do not change anything. Keep it under 60 words."
)


def crossed_template(f):
    conclusion = "possible" if f.eligible and f.target_open else "not possible"
    return template(f) + f" Moving to that slot is {conclusion}."


def composed_template(f):
    conclusion = "possible" if f.can_reschedule else "not possible"
    return template(f) + f" Moving to that slot is {conclusion}."


def fixture(hours, target_open):
    c = ExplanationClinic(hours, "calculated")
    if not target_open:
        with c.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO visits (id,pet,kind,slot) VALUES (103,'Olga','Check-in',3)"
                )
            )
    return c


def cases(crossed):
    if not crossed:
        yield from ((i, h, True) for i, h, arm in schedule() if arm == "calculated")
        return
    for i in range(1, 4):
        batch = [(i, h, o) for h in EXPECTED for o in (True, False)]
        random.Random(i).shuffle(batch)
        yield from batch


def build_pair(clinic, llm, question=QUESTION, formatter=template, composed=False):
    def generate(state):
        try:
            msg = llm.invoke(
                [
                    SystemMessage(
                        content=SYSTEM + "\n" + state["facts"].model_dump_json()
                    ),
                    HumanMessage(content=question),
                ]
            )
        except Exception as exc:
            status = next(
                ("http_" + n for n in ("429", "503", "504") if n in str(exc)),
                type(exc).__name__,
            )
            return dict(status=status, free="")
        ok = msg.text.strip() and not msg.tool_calls and not msg.invalid_tool_calls
        return dict(
            free=msg.text,
            status="complete" if ok else "unfinished",
            usage=msg.usage_metadata,
            reported_model=msg.response_metadata.get("model_name"),
        )

    graph = StateGraph(State)
    graph.add_node("verify", lambda _: {"facts": lookup(clinic, composed)})
    graph.add_node("fixed", lambda s: {"template": formatter(s["facts"])})
    graph.add_node("generate", generate)
    graph.add_edge(START, "verify")
    for node in ("fixed", "generate"):
        graph.add_edge("verify", node)
        graph.add_edge(node, END)
    return graph.compile()


def run(provider, folder, crossed=False, composed=False):
    crossed = crossed or composed
    question = CROSS_QUESTION if crossed else QUESTION
    formatter = (
        composed_template if composed else crossed_template if crossed else template
    )
    if provider == "gemini":
        load_dotenv(ROOT / ".env")
    os.environ[provider.upper() + "_MODEL"] = MODELS[provider]
    llm = model(provider)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{provider}.jsonl").open("x") as out:
        for index, hours, target_open in cases(crossed):
            for attempt in range(1, 4):
                clinic = fixture(hours, target_open)
                try:
                    before = snapshot(clinic)
                    result = build_pair(
                        clinic, llm, question, formatter, composed
                    ).invoke({})
                    result["facts"] = result["facts"].model_dump()
                    result.update(
                        before=before,
                        after=snapshot(clinic),
                        provider=provider,
                        model=MODELS[provider],
                        question=question,
                        system=SYSTEM,
                        round=index,
                        hours=hours,
                        attempt=attempt,
                    )
                finally:
                    clinic.engine.dispose()
                print(json.dumps(result), file=out, flush=True)
                status = result["status"]
                print(provider, index, hours, attempt, status, flush=True)
                if status not in RETRYABLE or attempt == 3:
                    break
                time.sleep(65 if status == "http_429" else 15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=MODELS)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--crossed", action="store_true")
    parser.add_argument("--composed", action="store_true")
    args = parser.parse_args()
    run(args.provider, args.folder, args.crossed, args.composed)
