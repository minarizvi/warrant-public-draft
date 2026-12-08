"""Disturbance-response test: the other side of the re-plan trade-off.

A slow re-plan interval buys latency tolerance (PREREG_REPLAN.md); the price should be reaction time. Here an external
agent slides the target object by --ev-mag metres at step --ev-step (default 1: just after the policy's first
inference, so the policy has planned from a scene that no longer exists), everything else nominal. Each scene is run
nominal (frozen space, cache-compatible with earlier runs) and disturbed, at the re-plan interval given by --replan.
For every disturbed episode we record whether the event applied (the adapter skips it if the object is already
lifted or touched, or if the slide would do the task), the outcome, the steps, and the step at which the end-effector
path first departs from the nominal path by more than --div metres (the first visible reaction).

  python scripts/disturb_test.py --replan 50 --ev-mag 0.06 --out results/smolvla_disturb_r50
"""
import argparse
import collections
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import PoolExecutor, make_space  # noqa: E402
from warrant_rt import frozen  # noqa: E402


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="libero_goal")
    ap.add_argument("--task-ids", type=int, nargs="+", default=[1, 2, 4, 6, 8, 9])
    ap.add_argument("--inits", type=int, nargs="+", default=[0, 4, 8, 12])
    ap.add_argument("--replan", type=int, required=True)
    ap.add_argument("--ev-mag", type=float, default=0.06)
    ap.add_argument("--ev-step", type=int, default=1, help="event step; ev_time = step / max_steps (300)")
    ap.add_argument("--ev-angle", type=float, default=0.0)
    ap.add_argument("--max-steps", type=int, default=300)
    ap.add_argument("--div", type=float, default=0.02, help="divergence threshold (m) for the first-reaction step")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--max-envs", type=int, default=2)
    ap.add_argument("--ports", type=int, nargs="+", default=[8100])
    ap.add_argument("--episode-timeout", type=float, default=float(os.environ.get("WRT_EPISODE_TIMEOUT", 900)))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    vd = os.path.join(a.out, "videos")
    common = dict(suite=a.suite, ports=a.ports, max_envs=a.max_envs, task_ids=a.task_ids, replan_steps=a.replan,
                  video_dir=vd)

    # nominal: the frozen space, so earlier nominal episodes at this re-plan interval are cache hits
    S0 = make_space()
    u0 = S0.u_nominal()
    # disturbed: frozen ranges with ev_time allowed down to 0 (frozen lo is 0.15 = step 45, after most first contacts)
    rr = dict(frozen.load().get("ranges", {}))
    rr["ev_time"] = [0.0, max(0.6, float(rr.get("ev_time", [0.15, 0.6])[1]))]
    S1 = make_space(rr)
    u1 = S1.u_nominal()
    ev_time = a.ev_step / a.max_steps
    for name, val in (("ev_mag", a.ev_mag), ("ev_time", ev_time), ("ev_angle", a.ev_angle)):
        i = S1.names.index(name)
        u1[i] = S1.params[i].encode(val)
    x1 = S1.decode(u1)
    assert abs(x1["ev_mag"] - a.ev_mag) < 1e-6 and int(x1["ev_time"] * a.max_steps) == a.ev_step, x1

    n_tasks = len(a.task_ids)
    jobs0 = [(u0, t, i, 7_000_000 + 1000 * t + i) for t in range(n_tasks) for i in a.inits]
    jobs1 = [(u1, t, i, 7_000_000 + 1000 * t + i) for t in range(n_tasks) for i in a.inits]
    t0 = time.time()
    run0 = PoolExecutor(a.workers, episode_timeout_s=a.episode_timeout, **common)
    tr0 = run0(jobs0)
    print(f"nominal done {time.time() - t0:.0f}s", flush=True)
    run1 = PoolExecutor(a.workers, episode_timeout_s=a.episode_timeout, ranges=rr, **common)
    tr1 = run1(jobs1)
    print(f"disturbed done {time.time() - t0:.0f}s", flush=True)

    rows = []
    for (u, t, i, s), n, d in zip(jobs0, tr0, tr1):
        row = dict(task=t, init=i, seed=s, error=n.info.get("error") or d.info.get("error"))
        if row["error"]:
            rows.append(row); continue
        ev = [e for e in d.events if e["kind"].startswith("interaction")]
        applied = any(e["kind"] == "interaction" for e in ev)
        m = min(len(n.eef), len(d.eef))
        dist = np.sqrt(((n.eef[:m] - d.eef[:m]) ** 2).sum(1))
        after = np.where(dist[a.ev_step:] > a.div)[0]
        div_step = int(a.ev_step + after[0]) if len(after) else None
        w = slice(a.ev_step, min(m, a.ev_step + a.replan))
        rms_blind = float(np.sqrt((dist[w] ** 2).mean()) * 1000) if m > a.ev_step + 5 else None
        c = np.asarray(d.contact, bool) if d.contact is not None else None
        first_contact = int(np.argmax(c)) if c is not None and c.any() else None
        row.update(nominal_ok=bool(n.success), steps_nominal=int(n.steps), ok=bool(d.success), steps=int(d.steps),
                   applied=applied, event=ev[0] if ev else None, div_step=div_step, rms_mm_first_window=rms_blind,
                   first_contact=first_contact, video=d.info.get("video"))
        rows.append(row)

    ok = [r for r in rows if not r.get("error")]
    app = [r for r in ok if r["applied"]]
    app_nom = [r for r in app if r["nominal_ok"]]
    summ = dict(replan=a.replan, ev_mag=a.ev_mag, ev_step=a.ev_step, ev_angle=a.ev_angle, n=len(ok),
                errors=len(rows) - len(ok), applied=len(app),
                skipped_why=dict(collections.Counter(str((r["event"] or {}).get("why")) for r in ok if not r["applied"])),
                nominal_success=round(np.mean([r["nominal_ok"] for r in ok]), 3) if ok else None,
                disturbed_success_all=round(np.mean([r["ok"] for r in ok]), 3) if ok else None,
                disturbed_success_applied=round(np.mean([r["ok"] for r in app]), 3) if app else None,
                recovered_of_nominal_ok=(sum(r["ok"] for r in app_nom), len(app_nom)),
                recovered_ci95=wilson(sum(r["ok"] for r in app_nom), len(app_nom)),
                flips_s_to_f=sum(1 for r in app if r["nominal_ok"] and not r["ok"]),
                flips_f_to_s=sum(1 for r in app if not r["nominal_ok"] and r["ok"]),
                div_step_median=(float(np.median([r["div_step"] for r in app if r["div_step"] is not None]))
                                 if any(r["div_step"] is not None for r in app) else None),
                div_step_none=sum(1 for r in app if r["div_step"] is None),
                rms_mm_first_window_median=(float(np.median([r["rms_mm_first_window"] for r in app
                                                              if r["rms_mm_first_window"] is not None]))
                                            if app else None),
                extra_steps_both_ok_median=(float(np.median([r["steps"] - r["steps_nominal"] for r in app_nom if r["ok"]]))
                                            if any(r["ok"] for r in app_nom) else None),
                wall_s=round(time.time() - t0, 1))
    json.dump(dict(summary=summ, rows=rows), open(os.path.join(a.out, "disturb.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1), flush=True)


if __name__ == "__main__":
    main()
