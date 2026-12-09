# Pre-registration: Re-plan interval and pi0.5 observation latency (Mac)

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 10 November 2026, 19:18 UTC. Written after the `PREREG_DELAY.md` results were read (re-plan 5: a 200 ms stale image costs
29.2 points, both delays 56.9) and before any episode below. No smoke test at re-plan 10 with delays has been run.*

## Why

`PREREG_DELAY.md` proposed that pi0.5 re-planning every 5 steps from an outdated image could cause over-correction.
This test asks whether executing more of each plan reduces the effect. The checkpoint emits 10-step chunks, so
re-plan 10 is the longest interval available.

## Setup

As `PREREG_DELAY.md` with one change: **re-plan 10** instead of 5. pi0.5-LIBERO (PyTorch port, MPS, seeded noise,
224 px), the 72 scenes of block F, nominal otherwise, same seeds. `scripts/latency_budget.py --replan 10 --conditions
0,0 0,4 3,4`, fresh cache `results/mac/cache_pi05_r10_delay`, out `results/mac/pi05_delay_r10`. (c, o) = command delay
c steps, observation latency o steps; one step = 50 ms. Re-plan 5 numbers are those of `PREREG_DELAY.md` (same scenes,
same seeds, paired by scene).

## Predictions (Wilson 95% CIs; exact McNemar on scene pairs)

- **R0 (gate):** success at re-plan 10, (0,0), is ≥ 85% (61/72); ≤ 5% of episodes crash. Otherwise nothing below is scored.
- **R1 (camera delay alone):** the drop from (0,0) to (0,4) at re-plan 10 is at least 10 points smaller than at re-plan 5
  (29.2), i.e. ≤ 19.2 points. *Fails* if it is ≥ 26 points. In between: undecided.
- **R2 (absolute):** success at (0,4) is ≥ 10 points higher at re-plan 10 than at re-plan 5 (46/72, 64%). Paired McNemar
  reported. *Fails* if the difference is < 3 points.
- **R3 (both delays):** the drop from (0,0) to (3,4) at re-plan 10 is at least 15 points smaller than at re-plan 5 (56.9),
  i.e. ≤ 41.9 points. *Fails* if it is ≥ 52 points.
- **Report, no test:** per-task splits, median steps to success.

## Rules

Scoring script `scripts/replan_score.py`, written before the data are read. Crashed episodes are re-run once.

## What this does not show

Re-plan intervals above 10 (the checkpoint cannot), other delays, why the policy is sensitive, or real hardware. A
protective effect here says the setting matters, not that it is safe.

## Results (10 November 2026, 19:53 UTC; `results/mac/pi05_delay_r10/score.json`; 216 episodes, 35 min, 0 crashes)

- **R0 met:** re-plan 10, no delay: 70/72 (97%, CI 90–99%).
- **R1 failed:** with the camera image 200 ms late, re-plan 10 falls to **50/72 (69%, CI 58–79%)**, a drop of **27.8
  points**, against 29.2 at re-plan 5. The prediction was a drop ≤ 19.2; the fail line was ≥ 26.
- **R2 not met (undecided):** success at (0,4) is 5.6 points higher at re-plan 10 (50 vs 46 of 72); 10 scenes succeed
  only at re-plan 10 and 6 only at re-plan 5; McNemar p = 0.45. Prediction ≥ 10 points; fail line < 3.
- **R3 not met (undecided):** both delays, (3,4): **33/72 (46%, CI 35–57%)**, a drop of 51.4 points against 56.9 at
  re-plan 5. Prediction ≤ 41.9; fail line ≥ 52. Paired: 14 scenes only at re-plan 10, 7 only at re-plan 5, p = 0.19.
- **Report:** median steps to success 86 (0,0), 140 (0,4), 213 (3,4), as at re-plan 5 (86, 143, 233). Per task at
  (0,4): 11, 11, 6, 8, 6, 8 of 12 (tasks 1 2 4 6 8 9).

Interpretation: increasing the interval did not reduce pi0.5’s observation-latency effect. The success loss was
similar at both settings (28 vs 29 points), with no clear difference at this sample size. This test does not support
less frequent re-planning as a remedy. It leaves the cause of the sensitivity, and an effective remedy, unresolved.
