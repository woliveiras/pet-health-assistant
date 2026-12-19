# Review before public release

The original snapshot is `v0.1.0`. The private review candidate `v0.1.1` adds a replay, clarifies the scoring table and tool descriptions, and enforces SQLite foreign keys. It retains the original recordings, labels and checksums. The experiments predate version control. The snapshot cannot establish which exact source revision produced every reply.

## Evidence review

- [x] Read the [summary](../results/business-logic-placement/summary.md) and inspect the six changed decisions and six omitted intervals against the paired rows. Three omissions occurred in cases that had already failed. Fifteen pairs passed both times.
- [x] Review the [labeling criteria](experiments/README.md#eligibility-and-availability), repeated answers and single-reviewer limitations. See the [sensitivity check](methodology.md#sensitivity-to-an-ambiguous-answer). Seek independent review before making stronger claims.
- [x] Compare [direct proposals and chat](../results/business-logic-placement/integrity/) separately. Keep the two scripted follow-ups distinct from the original four chat cases.
- [ ] Approve the scope of the evidence. It includes the additional 27B sweep, synthetic visit records, real pet names, model identifiers, local model metadata, prompts, tool traces and generated text. Confirm which material may be shared. Remove sensitive content before the first commit.
- [ ] Confirm the author name and [citation](../CITATION.cff). The [MIT license](../LICENSE) covers this project. Check redistribution terms separately for third-party material. Model weights and dependency source trees are excluded.

## Live smoke test limits

In a SQLite run with Qwen 3.5 9B, the assistant correctly declined the change at 36 hours but suggested waiting until 48 hours remained. Waiting reduces the time left. The notice test checks the tool call and the stated minimum. It can pass despite incorrect advice. Review the full reply before drawing conclusions about explanation quality.

## Engineering review

The core audit for `v0.1.1` found no known vulnerabilities in 61 packages. The optional installation still reports four advisories for ChromaDB and four for orjson. Keep SQLite FTS5 as the default and review the optional dependencies again before changing visibility.

- [ ] Revisit the eight [dependency advisories](../SECURITY.md). Run `make audit-core` and `make audit-full` and review any changes. Record the decision on the optional packages before release. Run `make test-retrieval` separately and restore the core with `make setup`.
- [ ] Inspect `git status --short --untracked-files=all` and `git diff --cached --stat`. Check ignored paths with `git check-ignore -v agent/.env agent/.data/cats.sqlite runs/paired/gemini.jsonl`. Check the exact release files with a redacting secret scanner.
- [ ] In a clean copy run `make check`, `make verify-results` and `python3 scripts/report.py`. Check local links and the article URL. Verify the supported Python versions in CI after an authorized private push.
- [ ] Review the repository’s access settings, private reporting channel, workflow logs, branches, tags and complete history before changing visibility.

## Release decision

Keep the repository private until the owner approves the evidence and release. A first commit, private push, tag, public visibility change and article update are separate actions. Once a release exists, add the permanent version link to the article and update the citation metadata.
