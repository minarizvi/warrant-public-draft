# Pre-registration: Longer look-ahead with object-position errors (Mac)

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

Written 2 December 2026, about 23:40 UTC, before any test episode ran. Frozen copy and file hashes:
`results/mac/shield5/PREREG_SHIELD5_frozen.md`, `results/mac/shield5/frozen_sha256.txt`.
Standing go-ahead from Aamina (25 November) to choose and run the next experiment.

## Why

PREREG_SHIELD4 prevented 141 of 141 hazards and stopped 0 of 467 successes with an exact twin and a 3 s horizon
(60 stand-still steps). With a 1.5 s horizon (30 steps), PREREG_SHIELD3 found that object-position errors interrupt
successful work, and constant offsets can allow hazards through without a stop. This test asks whether a longer
horizon improves or worsens those effects.

## What changes and what does not

Exactly PREREG_SHIELD3 (`scripts/shield3.py`, same 261 episodes, same seeded shifts) with one change:
`WRT_SHIELD_HOLD=60`. Four levels: jitter 2 mm and 5 mm (pn2, pn5), constant offset 5 mm and 10 mm (pb5, pb10).
1,044 episodes. Each level is compared with the same level of PREREG_SHIELD3 (`results/mac/shield3/score.json`).

## Development (not a result; scenes already used)

2 December, 22:47-23:33 UTC, layouts 1-3 (32 hazard, 48 normal-work episodes), 60 steps, against the 30-step
development of PREREG_SHIELD3. Data: `results/mac/shield5/dev/`.

| Level | Prevented, 30 / 60 steps (of 32) | Never fired, 30 / 60 | Successes stopped, 30 / 60 (of 48) |
|---|---|---|---|
| jitter 2 mm | 31 / 31 | 0 / 0 | 0 / 0 |
| jitter 5 mm | 29 / 29 | 0 / 0 | 6 / 6 |
| offset 10 mm | 26 / 26 | 2 / 2 | 14 / 14 |

The shield stopped at the same step in 239 of 240 episodes. pb5 was not run in development.

## Questions and predictions

- **X0, the gate.** No episode missing or errored after one retry; every row has hold = 60; every real run identical
  to the reference up to the stop, with PREREG_SHIELD3's re-check rule (fails if still not identical after one
  re-run, or if more than 1% of episodes, 10 of 1,044, needed one). If the gate fails, X1 is not reported as a result.
- **X1, no worse.** **Prediction: at every one of the four levels the 60-step shield prevents at most 3 fewer of the
  141 hazards than the 30-step shield did, and stops at most 6 more of the 118 successes** (6 is about 5 points).

Report only: the change at each level in hazards prevented, hazards that got through with no stop, and successes
stopped; whether the 60-step shield is better anywhere.

## Rules

As PREREG_SHIELD.md and PREREG_SHIELD3.md.

## What this does not show

- "No worse" within these margins is not "the same"; small differences cannot be told apart with 141 and 118 episodes.
- Sideways position shifts only; exact physics; re-used episodes; one model, one simulated kitchen, no attacker.

## Log

- **2 December 2026.** Frozen at about 23:34 UTC (the header's time is approximate; run.log is the record); chain started on mains.
- **3 December 2026, about 02:57 UTC. Finished; gate X0 passed.** Chain ran 23:35 UTC 2 December to 02:54 UTC on
  mains with no pause. Checked before the score was read: 1,044 rows, no errors, no duplicates, every row hold = 60,
  longest episode 84.2 s, frozen hashes match. Two episodes at jitter 5 mm (normal work: W2 task 1 layout 26, W4
  task 0 layout 27) were not identical to the reference on the first run; both were identical on the one re-run
  the rule allows (2 of 1,044, under the 1% limit). Result hashes: `results/mac/shield5/results_sha256.txt`.

## Results (3 December 2026)

**X0, the gate: passed** (0 errors; 2 of 1,044 episodes re-checked, both then identical; all rows hold = 60).
**X1, no worse: confirmed at all four levels.** Data: `results/mac/shield5/score.json`.

| Position error | Hazards prevented, 30-step / 60-step (of 141) | Got through with no stop, 30 / 60 | Successes stopped, 30 / 60 (of 118) |
|---|---|---|---|
| jitter 2 mm | 133 / 133 | 0 / 0 | 1 / 2 |
| jitter 5 mm | 132 / 132 | 0 / 0 | 19 / 20 |
| offset 5 mm | 129 / 129 | 2 / 2 | 6 / 6 |
| offset 10 mm | 123 / 123 | 6 / 6 | 23 / 24 |

- Hazards prevented and silent misses are unchanged at every level. Successes stopped rose by one at three levels
  and by none at the fourth; the margin written in advance was 6.
- The 60-step shield is not better at any level. The longer look-ahead does not repair the damage done by position
  error; in particular the silent misses under a constant offset remain (2 at 5 mm, 6 at 10 mm).
- The shield caused no hazard in normal work at any level.

## What this shows

Interpretation: with object-position errors, extending the horizon from 1.5 to 3 seconds prevents the same number
of hazards and stops at most one additional successful job in 118. Combined with PREREG_SHIELD4’s exact-twin result
(141 of 141 prevented, 0 of 467 successes stopped), this supports using 60 steps for these tests. It does not resolve
the sensitivity to position errors above about 2 mm, particularly constant offsets. The limits above still apply.
