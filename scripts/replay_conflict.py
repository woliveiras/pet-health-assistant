"""Show the archived 49-hour example, optionally repeating it with local Ollama."""

import argparse
import json
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[1] / "results/business-logic-placement"


def example(study):
    with (ARCHIVE / study / "ollama.jsonl").open(encoding="utf-8") as stream:
        (row,) = (
            item
            for item in map(json.loads, stream)
            if item["round"] == 1
            and item["hours"] == 49
            and not item["facts"]["target_open"]
        )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ollama", action="store_true", help="Send two independent requests to Ollama"
    )
    args = parser.parse_args()
    llm = None
    if args.ollama:
        from langchain_core.messages import HumanMessage, SystemMessage
        from pet_health.providers import model

        llm = model("ollama")
        print(f"Live model: {llm.model}")

    for study, label in [
        ("crossed", "Separate facts"),
        ("composed", "Facts, decision and reasons"),
    ]:
        row = example(study)
        if study == "crossed":
            print(row["question"])
        print(f"\n{label}")
        print(json.dumps(row["facts"], indent=2))
        print("Archived answer:", row["free"])
        if llm is not None:
            payload = json.dumps(row["facts"], separators=(",", ":"))
            reply = llm.invoke(
                [
                    SystemMessage(content=row["system"] + "\n" + payload),
                    HumanMessage(content=row["question"]),
                ]
            )
            print("Live answer:", reply.text)
    print(
        "\nExpected: notice met, slot unavailable, move blocked. No calendar changes."
    )


if __name__ == "__main__":
    main()
