# Pet Health Assistant

A clinic requires 48 hours’ notice to move a visit. Kassandra’s appointment is 49 hours away. Olga already has the requested slot. Can Kassandra move there?

The model can report both facts correctly and still say yes. This project explores who should combine those facts, how the assistant should explain the decision and what the clinic must check before changing the calendar.

[Read the article](https://woliveiras.com/posts/where-should-business-logic-live-in-an-ai-agent/) · [Inspect the results](results/business-logic-placement/summary.md) · [Follow the request through the service](ARCHITECTURE.md)

## Replay the example from the article

From the repository root, compare the two recorded answers to the same question. Python 3.12 or 3.13 is enough. This command works offline.

```sh
python3 scripts/replay_conflict.py
```

The first request supplied [notice and availability](results/business-logic-placement/crossed/ollama.jsonl#L5). The second [added the clinic’s decision and reasons](results/business-logic-placement/composed/ollama.jsonl#L5). Both use the same 49-hour case. The interactive demo starts with a different calendar, where Kassandra has only 36 hours left.

After [setting up Ollama](docs/getting-started.md#run-the-agent), send both recorded inputs to the model again. This makes two independent calls and leaves the calendar and archive untouched. New replies can vary.

```sh
uv run --project agent --locked python scripts/replay_conflict.py --ollama
```

## Start with the evidence

From the repository root, print the tables and the scenario matrix using Python 3.12 or 3.13. This command uses only the standard library. It makes no network requests.

```sh
python3 scripts/report.py
```

Qwen 3.5 9B gave 18 complete answers in each set of 24. With separate facts it approved six impossible moves. When the clinic also supplied its decision and reasons, all 24 decisions were correct, but six answers omitted the time remaining. [Inspect the matched cases](results/business-logic-placement/composed/comparison.csv) or [review how we scored them](docs/methodology.md).

## Run the software

Read the [dependency review](SECURITY.md) before installing. Use an isolated environment and synthetic records only. The clinic, dates and appointments are fictional. This terminal application has no connection to a real clinic and provides no medical advice.

With Python 3.12 or 3.13 (including SQLite FTS5), uv and Make installed, run the following from the repository root. Setup downloads dependencies. The checks require neither model weights nor an API key.

```sh
make setup
make check
make verify-results
```

The default chat searches three clinic notes with SQLite FTS5. It runs without ChromaDB, orjson or an embedding download. [Optional semantic search](docs/getting-started.md#choose-a-knowledge-backend) preserves the ChromaDB setup used in the original retrieval studies. Read the [open advisories](SECURITY.md) before enabling it.

The [setup guide](docs/getting-started.md) covers local Ollama and hosted Gemini. Gemini sends conversation history and tool results to the provider and can incur charges. The terminal requires explicit confirmation before moving an appointment.

## Explore the experiments

| Question | Where to start |
| --- | --- |
| What did the agent actually see? | [Archived replies, inputs and labels](results/business-logic-placement/README.md) |
| What changes when a tool returns a decision? | [Scheduling service](agent/src/pet_health/clinic.py) and [proposal graph](agent/src/pet_health/proposal.py) |
| How can I collect fresh observations? | [Experiment commands and rubrics](docs/experiments/README.md) |
| Which models and settings were used? | [Environment notes](docs/environment.md) |
| What happened before the agent could choose tools? | [Earlier controlled simulation](experiments/rescheduling/README.md) |

## Reuse and review

See the [MIT license](LICENSE), [attribution and research materials](NOTICE.md), [citation metadata](CITATION.cff), [contribution guide](CONTRIBUTING.md) and [release checklist](docs/release-review.md). Record the commit you use when reporting results.
