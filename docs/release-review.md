# Review before public release

The original snapshot is `v0.1.0`. The private review candidate `v0.1.1` adds a replay, clarifies the scoring table and tool descriptions, and enforces SQLite foreign keys. It retains the original recordings, labels and checksums. The experiments predate version control. The snapshot cannot establish which exact source revision produced every reply.

## Scope reviewed on December 19, 2026

At the time of the snapshot review, the remote contained one branch, `main`, and two annotated tags. The first commit (`ca37252`, `v0.1.0`) contains 115 files. The second (`efb2004`, `v0.1.1`) contains 116. Both commits would be visible in the public history. The 23 JSONL files (620 records) and 18 CSV files are identical across the two tags. Only the generated summary changed under `results/`.

## Evidence review

- [x] Read the [summary](../results/business-logic-placement/summary.md) and inspect the six changed decisions and six omitted intervals against the paired rows. Three omissions occurred in cases that had already failed. Fifteen pairs passed both times.
- [x] Review the [labeling criteria](experiments/README.md#eligibility-and-availability), repeated answers and single-reviewer limitations. See the [sensitivity check](methodology.md#sensitivity-to-an-ambiguous-answer). Seek independent review before making stronger claims.
- [x] Compare [direct proposals and chat](../results/business-logic-placement/integrity/) separately. Keep the two scripted follow-ups distinct from the original four chat cases.
- [x] Check [citation metadata](../CITATION.cff) against the author, version, repository and [MIT license](../LICENSE). Validate the citation against CFF 1.2.0.
- [x] Review the [provider terms and model cards](../NOTICE.md#reusing-recorded-replies). The archived CSV and JSONL files contain no citation fields or source URLs. We cannot reconstruct citation metadata omitted during collection.
- [x] The owner approved retaining the complete evidence in both snapshots for the planned release. The archive includes real pet names, fictional health and booking records, prompts, tool traces, generated replies, reviewer labels and the additional 27B sweep. The [environment notes](environment.md) include hardware, software versions and model digests. Git history retains author and committer details.

## Live smoke test limits

In a [free-response smoke test](getting-started.md#what-the-live-tests-cover) using SQLite, Qwen 3.5 9B correctly declined the change at 36 hours but suggested waiting until 48 hours remained. Waiting reduces the time left. The notice test checks the tool call and the stated minimum. It can pass despite incorrect advice. Review the full reply before drawing conclusions about explanation quality.

## Engineering review

- [x] Keep SQLite FTS5 as the default and retain ChromaDB for [optional historical comparisons](../SECURITY.md#dependency-decision). The core audit found no known vulnerabilities in 61 packages. The full audit failed with eight advisories in 122 packages, four each for ChromaDB and orjson. All ten retrieval tests passed. We restored the core profile afterward.
- [x] Check the tracked files and ignore rules for credentials, local calendars and new runs. Gitleaks 8.30.1 reported no leaks across both commits or the logs of ten GitHub Actions runs. No workflow artifacts were listed. A secret scan cannot establish consent to publish.
- [x] Reproduce the report and the 49-hour example from a clean copy of `v0.1.1`. The report matched the saved summary byte for byte. Offline checks and score verification passed. The tag CI passed on Python 3.12 and 3.13. The article URL returned HTTP 200.
- [x] Check access and remote refs. The repository was private at review time. Both tags point to their original commits.
- [x] The owner selected [direct email](../SECURITY.md#reporting) for private vulnerability reports.

## Release decision

Keep the repository private until the owner explicitly approves the visibility change. Before opening it, resolve any outstanding attribution questions and recheck changes since the snapshot review, including new commits, workflow logs and dependency advisories. Once the chosen tag is public, link the article to that tag and show readers how to run `python3 scripts/replay_conflict.py`.
