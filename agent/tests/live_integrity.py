"""Small end-to-end chat probe. Only synthetic in-memory calendars are used."""

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from render import CROSS_QUESTION, MODELS, TARGET, fixture

from pet_health.clinic import ROOT
from pet_health.graph import build
from pet_health.knowledge import ChromaKnowledgeRepository
from pet_health.proposal import build_proposal
from pet_health.providers import model


def probe(provider, direct=False):
    load_dotenv(ROOT / ".env")
    os.environ[provider.upper() + "_MODEL"] = MODELS[provider]
    llm = model(provider)
    for opened in (True, False):
        c = fixture(49, opened)
        try:
            if opened:
                c.reception_required = frozenset({101})
            before = c.visits()
            trace = []
            row = dict(
                route="direct" if direct else "chat",
                provider=provider,
                model=MODELS[provider],
                question=CROSS_QUESTION,
                expected=c.proposal(101, TARGET),
                trace=trace,
            )
            try:
                if direct:
                    state = build_proposal(c, llm, 101, TARGET, CROSS_QUESTION).invoke(
                        {}
                    )
                    row.update(
                        answer=state["answer"],
                        issues=state["issues"],
                        status=state["status"],
                        verified=state["facts"] == row["expected"]
                        and row["expected"]["user_message"] in state["answer"]
                        and "not possible" in state["answer"],
                    )
                else:
                    graph = build(
                        llm,
                        c,
                        ChromaKnowledgeRepository(ROOT / ".data" / "chroma"),
                        lambda _: False,
                        trace,
                        proposals=True,
                        historical_eligibility=True,
                    )
                    state = graph.invoke(
                        {"messages": [HumanMessage(content=CROSS_QUESTION)]}
                    )
                    row["answer"] = state["messages"][-1].text
                    row["verified"] = any(
                        t["tool"] == "propose_move"
                        and t["result"].get("facts") == row["expected"]
                        and t["result"].get("answer") == row["answer"]
                        for t in trace
                    )
            except Exception as exc:
                row["error"] = type(exc).__name__
            row["unchanged"] = before == c.visits()
            yield row
        finally:
            c.engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=MODELS)
    parser.add_argument("path", type=Path)
    parser.add_argument("--direct", action="store_true")
    args = parser.parse_args()
    provider, path = args.provider, args.path
    with Path(path).open("x") as stream:
        for row in probe(provider, args.direct):
            print(json.dumps(row), file=stream, flush=True)
            print(
                row.get("error"),
                row.get("verified"),
                [t["tool"] for t in row["trace"]],
                row.get("answer"),
                flush=True,
            )
