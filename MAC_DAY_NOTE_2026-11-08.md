# Mac day: F0 result and the decisions that follow (written before any F1 episode)

*Warrant lab · 8 November 2026, 20:45 UTC. Machine: MacBook Pro, Apple M5 Pro, 24 GB, macOS 26.6. Written after F0 and its
diagnostics, before any F1–F4 episode has run. Registration this day follows: `PREREG_EXP3.md` addendum 1, block F
(SmolVLA on a GPU) and the `gpu_day.sh` step-5 recipe; `CLAUDE.md` (Mac brief) for F0's stricter trace-level gate.*

## Environment deviations from the CPU droplet (recorded before use)

Sim venv: Python 3.8.20 (uv), robosuite 1.4.1, mujoco 3.2.3, bddl 1.0.1, numpy 1.22.4, gym 0.25.2, robomimic 0.2.0,
imageio 2.35.1, opencv-python 4.6.0.66, easydict 1.9, LIBERO at f78abd6 (openpi 215abfb), as on the droplet, except:
- numba 0.56.4 / llvmlite 0.39.1 (droplet: 0.53.1 / 0.36.0; no Apple-silicon wheels for the old pair);
- torch 1.11.0 CPU wheel in the sim venv (droplet: 1.11.0+cu113; the sim side does not run torch);
- robosuite and robomimic installed without dependencies (skips `pynput`/`pyobjc` and `egl-probe`, which do not build on
  macOS and are not used by offscreen episodes); msgpack 1.0.5; `MUJOCO_GL=cgl`.
Policy venv: Python 3.10, lerobot 0.4.4, torch 2.10.0, transformers 4.57.6; `serve_smolvla.py --device auto` → `mps`.
Harness code is byte-identical to the droplet's: the adapter code hash (`cf5fba1047d074f0`) reproduces the droplet's cache
keys for the reference episodes.

## F0 result (as run: `results/mac/f0/f0.json`, `scripts/mac_f0_replay.py`)

Six cached nominal re-plan-50 episodes (campaign tasks 0–5 × inits 0/4/4/8/12/0; two of them 300-step failures) re-run
fresh with the policy on MPS. **Gate (< 1 mm and identical outcome on all 6): FAILED.**
- Outcome identical 6/6; step count identical 5/6 (task 5 init 0: 130 vs 129).
- Max end-effector deviation: 2.8, 4.0, 4.9, 7.1 mm on the four successes; 21.8 and 132.7 mm on the two failures.
  First step over 1 mm: 8–21. First-action difference ≈ 0.002–0.004 (actions are in [-1, 1]).
Diagnostics (to locate the difference; not a gate):
- **Simulator alone is equivalent.** The droplet's recorded actions replayed open-loop in the Mac simulator reproduce the
  droplet's end-effector paths to ≤ 0.0032 mm, with identical outcome and steps on all 6 (`results/mac/f0/diag_sim.json`).
- **The policy arithmetic differs.** The policy on the Mac's own CPU (port 8101) is not bit-exact with the droplet either:
  first-action differences 0.002–0.006, max deviation 4–50 mm, outcomes 6/6 identical, steps off by one on 3/6
  (`results/mac/f0_cpu/f0.json`). So the cause is ARM vs x86 float kernels, not MPS specifically.
- **MPS is deterministic.** Two MPS runs of the same 6 episodes agree to 0.0 mm and 0.0 in every action
  (`results/mac/f0_rep_mps/`): within this machine, a cached episode is the same episode.
- Wall time on MPS: 2.3–3.0 s per ~90-step success, 5.7–5.8 s per 300-step failure (first episode 18.6 s incl. env build);
  Mac CPU policy 19–59 s; the droplet ~1–3 min.

## Decisions (binding for today)

1. **Mac results are their own runs, a separate policy configuration ("SmolVLA on Apple MPS"), never pooled with the
   CPU data.** This is the consequence both the Mac brief and `PREREG_EXP3.md` F0 prescribe for a failed replay gate.
   The EXP3 F0 two-part gate is reported too: (a) run-twice repeatability < 1 mm — met (0.0 mm, 6 scenes); (b) nominal
   outcome agreement with the CPU on the 24 CPU scenes ≥ 22/24 — read off the F1 nominal condition when it runs. The
   decision in 1 does not depend on (b).
2. **Every comparison stays within this machine**: each test runs its own nominal and perturbed conditions on the Mac.
   Fresh caches per test (`results/mac/cache_f1_r50`, `cache_f2_r50`, `cache_f2_r10`, `cache_f4`), no droplet cache is
   read, and `WRT_POLICY_ID=smolvla_libero@flip@mps` so a Mac trace can never collide with a droplet trace's key if the
   caches are ever merged. Nominal episodes in F2 are re-run, not taken from F1.
3. **Scenes as registered for block F**: 72 scenes = LIBERO-Goal tasks 1 2 4 6 8 9 × development inits 0 2 … 22, seeds
   7 000 000 + 1000·t + i. The 24 CPU scenes (inits 0 4 8 12) are a subset; for each test the 24-scene subset is
   also reported beside the CPU number, as a descriptive cross-machine comparison only.
4. **Predictions and how they are scored** (unchanged from their registrations; restated, nothing new is added):
   - F1 = **P-F1**: at re-plan 50 on 72 scenes, success under 150 ms command delay (act_delay 3) is within 10 points of
     the Mac nominal. All 11 latency conditions are run (as `gpu_day.sh`). P-R4's observation-latency check (≤ 3/24
     flips at obs 2 and 4) is reported on the 24-scene subset as descriptive.
   - F2 = `PREREG_DISTURB.md` P-D1–P-D4 with addendum 1 (pooled over +x and +y), applied to the Mac's own runs, on 72
     scenes (the block-F scene set), with the 24-scene subset reported beside it. **P-F2 cannot be scored today** (needs
     pi0.5 data from block E, CUDA only); reported as not run.
   - F3 = `PREREG_GATE.md` with addenda v2 and v3, on the Mac's F2 episodes, `gate_analysis.py --calib success`.
     G0 (twin error < 1 mm) must hold on this machine. G1–G4 and P1–P3 are scored as written.
   - F4 = **P-F3**: one random-arm campaign, 26 axes, `exp2_cfg.json`, seed 201, inits 0–24 (as `gpu_day.sh`): the
     timing group's share among attributed single-cause failures < 50%; fails if ≥ 70%.
5. Parallelism: up to two MPS server processes and several simulator workers. Within-machine determinism under that
   parallelism is checked by comparing the F1 nominal traces for the six F0 scenes against `results/mac/f0/*.pkl`;
   a mismatch is reported and stops the day.

## Incident, 20:52 UTC (before any F1 outcome existed)

The first F1 launch (20:45) produced no episodes: every episode raised at the final video write (`imageio-ffmpeg` 0.5.1
ships no Apple-silicon ffmpeg binary), the adapter recorded it as a crash, and crashes are never cached or counted.
Stopped at 20:51 with 0 traces written. Fix: `IMAGEIO_FFMPEG_EXE` points at the arm64 ffmpeg 9.0 binary that the policy
venv's imageio-ffmpeg ships (video files only; no effect on episodes). Relaunched unchanged otherwise.

## Incident 2, 9 November 2026, 10:35 UTC (F2 per-scene outcomes not yet read; only run summaries' counts were printed)

The battery ran down at 21:06 UTC; the Mac slept from ~21:12 UTC (8 Nov) to ~10:18 UTC (9 Nov), then resumed on AC power.
The F2 unit running across the sleep (re-plan 50, +y) recorded 3 of 72 scenes as `timeout: worker exceeded its limit`
(the pool's wall-clock deadline expired during sleep). Timeouts are infrastructure faults, never cached and never counted
as outcomes. As the harness is designed for (resumable through the cache), that unit is re-run once: 69 scenes are cache
hits (identical traces, MPS is deterministic), only the 3 timed-out scenes run. The first attempt's file is kept as
`f2_disturb_r50_a1/disturb_attempt1.json`. The other three F2 units had 0 errors. Wall times of the sleep-spanning unit
are not meaningful.
