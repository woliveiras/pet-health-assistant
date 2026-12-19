# Contributing

Start with the [architecture](ARCHITECTURE.md) and [study design](docs/methodology.md). Use English for documentation, test names and synthetic fixtures.

1. State the question and the observable behavior you expect. For a scheduling change, specify the original visit, target, notice, approval and final calendar independently.
2. Keep deterministic checks in the scheduling service. Exercise the service as well as the chat when a rule affects both. Use stubs for offline tests.
3. Run `make check` and `make verify-results` from the root after [setup](docs/getting-started.md). Use `make format` to format code. Review [security guidance](SECURITY.md) before installing.
4. Save fresh runs under an unused directory in `runs/`. Never overwrite the archive to make a regression pass. Document protocol changes, failed calls, reviewer decisions and model identifiers separately.
5. Explain the change, limitations and checks in your pull request. Never attach credentials, actual medical records or unreviewed traces.

CI exercises both supported Python versions. Live model calls require explicit opt-in and may cost money. The core audit runs on pushes and pull requests. Weekly and manual runs also exercise both retrieval backends and audit the complete dependency set. Review Dependabot updates against both configurations.
