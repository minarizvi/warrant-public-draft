# Pre-registration: Experiment 3: mechanisms of pi0.5 timing failures

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 4 November 2026. Written before any experiment 3 episode; the code was tested only against a stub executor (`scripts/stub_test_exp3.py`) and will get a 2-failure smoke run first. Frozen at registration: `frozen_exp2.json`, and the code hash written by `scripts/exp3.sh` to `results/exp3/registration.json`.*

## Why

Experiments 1–2 attributed 77–86% of pi0.5 failures across three suites to control timing; every 50 ms of delay
roughly halved the odds of success. They also found that 63–84% of failures never secured the object, and that delay
slowed the grasp before preventing it. The mechanism remained unresolved. Two attempts to assign rule-based failure
families failed their agreement test. Experiment 3 instead proposes three measurements using seeded replay, each
with a prediction and a failure threshold.

## Probes

**A. Staleness (re-plan interval × latency).** pi0.5 emits 50-step action chunks and the LIBERO client executes 5 before re-planning. Under delay the executed chunk is stale. If staleness is the mechanism, the latency budget should move with the re-plan interval.
- **Run:** `latency_budget.py` on the Goal development scenes (12 initial states × 6 tasks = 72 episodes per condition, 11 conditions) at re-plan intervals 1, 5 (the baseline, already measured) and 10.
- **Prediction P-A:** at observation latency 4 steps, success at re-plan 1 exceeds success at re-plan 5 by ≥ 15 points (baseline 64%); at re-plan 10 it is lower than at 5. *Fails if* the 90%-budget is unchanged (±1 step) across re-plan intervals: then staleness is not the mechanism and "re-plan more often" is not a fix.
- **Confound stated:** re-plan 1 also changes nominal behaviour (more inference, different smoothness). The nominal row is reported for each interval; the comparison is the *drop from nominal*, not the raw rate.

**B. Point of no return.** For each experiment 2 failure whose cause is in the per-step groups (timing, actuation; 56 of 82 are timing-only), replay the exact episode with the perturbation switched to nominal from step *t* on, and bisect for the earliest *t* at which it still fails (t_lock). Deterministic replay makes the prefix identical.
- **Run:** `ponr.py`, about 9 episodes per failure (one seed), ≈ 600 episodes.
- **Prediction P-B1:** the median t_lock falls in the approach or grasp phase (P0/P1) for ≥ 60% of failures (the phase analysis says failures never secure the object; this tests whether the *decision* is made there too, or earlier).
- **Prediction P-B2:** t_lock precedes the first observable event (STILL or KEEP violation, from the STL analysis) in ≥ 50% of failures with such an event, by a median of ≥ 10 steps (0.5 s). If so, a runtime monitor has lead time; *fails if* lock-in coincides with the event (median lead < 5 steps): then failures are not foreseeable from the trajectory.
- **Checks:** switching at step 0 must succeed (else the scene is intrinsic for that seed and is skipped; count reported); the unswitched replay must fail (it is the exemplar; a mismatch is a determinism bug and stops the experiment).

**C. Hesitation.** Replay each attributed failure with k = 8 noise seeds per inference (the executed action unchanged) and log the spread of the other 7 chunks against it; do the same for the scene's nominal episode (all groups reset, same seed).
- **Run:** `hesitation.py`, 82 × 2 episodes, 8× inference each.
- **Prediction P-C:** the pre-lock-in spread in the failing episode exceeds the same-window spread in the nominal episode (ratio > 1) in ≥ 65% of failures, median ratio ≥ 1.3. *Fails if* the median ratio is ≤ 1.1: then the policy is confidently wrong under delay, not hesitant, and sampling disagreement is not a usable uncertainty signal.

**D. Second policy (only if a second LIBERO checkpoint is served).** Candidates: openpi `pi0_fast_libero` if its checkpoint is still published; otherwise OpenVLA-OFT-LIBERO on its own server. `latency_budget.py` on Goal and Spatial development scenes.
- **Prediction P-D:** the second policy's 90% budget on observation latency is within ±1 step of pi0.5's (3 steps). *Either outcome is useful*; a budget ≥ 2 steps larger would say the law is pi0.5-specific.

## Reported whatever happens

Every rate with its Wilson interval; the smoke run; episode counts and cost; the intrinsic-for-seed and error counts in B; the nominal rows in A; the full spread series in C.

## Rules

- **R1.** No change after registration except logged bug fixes with the affected runs re-run.
- **R2.** A determinism mismatch in B (unswitched replay succeeds) stops the experiment until explained.
- **R3.** Scenes and failures are those of experiment 2 (held-out initial states 25–49 for B and C; development states 0–22 for A and D, as in the latency budget).

## What this changes if it works

The intended output is a report connecting the attributed cause, lock-in step and phase, measured mechanism
(stale chunk, hesitation or confident error), and observed behaviour. A further aim is to measure how much warning
a runtime monitor could provide.

## Addendum 1 (7 November 2026, written before the GPU session; no experiment 3 episode has run)

Since registration, the CPU work on SmolVLA produced the loop law (`PREREG_REPLAN.md`: residual ∝ delay / re-plan interval, 2.64 mm per % stale, R² 0.99) and the disturbance trade-off (`PREREG_DISTURB.md`: recovery from a 6 cm pre-grasp slide 10% at re-plan 50 vs 32% at re-plan 10). This addendum adds the pi0.5 mirror of both, and SmolVLA on the GPU, to the same session. Probes A–C run first and exactly as registered; nothing below changes them. Script: `scripts/gpu_day.sh` (steps 3–5). Scenes: development initial states 0–22 (R3).

**A′. pi0.5 loop curve.** `latency_budget.py` at re-plan 25 and 50 (A gives 1, 5, 10), the 11 latency conditions, 72 scenes each; then `shift_test.py` per re-plan interval and `loop_curve.py` over all five.
- **P-A′1:** pi0.5's residual slope through the origin is between 0.8 and 2.0 mm per % stale over the pooled command-delay points (re-plan 5 alone gave 1.26), R² ≥ 0.9. *Fails if* the per-interval slopes differ by more than 2× between re-plan 5 and re-plan 50: then the stale share is not the right variable for this policy.
- **P-A′2:** at re-plan 50, a 150 ms command delay (6% stale) leaves success within 5 points of the re-plan-50 nominal, as it did for SmolVLA (4 points).
- **Reported, not tested:** the nominal success of pi0.5 at re-plan 25 and 50 (it was trained and evaluated at 5; an open loop may itself cost it), the derived budget per re-plan interval.

**E. pi0.5 disturbance.** `disturb_test.py`, 6 cm slide at step 1, +x and +y, re-plan 5 and 50, 72 scenes each (288 disturbed episodes). Same quantities and skip rules as `PREREG_DISTURB.md`; pooled over directions; underpowered if fewer than 12 applied scenes with nominal success at either loop.
- **P-E1:** at re-plan 5, recovery among applied scenes with nominal success ≥ 60%. *Kill:* < 30%: then "closing the loop recovers a displaced object" fails for pi0.5 too, and disturbance robustness is a policy property for both policies.
- **P-E2:** recovery at re-plan 50 is ≥ 20 points lower than at re-plan 5, with ≥ 4 fewer scenes.
- **P-E3:** median first departure from the nominal path ≥ step 45 at re-plan 50 and ≤ step 30 at re-plan 5 (the SmolVLA result showed this quantity is an upper bound on reaction; the threshold is loosened from 25 to 30 for that reason, before any pi0.5 episode).

**F. SmolVLA on the GPU** (only if `setup_smolvla.sh` brings the server up; a failure to install skips F and is reported).
- **F0 gate:** replay check: two scenes run twice on the GPU agree in outcome and step count with end-effector paths within 1 mm; and the GPU nominal outcomes on the 24 CPU scenes (tasks 1 2 4 6 8 9 × inits 0 4 8 12, re-plan 50) agree with the CPU outcomes on ≥ 22 of 24. If either fails, F's results are reported as a separate policy configuration, not pooled with the CPU data.
- **P-F1:** SmolVLA's 150 ms command-delay drop at re-plan 50 on 72 scenes is within 10 points of nominal (CPU, 24 scenes: 4 points).
- **P-F2:** pi0.5 disturbance on the same 72 scenes (E) and SmolVLA disturbance at re-plan 50 (F): SmolVLA's pooled recovery at re-plan 50 is below pi0.5's at re-plan 5 by ≥ 30 points.
- **P-F3 (random-arm campaign, 26 axes, exp2's configuration):** among attributed single-cause failures, the timing group's share is below 50% for SmolVLA at re-plan 50 (pi0.5 at re-plan 5: 77–86%). *Fails if* ≥ 70%: then the open loop does not buy family-level latency tolerance after all.
- **Reported:** SmolVLA's family coverage table beside pi0.5's; per-scene outcome agreement GPU vs CPU.

**Order and stopping.** 1 setup and smoke gate → 2 experiment 3 (A, B, C) → 3 A′ → 4 E → 5 F → 6 pack. If the session is cut short, whatever has completed is analysed under its own registration; nothing is re-run to improve a number. R1 and R2 apply throughout.
