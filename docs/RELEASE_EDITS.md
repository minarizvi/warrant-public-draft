# Public-release edits — 9 December 2026

The 27 top-level experiment write-ups have also been edited for readability. Titles, motivation paragraphs and
interpretations now use more direct language. Promotional phrasing has been removed, and explanations of observed
behaviour no longer imply that the experiments measured a policy's internal understanding. Methods, prompts,
prediction thresholds, numerical results, negative findings and caveats retain their meaning. Tables, inline code
and dated incident and run logs are unchanged. Frozen copies, scripts that ran or scored experiments, and data are
unchanged.

The versions immediately before this prose edit are available at
[the preceding commit](https://github.com/minarizvi/warrant-public-draft/tree/3d52c407aa545f1fdfc1582e253ea899b5fcb4cd).
`pre_prose_edit_sha256` in `PUBLIC_DOC_EDITS.json` identifies those versions. The record retains the earlier
`original_sha256` values, so the earlier release edits remain traceable. Editing a reading copy does not establish
that its original plan predated the experiment; the historical limitations in [INTEGRITY.md](INTEGRITY.md) still apply.

The verifier now reports `edited` when a historical document hash matches a recorded pre-edit or frozen version,
the current reading-copy hash matches the manifest, and any preserved frozen copy also matches. This distinguishes
declared prose edits from unexplained changes. Pre-edit hashes in this manifest are declarations checked against
repository history during the edit, not a substitute for the original experiment-time record.

The earlier release edit omitted compute/time discussion from selected public reading copies at the maintainer's request. Task-success effects, false
alarms, harms, predictions, negative results, control delays, look-ahead horizons and incident logs remain part of
the research record. The raw scores, historical scripts, hash files and frozen preregistration copies are unchanged;
they may still contain resource measurements.

`PUBLIC_DOC_EDITS.json` records each edited preregistration's original and current SHA-256 and, where available,
the frozen-copy SHA-256. The original reading copies can be inspected at
[the initial release snapshot](https://github.com/minarizvi/warrant-public-draft/tree/949cec92ae2bceea354fabb7d48c35cc5ce46219).
These are explicitly edited reading copies, not claims that their bytes are the frozen originals.

The verifier checks the current edition hashes and the nine available frozen/current pairs separately from the
historical manifests. The pre-existing SHIELD timestamp correction is also listed explicitly. TWIN3 and BLIND's
development-phase document remain unverifiable against the unavailable historical versions described in
[INTEGRITY.md](INTEGRITY.md).

Other release changes narrow README claims, bring the reused-evaluation caveat alongside the shield result, cite
prior work, add a count-reproduction example and chart, correct the self-test failure path, and provide a portable
launcher for individual Python scripts. No new robot experiments or model evaluations were performed for this edit.
