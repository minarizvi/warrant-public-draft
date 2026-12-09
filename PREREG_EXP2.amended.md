# Pre-registration: Experiment 2: failure rules v1 on a held-out suite

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 4 November 2026. Written before any experiment 2 campaign episode. Frozen at registration:*

- *settings:* `frozen_exp2.json`, which is `frozen.json` plus `"taxonomy": "v1"`;
- *campaign configuration:* `scripts/exp2_cfg.json`;
- *code:* sha256 recorded in `results/exp2/registration.json` by `scripts/exp2.sh` before the first episode.

## Why

**Earlier findings.** Phase 2 (`phase2-results-2026-11-04.md`) reported:
- **V1 KILL.** The v0 rules left 54% of pi0.5's attributed failures on LIBERO-Spatial unexplained.
- **V3 PASS on Spatial, KILL on Object.** Single causes were stable; causes involving several groups flipped.
- **Timing caused 86% of failures.**

**Labelling pass.** One AI labeller, not independent of the rule author, watched 40 failures. It put all 21 v0-unexplained failures into existing families, LSM or CI: a rule gap, not a missing family. Its agreement with v0 was κ = 0.12.

**Rules v1** (`framework.classify_v1`) keep the five families and define them by measured behaviour (`framework.behaviour`):
- **LSM, purposeful but wrong:** the target is lifted and not delivered, another object is carried, or an empty gripper goes to the goal.
- **CI, execution failure:** missed grasps, knocking or pushing, wandering, or a drop, with a plant or timing cause.
- **DS:** an input-only cause, before any lift.
- **HIB:** the interaction alone.

**Ablation** gets three extra re-runs whenever a variant's success rate lands within a third of the restore threshold.

**Exploratory re-score.** On Phase 2's own data, v1 leaves 0% unexplained on Spatial and on Object. That is partly by construction, since v1 assigns almost everything to some family. Agreement with the AI labels is κ = 0.26, because the boundary between CI and LSM is where rules and labels disagree. Neither number is evidence; v1 was designed after seeing these data.

## What is tested

**Policy and suite.**
- pi0.5-LIBERO on **LIBERO-Goal**, which no harness run has touched except the development-scene latency check.
- Six pick-and-place tasks: suite task ids 1, 2, 4, 6, 8 and 9 (bowl on stove, wine bottle on cabinet, bowl on cabinet, cream cheese in bowl, bowl on plate, wine bottle on rack).
- The other four tasks (drawers, stove knob, pushing) are out of scope. The failure signatures assume pick and place.

**Scenes.** Initial states 25–49.

**Frozen inputs.** The same 26-parameter space, frozen ranges and thresholds, executor and episode cache.

**Campaigns.**
- `random` seeds 201 and 202, and `surrogate` seed 201, run concurrently.
- Configuration: as in Phase 2 (`registered_cfg.json`) plus `ablate_adaptive: 3`.
- Then V3 re-ablation of 20 failures (seed 2026, offset 50000, adaptive), and a V2 packet of 40 failures (seed 2026).

## Registered verdicts (`scripts/verdicts_exp2.py`)

| | Question | Measure | PASS | KILL |
|---|---|---|---|---|
| **V1** | Do rules v1 cover a held-out suite? | Unexplained share among distinct cause-attributed failures, 95% Wilson CI | upper bound < 35% | point estimate > 35% |
| **V2** | Do the v1 families mean what they say? | κ between v1 and labels from people who watched the videos without seeing the rule output; adjudicated, as in Phase 2 | κ ≥ 0.6 | κ < 0.4 |
| **V3** | Is attribution stable with adaptive ablation? | 20 attributed failures re-ablated with fresh seeds; same cause set | ≥ 75% | < 50% |
| **V5** | Does the timing finding replicate on a new suite? | Share of attributed failures with timing in the cause | prediction ≥ 10% | (descriptive) |

- Between PASS and KILL, a verdict is **inconclusive**.
- **V1 is expected to pass,** because v1 is close to a partition of behaviour. A pass shows the rules apply to a new suite, not that the families are right. **V2 tests whether the labels agree with observed behaviour.**
- **V2 needs human labellers.** An AI labelling pass is reported alongside it and labelled as such. It is not independent of the rule author and does not decide V2.

## Reported whatever happens

- Nominal success on the six tasks, crashes and invalid scenes.
- Families, cause kinds and manifestations.
- How often adaptive ablation added runs.
- V3 broken down by single versus multi-group causes.
- **The latency budget:** success against 0–3 steps of command delay and 0–4 steps of observation latency, per task, on development scenes 0–22 (`scripts/latency_budget.py`). It is descriptive.

## Rules

- **R1. Frozen.** No change after registration, except logged bug fixes, with the affected runs re-run in full.
- **R2. Crashes and invalid scenes.** As in Phase 2.

## Amendment E2-1 (4 Nov 2026, 20:10 UTC: during the campaigns, before any experiment 2 failure was labelled or any verdict computed)

**V2 labelling method (deviation from two independent human labellers).**
- **Who labels:** an AI pass (Claude), followed by a review by the founder, who accepts or corrects each label.
- **Blindness:** both see the packet (video, prompt, non-nominal parameters, ablation table) without the rule output. The AI labels are saved and hashed before the key is opened. The founder's corrections, if any, become the adjudicated label.
- **Thresholds unchanged:** κ ≥ 0.6 is a pass, κ < 0.4 a kill. The result is reported as "V2 (AI + human review)". A later two-person blind labelling would supersede it.
- **AI labelling evidence:** to reduce the frame misreads found in Phase 2, the AI pass sees 12 frames per failure, plus plots of target height, gripper opening, distance to the target and distance to the goal. A human watching the full video sees the same events.
- **Same method applied to Phase 2's packet:** the founder accepted the AI labels. κ(v0, labels) = 0.12, so V2 for Phase 2 is a **KILL** under this deviation.
