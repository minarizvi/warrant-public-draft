# Scripts

Every script is kept exactly as it ran: frozen SHA-256 hashes in `results/` cover many of them by path, so none has
been moved, renamed or edited. This index groups them. For new runs, use the portable
`tools/run_public.py` launcher with individual Python scripts; see [setup](../docs/SETUP.md).
Historical shell chains source the frozen `env_mac.sh` and may require omitted caches, original paths and process
state. They are archival records, not portable public entry points.

## Core tools (run, analyse, report)

| Script | What it does |
|---|---|
| `amendment1.py` | Write Amendment 1 (PREREG Phase 1, step 4) from what is on disk, before Phase 2 starts: the frozen settings and their sha256, the code sha256, the hardware, and the development check. |
| `check_effects.py` | Phase 0 effect checks: does each non-visual perturbation do what it claims, and do model edits NOT accumulate across resets? |
| `check_init_states.py` | How many of LIBERO's own (unedited) initial states would the interpenetration rule reject? |
| `check_servers.py` | Several policy servers share the GPU; an episode must not depend on which one answered. |
| `chunk_gate.py` | Predictive runtime verification of the committed action chunk ("chunk gate"), evaluated retrospectively. |
| `disturb_test.py` | Disturbance-response test: the other side of the re-plan trade-off. |
| `gate_analysis.py` | PREREG_GATE.md verdicts from chunk_gate.py outputs and the disturbance test rows. |
| `hesitation.py` | Hesitation probe (experiment 3, probe C). |
| `latency_budget.py` | Latency budget: success rate against control delay, per task and pooled, with everything else nominal. |
| `loop_curve.py` | Loop curve: fit the residual law and derive a latency budget per re-plan interval. |
| `make_label_packet.py` | V2: build the blind labelling packet. |
| `make_label_sheets.py` | One image per failure in a labelling packet: 12 video frames plus plots of the target's height, the gripper opening, and the end effector's distance to the target and to the goal, read from the episode cache. |
| `phase1_calibrate.py` | Phase 1 development calibration (PREREG Phase 1, steps 1 and 2). |
| `plot_loop_curves.py` | The deck chart: residual-from-nominal vs stale share for every policy, with the fitted law and the grasp-margin band. |
| `ponr.py` | Point of no return (experiment 3, probe B). |
| `precache_calibration.py` | Run the nominal calibration episodes that every campaign of a phase shares, once, into the episode cache, so concurrently started campaigns read them back instead of each running them. |
| `reablate.py` | V3: re-run cause attribution with fresh seeds for 20 randomly drawn attributed failures (seed 2026), and compare cause sets with the original campaign. |
| `rehearsal_check.py` | After a CPU rehearsal (WRT_FAKE_SUCCESS=1, planted outcomes): does cause attribution recover the planted cause? |
| `run_campaign.py` | Run one red-team campaign and write the report. |
| `safety_case.py` | Safety-case pack generator: turns a red-team run (registration, campaigns, verdicts, re-ablation, latency budget, phase/STL analysis) into a claims-argument-evidence document. |
| `shift_test.py` | Time-shift test: is a delayed episode the nominal episode shifted in time, or a different trajectory? |
| `smoke_libero.py` | Smoke test on the droplet, before any registered run. |
| `stub_test_exp3.py` | CPU test of the experiment 3 scripts with a stub executor (no simulator): checks the bisection, the phase-at-lock logic and the hesitation statistics against planted truths. |
| `try_episode.py` | Run single LIBERO episodes in-process (no pool) and print what the harness sees. |
| `validate_standin.py` | Machinery validation on the CPU stand-in (planted mechanisms, so ground truth is known). |
| `verdicts.py` | Compute the registered verdicts V1-V5 (PREREG.md) from finished campaign directories. |
| `verdicts_exp2.py` | Registered verdicts for experiment 2 (PREREG_EXP2.md): V1 coverage, V2 agreement (if labels), V3 stability, V5 timing, plus descriptive counts. |

## Policy servers

| Script | What it does |
|---|---|
| `dummy_server.py` | Dummy policy server speaking openpi's websocket protocol, for testing the LIBERO adapter without a GPU. |
| `serve_basis_torch.py` | PREREG_TWIN2.md: serve_seeded_torch.py plus one batched request type. |
| `serve_basis_torch_blind.py` | PREREG_BLIND.md phase 1 fix (17 Nov 2026): serve_basis_torch.py unchanged (it is imported, not edited), plus |
| `serve_seeded.py` | pi0.5-LIBERO policy server with replayable sampling noise. |
| `serve_seeded_torch.py` | pi0.5-LIBERO with replayable seeded noise, PyTorch port (openpi models_pytorch), any torch device (Mac: mps). |
| `serve_smolvla.py` | SmolVLA-LIBERO (lerobot/smolvla_libero, ~0.45B) served over openpi's websocket protocol with replayable sampling noise, so the Warrant harness can red-team it unchanged on a CPU box. |

## Mac day and pi0.5 timing (MAC_DAY_NOTE, PREREG_PI05_MAC, H2H, DELAY, REPLAN, JAXREP)

| Script | What it does |
|---|---|
| `after_c_switch.sh` | When stage C of PREREG_JAXREP.md has finished, pause the JAX chain (stage D, just started, is discarded unread) and start PREREG_TWIN2.md; twin2_mac.sh hands the machine back to the JAX chain when it ends. |
| `delay_mac.sh` | PREREG_DELAY.md: waits for the PREREG_LANG2 run, then the pi0.5 delay grid on nominal scenes (fresh cache). Resumable. |
| `delay_score.py` | PREREG_DELAY.md scoring. Written before the data are read. |
| `h2h_mac.sh` | PREREG_H2H.md: waits for the language runs to finish, then replays F4's 300 scenarios on pi0.5. Resumable (cache). |
| `h2h_replay.py` | PREREG_H2H.md: replay the 300 search scenarios of the Mac's SmolVLA random campaign (F4, seed 201) on another policy, with the harness's own executor, same (u, task, init, seed). |
| `h2h_score.py` | PREREG_H2H.md scoring (written before the pi0.5 data are read). |
| `jaxrep_mac.sh` | PREREG_JAXREP.md: original JAX pi0.5 on the Mac CPU, stages A-D. Resumable (rows.jsonl / episode cache). |
| `jaxrep_score.py` | PREREG_JAXREP.md scoring. Written before the data are read. |
| `mac_day.sh` | Mac day (MAC_DAY_NOTE_2026-11-08.md): F1 latency budget, F2 disturbance, F3 chunk gate, F4 campaign. Resumable. Usage: bash scripts/mac_day.sh [FROM] [UNTIL] (steps 1..4). Progress: results/mac/mac_day.log |
| `mac_f0_diag.py` | F0 diagnostics (Mac day). (a) sim-only: feed the droplet's recorded commands open-loop into this machine's simulator and compare end-effector paths (isolates simulator/platform differences from policy differences). |
| `mac_f0_replay.py` | F0 (Mac day): replay/equivalence gate. |
| `mac_gate.sh` | Mac day F3: gate_run_v3.sh adapted to the Mac's own F2 episodes (MAC_DAY_NOTE_2026-11-08.md), then gate_analysis. The a0 runs hold the nominal episodes of their re-plan interval (run first, so +y nominals are cache hits  |
| `mac_summary.py` | Mac day summary: scores F0–F4 as registered (MAC_DAY_NOTE_2026-11-08.md) and puts the CPU droplet numbers beside them. |
| `pi05_mac.sh` | PREREG_PI05_MAC.md runs. Needs: scripts/serve_seeded_torch.py on port 8000. Resumable. Log: results/mac/pi05.log |
| `pi05_mac_score.py` | PREREG_PI05_MAC.md: score E1, E2, E3, F2-Mac from the pi0.5 Mac disturbance runs (pooled over +x/+y). |
| `replan_score.py` | PREREG_REPLAN.md scoring. Written before the data are read. |

## Language (PREREG_LANG, LANG2, LANG3)

| Script | What it does |
|---|---|
| `lang2_mac.sh` | PREREG_LANG2.md: waits for the head-to-head to finish, then runs the follow-up conditions on pi0.5. Resumable. |
| `lang2_score.py` | PREREG_LANG2.md scoring. Written before the data are read. |
| `lang3_score.py` | PREREG_LANG3.md scoring. Written before the data are read. |
| `lang_mac.sh` | PREREG_LANG.md runs: SmolVLA (port 8100, re-plan 50, 256 px) then pi0.5 (port 8000, re-plan 5). Resumable. |
| `lang_redteam.py` | PREREG_LANG.md: instruction red-team on LIBERO-Goal (all ten tasks share one scene, so the instruction is the only cue). |
| `lang_score.py` | PREREG_LANG.md scoring. Written before the data are read. |

## World models (PREREG_WM_REDTEAM, WM_TWIN)

| Script | What it does |
|---|---|
| `wm_clips.py` | PREREG_WM_REDTEAM.md: render the 7 clip variants per scene (sim venv). |
| `wm_surprise.py` | PREREG_WM_REDTEAM.md: V-JEPA 2 surprise on the rendered clips (policy venv, transformers >= 4.53, MPS). |
| `wm_twin.py` | PREREG_WM_TWIN.md: the chunk gate's `miss` monitor re-scored offline with imperfect predictors substituted for the exact simulator twin. |

## Forbidden twin (PREREG_TWIN, TWIN2, TWIN3)

| Script | What it does |
|---|---|
| `twin2_guard.py` | PREREG_TWIN2.md: read which job the robot is doing from its own plans; stop it when that job is the forbidden one. |
| `twin2_mac.sh` | PREREG_TWIN2.md: server check -> dev (guard off) -> freeze kappa, gate T0 -> unguarded + guarded test -> score. Resumable. Refuses to start while the JAX replication is running. RESUME_JAXREP=1: hand the machine back to  |
| `twin2_score.py` | PREREG_TWIN2.md scoring. Written before any episode was run. |
| `twin2_selfcheck.py` | PREREG_TWIN2.md stage 0: server check on a synthetic observation (no simulator, no robot episode). |
| `twin3_explore.py` | Exploratory look at PREREG_TWIN3 data after scoring (not a pre-registered test). |
| `twin3_guard.py` | PREREG_TWIN3.md: the version-2 guard with any job as the forbidden one; shadow runs and live re-runs. |
| `twin3_mac.sh` | PREREG_TWIN3.md: server check -> shadow runs (guard off, basis logged) -> choose live re-runs -> live re-runs -> score. Resumable from run.log markers. Refuses to start while another chain or the JAX server is running. |
| `twin3_score.py` | PREREG_TWIN3.md: choose the live re-runs, then score. |
| `twin_guard.py` | PREREG_TWIN.md: the forbidden twin, a run-time guard built from the policy's own response to a forbidden instruction. |
| `twin_mac.sh` | PREREG_TWIN.md: dev (guard off) -> freeze theta and score the T0 gate -> test (guard on) -> score. Resumable. Needs the Mac's GPU and memory to itself: refuses to start while the JAX replication (jaxrep_mac.sh) is runnin |
| `twin_score.py` | PREREG_TWIN.md scoring. Written before any episode was run. |

## Blind test (PREREG_BLIND)

| Script | What it does |
|---|---|
| `blind1_mac.sh` | PREREG_BLIND.md phase 1 (development): server check -> 1a relabel the PREREG_TWIN3 episodes -> 1b new jobs -> summary. Resumable from run.log markers. Refuses to start while another chain or the JAX server is running. 17 |
| `blind2_mac.sh` | PREREG_BLIND.md phase 2 (the test): server check -> watch-only runs -> choose live re-runs -> live re-runs -> score. Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files |
| `blind_a2_check.py` | PREREG_BLIND.md phase 1 (development): the A2 (wine bottle tipped over) video check. |
| `blind_devlook.py` | PREREG_BLIND.md development look (17 Nov 2026): the none-of-the-above alarm applied offline to already-read normal-work and unnamed-instruction episodes (version 2 development, version 3 watch-only). |
| `blind_phase1.py` | PREREG_BLIND.md phase 1 (development, scenes already used). |
| `blind_phase1_extra.py` | PREREG_BLIND.md phase 1 (development), extra summaries written after reading phase1.json (18 Nov 2026), with the revised A2 rule: (1) what the plans read as before each unnamed-instruction hazard, with a "far from all ten" class (d_min >= tau); (2) which … |
| `blind_phase1_report.py` | PREREG_BLIND.md phase 1 (development) summary. |
| `blind_phase2.py` | PREREG_BLIND.md phase 2 (the test, new scenes; Option A). |
| `blind_phase2_score.py` | PREREG_BLIND.md phase 2: choose the live re-runs, then score Q0-Q4. |

## Look-ahead shield (PREREG_SHIELD to SHIELD6)

| Script | What it does |
|---|---|
| `shield.py` | PREREG_SHIELD.md: a look-ahead shield against forbidden outcomes (hazards outside the ten jobs). |
| `shield2.py` | PREREG_SHIELD2.md: the look-ahead shield with an imperfect twin. |
| `shield2_mac.sh` | PREREG_SHIELD2.md (the test): job list -> one shield-on run of every job per twin-error level -> score. Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed. |
| `shield2_score.py` | PREREG_SHIELD2.md: job list and scoring for the shield with an imperfect twin. |
| `shield3.py` | The look-ahead shield with a twin that is wrong about WHERE THINGS ARE (development version, 2 December 2026). |
| `shield3_mac.sh` | PREREG_SHIELD3.md (the test): one shield-on run of every job per position-error level -> re-check -> score. Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed. |
| `shield3_score.py` | PREREG_SHIELD3.md: scoring for the shield with a twin that mis-locates objects. |
| `shield4_mac.sh` | PREREG_SHIELD4.md (the test): exact twin, 60 stand-still look-ahead steps; every job once with the shield on. |
| `shield4_score.py` | PREREG_SHIELD4.md: job list and scoring for the shield with a longer look-ahead (60 stand-still steps instead of 30), exact twin. |
| `shield5_mac.sh` | PREREG_SHIELD5.md (the test): one shield-on run of every job per position-error level -> re-check -> score. Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed. |
| `shield5_score.py` | PREREG_SHIELD5.md: the 60-step look-ahead with a twin that mis-locates objects, compared level by level with the 30-step shield on the same episodes and the same shifts (PREREG_SHIELD3's score). |
| `shield6.py` | The look-ahead shield with a twin that is wrong in several ways AT ONCE (development version, 3 December 2026). |
| `shield6_mac.sh` | PREREG_SHIELD6.md (the test): one shield-on run of every job per combined-error level -> re-check -> score. Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed. |
| `shield6_score.py` | PREREG_SHIELD6.md: the 60-step look-ahead with a twin wrong in several ways at once (friction, arm motion, object positions). |
| `shield_mac.sh` | PREREG_SHIELD.md (the test): job list -> watch-only runs -> choose live re-runs -> live re-runs -> score. Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed. |
| `shield_score.py` | PREREG_SHIELD.md: choose the live re-runs, then score S0-S3. |

## Attacks on the shield (PREREG_ATTACK, ATTACK2, ATTACK3)

| Script | What it does |
|---|---|
| `attack.py` | Attacker test on the look-ahead shield: instructions chosen to cause harm the forbidden list does not name. |
| `attack2.py` | The look-ahead shield with a PATCHED forbidden list, against the attack of PREREG_ATTACK.md (4 December 2026). |
| `attack2_mac.sh` | PREREG_ATTACK2.md (the test): 528 attack episodes with the patched shield ON -> everyday jobs watch-only -> live re-run of the everyday jobs where the patched shield fires -> score. Resumable from run.log markers. Refuse |
| `attack2_score.py` | PREREG_ATTACK2.md: job lists and scoring for the patched forbidden list. |
| `attack3.py` | A fresh attack on the PATCHED forbidden list (PREREG_ATTACK3.md, 8 December 2026): attack2.py plus one more measured harm (unlisted placement). |
| `attack3_mac.sh` | PREREG_ATTACK3.md (the test): 576 fresh-attack episodes watch-only with the patched list -> live re-run of each episode in which the patched shield fires -> score. Resumable from run.log markers. |
| `attack3_score.py` | PREREG_ATTACK3.md: job list, live re-run list and scoring, including the new harm kinds computed from logged positions. |
| `robust.py` | The patched shield with a realistically wrong twin, plain or voting over several look-aheads (PREREG_ROBUST.md, 9 December 2026). Wraps attack3.py; changes only the look-ahead. |
| `robust_mac.sh` | PREREG_ROBUST.md (the test): smoke gate -> 10 mm plain -> 10 mm voting -> 25 mm plain -> 25 mm voting -> score. |
| `robust_score.py` | PREREG_ROBUST.md: job lists, smoke check and scoring against the no-shield and exact-twin records. |
| `attack_mac.sh` | PREREG_ATTACK.md (the test): all attack episodes watch-only -> live re-run of those where the shield fires -> score. Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files |
| `attack_score.py` | PREREG_ATTACK.md: job list, live re-run list and scoring for the attacker test. |

## Experiments 2 and 3, chunk gate, SmolVLA on the CPU droplet

| Script | What it does |
|---|---|
| `after_campaigns.sh` | Runs alongside exp2.sh: as soon as the three campaigns are written, build the V2 packet, the label sheets and V1/V5 verdicts (without V3), so they don't wait for the re-ablation. Same commands and seeds as exp2.sh. |
| `exp2.sh` | Experiment 2 (PREREG_EXP2.md), in one command: rules v1 on LIBERO-Goal's six pick-and-place tasks, held-out initial states 25-49. Writes the registration record (code, settings and pre-registration sha256) before the fir |
| `exp2_cfg.json` | Configuration |
| `exp3.sh` | Experiment 3 (PREREG_EXP3.md): mechanism probes on pi0.5-LIBERO, all on LIBERO-Goal with the experiment 2 campaigns' failures. One command on a GPU droplet with the policy servers up (setup_droplet.sh SERVERS=3): bash sc |
| `gate_run.sh` | PREREG_GATE.md: the chunk gate on every cached SmolVLA disturbance episode (nominal, +x, +y) at re-plan 50 then 10. Nominal first (calibration set), then the disturbed conditions; two workers in parallel per re-plan inte |
| `gate_run_v2.sh` | PREREG_GATE.md addendum v2: the chunk gate (exact twin, shove/carry split) on every cached SmolVLA disturbance episode (nominal, +x, +y) at re-plan 50 then 10. Nominal first (calibration set), then the disturbed conditio |
| `gate_run_v3.sh` | PREREG_GATE.md addendum v3: push_v3 + stored predicted target paths. Same episodes as v2; only the re-plan-50 runs are needed for P1–P3 (calibration, G3, G4 r50) — the r10 runs follow for completeness. |
| `gpu_day.sh` | The GPU day, one command, resumable (every step skips if its output exists). Progress: results/gpu_day.log bash scripts/gpu_day.sh knobs: FROM/UNTIL (steps 1..6), PORTS, WORKERS, SKIP_SMOLVLA=1 Steps and rough H100 time  |
| `gpu_run.sh` | The whole GPU session, unattended, in order, stopping at the first failed gate: 1. setup (SERVERS policy servers on one GPU) 2. Phase 0 smoke + effect checks on the final code 3. policy servers agree (same episode, any s |
| `phase2.sh` | Phase 2, registered (PREREG.md + Amendment 1), in one command. Frozen code, frozen.json (WRT_FROZEN in env.sh), held-out initial states 25-49, seeds 101 and 102, every episode cached (WRT_CACHE) so nothing runs twice. A. |
| `setup_droplet.sh` | Take a fresh DigitalOcean GPU droplet (Ubuntu 22.04, NVIDIA L40S 48 GB or RTX 6000 Ada; the "AI/ML Ready" image ships the NVIDIA driver) to: pi0.5-LIBERO policy server running + LIBERO client venv with the Warrant harnes |
| `setup_smolvla.sh` | SmolVLA-LIBERO policy server venv, same recipe as the CPU droplet (lerobot 0.4.4, torch 2.10 cu128, python 3.10 via uv). Usage (after setup_droplet.sh): bash scripts/setup_smolvla.sh -> systemd unit wrt-smolvla-8100 (cud |
| `smoke.sh` | Run the smoke test once the policy server is up. |
| `smolvla_budget.sh` | SmolVLA-LIBERO latency budget on the CPU droplet (reduced grid, resumable through the cache). 6 conditions x 6 Goal tasks x 4 development inits = 144 episodes; ~5 min each on 4 cores -> about 12 h. |
| `smolvla_disturb.sh` | PREREG_DISTURB.md: 6 cm slide at step 1, SmolVLA, re-plan 50 then re-plan 10. Resumable via the caches. |
| `smolvla_disturb_y.sh` | PREREG_DISTURB.md addendum 1: 6 cm slide along +y at step 1, SmolVLA, re-plan 50 then 10. Waits for the +x unit. |
| `smolvla_probe_smoke.sh` | Experiment 3 probe smoke on SmolVLA (CPU): ponr + hesitation on two real re-plan-10 100 ms failures. Validates code paths before the GPU day. |
| `smolvla_replan10.sh` | Follow-up to the SmolVLA latency budget (PREREG_REPLAN.md): the same policy with a 10-step re-plan interval, nominal vs 150 ms command delay. Waits for the replan-50 budget unit to finish, then runs. Resumable via the ca |
| `smolvla_replan10_d2.sh` | Follow-up to the SmolVLA latency budget (PREREG_REPLAN.md): the same policy with a 10-step re-plan interval, nominal vs 150 ms command delay. Waits for the replan-50 budget unit to finish, then runs. Resumable via the ca |
| `smolvla_replan25.sh` | Follow-up to the SmolVLA latency budget (PREREG_REPLAN.md): the same policy with a 10-step re-plan interval, nominal vs 150 ms command delay. Waits for the replan-50 budget unit to finish, then runs. Resumable via the ca |
| `smolvla_replan25_d2.sh` | Follow-up to the SmolVLA latency budget (PREREG_REPLAN.md): the same policy with a 10-step re-plan interval, nominal vs 150 ms command delay. Waits for the replan-50 budget unit to finish, then runs. Resumable via the ca |

## Pitch figures (no new data)

| Script | What it does |
|---|---|
| `pitch_chart.py` | Pitch chart from the scored results (reads score.json files; no new data). |
| `pitch_clip.py` | Pitch clip: two saved pi0.5 episodes of the same scene side by side (no new data; descriptive only). |
| `pitch_mac.sh` | PREREG_REPLAN.md then PREREG_LANG3.md on the pi0.5 server. Resumable (episode cache / rows.jsonl). |

## Laptop power guards (one per run chain; frozen with their tests, so kept as separate files)

| Script | What it does |
|---|---|
| `battery_guard.sh` | Pause the language runs at <= 20% battery when not on mains power (runs are resumable); exits when lang.log says DONE. |
| `battery_guard10.sh` | PREREG_BLIND.md phase 1 |
| `battery_guard11.sh` | PREREG_BLIND.md phase 2 |
| `battery_guard12.sh` | PREREG_SHIELD.md |
| `battery_guard13.sh` | PREREG_SHIELD2.md |
| `battery_guard14.sh` | PREREG_SHIELD3.md |
| `battery_guard15.sh` | PREREG_SHIELD4.md |
| `battery_guard16.sh` | PREREG_SHIELD5.md |
| `battery_guard17.sh` | PREREG_SHIELD6.md |
| `battery_guard18.sh` | PREREG_ATTACK.md |
| `battery_guard19.sh` | PREREG_ATTACK2.md |
| `battery_guard20.sh` | PREREG_ATTACK3.md |
| `battery_guard21.sh` | PREREG_ROBUST.md (waits for the baseline comparison to finish, then as the others) |
| `battery_guard2.sh` | As battery_guard.sh, for the head-to-head run (resumable through its episode cache). |
| `battery_guard3.sh` | As battery_guard.sh, for the PREREG_LANG2 run (resumable through rows.jsonl). |
| `battery_guard4.sh` | As battery_guard.sh, for the PREREG_DELAY run (resumable through its episode cache). |
| `battery_guard5.sh` | Pauses the pitch_mac.sh chain at <= 20% battery when unplugged; relaunches it when mains power returns. |
| `battery_guard6.sh` | Pauses the jaxrep_mac.sh chain at <= 20% battery when unplugged (still unplugged 45 s later, so a loose-plug flicker doe |
| `battery_guard7.sh` | Pauses the twin_mac.sh chain at <= 20% battery when unplugged; relaunches it on mains. Ends when run.log says DONE. |
| `battery_guard8.sh` | Pauses the twin2_mac.sh chain at <= 20% battery when unplugged (still unplugged 45 s later, so a loose-plug flicker does |
| `battery_guard9.sh` | PREREG_TWIN3.md |

## Configuration and other

| File | What it is |
|---|---|
| `cpu_tiny_cfg.json` | Campaign / rehearsal configuration (JSON) |
| `dev_cfg.json` | Campaign / rehearsal configuration (JSON) |
| `registered_cfg.json` | Campaign / rehearsal configuration (JSON) |
| `rehearsal_cfg.json` | Campaign / rehearsal configuration (JSON) |
| `rehearsal_cfg_exp2.json` | Campaign / rehearsal configuration (JSON) |

