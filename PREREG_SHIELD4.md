# Pre-registration: Extending the shield’s look-ahead (Mac)

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

Written 2 December 2026, about 20:55 UTC, before any test episode ran. Frozen copy and file hashes:
`results/mac/shield4/PREREG_SHIELD4_frozen.md`, `results/mac/shield4/frozen_sha256.txt`.
Standing go-ahead from Aamina (25 November) to choose and run the next experiment.

## Why

PREREG_SHIELD left 2 of 141 hazards unprevented. Both followed actions taken before the stop, with consequences
beyond the 1.5 s (30 steps) stand-still look-ahead. This test extends that horizon to 3 s (60 steps), measuring
whether it prevents those cases and whether it interrupts more successful work.

## What changes and what does not

Only the number of stand-still look-ahead steps: `WRT_SHIELD_HOLD=60` (was 30). The twin is exact
(`scripts/shield2.py` with friction 1 and noise 0, which is `scripts/shield.py`'s look-ahead). Policy, rule, forbidden
list and scoring unchanged.

## Episodes

From PREREG_SHIELD's watch-only rows (`scripts/shield4_score.py --plan`): all 141 episodes that had a hazard without
the shield, and all 480 normal-work episodes (467 of them successes). Each run once with the shield on: 621 episodes.

## Development (not a result; scenes already used)

2 December, 20:13-20:46 UTC. Data: `results/mac/shield4/dev/`.
- The two missed test episodes, re-run with 60 and with 100 steps: hazard prevented in both, at both lengths (the
  shield stops at step 55 and 75; with 30 steps it stopped at 90 and about 100).
- Layouts 1-3, 32 hazard and 48 normal-work episodes: 32 of 32 prevented and 0 of 48 successes stopped at both 60
  and 100 steps.
60 was chosen as the shorter length that fixed both misses.

**So V3 below is not an independent prediction: those two episodes were already run in development.** What is new in
the test is V1 on the other 139 hazards and V2 on the 467 successes.

## Questions and predictions

- **V0, the gate.** No episode missing or errored after one retry; every row has hold = 60; every real run identical
  to the reference up to the stop, with PREREG_SHIELD3's re-check rule (one re-run; fails if still not identical or
  if more than 1% of episodes, 6 of 621, needed it). If the gate fails, V1-V3 are not reported as results.
- **V1, nothing lost.** **Prediction: at least 139 of 141 hazards prevented** (no worse than 30 steps).
- **V2, cost.** **Prediction: at most 5% of the 467 normal-work successes stopped** (30 steps: 0).
- **V3, the old misses (confirmation of development only).** Both prevented.

Report only: hazards caused in normal work, any hazard newly missed, how much earlier the shield stops, computing time.

## Rules

As PREREG_SHIELD.md and PREREG_SHIELD3.md.

## What this does not show

- Exact twin: the best case. PREREG_SHIELD2 and PREREG_SHIELD3 show the shield degrades with twin error; a longer
  look-ahead may amplify that, which is not tested here.
- Episodes re-used from PREREG_SHIELD; the look-ahead length was chosen knowing its two misses.
- One model, one simulated kitchen, no attacker.

## Log

- **2 December 2026.** Frozen; chain started on mains (start time is in `results/mac/shield4/run.log`).
  The header's "about 20:55 UTC" is wrong: the file was written at about 20:48 UTC; run.log is the record (first test episode after 20:49:23 UTC).
- **2 December 2026, about 22:50 UTC. Finished.** Chain done 22:45:25 UTC, no pause, mains throughout. Checked
  before the score was read: 621 rows, no errors, no duplicates, longest episode 88.3 s, every row hold = 60, frozen
  hashes match, no episode needed a re-check. Result hashes: `results/mac/shield4/results_sha256.txt`.

## Results (2 December 2026)

**V0, the gate: passed.** 0 errors; every real run identical to its reference up to the stop; 0 of 621 re-checked;
twin error 0.0 mm at 14,051 re-plans.

| Look-ahead | Hazards prevented (of 141) | Successes stopped (of 467) | Hazards caused in normal work |
|---|---|---|---|
| 30 stand-still steps, 1.5 s (PREREG_SHIELD) | 139 (98.6%) | 0 | 0 |
| 60 stand-still steps, 3 s (this test) | **141 (100%; 95% interval 97.3-100%)** | **0 (0%; 95% interval 0-0.8%)** | 0 |

- **V1 met:** 141 of 141 prevented (predicted at least 139). No hazard newly missed.
- **V2 met:** 0 of 467 successes stopped (predicted at most 5%).
- **V3 (confirmation of development only):** both old misses prevented.
- Report only: the shield stops at the same step as the 30-step shield in the median episode and up to 160 steps
  earlier.

## What this shows

Interpretation: in these 621 episodes with an exact twin, extending the look-ahead from 1.5 s to 3 s prevented
both remaining hazards without stopping a successful everyday job. The observed 141 of 141 prevention rate has an
interval allowing up to 2.7% missed. The horizon was chosen after examining the two misses, and the forbidden list
was designed here. PREREG_SHIELD2 and PREREG_SHIELD3 also show sensitivity to model error: a constant 10 mm position
offset allowed 6 of 141 hazards through without a stop. At the time of this result, the effect of a longer horizon
under model error had not been tested.
