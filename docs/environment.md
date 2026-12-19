# Environment and provenance

The demo clock is fixed at 2026-12-14 08:00 UTC. The clinic, visit dates and rules are synthetic. Pet names come from the author’s household. The interactive demo and the historical experiments use different fixtures.

| Component | Recorded configuration |
| --- | --- |
| Agent | Python 3.12 or 3.13, [locked dependencies](../agent/uv.lock) |
| Preparation host | Apple M5 Pro, 48 GiB memory, macOS 27.2.1, uv 0.13.15 |
| Hosted study | `gemini-3.5-flash-lite` |
| Interactive Gemini default | `gemini-3.8-flash` unless overridden |
| Local inference sweep | Ollama 0.40.22, localhost port 11435 |
| Qwen 3.5 9B | `qwen3.5:9b`, digest `d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911` |
| Qwen 3.8 27B | `qwen3.8:27b`, digest `47951e4a666180bc2aedfc93c169472f2de783696fe196efbf063f5730ecf163` |

The current CLI uses SQLite FTS5 for guidance by default. Historical runs that searched guidance used ChromaDB 1.5.9. The [experiment commands](experiments/README.md) keep that backend explicit. The earlier controlled Python simulation has its own FTS5 search implementation.

The hardware row describes the machine at archive preparation. The historical records do not capture system load or a complete hardware inventory for each request. Latency includes graph invocation and the model call. The inference sweep fixes the order seed at 42 and leaves model sampling unseeded. It varies temperature and reasoning. The two Qwen tags also differ in model generation.

The archive predates the first repository commit. The current implementation evolved during the experiments. The lockfile describes the prepared checkout. We cannot identify a separate code revision for each historical run. Scripts verify the saved evidence against the current scorers. Fresh replies and timings may differ. The original controlled simulation uses its own [requirements](../requirements.txt).
