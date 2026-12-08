# warrant-rt changelog

## Public release draft (8 December 2026)

- Public copy of the repository below, with the experiment machine's home-folder path redacted in 169 log and data
  files (`REDACTIONS.tsv`; `tools/verify_frozen.py` checks redactions against the frozen hashes), the internal running
  summary left out, an authorship note and licences (Apache-2.0 code, CC BY 4.0 documents and data).

## Repository packaging (8 December 2026)

- First assembly as a git repository, from the Mac working copy. No existing file was edited, moved or renamed
  (frozen hashes cover scripts by path); additions only: `README.md`, `docs/` (results index, integrity notes,
  setup), `scripts/README.md`, `env/` (requirements and a portable `env/mac.sh`), `tools/verify_frozen.py`,
  `tools/selftest.sh`, `.gitignore`, `EXCLUDED.tsv`.
- The Mac experiments of 8 November to 5 December 2026 (Mac day F0–F4, PI05_MAC, H2H, DELAY, REPLAN (pi0.5), JAXREP,
  LANG 1–3, WM_REDTEAM, WM_TWIN, TWIN 1–3, BLIND, SHIELD 1–6, ATTACK 1–2) are not itemised below; their
  pre-registrations carry the results and `docs/RESULTS.md` indexes them.
- Not yet included: experiment 1 and experiment 2 results, `claude/` write-ups, the original SmolVLA
  `PREREG_REPLAN.md` (see `docs/INTEGRITY.md`), and attack3 (in progress).

## v0.8 (5 November 2026, unreleased)

- **Chunk gate (`scripts/chunk_gate.py`, `gate_analysis.py`, `gate_run{,_v2}.sh`; 7 Nov).** Predictive runtime verification of a VLA's committed action chunk by branch-and-restore in the simulator: field-wise `MjData` snapshot (qpos, qvel, act, qacc, qacc_warmstart, ctrl, applied forces, mocap, userdata, plugin_state, act_dot) restored with a kinematics-only forward, since robosuite's `MjSimState` drops the warm-start and the Python bindings have no `mj_copyData`. Twin error ≤ 0.001 mm and replay error ≤ 0.05 mm on 144 cached SmolVLA episodes, outcomes reproduced exactly. Monitors `stale`, `push_v3` (displacement accumulated inside not-held intervals; v1 gap-based and v2 contact-based versions kept — each had a carry artefact), `miss` (predicted close command > `grasp_r` from the target). Pre-registered test `PREREG_GATE.md` with v2 addendum: v1 failed on three code defects (fixed); v2 result — `miss` fires on 32/32 failures and 0/40 successes at re-plan 50, 0 false alarms on the held-out re-plan-10 nominal successes, but a median 20 steps *after* the policy's divergence (G2 failed); G3 collision warning failed in all three versions — with the sound v3 monitor the +y early contacts displace the target < 1 cm, so there is no shove to warn of; G4 selectivity met. Branch rows store the predicted target path so monitors can be re-defined from the files. Negative result kept: a kinematic tube from actions alone is not sound (p99 ≈ 300 mm at H = 50). `claude/chunk-gate-result-2026-11-07.md`.

- **Re-plan interval as a scenario axis.** With `WRT_SWEEP_REPLAN=1`, the space gains a 27th parameter `replan_steps` (group `timing`, int 5–50, nominal = `WRT_REPLAN`); the adapter reads it per episode. Without the flag nothing changes (26 parameters, all caches and pre-registration hashes intact). Motivation: SmolVLA at re-plan 50 is insensitive to 150 ms of command delay while pi0.5 at re-plan 5 loses odds every 50 ms; latency sensitivity is policy × loop, so the control-instability search has to sweep the loop (`PREREG_REPLAN.md`; confirmed 6 Nov: SmolVLA at re-plan 10 drops 79% → 33% under the same delay).
- **`scripts/shift_test.py`.** Time-shift test on a trace cache: for each scene and latency condition, the best time shift between delayed and nominal end-effector paths and the residual after shifting. Distinguishes "the same trajectory, later" from "a different trajectory". Needs no new episodes.
- `scripts/smolvla_replan10.sh`, `smolvla_replan25.sh`, `*_d2.sh`: the loop-curve runs (PREREG_REPLAN.md; five loop × delay points, all predictions met except one 2-point miss).
- **`scripts/loop_curve.py`.** Fits the residual law (median end-effector departure from the nominal path vs stale share delay/R, through the origin), brackets the grasp margin from the success drops with a monotone-robust rule, and derives a latency budget per re-plan interval, capped to the measured stale range and flagged when extrapolated in R or when the delay would exceed the interval. SmolVLA: 2.64 mm per % stale (R² 0.99), margin 17–49 mm at a 10-point tolerance; pi0.5 (exp2 data, re-plan 5 only): 1.26 mm per % stale, no collapse within the grid.
- **Safety-case generator `--loop` and `--replan`.** G3 prints the residual law, the measured points and the derived budget by re-plan interval; G5 states the limit for the deployment's own loop and which of measured/derived governs.
- **GPU-day prep:** `scripts/gpu_day.sh` (one command, resumable: smoke gate, experiment 3 as registered, pi0.5 loop curve at re-plan 25/50, pi0.5 disturbance, SmolVLA on GPU, pack); `scripts/setup_smolvla.sh` (lerobot 0.4.4 venv + systemd unit); `serve_smolvla.py --device` (cuda by default when available); `shift_test.py --filter` (one run dir out of a shared cache); `ponr.py`/`hesitation.py --episode-timeout` (exp3.sh passes 900 s to the k=8 hesitation run). Probe smoke on a real SmolVLA failure: both scripts clean (results/smolvla_probe_smoke). PREREG_EXP3.md addendum 1 (A′, E, F).
- **`scripts/disturb_test.py`** (run via `scripts/smolvla_disturb.sh`, `smolvla_disturb_y.sh`: 192 episodes; re-plan 50 recovers 10% vs 32% at re-plan 10 from a 6 cm pre-grasp slide). The other side of the trade-off: an external agent slides the target at a chosen step (ev_time range widened to [0, 0.6] for disturbed episodes only; nominal episodes stay on the frozen space and hit the cache); records whether the event applied, outcome, first-reaction step and the RMS departure from nominal over the blind window. Pre-registered in PREREG_DISTURB.md.
- **Fix: `latency_budget.py --episode-timeout` (env `WRT_EPISODE_TIMEOUT`).** The pool's worker deadline is `episode_timeout × (queue + 2)` with a 240 s default; at re-plan 10 SmolVLA takes ~8 min per episode on CPU, so the first re-plan-10 attempt hit the deadline after 23 nominal episodes and every remaining episode was recorded as `timeout: worker exceeded its limit` (`results/smolvla_replan10_attempt1`). Also: the summary print no longer crashes on an empty condition, and error reasons are printed. Cached episodes were unaffected (timeouts are never cached), so the re-run reuses the 23 nominal traces.

## v0.7 (4 November 2026)

- Experiment 3 probes (switch-time counterfactuals, noise-seed spread), `ponr.py`, `hesitation.py`, `latency_budget.py --replan/--conditions`, SmolVLA server, incremental cache writes, suite-qualified failure ids.
