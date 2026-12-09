# Pre-registration: pi0.5 under observation latency (Mac; confirmatory test)

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 10 November 2026, 01:50 UTC. Written after the head-to-head results (`PREREG_H2H.md`) were read and
before any episode below. Motivation is the exploratory split there. In random stress scenarios, pi0.5 failed in 9% with
no delay, 25% with command delay only, 23% with observation latency only, and 46% with both. On nominal scenes,
`PREREG_PI05_MAC.md` found no effect of 150 ms command delay alone (93% → 93%). The effects in the stress mix may be
smaller, or absent, on nominal scenes; that is what this tests.*

## Setup

pi0.5-LIBERO (PyTorch port, MPS, seeded noise, re-plan 5, 224 px; `PREREG_PI05_MAC.md`), the 72 scenes of block F
(LIBERO-Goal tasks 1 2 4 6 8 9 × inits 0 2 … 22), everything else nominal, seeds `7 000 000 + 1000·task + init`.
`scripts/latency_budget.py --conditions 0,0 0,4 3,3 3,4`, with a **fresh** episode cache (`results/mac/cache_pi05_r5_delay`),
so (0,0) is re-run, not read from cache. One step = 50 ms. (c, o) = command delay c steps, observation latency o
steps (the policy sees the frame from o steps ago). Out: `results/mac/pi05_delay_r5`.

## Predictions (Wilson 95% CIs; paired exact McNemar vs (0,0) reported for each)

- **D0 (gate):** (0,0) per-scene outcomes equal yesterday's (0,0) in `cache_pi05_r5` in ≥ 70/72. ≤ 5% of episodes
  crash. Otherwise nothing below is scored.
- **D1 (observation latency alone):** success at (0,4), 200 ms stale image, is ≥ 10 points below (0,0). *Fails* if the
  drop is < 3 points.
- **D2 (both delays):** success at (3,4) is ≥ 20 points below (0,0). *Fails* if the drop is < 5 points.
- **D3 (pi0.5 vs SmolVLA):** pi0.5's drop at (3,3) exceeds SmolVLA's drop at (3,3) on this Mac (`f1_latency_r50`:
  75.0% → 69.4%, 5.6 points; re-plan 50, 256 px) by ≥ 10 points. Different loops, as each policy is deployed; this is
  policy-as-deployed, not architecture.
- **Report, no test:** per-task splits, step counts, and the drop at (3,0) from yesterday's run for reference.

## Rules

Runs after `PREREG_LANG2.md` finishes, on the same pi0.5 server. Scoring script `scripts/delay_score.py`, written
before the data are read. Crashed episodes are re-run once.

## What this does not show

Delays above 150 ms (command) / 200 ms (observation), other suites, real hardware, or why the policy is sensitive.

## Results (10 November 2026, 06:03 UTC; `results/mac/pi05_delay_r5/score.json`; 288 episodes, 95 min)

- **D0 met:** the re-run (0,0) equals yesterday's per-scene outcomes in 72/72 scenes; 0 crashes.
- **D1 met:** 200 ms observation latency alone, (0,4): success **46/72 (64%, CI 52–74%)** vs 67/72 (93%), a drop of
  **29.2 points** (prediction ≥ 10). 23 scenes go from success to failure and 2 the other way; McNemar p = 2 × 10⁻⁵.
- **D2 met:** both, (3,4): success **26/72 (36%, CI 26–48%)**, a drop of **56.9 points** (prediction ≥ 20); 44
  success → failure, 3 the other way; p = 2 × 10⁻¹⁰.
- **D3 met:** at (3,3), pi0.5 falls to 30/72 (42%), a drop of 51.4 points, against SmolVLA's 5.6 (`f1_latency_r50`).
  The difference is 45.8 points (prediction ≥ 10). Different loops (re-plan 5 vs 50), as each is deployed.
- **Report:** command delay alone, (3,0), from yesterday: 67/72 (93%), no drop. Median steps to success 86 (0,0), 143
  (0,4), 219 (3,3), 233 (3,4): the episodes that succeed take much longer. Per task at (3,4): 9, 8, 3, 4, 2, 0 of 12
  (tasks 1 2 4 6 8 9). Task 9 (wine bottle on the rack) fails in every scene.

Interpretation: the observation-latency effect found in the stress campaign also appears on nominal scenes,
where it is larger. A 200 ms stale image reduces pi0.5 success by about 30 points; adding 150 ms command delay makes
the reduction about 57 points. Camera pipelines on real robots commonly add 50–200 ms, making this a deployment
question. SmolVLA changes much less under the same delays. The mechanism was not tested. One hypothesis is that
pi0.5 re-plans every 5 steps using an outdated image and then over-corrects with short relative-motion chunks.
