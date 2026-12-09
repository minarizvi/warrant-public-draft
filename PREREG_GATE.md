# Pre-registration: Predicting failures within a committed action chunk

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab, 7 November 2026, 17:10 UTC. Written after one development episode (+y, task 5 init 8, re-plan 50: twin
exactness 0.0 mm, `miss` fired at step 50, `push` did not) and before any other gated episode was run or read.*

## Claim under test

An open-loop VLA commits to R actions before observing the scene again. If the scene changes during that chunk,
the remaining actions are not automatically checked against the new state (PREREG_DISTURB.md reported 10% recovery
at re-plan 50). This test rolls those actions forward in a world model and checks the predicted trajectory. Here the
model is the simulator itself; on hardware, the check would depend on the fidelity of a digital twin. It requires
no access to the policy’s internal state, and any guarantee is conditional on the model.

`scripts/chunk_gate.py` evaluates three monitors every 5 steps and at the disturbance step, on replayed cached
SmolVLA episodes (24 LIBERO-Goal scenes; nominal, +x slide, +y slide; re-plan 50 and 10):

- `stale`: the target has moved > 2 cm since the chunk was planned. Model-free baseline: fires on every applied slide.
- `push`: in the predicted remainder the target is displaced > `push_eps` in xy while the gripper is open (the chunk will shove it).
- `miss`: in the predicted remainder the gripper's close command starts farther than `grasp_r` from the target's current position.

## Calibration rule (declared before the nominal results are read)

`push_eps` and `grasp_r` are set from the **nominal** re-plan-50 episodes only: the smallest values at which no nominal
episode fires, times 1.1, each reported with the raw nominal maximum. The disturbed episodes are then evaluated at
those thresholds. Defaults (1 cm, 4 cm) are reported alongside.

## Predictions

- **G0 twin exactness**: max |predicted − actual| over all branches < 1 mm on every episode (the branch-and-restore is exact).
- **G1 false alarms**: zero `push`/`miss` fires on nominal episodes at the calibrated thresholds (by construction) and on the re-plan-10 nominal episodes (held out from calibration).
- **G2 lead over the policy**: on applied disturbed re-plan-50 episodes that failed, `push` or `miss` fires before the policy's own first departure from the nominal path (`div_step` from the disturbance test) in ≥ 75% of episodes, median lead ≥ 20 steps. Fails if < 50%.
- **G3 collision warning**: on the +y re-plan-50 episodes where the arm hit the moved object while blind (first contact ≤ step 40 in the disturbance data), `push` fires ≥ 10 steps before the actual first contact in ≥ 4 of 5.
- **G4 selectivity**: on applied disturbed episodes that nonetheless succeeded (2 at re-plan 50, 6 at re-plan 10 in the disturbance data), `push`/`miss` fires in fewer than half, whereas `stale` fires in all. Fails if the predictive monitors fire in all of them (no better than the baseline).

## What a positive result does not show

That the gate would help on hardware (model fidelity), that the policy would recover after a forced re-plan (PREREG_DISTURB: re-plan 10 recovers 32%), or anything about the policy's internal state. It shows that the committed chunk's consequences are checkable before execution, with a lead time, from scene state alone.

---

## Addendum v2 — 7 November 2026, 17:45 UTC (written after the v1 re-plan-50 results were read, before any v2 result)

**v1 outcome (72 re-plan-50 episodes, `results/gate/`):** G0 **failed**: twin error up to 56.8 mm and replay error up to
109.6 mm, confined to 300-step contact-rich failure episodes (0.0–0.3 mm on every episode that succeeded). Cause found in
code, not data: robosuite's `MjSimState` holds only time/qpos/qvel, so the MuJoCo solver warm-start (`qacc_warmstart`),
`act` and `ctrl` were not restored after a branch; in contact phases that perturbs both the branch and the main rollout.
G1 met at the calibrated thresholds but only because calibration made them vacuous (push_eps 17 cm, grasp_r 43 cm);
G2 failed (2/23); G3 failed (0/7); G4 met (0/3 predictive fires, 3/3 stale). Two specification faults were found by
inspecting nominal episodes: (a) `push` used the gripper gap to decide "open", and a bowl-rim grasp keeps the gap above
the threshold, so a *carry* counted as a *shove* (15 cm "push" on nominal successes); (b) `miss` measured distance to
the object's body centre, and a rim grasp closes 5–16 cm from the centre, so the 4 cm default fired on every nominal
episode, and the calibration rule (no fire on *any* nominal episode, including the three nominal task-3 failures that
flail and close 28–39 cm away) pushed the threshold to 43 cm. v1 outputs are kept and reported as they are.

**v2 changes, declared before any v2 episode is read:**
1. Snapshot/restore copies the whole `MjData` (`mujoco.mj_copyData`), no `forward()` after restore. G0 is re-tested
   first on the worst v1 episodes (+y task 4 init 0: 56.8 mm; nominal task 3 init 12: 109.6 mm replay). If twin or
   replay error is still ≥ 1 mm on any of them, the twin is not exact and the gate's verdicts are reported as
   approximate, with the error.
2. `push` = predicted xy displacement of the target over steps where the fingers are **not in contact with the target**
   (a shove); displacement while in contact is a carry and is excluded. The v1 value is stored alongside as `push_v1`.
3. `miss` unchanged in definition. Calibration rule amended: thresholds from the nominal re-plan-50 episodes **that
   succeeded** (smallest no-fire value × 1.1); the original all-nominal rule is also reported. A nominal failure that
   the calibrated `miss` flags is reported as such (it is the gate catching an unforced failure), not as a false alarm.
4. `stale` is reported both as in v1 and masked by "target not grasped at branch time" (`grasped_now`), since a carry
   moves the target too.
5. Predictions G1–G4 stand as written against the v2 monitors and the amended calibration; G1's "zero" on nominal
   successes is by construction, G1 on re-plan-10 nominal episodes remains the held-out test.

**Addendum v2, note 2 (17:50 UTC droplet clock, after the first v2 test episodes):** with the field-wise restore the main rollout
is exact again (replay error 0.05 mm on a 300-step failure that had 110 mm in v1). A separate, pre-existing accounting
fault: the branch planned at t = 0 predicts steps 1–49 *before* the slide at t = 1, and those void predictions were
counted in `twin_err` (the 12–30 mm values on applied episodes, identical in v1 and v2). They are now reported apart as
`twin_err_pre_event_mm`; G0 is judged on `twin_err_mm`, predictions made in the same world as the outcome.

**Addendum v3 — 7 November 2026, 20:30 UTC (droplet clock), after the v2 result was read and written up
(`claude/chunk-gate-result-2026-11-07.md`).** v2 outcome: G0 met (≤ 0.001 mm), G4 met, G2 and G3 failed, G1 zero false
alarms on successes (in-sample and held-out) with nominal failures flagged. Remaining defect, located by inspection of
the stored rows: v2 `push` measured the predicted target displacement *from its position at branch time* over
contact-free steps, so after a grasp the predicted carry-then-release charged the whole carry distance (23–26 cm,
decaying as the carry completes) to the free steps after the release. One change, declared before any v3 episode is read:

1. `push_v3` = target xy displacement accumulated **inside** an interval where the target is not held, measured from
   that interval's own start (the position at the last held step, or at branch time for a leading free interval);
   held = close command (> 0) **and** finger contact, so an open-finger collision counts as a shove and a rim grasp does
   not. The predicted target path, contact flags and close-command flags are stored per branch so any later definition
   can be scored from the files. `push` (v2) and `push_v1` are kept alongside.
2. Calibration as in addendum v2 (nominal re-plan-50 successes, no-fire max × 1.1); the original rule also reported.
3. Predictions. **P1:** the calibrated `push_v3` threshold on nominal successes is below 5 cm (a release settles the
   object by millimetres, not decimetres); if it is not, the definition is still wrong and G3 is not re-scored.
   **P2 (G3 re-test, same 7 episodes):** `push_v3` fires ≥ 10 steps before first contact on ≥ 4/7. Fewer than 2/7 is a
   failure of the monitor, not of the data. **P3:** `push_v3` fires on 0 of the 9 disturbed successes (G4 unchanged).
   G0, G1, G2 are not re-scored (the change does not touch them); their v2 values stand.
