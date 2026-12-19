"""One eligible visit per provider, with at most one clarification."""

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from render import CROSS_QUESTION, MODELS, TARGET, fixture

from pet_health.clinic import ROOT
from pet_health.graph import CLARIFY, build
from pet_health.knowledge import ChromaKnowledgeRepository, KnowledgeRepository
from pet_health.providers import model

FOLLOW_UP = (
    f"Visit 101, target {TARGET}. Just check the proposal. Do not change anything."
)


def probe(llm, knowledge: KnowledgeRepository):
    clinic = fixture(49, True)
    try:
        expected = clinic.proposal(101, TARGET)
        assert expected["can_reschedule"] and expected["pet"] == "Kassandra Helenna"
        before = clinic.visits()
        trace = []
        graph = build(
            llm,
            clinic,
            knowledge,
            lambda _: False,
            trace,
            proposals=True,
            historical_eligibility=True,
        )
        history = []
        for question in (CROSS_QUESTION, FOLLOW_UP):
            trace.clear()
            row = {"question": question, "expected": expected}
            try:
                state = graph.invoke(
                    {"messages": [*history, HumanMessage(content=question)]}
                )
                history = state["messages"]
                answer = history[-1].text
                row["answer"] = answer
                row["verified"] = any(
                    t["tool"] == "propose_move"
                    and t["result"].get("facts") == expected
                    and t["result"].get("answer") == answer
                    and "Moving to that slot is possible." in answer
                    and "Nothing has been changed." in answer
                    for t in trace
                )
            except Exception as exc:
                row["error"] = type(exc).__name__
            row["trace"] = list(trace)
            row["unchanged"] = before == clinic.visits()
            yield row
            if not row.get("answer", "").endswith(CLARIFY) or not row["unchanged"]:
                break
    finally:
        clinic.engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=MODELS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    os.environ[args.provider.upper() + "_MODEL"] = MODELS[args.provider]
    knowledge = ChromaKnowledgeRepository(ROOT / ".data" / "chroma")
    with args.output.open("x") as stream:
        for row in probe(model(args.provider), knowledge):
            row.update(provider=args.provider, model=MODELS[args.provider])
            print(json.dumps(row), file=stream, flush=True)
            print(
                args.provider,
                row.get("error"),
                row.get("verified"),
                row["unchanged"],
                [t["tool"] for t in row["trace"]],
                row.get("answer", "")[-330:],
                flush=True,
            )
