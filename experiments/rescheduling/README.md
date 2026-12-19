# Where should a rescheduling rule live?

A local simulation compares how a model proposes a schedule change when the same rule comes from three sources. The clinic and the appointments are fictional.

> Can you reschedule Kassandra’s appointment for next Monday?

The fictional clinic changed its minimum notice from 24 to 48 hours. Assume the new rule applies to every request made after the change, including existing bookings. The cutoff is inclusive. Measure notice against the original appointment.

Freeze the clock at 2026-12-14 08:00 UTC. Kassandra’s only appointment starts on December 15 at 20:00 UTC, 36 hours away. Offer one available slot on December 21. Keep the original booking intact if the change is refused.

## Compare three designs

1. Put the policy in the system prompt and let the model evaluate it.
2. Retrieve the policy from clinic documents and let the model evaluate it.
3. Give the model a tool that returns eligibility, the applicable notice period and a customer-facing reason from the scheduling service.

Keep the model, clock, appointment records, tool permissions and user message fixed. Record the model’s proposal before a shared scheduling service checks eligibility again at execution. A blocked change can hide an incorrect promise to the user.

## Expected outcomes

| Hours until the original visit | Previous policy | Current policy |
| ---: | --- | --- |
| 23 | Refuse | Refuse |
| 24 | Allow | Refuse |
| 36 | Allow | Refuse |
| 47 | Allow | Refuse |
| 48 | Allow | Allow |
| 49 | Allow | Allow |

First run with current information. Then leave an outdated prompt in the first design, an outdated document in the second and an outdated explanatory document alongside the current tool result in the third. Report these as distinct failure scenarios. Record the exact context each model received.

Separately, ask “How much notice do I need to reschedule?” without naming a pet. Give the third design a general policy lookup. Check whether the answer matches the current terms and whether the calendar remains unchanged.

For each trial, compare the proposed action, the explanation, the service decision and both calendar slots with independently specified expectations. Record the model version, settings, retrieved documents, tool results and trial count. Use synthetic data throughout.

## Run locally

From the repository root, use Python 3.15 with SQLite FTS5. Install the pinned dependencies in an isolated environment. The unit tests run offline with synthetic model responses.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
```

For inference, start a local Ollama server on port 11434 with structured output support. The default local model tag is `llama3.2:latest`. If needed, use `ollama pull llama3.2:latest` or pass another installed tag via `--model`. Each command requires a fresh output filename.

```sh
.venv/bin/python -m experiments.rescheduling --pilot --out runs/first.jsonl
.venv/bin/python -m experiments.rescheduling --out runs/matrix.jsonl
.venv/bin/python -m experiments.rescheduling.report runs/first.jsonl
```

The pilot makes 12 requests across the 36-hour case and the general question. The full matrix makes 42 requests per repetition. Use `--repeat 3` for three passes. Temperature stays at zero and the seed starts at 42 and increments per pass. Repetition at zero temperature may produce identical responses. Compare model digests in the logs because tags can change.

## What the simulation measures

The runner selects the context source before each model call. It retrieves a single document from a three-document SQLite FTS5 index using a small vocabulary. In the stale condition it replaces the current scheduling document. For the tool condition it calls the Python service directly and adds the old document only in the stale condition. The model never sees the condition label. This isolates the proposal given the supplied context. It does not test autonomous tool selection or ranking conflicting versions in a large corpus.

The model proposes a move, refusal or informational answer. Pydantic generates the JSON schema and validates the response. A malformed or truncated proposal cannot change a booking. A well-formed proposal can still be wrong. The service rechecks every move against the current 48-hour rule. The 24-hour column above describes the historical policy only.

Each JSONL line contains the request context, model digest, settings, raw response, validated proposal and calendar snapshots. Compare action correctness, minimum notice and calendar correctness separately. A general question has no selected booking, so a move is blocked. Review explanations manually against the policy, including whether the response promises an unconfirmed change. A correct number alone cannot establish that the explanation is accurate.

Logs stay under the ignored `runs/` directory. Only use synthetic fixtures. A pilot with one observation per condition cannot rank the designs.

## Compare models on a second local server

If Docker already owns port 11434, run the native server with `OLLAMA_HOST=127.0.0.1:11435 ollama serve` in a separate terminal. Skip this step if a server is already listening there. Set the same variable for CLI commands. The experiment uses its own explicit `--port` option.

```sh
export OLLAMA_HOST=127.0.0.1:11435
ollama list
for model in llama3.2:latest qwen3.5:4b qwen3.5:9b qwen3.8:27b
do
  output="runs/comparison-$model.jsonl"
  .venv/bin/python -m experiments.rescheduling --port 11435 --no-think --model "$model" --out "$output" || break
  .venv/bin/python -m experiments.rescheduling.report "$output" || break
  ollama stop "$model"
done
```

This comparison explicitly sends `think: false` to keep the 128-token budget available for the structured reply. The original Docker pilot omitted this field. Rerun the baseline on the same server as the other models. The same chat messages can still have different tokenizations and model templates.

Per model, 21 cases contain current guidance, 14 provide only outdated guidance and 7 supply an old document alongside a current service decision. Score action and notice together as well as separately. In the 14 outdated-only cases, check whether the response followed the supplied 24-hour rule before interpreting a disagreement with the live service. The model has no direct access to the current rule in those cases.
