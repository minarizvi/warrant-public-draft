# Pre-registration: pi0.5 on the Mac (PyTorch port on MPS), disturbance and latency (side experiment)

*Warrant lab · 9 November 2026, ~13:20 UTC. Written after a 3-episode smoke test on a non-test scene (task 0 and 3,
init 1: 2/2 successes; a repeat identical) and before any test-scene episode. This is **not** experiment 3 and not its
block E. Those stay registered for the CUDA machine (JAX). This is a separate configuration, reported on its own.*

## Configuration

openpi 215abfb, PyTorch port (`models_pytorch`), checkpoint `gs://openpi-assets/checkpoints/pi05_libero` converted with
`examples/convert_jax_model_to_pytorch.py` (bfloat16; all 16 files size-checked). Server `scripts/serve_seeded_torch.py`
(seeded noise as `serve_seeded.py`) on `mps`, with three Mac-only changes needed to run at all: no `torch.compile`
(inductor lacks a reduction on MPS); float64 inputs cast to float32 before transfer; the timestep embedding computed in
float32, not float64 (MPS has no float64). Harness: adapter defaults for pi0.5 (re-plan 5, 224 px),
`WRT_POLICY_ID=pi05_libero@torch_mps`, fresh caches `results/mac/cache_pi05_r{5,50}`. Scenes: the 72 of block F
(LIBERO-Goal tasks 1 2 4 6 8 9 × inits 0 2 … 22).

## Runs

1. Latency at re-plan 5: conditions (0,0) and command delay 150 ms (3,0). 144 episodes.
2. Disturbance (`disturb_test.py`, 6 cm slide at step 1), +x and +y, at re-plan 5 and re-plan 50. Same quantities
   and skip rules as `PREREG_DISTURB.md`, pooled over directions.

## Predictions (thresholds copied from `PREREG_EXP3.md` addendum 1 where they exist)

- **M0 (is the port faithful, gate):** nominal success at re-plan 5 on the 72 scenes ≥ 80% (pi0.5-LIBERO is reported
  near 98% on LIBERO-Goal). Below 80%, the port is not judged faithful, and every result below is reported as
  "pi0.5-torch-MPS", with no claim about pi0.5.
- **E1:** at re-plan 5, recovery among applied scenes with nominal success ≥ 60%. *Kill:* < 30% (then closing the loop
  does not recover a displaced object for pi0.5 either, and disturbance robustness is a policy property for both).
- **E2:** recovery at re-plan 50 is ≥ 20 points lower than at re-plan 5, with ≥ 4 fewer scenes.
- **E3:** median first departure from the nominal path ≥ step 45 at re-plan 50 and ≤ step 30 at re-plan 5.
- **F2-Mac:** the Mac SmolVLA pooled recovery at re-plan 50 (F2: 8/58 = 14%) is below pi0.5-Mac at re-plan 5 by ≥ 30
  points.
- **L1 (latency sensitivity at re-plan 5):** success at 150 ms command delay is ≥ 10 points below nominal, with ≥ 5 of 72
  flips. Fails if the drop is < 5 points and ≤ 2 flips.
- **Report:** nominal success at re-plan 50; wall time per episode.

## Results, part 1 (9 November 2026, 13:40 UTC; `results/mac/pi05_latency_r5/latency.json`)

- **M0 met:** nominal success at re-plan 5 = 67/72 (93%, Wilson 85–97%). The port is judged faithful enough to report.
- **L1 neither met nor failed:** 150 ms command delay: 67/72 (93%), drop 0 points, 8 of 72 flips (4 success→failure,
  4 failure→success). Individual outcomes move, but the success rate does not, so there is no measured latency
  sensitivity here. This differs from the earlier GPU finding ("pi0.5 at re-plan 5 loses odds every 50 ms"). That came
  from a different configuration (JAX on CUDA) and scene set, so this is a discrepancy to check, not a refutation.
- Wall time: 144 episodes in 29.6 min with 3 simulator workers and one MPS server (≈ 12 s per episode).

## Incident, 9 November 2026, 13:49 UTC (no disturbance outcome read)

Battery at 18%. The run was stopped by hand during the re-plan-5 +x disturbance unit, so that a sleep would not turn
in-flight episodes into timeouts. Finished episodes are cached. The unit will be resumed unchanged (`scripts/pi05_mac.sh`
skips what exists; cached episodes are reused).

## Results, part 2 (9 November 2026, 17:45 UTC; `results/mac/pi05_disturb_score.json`, `scripts/pi05_mac_score.py`)

Resumed on mains power at 16:55 UTC, unchanged. 288 disturbance episodes, 0 errors.

**Design flaw found while reading the results (not a deviation made beforehand).** pi0.5-LIBERO outputs 10-step action
chunks (`openpi/training/config.py`, `pi05_libero`: `action_horizon=10`). The adapter executes `chunk[:replan]`, so the
"re-plan 50" condition actually re-planned every **10** steps. The registered contrast (5 vs 50) cannot be produced with
this checkpoint, so E2 and E3 **were not tested as registered**. Their numbers are reported below as a 5-vs-10
description only. (The same holds for any pi0.5-LIBERO "re-plan 50" condition elsewhere, including the CUDA experiment
3 plan, which should be checked.)

- **E1 met:** recovery at re-plan 5 = 57/77 (74%, Wilson 63–83%) among applied scenes with nominal success (85/144 applied).
- **F2-Mac met:** pi0.5-Mac at re-plan 5 recovers 74% vs SmolVLA-Mac at re-plan 50 14% (+60 points).
- **E2 not tested as registered.** Descriptive, re-plan 5 vs effective 10: 57/77 (74%) vs 65/82 (79%); re-planning
  every 10 steps was not worse.
- **E3 not tested as registered.** Descriptive: median first departure step 21 (re-plan 5), 23 (effective 10).
- **Report:** nominal success at "re-plan 50" (= 10) 97% (pooled disturbance runs, n = 144); at re-plan 5 93%.
  Wall time ≈ 8–16 min per 72-episode unit (≈ 7–14 s per episode).

Reading: pi0.5 on the Mac recovers from a 6 cm object slide about three times out of four, far more than SmolVLA with its
50-step plans (14%). Re-planning every 5 vs every 10 steps makes no measurable difference. Whether pi0.5 *with* long
open-loop chunks would fail like SmolVLA could not be tested, because its plans are never longer than 10 steps.
