.PHONY: setup lint format test check
setup:
	uv sync --project agent --locked

.PHONY: setup-retrieval audit-core audit-full test-retrieval
setup-retrieval:
	uv sync --project agent --locked --extra retrieval

audit-core:
	uv audit --project agent --locked --no-extra retrieval

audit-full:
	uv audit --project agent --locked

test-retrieval:
	PET_LIVE=0 PET_TEST_CHROMA=1 uv run --project agent --locked --extra retrieval pytest -q agent/tests/test_knowledge.py

lint:
	uv run --project agent --locked ruff check agent scripts
	uv run --project agent --locked ruff format --check agent scripts
	uv run --project agent --locked ruff check --isolated --select E4,E7,E9,F experiments petlab

format:
	uv run --project agent --locked ruff check --fix agent scripts
	uv run --project agent --locked ruff format agent scripts

test: export PET_LIVE := 0
test:
	uv run --project agent --locked pytest -q agent/tests
	uv run --project agent --locked python -m unittest discover -s experiments -t .

check: lint test

PROVIDER ?= ollama
KNOWLEDGE ?= sqlite
.PHONY: live
live: export PET_KNOWLEDGE := $(KNOWLEDGE)
live: export PET_PROVIDER := $(PROVIDER)
live:
	@case "$$PET_PROVIDER" in ollama|gemini) ;; *) echo "Use PROVIDER=ollama or PROVIDER=gemini"; exit 2 ;; esac
	@case "$$PET_KNOWLEDGE" in sqlite|chroma) ;; *) echo "Use KNOWLEDGE=sqlite or chroma"; exit 2 ;; esac
	PET_LIVE=1 uv run --project agent --locked $(if $(filter chroma,$(KNOWLEDGE)),--extra retrieval) pytest --tb=short -s -q agent/tests/test_live.py

RUN_DIR ?= runs/paired
ROUNDS ?= 3
.PHONY: compare score
compare:
	uv run --project agent --locked --extra retrieval python agent/tests/comparison.py "$(PROVIDER)" --rounds "$(ROUNDS)" --out "$(RUN_DIR)/$(PROVIDER).jsonl"

score:
	uv run --project agent --locked python agent/tests/score_trials.py "$(RUN_DIR)" --rounds "$(ROUNDS)"

EXPLAIN_DIR ?= runs/eligibility
.PHONY: explain explain-review explain-score
explain:
	uv run --project agent --locked --extra retrieval python agent/tests/explain.py "$(PROVIDER)" "$(EXPLAIN_DIR)"

explain-review:
	uv run --project agent --locked python agent/tests/score_explanations.py "$(EXPLAIN_DIR)" --export

explain-score:
	uv run --project agent --locked python agent/tests/score_explanations.py "$(EXPLAIN_DIR)"

RENDER_DIR ?= runs/render
.PHONY: render render-review render-score
render:
	uv run --project agent --locked python agent/tests/render.py "$(PROVIDER)" "$(RENDER_DIR)"

render-review:
	uv run --project agent --locked python agent/tests/score_render.py "$(RENDER_DIR)" --export

render-score:
	uv run --project agent --locked python agent/tests/score_render.py "$(RENDER_DIR)"

CROSS_DIR ?= runs/crossed
.PHONY: crossed crossed-review crossed-score
crossed:
	uv run --project agent --locked python agent/tests/render.py "$(PROVIDER)" "$(CROSS_DIR)" --crossed

crossed-review:
	uv run --project agent --locked python agent/tests/score_render.py "$(CROSS_DIR)" --crossed --export

crossed-score:
	uv run --project agent --locked python agent/tests/score_render.py "$(CROSS_DIR)" --crossed

COMPOSED_DIR ?= runs/composed
.PHONY: composed composed-review composed-score
composed:
	uv run --project agent --locked python agent/tests/render.py "$(PROVIDER)" "$(COMPOSED_DIR)" --composed

composed-review:
	uv run --project agent --locked python agent/tests/score_render.py "$(COMPOSED_DIR)" --composed --export

composed-score:
	uv run --project agent --locked python agent/tests/score_render.py "$(COMPOSED_DIR)" --composed

GUARDED_DIR ?= runs/guarded
SCHEMA_DIR ?= runs/guarded-schema
.PHONY: guarded guarded-schema guarded-score
guarded:
	uv run --project agent --locked python agent/tests/guarded.py "$(PROVIDER)" "$(GUARDED_DIR)"

guarded-schema:
	uv run --project agent --locked python agent/tests/guarded.py "$(PROVIDER)" "$(SCHEMA_DIR)" --schema

guarded-score:
	uv run --project agent --locked python agent/tests/score_guarded.py "$(COMPOSED_DIR)" "$(GUARDED_DIR)"
	uv run --project agent --locked python agent/tests/score_guarded.py "$(COMPOSED_DIR)" "$(SCHEMA_DIR)" --schema

.PHONY: verify-results
verify-results:
	uv run --project agent --locked python scripts/verify_results.py
