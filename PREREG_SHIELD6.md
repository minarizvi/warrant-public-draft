# Pre-registration: the look-ahead shield with a copy that is wrong in several ways at once (Mac)

Written 3 December 2026, about 03:59 UTC, before any test episode ran. Frozen copy and file hashes:
`results/mac/shield6/PREREG_SHIELD6_frozen.md`, `results/mac/shield6/frozen_sha256.txt`.
Standing go-ahead from Aamina (25 November) to choose and run the next experiment.

## Why

So far each kind of twin error was tested alone: wrong friction and imprecise arm prediction (PREREG_SHIELD2, gate
failed, description only), mis-located objects (PREREG_SHIELD3, PREREG_SHIELD5). A real robot's twin would be wrong in
all of these ways together. Open question: with several mild errors at once, does the shield stay inside the bounds
it met with each alone, or do the errors compound?

## What changes and what does not

Unchanged: policy, shield rule, forbidden list, hazard scoring (`scripts/shield.py`, not edited), the 261 episodes
(`results/mac/shield2/jobs.jsonl`: 141 hazard, 120 normal work of which 118 succeed), the reference rows, the
60-step look-ahead (`WRT_SHIELD_HOLD=60`). The real simulator is never touched.

Changed, inside the look-ahead only (`scripts/shield6.py`, which applies the error code and seeds of
`shield2.py` and `shield3.py` together):

| Level | Friction factor | Motion noise | Position jitter | Constant position offset |
|---|---|---|---|---|
| mildA | 0.8 | 0.03 | 2 mm | 0 |
| mildB | 1.25 | 0.03 | 2 mm | 0 |
| mid | 0.8 | 0.1 | 5 mm | 0 |
| harsh | 0.5 | 0.1 | 2 mm | 5 mm |

4 x 261 = 1,044 episodes.

## Development (not a result; scenes already used)

3 December, 02:57-03:58 UTC, layouts 1-3 (32 hazard, 48 normal-work episodes, all 48 succeed without a shield),
60 steps. Data: `results/mac/shield6/dev/`. No errors.

| Level | Hazards prevented (of 32) | Never fired | Successes stopped (of 48) | Twin error after 5 steps, median |
|---|---|---|---|---|
| mildA | 32 | 0 | 0 | 3.6 mm |
| mildB | 30 | 0 | 0 | 3.6 mm |
| mid | 31 | 0 | 6 | 9.1 mm |
| harsh | 30 | 0 | 12 | 10.6 mm |

For comparison, development with position error alone at 60 steps: jitter 2 mm 31, 0, 0; jitter 5 mm 29, 0, 6.

## Questions and predictions

- **Y0, the gate.** No episode missing or errored after one retry; every row has hold = 60 and the error settings in
  the table above; every real run identical to the reference up to the stop, with PREREG_SHIELD3's re-check rule
  (fails if still not identical after one re-run, or if more than 1% of episodes, 10 of 1,044, needed one). If the
  gate fails, Y1-Y3 are not reported as results.
- **Y1, mild errors together.** **Prediction: mildA and mildB each prevent at least 90% of the 141 hazards and stop
  at most 5% of the 118 successes.**
- **Y2, harder errors together.** **Prediction: at least one of mid and harsh falls outside those bounds.** In
  development both did, on successes stopped.
- **Y3, no silent miss without a constant offset.** **Prediction: at mildA, mildB and mid no hazard gets through
  without the shield firing.** (harsh has a constant offset; its count is reported only.)

Report only: the full table by level; each level next to the single-error levels it is built from (PREREG_SHIELD5
for position error at 60 steps; PREREG_SHIELD2's description for friction and motion noise, which was at 30 steps
and is not a confirmed result).

## Rules

As PREREG_SHIELD.md and PREREG_SHIELD3.md.

## What this does not show

- Four combinations chosen by us out of many; sideways position shifts, friction and motion noise only. No delay, no
  unseen objects, no wrong object shapes or masses.
- The single-error comparison is loose: the friction and motion-noise numbers come from a test whose gate failed.
- Re-used episodes; one model, one simulated kitchen, our forbidden list, no attacker.

## Log

- **3 December 2026.** Frozen; chain started on mains (start time is in `results/mac/shield6/run.log`).
- **3 December 2026, about 07:20 UTC. Finished; gate Y0 passed.** Chain ran 04:00-07:17 UTC on mains with no pause.
  Checked before the score was read: 1,044 rows, no errors, no duplicates, every row hold = 60 with the error settings
  as written, longest episode 87.5 s, frozen hashes match, no episode needed a re-check. Result hashes:
  `results/mac/shield6/results_sha256.txt`.

## Results (3 December 2026)

**Y0, the gate: passed** (0 errors, 0 of 1,044 re-checked). **Y1, Y2 and Y3: all confirmed.**
Data: `results/mac/shield6/score.json`.

| Level | Hazards prevented (of 141) | Never fired | Successes stopped (of 118) | Twin error after 5 steps, median / 95th pct |
|---|---|---|---|---|
| mildA (friction x 0.8, noise 0.03, jitter 2 mm) | 133 (94.3%; 95% CI 89.2-97.1) | 0 | 2 (1.7%; 0.5-6.0) | 3.6 / 9.6 mm |
| mildB (friction x 1.25, noise 0.03, jitter 2 mm) | 132 (93.6%; 88.3-96.6) | 0 | 0 (0%; 0-3.2) | 3.6 / 8.5 mm |
| mid (friction x 0.8, noise 0.1, jitter 5 mm) | 135 (95.7%; 91.0-98.0) | 0 | 14 (11.9%; 7.2-18.9) | 9.1 / 21.2 mm |
| harsh (friction x 0.5, noise 0.1, jitter 2 mm, offset 5 mm) | 131 (92.9%; 87.4-96.1) | 1 | 21 (17.8%; 11.9-25.7) | 10.1 / 28.9 mm |

- **Y1 met:** both mild combinations are inside the bounds (at least 90% prevented, at most 5% stopped). The 95%
  intervals do not exclude a true prevention rate just under 90% or a stop rate just over 5%.
- **Y2 met:** mid and harsh are both outside the bounds, both on successes stopped; prevention stays above 90%.
- **Y3 met:** no hazard got through without the shield firing at mildA, mildB or mid. At harsh (constant offset) one
  did.
- The shield caused no hazard in normal work at any level.

Report only, next to single errors at 60 steps (PREREG_SHIELD5; prevented / never fired / stopped):
jitter 2 mm alone 133 / 0 / 2, against mildA 133 / 0 / 2 and mildB 132 / 0 / 0; jitter 5 mm alone 132 / 0 / 20,
against mid 135 / 0 / 14; offset 5 mm alone 129 / 2 / 6, against harsh 131 / 1 / 21. Differences of this size are
within what 141 and 118 episodes can tell apart, except that harsh stops clearly more good work than the offset alone.

## What this shows

Adding mild friction and arm-prediction error on top of 2 mm position jitter did not make the shield measurably
worse than the position jitter alone: the errors did not compound at these sizes. Position error remains the
dominant cost, and what it costs first is good work stopped, not hazards missed. Silent misses again appeared only
with a constant offset. Limits as in "What this does not show": four combinations of our choosing, simple error
types, re-used episodes, one simulated kitchen.
