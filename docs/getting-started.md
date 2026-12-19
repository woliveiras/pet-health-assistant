# Getting started

A terminal agent helps a fictional household look up veterinary records and move existing appointments. The demo clock stays at December 14, 2026, 08:00 UTC. The interactive demo uses four cats. Kleber Maurício is the oldest, and Kassandra Helenna and Geremmyas Eduardo are the same age. Olga is the youngest. All birth dates are invented for testing. The application calculates age in completed years using the simulated clock. Kassandra Helenna’s visit is 36 hours away. Kleber Maurício’s vaccination visit qualifies for a change under the clinic’s 48-hour rule.

## Run the agent

From the repository root, use Python 3.12 or 3.13, uv and Make. Run `make setup` to install the locked dependencies. The app uses its own Python environment under `agent/`. Keep the original experiment's environment separate.

For local inference, start Ollama in one terminal and pull the model in another. This project uses port 11435. Check available disk space before downloading the model.

```sh
OLLAMA_HOST=127.0.0.1:11435 ollama serve
```

```sh
export OLLAMA_HOST=http://127.0.0.1:11435
export OLLAMA_BASE_URL="$OLLAMA_HOST"
ollama pull qwen3.5:9b
```

Run the article snippet, the replay and the agent in that second terminal. The snippet uses `OLLAMA_HOST`. The project checks `OLLAMA_BASE_URL` first, then `OLLAMA_HOST`, and defaults to port 11435. If Ollama already runs on port 11434, skip the server command and use 11434 in the first export. See [agent/.env.example](../agent/.env.example) for model settings.

```sh
uv run --project agent --locked pet-health --provider ollama --trace "Can I reschedule Kassandra's appointment for next Monday?"
```

For Gemini, copy `agent/.env.example` to `agent/.env` once and fill in `GEMINI_API_KEY` locally. Keep the key out of Git. The default provider sends conversation history and tool results to Gemini. Use synthetic data only.

```sh
uv run --project agent --locked pet-health --trace
```

Omit the question to chat. Type `/exit` to end the session. Try asking for a signed copy of a vaccination record or moving Kleber Maurício’s visit to Monday, December 21 at 08:00 UTC. Review the exact pet, original appointment and destination. Only typing `MOVE` at the confirmation prompt can authorize the change. Noninteractive requests cannot approve a move.

## Choose a knowledge backend

The CLI defaults to `--knowledge sqlite` with either provider. The three English notes use an in-memory SQLite FTS5 index with Porter stemming. For example, a search for “reschedule” can match “rescheduling”. Results are ranked by text relevance with ties ordered by document ID. A query with no matching terms returns no guidance. Use a Python build with FTS5 enabled.

For semantic retrieval, review [the optional dependency risks](../SECURITY.md) first. Use a disposable environment. The first search may download embedding weights.

```sh
make setup-retrieval
uv run --project agent --locked --extra retrieval pet-health --provider ollama --knowledge chroma "How do I get a signed vaccination record?"
make test-retrieval
```

The extra installs ChromaDB. The CLI flag selects it. If the package is missing the CLI explains how to install it. A direct `--proposal` skips document retrieval. Neither backend authorizes a change.

Run `make setup` again to remove optional packages from the project environment. Running a command without the extra can leave previously installed packages in place. The local embedding cache and existing Chroma data remain on disk.

## What persists

The LangGraph loop lets the model choose tools for up to ten model calls per turn. Pydantic checks change arguments. The scheduling service checks notice, availability and the reviewed booking version in a SQLite transaction. Alembic seeds one synthetic household on first use. SQLite rebuilds its guidance index for each session. The optional Chroma backend persists its collection in `agent/.data/chroma`. The interactive calendar uses `agent/.data/cats.sqlite`. The original demo database stays untouched. The comparison and live tests use the original Kassandra and Milo fixtures to keep the inputs identical across runs. Conversation history lasts for one session.

The CLI supports lookups and rescheduling. It has no real clinic integration, user authentication or clinical decision support. Review the service result printed for any attempted change. The terminal renders verified scheduling results from service records. A successful lookup can still refer to the wrong visit. Check the ID and destination before approval.

## Development

- `make audit-core` checks the default dependencies. `make audit-full` includes the optional extra. Both contact the advisory service.
- `make test-retrieval` exercises both repositories through the graph with scripted tool calls. The embedding model is real. No Gemini key or Ollama server is needed.
- `make lint` checks the agent with Ruff and verifies formatting. It also checks the historical Python files for syntax and common errors without rewriting them.
- `make format` applies safe lint fixes and formatting to the agent.
- `make check` runs lint and both offline test suites. Live tests are skipped.

### What the live tests cover

The [live tests](../agent/tests/test_live.py) let the model write the final reply. They exercise tool selection and calendar changes on the original two-pet fixture. The [interactive CLI](../agent/src/pet_health/cli.py) sets `proposals=True` and uses the verified scheduling path. A passing live test alone cannot tell you what the CLI would display.

- `make live` uses SQLite unless you pass `KNOWLEDGE=chroma`. This variable is independent of `PROVIDER`.
- `make live` or `make live PROVIDER=ollama` runs three Ollama scenarios with isolated in-memory calendars and a simulated reviewer. It uses exported environment variables or the local defaults. Model outputs can vary.
- `make live PROVIDER=gemini` runs the same three scenarios with Gemini and reads credentials from `agent/.env`. These calls use API quota and may incur charges.

In one run, Qwen declined a change with 36 hours left and advised waiting until 48 hours remained. The test passed because the model checked eligibility, mentioned 48 and left the calendar unchanged. Waiting would only reduce the time left. To inspect what reaches the user, follow the [verified proposal and chat tests](experiments/README.md#testing-the-decision-and-its-explanation).

## Why keep the original experiment?

In the [controlled experiment](../experiments/rescheduling/README.md), Python supplies the context. In the application, the model chooses whether to ask the scheduling service. If the agent gives a wrong answer, inspect the trace first. Replaying a case with the relevant facts supplied can help distinguish a missed lookup from an interpretation error.

Use the application for end-to-end evaluation. Comparing historical scores directly with the new agent would mix changes in prompts, tools and execution. New logs stay local under `runs/`. The [research archive](../results/business-logic-placement/README.md) includes selected synthetic runs.
