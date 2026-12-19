# Scheduling evidence

[Summary tables and outcome matrix](summary.md) · [Study design](../../docs/methodology.md) · [Environment](../../docs/environment.md) · [Fresh runs](../../docs/experiments/README.md)

From the repository root, `python3 scripts/report.py` prints the summary from the scored CSVs. After setup, `make verify-results` verifies [checksums](SHA256SUMS), runs the scorers on temporary copies of the logs and labels, compares every score table and the matched comparison, verifies recorded chat outcomes and rebuilds the summary. It never requests fresh completions. A successful replay confirms consistency with the stored assessments. It cannot validate the original reviewer’s judgment.

| Folder | Evidence |
| --- | --- |
| [paired](paired/) | Two policy documents, tool traces, calendar state and retries across twelve cases |
| [eligibility](eligibility/) | Three response contracts and optional tool use |
| [eligibility-explicit](eligibility-explicit/) | Follow-up asking Qwen to call the tool |
| [render](render/) | Mandatory lookup, template and free answer |
| [crossed](crossed/) | Separate scheduling facts |
| [composed](composed/) | Added decision and reasons, plus matched comparison |
| [guarded](guarded/) | Prompt-only JSON request and application validation |
| [guarded-schema](guarded-schema/) | Provider schema and application validation |
| [integrity](integrity/) | Chat, direct proposals and scripted clarification |
| [inference](inference/) | Local 9B settings sweep |
| [inference-27b](inference-27b/) | Additional 27B sweep for comparison |

The [sensitivity check](../../docs/methodology.md#sensitivity-to-an-ambiguous-answer) shows how a different reading of one Qwen reply affects the inference sweep.

Each JSONL line is a saved record. Depending on the study it describes an attempt or a turn. In the integrity folder the two lines in each open-slot file belong to one conversation. CSV review sheets contain original model text, including Markdown bullets. Read them as text or use a CSV reader with formula evaluation disabled.

The selection excludes partial duplicate logs, pilot runs, local databases, provider console logs and working notes. Inputs and outputs are preserved in their original form, including incorrect statements. Treat them as observations. The checksums cover the JSONL and CSV files. Keep new runs in the ignored `runs/` directory.
