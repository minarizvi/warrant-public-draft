"""Point of no return (experiment 3, probe B). For each cause-attributed failure whose cause lies in the per-step
groups (timing, actuation), replay the exact failing episode (same seeds) with the perturbation switched to nominal
from step t on, and find by bisection the earliest switch step t* at which the episode still fails: the step by
which the failure was locked in. Deterministic replay makes the prefix before t identical, so t* is exact for that
seed. Checks: switching at step 0 must succeed (otherwise the scene is intrinsic for this seed and it is skipped),
and the unswitched episode must fail (it does: it is the exemplar).

Outputs per failure: t_lock, the phase the robot was in at t_lock (from the exemplar trajectory: approach / grasp /
transport / place), the lock-in time as a fraction of the episode, and the cost.

  python scripts/ponr.py --env libero --suite libero_goal --task-ids 1 2 4 6 8 9 --campaigns ... --ports 8000 8001 \
      --workers 15 --out results/exp3/ponr.json [--seeds 2]  (extra seeds re-run the whole bisection on fresh noise)"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import PoolExecutor, make_space  # noqa: E402

PERSTEP = {"timing", "actuation"}
ATT = ("single", "overdetermined", "joint", "compound")


def phase_at(tr, t, goal_xy):
    """Phase of the exemplar trajectory at step t: P0 before the hand is within 8 cm, P1 until the object is off the
    table (> 5 cm) at the hand, P2 until it is within 10 cm of the goal, then P3."""
    T = tr.steps; t = min(t, T - 1)
    d = np.linalg.norm(tr.eef[:T] - tr.target[:T], axis=1); z = tr.target[:T, 2] - tr.target[:min(T, 20), 2].min()
    near = np.flatnonzero(d < 0.08); held = np.flatnonzero((z > 0.05) & (d < 0.10))
    if not len(near) or t < near[0]: return "P0_approach"
    if not len(held) or t < held[0]: return "P1_grasp"
    if goal_xy is not None:
        g = np.linalg.norm(tr.target[:T, :2] - np.asarray(goal_xy)[None, :2], axis=1)
        atg = np.flatnonzero((z > 0.05) & (g < 0.10))
        if len(atg) and t >= atg[0]: return "P3_place"
    return "P2_transport"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="libero"); ap.add_argument("--suite", required=True)
    ap.add_argument("--task-ids", type=int, nargs="+", default=None); ap.add_argument("--campaigns", nargs="+", required=True)
    ap.add_argument("--ports", type=int, nargs="+", default=None); ap.add_argument("--workers", type=int, default=15)
    ap.add_argument("--max-envs", type=int, default=3); ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--n", type=int, default=None, help="cap on failures (first n by id order)")
    ap.add_argument("--seeds", type=int, default=1, help="bisections per failure (seed offsets 0, 1, ...)")
    ap.add_argument("--episode-timeout", type=float, default=float(os.environ.get("WRT_EPISODE_TIMEOUT", 240)))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    S = make_space()
    recs, seen = [], set()
    for d in a.campaigns:
        for r in json.load(open(os.path.join(d, "campaign.json")))["records"]:
            rec = r["record"]
            if r["ablated"] and rec["cause_kind"] in ATT and set(rec["cause"]) <= PERSTEP and rec["id"] not in seen:
                seen.add(rec["id"]); recs.append(rec)
    recs.sort(key=lambda r: r["id"])
    if a.n: recs = recs[: a.n]
    run = PoolExecutor(a.workers, episode_timeout_s=a.episode_timeout, suite=a.suite, ports=a.ports, max_envs=a.max_envs, task_ids=a.task_ids, max_steps=a.max_steps)
    t0 = time.time(); cost = 0
    items = []
    for rec in recs:
        ex = rec["exemplar"]; u = np.array(rec["u"]); act = S.active_groups(u); un = S.reset_groups(u, act)
        for so in range(a.seeds):
            seed = ex["seed"] + 100000 * so
            jobs = [(u, ex["task"], ex["init"], seed, {"switch_t": 0, "switch_u": un.tolist()}), (u, ex["task"], ex["init"], seed)]
            r0, rT = run(jobs); cost += 2
            if rT.info.get("error") or r0.info.get("error"):
                items.append(dict(id=rec["id"], seed=seed, status="error")); continue
            if not rT.success and not r0.success:
                items.append(dict(id=rec["id"], seed=seed, status="intrinsic_for_seed")); continue
            if rT.success:
                items.append(dict(id=rec["id"], seed=seed, status="did_not_fail")); continue
            lo, hi = 0, rT.steps            # switch at lo succeeds, switch at hi (= never) fails
            while hi - lo > 1:
                mid = (lo + hi) // 2
                (rm,) = run([(u, ex["task"], ex["init"], seed, {"switch_t": mid, "switch_u": un.tolist()})]); cost += 1
                if rm.info.get("error"): hi = mid; continue
                if rm.success: lo = mid
                else: hi = mid
            goal = rT.info.get("goal_xy")
            items.append(dict(id=rec["id"], seed=seed, status="ok", cause=rec["cause"], cause_kind=rec["cause_kind"],
                              manifestation=rec["manifestation"], t_lock=hi, steps=rT.steps, frac=hi / rT.steps,
                              phase_at_lock=phase_at(rT, hi, goal), t_last_recoverable=lo))
            print(rec["id"], "t_lock", hi, "/", rT.steps, phase_at(rT, hi, goal), flush=True)
    ok = [x for x in items if x["status"] == "ok"]
    from collections import Counter
    summ = dict(n_failures=len(recs), n_ok=len(ok), status=dict(Counter(x["status"] for x in items)), cost=cost, wall_s=round(time.time() - t0),
                phase_at_lock=dict(Counter(x["phase_at_lock"] for x in ok)),
                frac_median=float(np.median([x["frac"] for x in ok])) if ok else None)
    json.dump(dict(summary=summ, items=items), open(a.out, "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
