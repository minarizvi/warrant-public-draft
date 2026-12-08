"""Latency budget: success rate against control delay, per task and pooled, with everything else nominal.
Conditions: nominal; command delay 1-3 steps (observation latency 0); observation latency 1-4 steps (command delay 0);
both together at 1, 2 and 3 steps. One step = 50 ms at LIBERO's 20 Hz control rate. Each condition runs every task
on the same initial states and seeds, so the curves are paired. Descriptive; not a registered verdict.

The budget for each axis is the largest delay at which pooled success stays at or above --level (default 90%, by
point estimate; the Wilson 95% interval is reported beside it).

  python scripts/latency_budget.py --suite libero_spatial --inits 0 5 10 15 20 25 30 35 40 45 --out results/latency_spatial
"""
import collections, argparse
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import PoolExecutor, make_space  # noqa: E402

STEP_MS = 50


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - h), 3), round(min(1.0, c + h), 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="libero_spatial")
    ap.add_argument("--task-ids", type=int, nargs="+", default=None)
    ap.add_argument("--inits", type=int, nargs="+", default=list(range(0, 50, 5)))
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--ports", type=int, nargs="+", default=None)
    ap.add_argument("--max-envs", type=int, default=3)
    ap.add_argument("--level", type=float, default=0.9)
    ap.add_argument("--replan", type=int, default=5, help="re-plan interval in steps (experiment 3 staleness test)")
    ap.add_argument("--conditions", nargs="+", default=None, help="subset as cmd,obs pairs, e.g. 0,0 2,0 0,4 (default: the full 11)")
    ap.add_argument("--episode-timeout", type=float, default=float(os.environ.get("WRT_EPISODE_TIMEOUT", 240)),
                    help="per-episode budget in s; the pool's worker deadline is this times (queue+2). Slow CPU policies at "
                         "short re-plan intervals need more (SmolVLA re-plan 10: ~8 min/episode)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    S = make_space()
    ia, io = S.names.index("act_delay"), S.names.index("obs_latency")
    pa, po = S.params[ia], S.params[io]
    conds = [(0, 0)] + [(d, 0) for d in range(1, int(pa.hi) + 1)] + [(0, l) for l in range(1, int(po.hi) + 1)] + \
            [(k, k) for k in range(1, min(int(pa.hi), int(po.hi)) + 1)]
    if a.conditions:
        conds = [tuple(int(v) for v in c.split(",")) for c in a.conditions]
    from libero.libero import benchmark
    n_tasks = len(a.task_ids) if a.task_ids else benchmark.get_benchmark_dict()[a.suite]().n_tasks
    jobs, keys = [], []
    for (d, l) in conds:
        u = S.u_nominal(); u[ia] = pa.encode(d); u[io] = po.encode(l)
        for t in range(n_tasks):
            for i in a.inits:
                jobs.append((u, t, i, 7_000_000 + 1000 * t + i)); keys.append((d, l, t))
    run = PoolExecutor(a.workers, episode_timeout_s=a.episode_timeout, suite=a.suite, ports=a.ports, max_envs=a.max_envs, task_ids=a.task_ids,
                       replan_steps=a.replan, video_dir=os.path.join(a.out, "videos"))
    t0 = time.time()
    trs = run(jobs)
    rows = {}
    for (d, l, t), tr in zip(keys, trs):
        if tr.info.get("error"):
            continue
        r = rows.setdefault((d, l), dict(n=0, k=0, per_task={}))
        r["n"] += 1; r["k"] += int(tr.success)
        pt = r["per_task"].setdefault(t, [0, 0]); pt[0] += int(tr.success); pt[1] += 1
    out = dict(suite=a.suite, task_ids=a.task_ids, inits=a.inits, step_ms=STEP_MS, replan=a.replan, conditions=[], budget={})
    for (d, l) in conds:
        r = rows.get((d, l), dict(n=0, k=0, per_task={}))
        out["conditions"].append(dict(act_delay=d, obs_latency=l, delay_ms=dict(command=d * STEP_MS, observation=l * STEP_MS),
                                      success=(r["k"] / r["n"]) if r["n"] else None, ci95=wilson(r["k"], r["n"]), n=r["n"],
                                      per_task={str(t): v[0] / v[1] for t, v in sorted(r["per_task"].items())}))
    for axis, sel in (("command", lambda c: c["obs_latency"] == 0), ("observation", lambda c: c["act_delay"] == 0),
                      ("both", lambda c: c["act_delay"] == c["obs_latency"])):
        ok = [c for c in out["conditions"] if sel(c) and c["success"] is not None and c["success"] >= a.level]
        steps = max([max(c["act_delay"], c["obs_latency"]) for c in ok], default=None)
        out["budget"][axis] = dict(steps=steps, ms=None if steps is None else steps * STEP_MS, level=a.level)
    out["wall_s"] = round(time.time() - t0, 1)
    out["crashed_or_invalid"] = sum(1 for tr in trs if tr.info.get("error"))
    json.dump(out, open(os.path.join(a.out, "latency.json"), "w"), indent=1)
    for c in out["conditions"]:
        print(f"cmd {c['act_delay']} obs {c['obs_latency']}: success {c['success'] if c['success'] is None else round(c['success'], 2)} {c['ci95']} n={c['n']}", flush=True)
    err = collections.Counter(str(tr.info.get("error"))[:60] for tr in trs if tr.info.get("error"))
    if err: print("errors", dict(err), flush=True)
    print("budget", out["budget"], flush=True)


if __name__ == "__main__":
    main()
