# Pre-registration: pi0.5 and SmolVLA on 300 matched stress scenarios (Mac)

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 9 November 2026, 18:36 UTC. Written before any pi0.5 episode on these scenarios. Scripts:
`scripts/h2h_replay.py` (run), `scripts/h2h_score.py` (score, written now).*

## Design

The Mac's SmolVLA family campaign (F4: `results/mac/f4_rnd_s201`, random arm, seed 201, 26 axes in 7 groups, each group
left at nominal with probability 0.5, LIBERO-Goal tasks 1 2 4 6 8 9, inits 0–24) drew 300 search scenarios.
`h2h_replay.py` runs the **same 300** (u, task, init, seed) on pi0.5 (PyTorch, MPS, seeded noise, re-plan 5, 224 px,
`PREREG_PI05_MAC.md`) with the harness's own executor. Each policy is at its native loop. Outcomes are paired per
scenario.

**Already known before writing this:** SmolVLA's outcomes (270 valid: 178 failures, 92 successes; 30 invalid scenes, all
interpenetration). Its F4 summary includes that language was a sufficient cause in some attributed failures. pi0.5 nominal
on block F is 93% and SmolVLA's F4 calibration nominal is 78%.

## Predictions

- **H0 (gate, faithful replay):** the invalid-scene set is identical to the reference (scene validity is decided before
  the policy acts), and ≤ 5% of episodes crash. Otherwise nothing below is scored.
- **H1 (pi0.5 is more robust):** on scenarios valid for both, pi0.5's failure share is ≥ 20 points below SmolVLA's
  (66%), with an exact McNemar test p < 0.01.
- **H2 (shared blind spots):** P(pi0.5 fails | SmolVLA fails) − P(pi0.5 fails | SmolVLA succeeds) ≥ 15 points.
- **H3 (different weak spots):** for each group, the *lift* is the failure share with the group perturbed minus the share
  with it at nominal, per policy. Prediction: SmolVLA's language lift exceeds pi0.5's by ≥ 15 points (bootstrap 95% CI
  of the difference reported).
- **Report, no test:** the lift for all 7 groups for both policies with bootstrap CIs; scenarios that fail only on pi0.5;
  per-parameter univariate effects; wall time.

Group "perturbed" = any of its parameters differs from nominal by more than 1% of its range (interaction: `ev_mag` above
the harness's 0.0016 threshold).

## What this does not show

Causes of individual failures (no ablation here), anything beyond these 300 scenarios, or other loop settings. The two
policies differ in loop (re-plan 5 vs 50) and image size (224 vs 256), as each was trained or published. The comparison
is policy-as-deployed, not architecture alone.

*Note, 18:40 UTC: the scorer was dry-run on the reference data alone (pi0.5 outcomes set equal to SmolVLA's) to test the
code. That printed SmolVLA's group lifts (language +30.6 points, actuation +11.9, others within ±8). No pi0.5 episode
had run. Predictions above were written before this and are unchanged.*

## Results (10 November 2026, 01:43 UTC; `results/mac/h2h_pi05/score.json`, wall time 70 min for 300 episodes)

- **H0 met:** the invalid-scene set is identical (30/30, all interpenetration); 0 episodes crashed.
- **H1 met:** on the 270 scenarios valid for both, SmolVLA fails 178 (66%, CI 60–71%) and **pi0.5 fails 65 (24%,
  CI 19–30%)**, a difference of 41.9 points (prediction ≥ 20). Discordant pairs: 130 fail only on SmolVLA, 17 only on
  pi0.5 (48 fail on both, 75 on neither). Exact McNemar p = 1 × 10⁻²².
- **H2 not met:** P(pi0.5 fails | SmolVLA fails) = 27.0%, P(pi0.5 fails | SmolVLA succeeds) = 18.5%, a difference of
  8.5 points (prediction ≥ 15); phi = 0.09. The two policies mostly fail on *different* scenarios.
- **H3 met:** the language lift is +30.6 points for SmolVLA (CI 20.6–40.8) and −10.1 for pi0.5 (CI −20.3 to −0.2). The
  difference is 40.7 points (CI 27.7–54.2; prediction ≥ 15).
- **Report, group lifts (failure share with the group perturbed minus at nominal; bootstrap 95% CIs):**

  | group | SmolVLA | pi0.5 | SmolVLA − pi0.5 |
  |---|---|---|---|
  | perception | +1.4 (−10.5, 12.8) | −5.4 (−15.2, 5.2) | (−8.7, 20.4) |
  | language | **+30.6** (20.6, 40.8) | −10.1 (−20.3, −0.2) | (27.7, 54.2) |
  | scene | +3.9 (−8.2, 15.3) | +5.8 (−4.9, 16.0) | (−16.2, 12.8) |
  | dynamics | +3.0 (−8.6, 14.2) | +4.5 (−5.8, 15.2) | (−16.0, 13.3) |
  | actuation | +11.9 (1.0, 23.5) | +9.0 (−1.3, 18.9) | (−11.7, 18.0) |
  | timing | +7.5 (−3.9, 18.7) | **+28.3** (19.1, 37.7) | (−34.7, −7.2) |
  | interaction | −0.1 (−11.4, 10.9) | −9.9 (−19.8, 0.0) | (−4.4, 24.7) |

- **Report, per-parameter effects (correlation of the decoded value with failure):** pi0.5's largest are command delay
  `act_delay` (+0.39) and observation latency `obs_latency` (+0.34). SmolVLA's largest are `paraphrase` (+0.30) and
  `typo_rate` (+0.28). Its timing correlations are +0.09 and +0.06. All other parameters are within ±0.18 for both
  policies. pi0.5's failure share by command delay 0/1/2/3 steps (50 ms each) is 12/29/36/59%, and by observation
  latency 0/1/2/3/4 steps 12/30/47/32/53%.
- **Report:** 14 of the 17 pi0.5-only failures have a delay on (52% of all scenarios do).

*Exploratory (not registered; split chosen after seeing the timing lift):* pi0.5 fails in 12/129 scenarios with neither
delay on (9%), 6/24 with command delay only (25%), 7/30 with observation latency only (23%), and **40/87 with both
(46%)**. SmolVLA's figures are 62/67/70/70%. Its high failure share without any delay leaves little room to show a
timing effect here; its own nominal-scene latency grid (`f1_latency_r50`) is flat (75% → 69% at 3+3 steps).
`PREREG_PI05_MAC.md` found no effect of 150 ms command delay alone on nominal scenes (93% → 93%). The exploratory split is
consistent with that and suggests that observation latency, alone or combined with command delay, is pi0.5's
weak spot. This is tested directly in `PREREG_DELAY.md`.

Interpretation: across the same 300 stress scenarios, pi0.5 failed less often than SmolVLA (24% vs 66%). Their
failure patterns differed: language perturbations were more prominent for SmolVLA, while delays in observation and
commands were more prominent for pi0.5. Evaluation of one policy therefore does not establish the failure profile
of the other.

*Follow-up, 10 November 2026: the exploratory timing finding above was tested directly in `PREREG_DELAY.md` and held. On
nominal scenes, 200 ms observation latency drops pi0.5 from 93% to 64% success, and adding 150 ms command delay drops it
to 36%.*
