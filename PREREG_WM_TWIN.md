# Pre-registration: The chunk gate with an imperfect predictor (project A, Mac)

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 9 November 2026, ~11:40 UTC. Written before any imperfect-twin score is computed and before the learned
model is trained. Data: the Mac's F2 episodes (`results/mac/f2_disturb_r{50,10}_a{0,1}`, SmolVLA on MPS, 72 scenes) and
the Mac's F3 gate verdicts (`results/mac/f3_gate_v3/verdict.json`). Script: `scripts/wm_twin.py`.*

## Why

`PREREG_GATE.md` checked committed action chunks using the simulator as the predictor (twin error ≤ 0.5 mm on
Mac). Hardware would instead require a learned or hand-built predictor and an estimate of object position. This test
measures how much of the gate’s performance remains when those estimates are imperfect.

## Design

The main monitor is `miss`: at branch step t, the largest distance between the predicted end-effector position at
each step where the committed remainder starts a close command, and the target's current position. It needs only
(i) the predicted end-effector path under the remaining committed actions and (ii) the target position now. Replays are
deterministic and the committed actions are exactly what was executed, so the exact twin's prediction equals the recorded
future path. The gate can therefore be re-scored offline from the traces with any predictor substituted:

- **T0 exact (oracle):** the recorded future end-effector path; the recorded target position.
- **T1 integrator (no model):** eef_{k+1} = eef_k + g ⊙ a_k[:3], gain g per axis by least squares on the training set.
- **T2 learned world model:** an MLP mapping (eef, last two eef velocities, gripper gap, 7-d action) → next eef step,
  trained on the Mac F1 episodes with observation-latency conditions only (cmd delay 0, obs latency 1–4: 288 episodes;
  never on F2 episodes), rolled out autoregressively over the committed remainder.
- **T0+σ perception error:** T0 with Gaussian noise of σ ∈ {0.5, 1, 2, 4, 8} cm added to the target's x, y and z at
  each branch (fixed seeds, 20 repeats; rates averaged).

Branch schedule, close-command detection, re-plan interval and the ev-step branch are as in `chunk_gate.py`. Calibration
is the `PREREG_GATE` addendum-v2 rule, applied separately for each predictor: `grasp_r` = 1.1 × the largest `miss` value
on nominal re-plan-50 successes.

## Quantities (re-plan 50 unless stated)

- catch: `miss` fires on applied disturbed failures (exact twin on the Mac: 71/74 in F3);
- false alarms: fires on applied disturbed successes (held out from calibration; F3: 0/20); and, held out entirely, on
  re-plan-10 nominal successes;
- first-fire step (median) on caught failures; and prediction error at the close step (median, p95, mm).

## Predictions

- **W0 (re-implementation check, gate):** T0 reproduces F3's `miss` first-fire step at its calibrated threshold on ≥ 95%
  of the re-plan-50 episodes. If not, the offline scorer is wrong and nothing below is scored.
- **W1 (a learned model keeps most of the value):** T2 catches ≥ 80% as many applied failures as T0, with ≤ 2 of the
  disturbed successes flagged. Fails if it catches < 50% as many, or flags ≥ 5.
- **W2 (the model matters):** T1 is worse than T2 on catch by ≥ 10 points, or flags ≥ 3 more disturbed successes.
  If T1 is as good as T2, the gate's value comes from the close command and the object estimate, not from dynamics.
- **W3 (perception budget):** the largest σ at which T0+σ keeps catch ≥ 90% of T0 and ≤ 2 disturbed-success flags is
  ≥ 2 cm. Reported as the gate's object-localisation budget.
- **Report, no test:** the same at re-plan 10; calibrated `grasp_r` per predictor; prediction-error distributions.

## What this does not show

How well any particular hardware world model works, since T2 is trained on the same simulator and robot. Whether the
gate helps the robot recover (it does not act). Video world models are out of scope here (project B).

## Result (9 November 2026, ~11:55 UTC; `results/mac/wm_twin/wm_twin.json`)

One wording note, before reading: "F3: 0/20 disturbed successes" pools both loops. Here re-plan 50 has 11 and re-plan 10
has 9, scored separately; the W1/W3 flag limits are applied to the re-plan-50 count as the design section says.

- **W0 met:** the offline scorer reproduces F3's `miss` first-fire step on 216/216 re-plan-50 episodes, with identical
  calibration (grasp_r 0.1922 m).
- **W1 met:** learned model T2 catches 70/74 applied failures (T0: 71/74), i.e. 99% as many, flags 0/11 disturbed
  successes, 0/54 nominal successes. Close-step error median 1.1 mm, p95 65 mm. Re-plan 10 (held out): 44/76 vs T0 52/76,
  0/9 flags.
- **W2 not met:** the no-model integrator T1 does as well as T2 (71/74, 0/11; close-step error median 4.4 mm, p95 58 mm).
  As the registration says, then: **the gate's value comes from the close command and the object estimate, not from
  dynamics.** `grasp_r` (19 cm) is coarse next to any of these predictors' errors. At re-plan 10 T1 keeps 52/76 vs T2's
  44/76.
- **W3 met:** object-position error budget 4 cm (catch ≥ 90% of T0 with 0 flags up to σ = 4 cm; 69.8/74 at 4 cm,
  59.5/74 at 8 cm, still 0 flags on disturbed successes).

Interpretation: `miss` works with committed close commands, approximate hand kinematics and an object-position
estimate within a few centimetres. A learned world model did not improve this check. It still failed to provide
early warning (G2) or collision warning (G3), which would require better dynamics prediction. W2 was not met.
