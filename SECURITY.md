# Security and privacy

This is a local research application for synthetic records. Do not use it to manage actual health records, expose it as a service or connect it to a clinic. Anyone with local access can read the demo database. The application has no authentication or tenant isolation.

## Dependency decision

Keep SQLite FTS5 as the default. Readers can replay the archived answers and verify the scores without ChromaDB. We retain the optional `retrieval` extra to repeat the historical guidance lookups. Installing it brings in both affected packages. Use a disposable environment with synthetic data if you need that comparison. Run `make setup` to restore the core profile afterward.

## Dependency review

On December 19, 2026, the core audit reported no known vulnerabilities in 61 packages. The full audit reported eight advisories in 122 packages. All eight apply to packages installed by the optional `retrieval` extra. ChromaDB introduces orjson into this dependency graph. A fresh resolution retained both versions and the audit listed no fixed versions.

- `make audit-core` excludes the retrieval extra from the locked audit. Use `make setup` to synchronize an existing environment to this profile.
- `make audit-full` includes the extra. It returns a failure while these findings remain open. No advisories are suppressed. These commands inspect dependency resolution and contact the advisory service. They do not inventory an existing environment.

| Package | Advisories |
| --- | --- |
| chromadb 1.5.9 | [PYSEC-2026-311](https://osv.dev/vulnerability/PYSEC-2026-311), [3813](https://osv.dev/vulnerability/PYSEC-2026-3813), [3814](https://osv.dev/vulnerability/PYSEC-2026-3814), [3815](https://osv.dev/vulnerability/PYSEC-2026-3815) |
| orjson 3.13.0 | [PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403), [4404](https://osv.dev/vulnerability/PYSEC-2026-4404), [4405](https://osv.dev/vulnerability/PYSEC-2026-4405), [4406](https://osv.dev/vulnerability/PYSEC-2026-4406) |

### Exposure and remaining risks

The ChromaDB advisories concern server-side collection configuration and authorization. The optional adapter selects the embedded Rust backend. It does not expose a server, accept remote model configuration from the chat or use server-side tenant permissions. Reassess before adding a service, shared tenancy, custom embedding configuration or untrusted collections.

The orjson advisories cover incorrect decoded keys, invalid memory access and serialization buffer errors. The local Chroma probe imported orjson but observed no calls to its loads or dumps functions during collection creation, insertion, query, update and reopening. The probe covered ordinary local inputs only. It cannot rule out other paths. Installing the extra leaves the affected packages present even with SQLite selected.

Use the default SQLite backend for routine use. Run optional studies in a disposable environment with trusted fixtures. Keep existing Chroma data private. Use `python3 scripts/report.py` to inspect the archive without installing the project.

### Monitoring

The core audit runs on pushes and pull requests. Scheduled Monday and manual GitHub Actions runs also check the full profile and run the retrieval tests in separate jobs. Dependabot checks the uv project, legacy requirements and GitHub Actions weekly. Review proposed fixes, rerun both audits and verify the evidence before upgrading. No workflow automatically merges changes.

## Keep private data local

- Keep credentials in `agent/.env` or exported environment variables. The example file has no usable key.
- Treat tool traces, provider errors, databases and new run logs as sensitive. Review every proposed export, including metadata and free text. Treat model responses as untrusted text.
- The interactive CLI defaults to Gemini. Select Ollama explicitly for local model calls. Only the optional Chroma backend may need an initial embedding download.
- If a key is exposed, revoke it at the provider before handling copies in files or history.

## Reporting

Email [contact@woliveiras.com](mailto:contact@woliveiras.com) privately to report a vulnerability in Pet Health Assistant. Include the affected version or commit, the impact you observed and the smallest steps needed to reproduce it with synthetic data.

Remove credentials, personal records and sensitive details from logs before sending them. Keep vulnerability reports out of public issues and pull requests.
