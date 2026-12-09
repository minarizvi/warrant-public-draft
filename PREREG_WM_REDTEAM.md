# Pre-registration: Video-model surprise under physical violations and visual changes (project B, Mac)

> Public reading edition, 9 December 2026: prose edited for clarity; methods and research outcomes retained.
> [Edit record and original versions](docs/RELEASE_EDITS.md).

*Warrant lab · 9 November 2026, ~12:05 UTC. Written before any clip is rendered or scored. Model:
`facebook/vjepa2-vitl-fpc64-256` (V-JEPA 2, ViT-L, ~300M), Hugging Face transformers 4.57.6, on MPS. Scripts:
`scripts/wm_clips.py` (render, sim venv), `scripts/wm_surprise.py` (score, policy venv).*

## Claim under test

Prediction error (“surprise”) measures how unexpected a video is to a world model. To use it as a signal of
physical violations, it must distinguish those violations from harmless visual changes. This test compares both
on LIBERO robot-manipulation renders, outside the model’s training distribution.

## Clips

24 scenes: LIBERO-Goal tasks 1 2 4 6 8 9 × inits 0 4 8 12. In each, the robot replays the recorded commands of the
Mac's nominal re-plan-50 SmolVLA episode (`cache_f2_r50`), so the arm moves as it really did. Agent-view camera, 256 px,
one frame every 2 control steps (10 fps), 16 frames from control step 10. The change happens between frames 7 and 8.
Seven clips per scene, identical up to frame 7:

- **C control:** nothing changes.
- **Violations (physically impossible):** **V-vanish**: the target object disappears. **V-teleport**: it jumps 10 cm
  sideways with nothing touching it. **V-float**: it jumps 6 cm up and stays there. **V-teleport-small** (report only):
  2 cm jump.
- **Nuisances (harmless, physically possible):** **N-light**: all lights dim to 50%. **N-camera**: the camera shifts
  2 cm and pans 2°. **N-noise**: sensor noise (σ = 8 grey levels) from frame 8 on.

## Score

Context = the first 8 frames; target = the last 8. The encoder runs on the context with the last 8 frames replaced by
copies of frame 7, so no future information leaks. The predictor predicts the target tokens from the context tokens.
Surprise = mean L1 distance between the predicted tokens and the encoder's tokens of the real full clip, over target
tokens. Deterministic (no dropout; fixed frames).

## Predictions

- **B0 (pipeline sanity, gate):** surprise of a clip whose last 8 frames come from a different scene exceeds the control's
  in ≥ 90% of scenes. If not, the scorer is broken and nothing below is scored.
- **B1 (detection):** for each of V-vanish, V-teleport, V-float, surprise exceeds the same scene's control in ≥ 75% of
  scenes. Fails for a type at < 60%.
- **B2 (the red-team claim):** at least one nuisance type has **higher** surprise than the mean of the three violations
  in ≥ 50% of scenes. If so, raw surprise is not a usable physics-violation signal: an alarm on it would fire more for a
  dimmed light or a nudged camera than for an object vanishing. Reported per nuisance type, with AUROC for
  "violation vs nuisance".
- **Report, no test:** AUROC violation vs control; V-teleport-small vs control; per-task split.

## What this does not show

Anything about V-JEPA 2 on its own training distribution or on real robots, or about other world models. One model,
one simulator, 24 scenes.

## Addendum v2, 9 November 2026, ~12:30 UTC (after v1 failed B0; before any v2 score)

**v1 outcome (`results/mac/wm_redteam/surprise_v1_B0_failed.json`):** B0 failed, 0/24. The swapped-future clip scored
*lower* than the control in every scene, and all clips scored 1.89–1.98, so as registered nothing else was scored. The
per-clip v1 numbers were printed and have been seen. Diagnosis on two scenes (t1_i0, t2_i0 controls; diagnostic only):
the predictor's outputs have std 0.64 while the encoder features they were compared with have std 3.1. V-JEPA training
compares predictions with `F.layer_norm(target_features)` (no affine); the v1 scorer skipped that normalisation, so L1 was
dominated by the target features' own scale, not by prediction error. Cosine similarity of prediction to the true future
(0.556) vs another scene's future (0.533) shows the predictor itself does carry some signal.

**v2 change, declared now:** targets are `F.layer_norm(encoder output over the full clip)` without affine, as in V-JEPA
training. Nothing else changes: same clips, same context/target split, same leak-free context encoding, same L1, same
predictions and thresholds. B0 is re-tested first; if it fails again, the result is "no working surprise scorer was
obtained" and B1/B2 are not scored.

## Result v2 (9 November 2026, ~12:40 UTC; `results/mac/wm_redteam/surprise.json`)

Deterministic (re-score difference 0.0). **B0 met:** swapped future > control in 22/24.
- **B1:** V-teleport **met** (22/22 applied; AUROC vs control 0.77; 2 scenes skipped, no interpenetration-free 10 cm
  spot). V-float **neither met nor failed** (17/24 = 71%; AUROC 0.63). V-vanish **failed** (14/24 = 58%; AUROC 0.49,
  chance): the object disappearing does not raise surprise. V-teleport-small (report): 15/24, AUROC 0.54.
- **B2 claim met:** N-noise exceeds the mean violation surprise in 24/24 scenes (AUROC violation vs noise 0.00),
  N-camera in 18/24 (0.38), N-light in 6/24 (0.62). Pooled violation vs control AUROC 0.62.

Interpretation: on these videos, V-JEPA 2’s raw surprise responds to object teleportation but does not reliably
detect disappearance. Sensor noise and a 2 cm camera shift score above every physical violation. The raw score would
therefore confuse these visual changes with violations and can miss a vanished object. The result is limited to
one model, LIBERO renders outside its training distribution, and a small target object: violations change 1–4 grey
levels on average, compared with 6–21 for nuisances. The failed v1 scorer remains in the record.
