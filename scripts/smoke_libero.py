"""Smoke test on the droplet, before any registered run. Writes results/smoke.json and prints a PASS/FAIL table.

  A. Nominal: 10 libero_spatial tasks x 3 inits, no perturbation. Gate: success >= 85% (pi0.5 reports 98.8%).
  B. Every parameter alone at each end that differs from nominal (tasks spread 0-9, init 0): must run without a crash (an
     "invalid_scene" rejection is reported, not a crash); perception parameters must change the first camera frame
     (> 0.2% of pixels differ by more than 10 levels in some channel); time per episode is recorded.
  D. Table height used for drop/eject detection, printed against the objects' start heights.
  C. Throughput: episodes per hour with --workers parallel simulators against the one server; worker memory.
  E. Replay: three episodes run twice must match (seeded policy noise, deterministic simulator).
Usage: source env.sh && python scripts/smoke_libero.py --workers 5
"""
import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import LiberoAdapter, PoolExecutor, make_space  # noqa: E402


def first_frame(ad, u, task=0, init=0, seed=0):
    """Render the policy's first view under scenario u (no policy call)."""
    x = ad.space.decode(u)
    env, inits = ad._env(task)
    env.seed(seed); env.reset(); ad._apply_model(env, x)
    obs = env.set_init_state(inits[init])
    img = obs["agentview_image"][::-1, ::-1].astype(float)
    if x["img_noise"] > 0:
        img = img + np.random.default_rng(seed).normal(0, x["img_noise"], img.shape)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--out", default="results/smoke.json")
    ap.add_argument("--max-steps", type=int, default=None, help="CPU adapter test only: shorter episodes")
    ap.add_argument("--nominal-inits", type=int, default=3, help="A: initial states per task (registered: 3)")
    ap.add_argument("--dummy", action="store_true", help="dummy policy: report A but do not gate on success")
    ap.add_argument("--max-envs", type=int, default=None, help="LIBERO envs cached per worker (~1 GB each)")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    S = make_space(); un = S.u_nominal()
    ex = PoolExecutor(a.workers, suite="libero_spatial", video_dir="results/smoke_videos", max_steps=a.max_steps,
                      max_envs=a.max_envs)
    out = {}
    # A
    t0 = time.time()
    jobs = [(un, t, i, 100 + 3 * t + i) for t in range(10) for i in range(a.nominal_inits)]
    tr = ex(jobs)
    errs = [x.info.get("error") for x in tr if x.info.get("error")]
    ok = [x for x in tr if not x.info.get("error")]
    succ = float(np.mean([x.success for x in ok])) if ok else 0.0
    out["A_nominal"] = dict(n=len(tr), valid=len(ok), success=succ, errors=errs[:5], secs=round(time.time() - t0, 1),
                            gate=bool((succ >= 0.85 or a.dummy) and len(errs) <= 1))
    print("A nominal success", succ, "errors", len(errs), flush=True)
    # B
    ad = LiberoAdapter(suite="libero_spatial", max_steps=a.max_steps)
    f0 = first_frame(ad, un)
    jobs, names = [], []
    for k, p in enumerate(S.params):
        for end in (0.0, 1.0):
            u = un.copy(); u[k] = end
            if p.requires:                                      # make the parameter it depends on active too
                j = S.names.index(p.requires); u[j] = 1.0
            if p.is_nominal(p.decode(end)) and not p.requires:
                continue                                        # this end IS nominal: nothing to test
            jobs.append((u, len(jobs) % 10, 0, 7)); names.append((p.name, p.group, end))   # spread over tasks
    t0 = time.time()
    tr = ex(jobs)
    rows = []
    for (n, g, end), x, (u, task, _, _) in zip(names, tr, jobs):
        d = None
        if g == "perception":
            d = float(np.mean(np.abs(first_frame(ad, u) - f0).max(-1) > 10))     # share of visibly changed pixels
        err = x.info.get("error")
        crashed = bool(err) and not str(err).startswith("invalid_scene")
        rows.append(dict(param=n, group=g, end=end, task=task, success=bool(x.success), steps=x.steps, error=err,
                         changed_pixels=d, ok=(not crashed) and (d is None or d > 0.002)))
        print(f"B {n:18s} {end:.0f} success={x.success} steps={x.steps} changed={d} err={err}", flush=True)
    out["B_params"] = rows
    out["B_secs_per_episode_parallel"] = round((time.time() - t0) / len(jobs), 2)
    out["C_episodes_per_hour"] = round(3600 / max(1e-6, out["B_secs_per_episode_parallel"]))
    out["C_worker_rss_mb_max"] = max(float(x.info.get("rss_mb", -1)) for x in tr)
    # D: table height check
    env, inits = ad._env(0); env.reset(); ad._apply_model(env, S.decode(un)); env.set_init_state(inits[0])
    inner = env.env
    out["D_table"] = dict(table_z=ad._table_z(inner),
                          object_z={n: float(inner.sim.data.body_xpos[inner.obj_body_id[n]][2]) for n in inner.objects_dict})
    print("D table_z", out["D_table"], flush=True)
    # E: replay. The same (scenario, task, init, seed) twice must give the same episode: the simulator is
    # deterministic and scripts/serve_seeded.py fixes the policy's sampling noise from the episode seed.
    rj = [(un, t, 0, 900 + t) for t in (0, 3, 6)]
    r1, r2 = ex(rj), ex(rj)
    pairs = [(x, y) for x, y in zip(r1, r2) if not x.info.get("error") and not y.info.get("error")]
    diffs = [float(np.abs(x.eef[:min(len(x.eef), len(y.eef))] - y.eef[:min(len(x.eef), len(y.eef))]).max())
             for x, y in pairs]
    out["E_replay"] = dict(n=len(rj), valid_pairs=len(pairs), seeded=all(x.info.get("policy_noise_seeded") for x in r1),
                           same_outcome=all(x.success == y.success and x.steps == y.steps for x, y in pairs),
                           max_eef_diff=max(diffs) if diffs else None)
    out["E_replay"]["gate"] = bool(out["E_replay"]["seeded"] and out["E_replay"]["same_outcome"] and len(pairs) == len(rj))
    print("E replay", out["E_replay"], flush=True)
    out["PASS"] = bool(out["A_nominal"]["gate"] and all(r["ok"] for r in rows) and out["E_replay"]["gate"])
    json.dump(out, open(a.out, "w"), indent=1)
    print("PASS" if out["PASS"] else "FAIL", "| episodes/hour", out["C_episodes_per_hour"],
          "| max worker RSS MB", out["C_worker_rss_mb_max"])


if __name__ == "__main__":
    main()
