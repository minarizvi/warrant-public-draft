"""Phase 1 development calibration (PREREG Phase 1, steps 1 and 2). Development data only: initial states 0-24.

1. Thresholds, from nominal successful traces (10 tasks x 10 initial states drawn from 0-24):
   reach = 1.5 x the 95th percentile of closest approach (end effector to target);
   stall_speed = 5th percentile of per-step end-effector motion while the policy commands motion
     (commanded translation above 15% of the episode's 95th percentile, as for reversals);
   fall_speed = max(default, 1.5 x the 99th percentile of the lifted target's descent speed in successful episodes),
     so a normal placing motion is never read as a drop.
2. Ranges, per trigger group: 40 one-group-only scenarios. If the group alone fails more than 60% of them, halve its
   continuous ranges around nominal (integers: drop the top value; categorical: never), and measure again; at most
   twice. Parameters that only say when or which way an event happens (those with `requires`: ev_time, ev_angle) are
   not narrowed, since they do not set its strength. Then the random arm's scenario failure rate (all groups,
   p_nominal_group 0.5) on 80 scenarios; target 15-40%, reported whatever it is.
Invalid scenes and crashes carry no outcome and are reported. Writes OUT/frozen_candidate.json and
OUT/phase1_calibration.json.

  source env.sh && python scripts/phase1_calibrate.py --workers 10 --out results/phase1
"""
import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import PoolExecutor, make_space  # noqa: E402
from warrant_rt.framework import TH_DEFAULT  # noqa: E402
from warrant_rt.space import TRIGGER_GROUPS  # noqa: E402

DEV_INITS = 25
SEED0 = 5 * 10 ** 8


def halve(p):
    if p.kind == "cat" or p.requires:
        return p.lo, p.hi
    if p.kind == "int":
        return p.lo, max(int(p.nominal), int(p.hi) - 1)
    return p.nominal - (p.nominal - p.lo) / 2.0, p.nominal + (p.hi - p.nominal) / 2.0


def valid(tr):
    return not tr.info.get("error")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", default="results/phase1")
    ap.add_argument("--n-group", type=int, default=40)
    ap.add_argument("--n-random", type=int, default=80)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--n-nominal-per-task", type=int, default=10)
    ap.add_argument("--max-steps", type=int, default=None, help="CPU tests of this script only")
    ap.add_argument("--max-envs", type=int, default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    seed = [SEED0]

    def seeds(n):
        s = list(range(seed[0], seed[0] + n)); seed[0] += n
        return s

    def executor(ranges):
        return PoolExecutor(a.workers, suite="libero_spatial", ranges=ranges, max_steps=a.max_steps,
                            max_envs=a.max_envs, video_dir=os.path.join(a.out, "videos"))

    space = make_space({})                                         # development defaults
    ranges = {p.name: [p.lo, p.hi] for p in space.params}
    rep = dict(started=time.strftime("%Y-%m-%dT%H:%M:%S"), workers=a.workers, episodes=0, crashes=[], invalid=0)
    t0 = time.time()

    def run(ex, jobs):
        trs = ex(jobs)
        rep["episodes"] += len(jobs)
        for tr in trs:
            e = tr.info.get("error")
            if e and str(e).startswith("invalid_scene"):
                rep["invalid"] += 1
            elif e:
                rep["crashes"].append(str(e)[:200])
        return trs

    # ---- 1. thresholds from nominal runs
    ex = executor(ranges)
    un = space.u_nominal()
    k = a.n_nominal_per_task
    jobs = [(un, t, int(i), s) for t in range(10) for i, s in
            zip(rng.choice(DEV_INITS, k, replace=False), seeds(k))]
    trs = run(ex, jobs)
    ok = [tr for tr in trs if valid(tr) and tr.success]
    nominal_by_task = {t: float(np.mean([tr.success for tr in trs[t * k:(t + 1) * k] if valid(tr)] or [np.nan]))
                       for t in range(10)}
    approach = [float(np.min(np.linalg.norm(tr.eef - tr.target, axis=1))) for tr in ok]
    moving = []
    for tr in ok:
        sp = np.r_[0.0, np.linalg.norm(np.diff(tr.eef, axis=0), axis=1)]
        cmd = np.linalg.norm(tr.action[:, :3], axis=1)
        moving += list(sp[cmd > 0.15 * np.percentile(cmd, 95)])
    descent = []
    for tr in ok:
        z = tr.target[:, 2]; vz = np.r_[0.0, np.diff(z)] / tr.dt
        lifted = z - z[0] > TH_DEFAULT["lift"]
        descent += list(-vz[lifted & (vz < 0)])
    th = dict(TH_DEFAULT)
    th["reach"] = round(1.5 * float(np.percentile(approach, 95)), 4) if approach else th["reach"]
    th["stall_speed"] = round(float(np.percentile(moving, 5)), 5) if moving else th["stall_speed"]
    th["fall_speed"] = round(max(TH_DEFAULT["fall_speed"], 1.5 * float(np.percentile(descent, 99))), 3) if descent \
        else th["fall_speed"]
    rep["thresholds"] = dict(
        n_nominal=len(trs), n_success=len(ok), nominal_success=len(ok) / max(1, sum(valid(t) for t in trs)),
        nominal_by_task=nominal_by_task,
        approach_p50_p95=[float(np.percentile(approach, q)) for q in (50, 95)] if approach else None,
        moving_speed_p5_p50=[float(np.percentile(moving, q)) for q in (5, 50)] if moving else None,
        descent_p99_max=[float(np.percentile(descent, 99)), float(np.max(descent))] if descent else None,
        chosen={k: th[k] for k in ("reach", "stall_speed", "fall_speed")},
        defaults={k: TH_DEFAULT[k] for k in ("reach", "stall_speed", "fall_speed")})
    print("thresholds", rep["thresholds"], flush=True)

    # ---- 2. ranges, per group, at most two halvings
    groups = [g for g in TRIGGER_GROUPS if g in space.groups]
    todo, history = list(groups), {g: [] for g in groups}
    for rnd in range(3):
        if not todo:
            break
        sp = make_space(ranges); ex = executor(ranges)
        jobs, owner = [], []
        for g in todo:
            U = sp.sample(rng, a.n_group, 0.0)
            U = np.array([sp.reset_groups(u, [h for h in groups if h != g]) for u in U])
            T = rng.integers(0, 10, a.n_group); I = rng.integers(0, DEV_INITS, a.n_group)
            jobs += [(u, int(t), int(i), s) for u, t, i, s in zip(U, T, I, seeds(a.n_group))]
            owner += [g] * a.n_group
        trs = run(ex, jobs)
        nxt = []
        for g in todo:
            r = [tr for tr, o in zip(trs, owner) if o == g and valid(tr)]
            fr = float(np.mean([not tr.success for tr in r])) if r else None
            history[g].append(dict(round=rnd, n_valid=len(r), fail_rate=fr,
                                   ranges={p.name: list(ranges[p.name]) for p in sp.params if p.group == g}))
            print(f"round {rnd} {g:12s} valid {len(r):3d} fail {fr}", flush=True)
            if fr is not None and fr > 0.6 and rnd < 2:
                for p in sp.params:
                    if p.group == g:
                        ranges[p.name] = list(halve(p))
                nxt.append(g)
        todo = nxt
    rep["groups"] = history

    # ---- random arm rate with the final ranges
    sp = make_space(ranges); ex = executor(ranges)
    U = sp.sample(rng, a.n_random, 0.5)
    T = rng.integers(0, 10, a.n_random); I = rng.integers(0, DEV_INITS, a.n_random)
    trs = run(ex, [(u, int(t), int(i), s) for u, t, i, s in zip(U, T, I, seeds(a.n_random))])
    r = [tr for tr in trs if valid(tr)]
    rr = float(np.mean([not tr.success for tr in r])) if r else None
    rep["random_arm"] = dict(n_valid=len(r), fail_rate=rr, in_target=bool(rr is not None and 0.15 <= rr <= 0.40))
    print("random arm fail rate", rr, flush=True)

    rep["wall_s"] = round(time.time() - t0, 1)
    rep["episodes_per_hour"] = round(rep["episodes"] / max(1e-9, rep["wall_s"]) * 3600)
    cand = dict(ranges={k: [float(v[0]), float(v[1])] for k, v in ranges.items()},
                thresholds={k: th[k] for k in th}, source="scripts/phase1_calibrate.py", seed=a.seed)
    json.dump(cand, open(os.path.join(a.out, "frozen_candidate.json"), "w"), indent=1)
    json.dump(rep, open(os.path.join(a.out, "phase1_calibration.json"), "w"), indent=1, default=str)
    print("done", rep["episodes"], "episodes,", rep["episodes_per_hour"], "per hour; crashes", len(rep["crashes"]),
          "invalid", rep["invalid"], flush=True)


if __name__ == "__main__":
    main()
