import argparse
import json
import sys

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage

from .clinic import ROOT
from .demo import CatDemo
from .graph import build, utc_target
from .knowledge import repository
from .proposal import build_proposal
from .providers import model


def confirm(details):
    print("Proposed change", json.dumps(details, indent=2))
    return sys.stdin.isatty() and input("Type MOVE to confirm > ").strip() == "MOVE"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["gemini", "ollama"], default="gemini")
    parser.add_argument("--knowledge", choices=["sqlite", "chroma"], default="sqlite")
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--proposal", nargs=2, metavar=("VISIT_ID", "TARGET_ISO"))
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    try:
        llm = model(args.provider)
    except ValueError as exc:
        parser.error(str(exc))
    data = ROOT / ".data"
    data.mkdir(exist_ok=True)
    trace = []
    clinic = CatDemo(data / "cats.sqlite")
    if args.proposal:
        if args.question:
            parser.error("Use --proposal without a chat message.")
        try:
            visit_id = int(args.proposal[0])
            at = utc_target(args.proposal[1])
            state = build_proposal(
                clinic,
                llm,
                visit_id,
                at,
                f"Can I move visit {visit_id} to {at}? Explain notice, hours remaining and availability.",
            ).invoke({})
        except ValueError as exc:
            parser.error(str(exc))
        if args.trace:
            print(
                json.dumps(
                    {k: state[k] for k in ("facts", "status", "issues", "layout")}
                )
            )
        print(f"Visit {visit_id} to {at}.", state["answer"])
        return
    try:
        knowledge = repository(data, args.knowledge)
    except RuntimeError as exc:
        parser.error(str(exc))
    graph = build(llm, clinic, knowledge, confirm, trace, proposals=True)
    history = []
    while True:
        try:
            question = args.question or input("You > ")
        except EOFError:
            break
        if not question or question == "/exit":
            break
        trace.clear()
        state = graph.invoke({"messages": [*history, HumanMessage(content=question)]})
        history = state["messages"]
        for item in trace:
            if args.trace or item["tool"] == "reschedule":
                print(json.dumps(item, ensure_ascii=False))
        last = history[-1]
        if last.tool_calls or last.invalid_tool_calls or not last.text:
            print("No final answer. Check recorded changes before trying again.")
            break
        print(last.text)
        if args.question:
            break
