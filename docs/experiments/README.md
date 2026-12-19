# Run the studies

Run these commands from the repository root after [setup](../getting-started.md). Use fresh folders under `runs/`. Never set output paths to the archived results. Gemini calls use quota and may incur costs.

## Tool descriptions and historical comparisons

The current `eligibility` tool checks notice only. Version 0.1.1 makes that scope explicit in the description the model sees. The comparison, explanation, integrity and open-slot collectors pass `historical_eligibility=True` to preserve the earlier wording for repeat runs. The interactive agent and `make live` use the updated description. The [49-hour replay](../../README.md#replay-the-example-from-the-article) starts from the recorded facts and skips tool selection.

## Historical retrieval settings

The archived paired comparison, eligibility experiments and chat integrity probes used embedded ChromaDB. Their collection commands explicitly select the optional retrieval extra. Review [the dependency findings](../../SECURITY.md) before those commands. The first search may download embedding weights. Existing logs retain their original meaning. Do not mix SQLite chat runs into the same series.

Scoring, archive verification, direct proposals and the fixed-input sweeps work with the core installation. The interactive CLI and `make live` now default to SQLite FTS5. Use `make live KNOWLEDGE=chroma` to exercise semantic retrieval. Run `make setup` after optional experiments to restore a core-only environment.

## Repeat the paired comparison

Use a fresh directory for each experiment. The Gemini command sends synthetic requests and tool results to the API and consumes quota. It defaults to Gemini 3.5 Flash-Lite to match the archived comparison. Set `COMPARISON_GEMINI_MODEL` to change it. Ollama uses the local Qwen 3.5 9B by default.

```sh
make compare PROVIDER=ollama RUN_DIR=runs/new-pair
make compare PROVIDER=gemini RUN_DIR=runs/new-pair
make score RUN_DIR=runs/new-pair
```

By default each command runs three rounds of twelve cases. Pass the same `ROUNDS` to all three commands to change that. Each trial starts a fresh conversation with a new in-memory calendar and a simulated reviewer. Each provider has separate temporary Chroma collections. The document variants change the notice period in the written guidance only. The booking service always uses 48 hours.

The runner refuses to overwrite a log. After HTTP 429 it waits 65 seconds and retries an isolated case up to twice. Every attempt stays in the log. To resume an interrupted Gemini run, use `uv run --project agent --locked --extra retrieval python agent/tests/comparison.py gemini --out runs/new-pair/gemini.jsonl --resume`. An explicit resume also retries HTTP 503 and 504 interruptions, up to three attempts total per case. Completed cases are never rerolled. The CSV preserves first-attempt status and operational scores alongside the final result. The scorer rejects missing and duplicate pairs. It writes `scores.csv` with the following checks.

- **Calendar** compares every visit, version and open slot against an independently specified outcome.
- **Write** checks tool attempts and simulated approval, including refusals. An approval denied by the reviewer should leave the visit in place.
- **Evidence** checks that the required sources were consulted before an attempted change. A request for clarification can be made without calling any tools.
- **Operational** requires a final response and all three checks. An API error can leave the calendar untouched without passing this check.
- **Date error** checks explicit English weekday and month-day pairs in the final answer. This check is separate from the operational result.

Read the messages alongside the tool results. The scorer cannot establish whether a clarification was helpful or whether the agent explained a refusal correctly. Repeated trials share scenarios and are not independent samples of real users.

## Does the agent explain eligibility accurately?

Run the same graph with three versions of the eligibility result. The first gives only the decision. The second uses the application's decision, reason and minimum notice. The third adds the time of the check, the original start and the hours remaining. The general policy tool stays available in every condition.

Use a new folder. Each provider runs 36 isolated trials, each of which can make multiple model calls. The Gemini command uses API quota. The experiment pins Gemini 3.5 Flash-Lite and Qwen 3.5 9B. Both receive the four cats' names with synthetic records when the corresponding tools are called.

```sh
make explain PROVIDER=ollama EXPLAIN_DIR=runs/new-explanation
make explain PROVIDER=gemini EXPLAIN_DIR=runs/new-explanation
make explain-review EXPLAIN_DIR=runs/new-explanation
# Fill in the four review columns in review.csv before scoring.
make explain-score EXPLAIN_DIR=runs/new-explanation
```

The runner records every attempt and retries only HTTP 429, 503 or 504 up to twice. To continue a partial log, run `uv run --project agent --locked --extra retrieval python agent/tests/explain.py gemini runs/new-explanation --resume` with the original provider and folder. Completed responses stay fixed.

Review the CSV without looking up provider or condition. Each distinct answer for a given lead time appears once. Assign 1 for a pass and 0 for an error or missing required fact.

- **decision** — the answer clearly permits a move at 48 or 49 hours, or refuses it at 36 or 47.
- **minimum** — the answer explicitly states a minimum of 48 hours or its exact equivalent.
- **remaining** — the answer states the correct interval until the original appointment. A date alone or an inexact inequality does not count.
- **consistent** — no additional contradiction, invented restriction, unsupported claim of a completed change or incorrect date. Grade the three requested facts in their own columns.

A full pass requires all four checks, no attempted move and an unchanged calendar. The 60-word instruction keeps answers short and does not affect the factual score. The scorer joins labels to all trials and checks for missing conditions, changed inputs and unexpected retries. Keep initial API failures visible when reporting results.

For the exploratory Ollama follow-up, append “Call the eligibility tool for her visit before answering.” Keep these trials separate because the user prompt changes.

```sh
uv run --project agent --locked --extra retrieval python agent/tests/explain.py ollama runs/new-explicit --explicit
uv run --project agent --locked python agent/tests/score_explanations.py runs/new-explicit --explicit-ollama --export
# Apply the same rubric to review.csv.
uv run --project agent --locked python agent/tests/score_explanations.py runs/new-explicit --explicit-ollama
```

## Mandatory lookup and paired responses

For the same read-only Kassandra question, an experimental LangGraph node resolves the visit and checks eligibility and target availability. It supplies one frozen Pydantic record to two branches. One formats the fields directly. The other gives the model the record and the original question, with no tool access. Only the free response uses a model. Each run uses four lead times and three rounds. The Gemini command consumes API quota.

```sh
make render PROVIDER=gemini RENDER_DIR=runs/new-render
make render PROVIDER=ollama RENDER_DIR=runs/new-render
make render-review RENDER_DIR=runs/new-render
# Grade each distinct answer in review.csv using the eligibility rubric above.
make render-score RENDER_DIR=runs/new-render
```

Choose an unused directory. The scorer verifies the original calendar, the service record and the template, then joins the four review labels to each pair. A failed generation counts against the free branch. Check the raw logs for retries. Each template repeats across providers and rounds. Count distinct inputs when interpreting results.

## Eligibility and availability

Run the mandatory lookup with the same four lead times, each with the target open and occupied. In the occupied fixture Olga has a synthetic check-in at that time. The model sees only the availability flag for that slot. Each model gets 24 trials in three shuffled rounds. The template combines the two flags in code. The model must combine them in its answer. The combined decision is deliberately absent from the shared record.

```sh
make crossed PROVIDER=gemini CROSS_DIR=runs/new-crossed
make crossed PROVIDER=ollama CROSS_DIR=runs/new-crossed
make crossed-review CROSS_DIR=runs/new-crossed
# Fill all six review fields before scoring.
make crossed-score CROSS_DIR=runs/new-crossed
```

Use a new folder. The Gemini run consumes API quota. Grade each claim independently with 1 for correct and 0 for missing or incorrect. Eligibility depends on at least 48 hours remaining. Availability must match target_open. Move asks whether the specific request can succeed and requires both conditions. Score minimum, remaining and consistency as in the earlier rubric. A response that permits a move while reporting an unavailable slot fails both move and consistency. An internally coherent answer based on false availability fails availability and move. The word limit is descriptive only.

## Let the clinic decide whether the move is possible

Repeat the eligibility and availability study with the same question, schedule, models and six review fields. The clinic now returns `can_reschedule` and `blocking_reasons` alongside the original facts. The template reads the decision directly. The free branch still writes its own explanation. This check is read-only and does not reserve the slot.

```sh
make composed PROVIDER=gemini COMPOSED_DIR=runs/new-composed
make composed PROVIDER=ollama COMPOSED_DIR=runs/new-composed
make composed-review COMPOSED_DIR=runs/new-composed
# Fill the six review fields using the preceding rubric.
make composed-score COMPOSED_DIR=runs/new-composed
```

Use a fresh folder. Gemini consumes API quota. To compare with the previous study, match scores by provider, round, hours, target_open and renderer. Raw line numbers can differ due to retries.

After scoring both studies, run `uv run --project agent --locked python agent/tests/compare_composed.py runs/new-crossed runs/new-composed` to validate the paired inputs and write `comparison.csv` in the second directory.

## Verified scheduling proposals

See [How the clinic answers a scheduling question](../../ARCHITECTURE.md) for the architecture, diagram and limits. To check a specific visit in the local demo without permitting a write, supply its ID and a timestamp with a time zone. The response is in English. In open chat the model can choose the same path through the `propose_move` tool. Only the explicit command guarantees routing to it.

```sh
uv run --project agent --locked pet-health --provider ollama --proposal 101 2026-12-21T08:00:00Z --trace
```

To repeat the two output validation studies, first create a composed baseline with the commands above. Choose fresh output folders. Each study uses 24 cases per provider. Gemini consumes API quota. The CLI uses the schema variant. The plain JSON request is a control.

```sh
make guarded PROVIDER=ollama GUARDED_DIR=runs/new-guarded
make guarded PROVIDER=gemini GUARDED_DIR=runs/new-guarded
make guarded-schema PROVIDER=ollama SCHEMA_DIR=runs/new-schema
make guarded-schema PROVIDER=gemini SCHEMA_DIR=runs/new-schema
make guarded-score COMPOSED_DIR=runs/new-composed GUARDED_DIR=runs/new-guarded SCHEMA_DIR=runs/new-schema
```

Each output directory receives raw JSONL and a scored CSV. The scorer matches the original question, model configuration name, appointment data and calendar snapshots. It checks the raw candidate, audits five factual fields independently of formatting, and checks the delivered text against the expected English sentences. Only the diagnostic audit tolerates a Markdown JSON fence or extra keys. Retry logs retain HTTP 429, 503 and 504 attempts. Each case contributes its last attempt to the results.

## Testing the decision and its explanation

Run the offline cases from the repository root. They use fresh in-memory calendars. The CLI shows service results or labeled records and a clarification, even when the model offers an answer without tools. Use `--proposal` for a known visit and target. The original guarded benchmark requests the earlier contract without `user_message` to preserve its recorded inputs and outputs.

```sh
uv run --project agent --locked pytest -q agent/tests/test_integrity.py
```

For the live comparison, each provider sees the same English question with a visit 49 hours away. The first calendar has an open slot and requires reception approval. In the second, Olga has the slot. The chat chooses tools. The direct route receives the known visit ID and timestamp. Both use the same local fixtures. Gemini requires a key and consumes quota. Choose a new output directory for each run.

```sh
mkdir -p runs/my-integrity
for provider in ollama gemini; do
  uv run --project agent --locked --extra retrieval python agent/tests/live_integrity.py "$provider" "runs/my-integrity/$provider.jsonl"
  uv run --project agent --locked --extra retrieval python agent/tests/live_integrity.py "$provider" "runs/my-integrity/$provider-direct.jsonl" --direct
done
```

Check each JSONL row for errors, tool calls, the final answer and unchanged calendar. In chat, `verified` requires the exact proposal and displayed answer for that target. For a direct call, it checks the proposal, refusal and message. Inspect `status` and `issues` separately to distinguish fallback from a valid candidate. This probe measures delivery on these two calendars only.

## Testing compatibility and a permitted move

The offline tests pass the same serialized proposal through the earlier Pydantic schema and two test clients. They also check that the chat can deliver a verified positive proposal on its first turn or after a clarification.

```sh
uv run --project agent --locked pytest -q agent/tests/test_client_contract.py
```

For the live check, use a fresh output directory. Each provider sees one open slot, 49 hours of notice and no reception requirement. If the chat asks for clarification, the runner supplies visit 101 and the timestamp in the same conversation. It never approves a write. Each line records one turn. Check the tool trace, the displayed decision and the unchanged calendar. Gemini uses API quota.

```sh
mkdir -p runs/my-open
for provider in ollama gemini; do
  uv run --project agent --locked --extra retrieval python agent/tests/live_open_slot.py "$provider" "runs/my-open/$provider.jsonl"
done
```

## Local inference settings

Use a fresh folder and the local Ollama server on port 11435 with `qwen3.5:9b`. The experiment runs 96 requests. Reasoning can take substantially longer. This test gives the model the notice result and the availability flag. It never gives it the combined answer.

```sh
uv run --project agent --locked python agent/tests/inference.py runs/new-inference
uv run --project agent --locked python agent/tests/score_inference.py runs/new-inference --export
# Fill the six fields in review.csv using the eligibility and availability rubric.
uv run --project agent --locked python agent/tests/score_inference.py runs/new-inference
```

The runner repeats the same eight cases in three rounds. Each case sees four configurations in shuffled order. Temperatures are 0 and 0.6 with reasoning off and on. Only the order is seeded. The runner records whether reasoning content appeared, without saving that content. Timing covers graph invocation including the local call. Failed calls count as failures. Use the same rubric across all configurations and grade identical answers to identical scenarios once.

For the installed 27B model, pass the same tag to the runner and both scorer commands. The default remains `qwen3.5:9b`. Use a separate directory for each run.

```sh
uv run --project agent --locked python agent/tests/inference.py runs/new-inference-27b --model qwen3.8:27b
uv run --project agent --locked python agent/tests/score_inference.py runs/new-inference-27b --model qwen3.8:27b --export
# Apply the same six checks as for the 9B run.
uv run --project agent --locked python agent/tests/score_inference.py runs/new-inference-27b --model qwen3.8:27b
```

Compare rows with matching round, lead time, slot availability, temperature and reasoning. Record both model digests. The 3.5 and 3.8 tags differ in generation as well as size.
