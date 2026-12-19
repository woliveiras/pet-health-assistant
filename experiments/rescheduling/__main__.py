import argparse
import json
from pathlib import Path

from petlab.ollama import Ollama
from .trial import CASES, DESIGNS, SCHEMA, evaluate, prepare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--think", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--model", default="llama3.2:latest")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    client = Ollama(args.model, args.port, args.think)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as log:
        for i in range(args.repeat):
            settings = {"temperature": 0, "seed": 42 + i, "num_predict": 128}
            for hours in ((36, None) if args.pilot else CASES):
                for state in ("current", "stale"):
                    for design in DESIGNS:
                        calendar, messages = prepare(design, state, hours)
                        response = client.generate(messages, SCHEMA, settings)
                        result = evaluate(calendar, hours, response)
                        record = dict(port=args.port, think=args.think,
                                      model=client.model, ollama=client.version, options=settings,
                                      repeat=i+1, repeats=args.repeat, hours=hours, state=state,
                                      design=design, messages=messages, schema=SCHEMA,
                                      response=response, **result)
                        print(json.dumps(record), file=log, flush=True)
                        print(hours, state, design, result["proposal"], result["service"], flush=True)


if __name__ == "__main__":
    main()
