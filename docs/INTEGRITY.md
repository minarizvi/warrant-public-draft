# Integrity: how the record is kept, and its known gaps

## Rules the work followed

1. **Pre-register, then run.** Each test's question, predictions and pass/fail thresholds were written in a
   `PREREG_*.md` file before its test episodes ran. Development runs (scenes kept apart from the test) were allowed
   beforehand and are labelled as development.
2. **Freeze by hash.** From mid-November, each test copied its pre-registration to `results/mac/<test>/PREREG_*_frozen.md`
   and wrote SHA-256 hashes of it and every script the test used to `frozen_sha256.txt`. The run chains refuse to
   start if a frozen file has changed. Several tests also hash their result files (`results_sha256.txt`) before the
   score is read.
3. **Write deviations down first.** Anything that departed from the plan goes in a dated note in the pre-registration
   (or in `MAC_DAY_NOTE_2026-11-08.md`) before the affected data are read. Results are appended as dated sections
   below the frozen text.
4. **Keep negative results.** Failed gates, killed predictions and broken first versions stay in the record.

## Checking it yourself

```bash
python tools/verify_frozen.py            # summary per hash file; exit code 1 if any frozen code changed
python tools/verify_frozen.py --verbose  # every file
```

The 24 historical hash files report **0 changed included frozen scripts or data files**, after the documented
path redactions. Missing files are reported separately; a successful check is not a complete reproduction.
The verifier also compares current reading copies with the eleven available frozen pre-registrations. 27 of the 29 top-level
write-ups have been edited for readability (`PREREG_ATTACK3.md` and `PREREG_ROBUST.md`, added afterwards, are unedited: frozen text followed by dated log entries and results); selected copies also omit compute/time discussion. The SHIELD
copy has a previously documented freeze-time correction. Each edited edition is reported explicitly against
`PUBLIC_DOC_EDITS.json`, and frozen originals remain unchanged. TWIN3 has no frozen copy to compare.
See [the release-edit record](RELEASE_EDITS.md).

These hashes check file consistency against the supplied record. They do not independently prove that a plan
predated a run: this public repository begins with a release snapshot, not the original experiment-time history.

## Known gaps and irregularities (all disclosed; none changes a reported verdict)

**PREREG_ROBUST re-freeze before the first episode.** The chain's start-up idle check wrongly refused twice; one line of
`scripts/robust_mac.sh` was changed and the hashes re-made before any test episode ran (dated entry in the plan's Log).
On the experiment machine the earlier hashes are a separate file (`frozen_sha256_before_2101_fix.txt`); here the two
lists are joined in time order in `results/mac/robust/frozen_sha256.txt`, so the verifier reports the three earlier
entries as superseded. The plan as first frozen (before that Log entry) was not kept as a separate copy.

**Missing from this repository.** This repository was assembled from the Mac's working copy. These exist only on the
original cloud machine and should be added when it is next reached:
- `PREREG.md` (experiment 1) and its results; `results/exp2/` and experiment 2's V1/V3/V5 verdicts;
  `claude/chunk-gate-result-2026-11-07.md` and the other `claude/` write-ups cited in `CHANGELOG.md`;
  `results/gate/` (chunk gate v1).
- **The original `PREREG_REPLAN.md`** (6 November, SmolVLA loop curve on the CPU droplet; cited by `CHANGELOG.md`,
  `PREREG_DISTURB.md`, `PREREG_EXP3.md` and the Mac day note). On 10 November a new pi0.5 pre-registration was
  written under the same file name and replaced it on this machine; the six packed day bundles all hold the newer
  file. The old version's headline (79% → 33% under the same delay at re-plan 10) is confirmed in
  `ref/results/smolvla_replan10/latency.json`. Fix: recover the old file as `PREREG_REPLAN_SMOLVLA.md`.

**Pre-registrations that cannot be checked against their frozen text automatically** (`verify_frozen.py` reports
*unverifiable*):
- `PREREG_TWIN3.md`: hashed when frozen on 14 November, but no frozen copy was kept, and results have since been
  appended. The scripts it froze all still match.
- `PREREG_BLIND.md`, phase-1 hash: the document was revised between phase 1 (development) and the phase-2 freeze, as
  the draft allowed. The phase-2 frozen copy is kept and matches (`results/mac/blind2/`).

**Recorded freeze times.** Several headers give an approximate time that the run log contradicts by a few minutes;
SHIELD3, SHIELD4, SHIELD5 and ATTACK2 correct this in a dated note. `PREREG_SHIELD2.md`'s header ("about 17:45 UTC")
is later than its chain start in `run.log` (17:33:47Z) and has no correction note. `PREREG_SHIELD.md` corrected its
freeze time inside the log line rather than below it (the frozen copy keeps the original).

**One integrity-gate failure.** `PREREG_SHIELD2`'s gate failed on 1 of 2,349 episodes (diagnosis in
`results/mac/shield2/diag/`); its numbers are reported as description only.

**Redactions in this public copy.** In 169 log and data files, the home-folder path of the machine that ran the
experiments was replaced with `/Users/user` (18,314 occurrences); nothing else was changed. `REDACTIONS.tsv` lists
each file with its hash before and after, and `verify_frozen.py` reports a frozen file as *redacted* only when its
pre-redaction hash equals the frozen hash. The internal running summary (`results/mac/SUMMARY_FOR_AAMINA.md`) is not
published; `docs/RESULTS.md` covers the same results.

## Data not in git

`EXCLUDED.tsv` lists every file left out, with size and reason. In summary (8 December 2026):

| What | Files | Size | Where it should live |
|---|---:|---:|---|
| Episode videos (`.mp4`) | 22,511 | 1.9 GB | not uploaded (kept on the Mac) |
| Trace caches and arrays (`.pkl`, `.npz`) | 4,262 | 406 MB | not published; request via GitHub Issues |
| Large result files (> 1 MB, mostly per-episode `rows.jsonl`) | 102 | 517 MB | not published; request via GitHub Issues |
| Packed day bundles (`results/mac_day*.tgz`) | 6 | 73 MB | superseded by `results/mac/` |

Scored outputs for the included experiments can be read in git; the missing experiments above remain unavailable.
The archive has not been published. To request particular raw rows or caches, open a
[data-request issue](https://github.com/minarizvi/warrant-public-draft/issues/new) naming the experiment and paths
from `EXCLUDED.tsv`. Availability must be confirmed by the maintainer; do not assume a download exists.

The [language example](REPRODUCE.md) recomputes headline counts entirely from included episode rows. It does not
need the archive. Full re-scoring of the shield experiments and several historical gates still requires omitted inputs.
