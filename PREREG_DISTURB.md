# Pre-registration: Disturbance recovery at different re-plan intervals

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 6 November 2026, 18:20 UTC (timestamp corrected from a mis-typed 19:40 at 18:25 UTC, before any disturbed episode ran; nominal episodes run first). Written before any disturbed episode. Policy `lerobot/smolvla_libero`, CPU droplet, LIBERO-Goal tasks 1 2 4 6 8 9 × inits 0 4 8 12, seeds 7 000 000 + 1000·t + i (the same 24 scenes as PREREG_REPLAN.md). Script `scripts/disturb_test.py`.*

## Claim under test

PREREG_REPLAN.md linked SmolVLA’s delay tolerance at re-plan 50 to open-loop execution (trajectory error ≈ 2.7 mm
per % of actions planned from a stale state). That interval can also delay a response to a scene change by up to
50 steps (2.5 s). This test compares disturbance recovery at re-plan 50 and re-plan 10 on matched scenes.

## Design

The adapter's interaction event slides the target object by **6 cm along +x at step 1**, i.e. immediately after the policy's first inference (plan from a scene that no longer exists). The event is skipped by the adapter if the object is already lifted or touched (impossible at step 1) or if the slide would satisfy the goal or move the object within the goal radius while closer than before, or interpenetrate another body; skipped scenes are recorded and excluded from the recovery comparison. The frozen space has ev_time ≥ 0.15 (step 45); this test overrides that one range to [0, 0.6], which changes the cache context for disturbed episodes only. Nominal episodes use the frozen space (cache hits where they exist).

Conditions: re-plan 50 nominal / disturbed; re-plan 10 nominal / disturbed. 96 episodes, of which up to 48 are cached.

Quantities per scene: outcome; steps; `div_step` = first step after the event at which the end-effector is > 2 cm from its nominal-episode position at the same step (first visible reaction); `rms_mm_first_window` = RMS end-effector distance from nominal over steps 1..R after the event (R = re-plan interval); first contact step.

## Predictions

- **P-D1 (blindness is visible in the trajectory):** at re-plan 50, the median `div_step` among applied scenes is ≥ 45 (the policy does not react until it re-plans at step 50) and the median RMS from nominal over steps 1–50 is < 20 mm. At re-plan 10, the median `div_step` is ≤ 25. Fails if the re-plan-50 median `div_step` is < 35 or the re-plan-10 median is > 40.
- **P-D2 (recovery):** among applied scenes whose nominal episode succeeded, the fraction that still succeed when disturbed is at least 20 points higher at re-plan 10 than at re-plan 50, with at least 4 more scenes recovered. **Kill:** the difference is ≤ 5 points and ≤ 1 scene: the open loop costs nothing at a 6 cm pre-grasp displacement, and the "price of the open loop" claim is unsupported at this disturbance.
- **P-D3 (time to recover):** among scenes that succeed in both loops when disturbed, the re-plan-50 episode takes at least 20 more steps than its own nominal, and at least 10 more than the re-plan-10 disturbed episode (medians).
- **Report, no test:** disturbed success at each loop vs its nominal; how many events were skipped and why; the per-task split.

## Power

24 scenes; expect ≥ 16 applied with nominal success (19 nominal successes at both loops; some slides may be skipped as "toward the goal"). If fewer than 12 such scenes are available at either loop, P-D2 is underpowered and will be reported as such, not as a pass.

## Addendum 1 (6 November 2026, 22:20 UTC): a second slide direction for power

Written after the re-plan-50 half had finished and its outcomes were seen, and before any re-plan-10 disturbed outcome was looked at (10 of 24 had run, unread). At re-plan 50 the +x slide was applied on only 8 of 24 scenes (12 skipped as interpenetration, 4 as "toward the goal"), 5 of them with nominal success: below the 12-scene floor, so P-D2 is **underpowered at +x on its own**, as the Power section said it would be reported. Seen at re-plan 50 (and therefore not predictions): median `div_step` 54.5, RMS over steps 1–50 6.7 mm, 0 of 5 recovered.

To add power, a follow-up run slides the same 6 cm along **+y (ev_angle = π/2)** at step 1, at both loops, on the same 24 scenes; nominal episodes are cache hits. The skip rule is deterministic per scene and direction, so this adds whichever scenes +y does not interpenetrate.

- **P-D2 is evaluated pooled across the two directions** (each applied scene×direction counts once), with the same thresholds (≥ 20 points and ≥ 4 scenes; kill ≤ 5 points and ≤ 1 scene). It is reported as underpowered if the pooled applied-with-nominal-success count at either loop is still < 12.
- **P-D1 and P-D3** are evaluated per direction and pooled; the thresholds are unchanged. The re-plan-50 +x values above already meet P-D1's re-plan-50 half; the re-plan-10 half is untouched by this addendum.
- **New, P-D4 (does re-planning recover a moved object at all):** pooled, among applied scenes with nominal success, re-plan-10 recovers ≥ 25% (Wilson lower bound > 5%). If re-plan 10 also recovers ≤ 10%, the finding is not "the open loop is slow to react" but "the policy cannot re-grasp a displaced object whatever the loop", and the recommendation engine must report disturbance robustness as a policy property, not a loop setting.
