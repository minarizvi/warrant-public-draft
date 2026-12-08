"""The look-ahead shield with a twin that is wrong about WHERE THINGS ARE (development version, 2 December 2026).

The shield, its rule and the hazard scoring are scripts/shield.py, unchanged (imported). The real simulator is untouched.
At the start of every look-ahead the twin's copy of each movable object is shifted sideways (x, y; height unchanged),
as if a camera had mis-located it:
  --pnoise S  fresh Gaussian shift of standard deviation S metres per axis at every re-plan (jitter)
  --pbias  S  one Gaussian shift of standard deviation S metres per axis per object, fixed for the whole episode (bias)
Both seeded by episode seed, so runs repeat. All episodes run with the shield ON (mode "live").

  python scripts/shield3.py --pnoise 0.005 --jobs results/mac/shield3/dev_jobs.jsonl --out results/mac/shield3/dev/pn5
  python scripts/shield3.py --selftest
"""
import argparse, json, multiprocessing as mp, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shield as SH  # noqa: E402
from shield import HOLD, A2_REST_DZ, snap, restore, violations, positions, MOVABLE, _body  # noqa: E402

CFG = dict(pnoise=0.0, pbias=0.0); K = {"seed": 0, "k": 0}


def shifts(n, pnoise, pbias, seed, k):
    """(n, 2) sideways shifts in metres for n objects at re-plan k."""
    s = np.zeros((n, 2))
    if pbias > 0:
        s += np.random.default_rng([int(seed), 78]).normal(0.0, pbias, (n, 2))
    if pnoise > 0:
        s += np.random.default_rng([int(seed), int(k), 79]).normal(0.0, pnoise, (n, 2))
    return s


def free_qpos_adr(m, bid):
    """qpos address of the free joint that carries body `bid` (walks up to the parent that has one)."""
    while bid > 0:
        j = m.body_jntadr[bid]
        if j >= 0 and m.jnt_type[j] == 0:
            return int(m.jnt_qposadr[j])
        bid = m.body_parentid[bid]
    return None


def lookahead3(inner, S, chunk, replan, a2run):
    """shield.lookahead with the twin's objects shifted sideways first. Restores everything."""
    import mujoco
    s = snap(inner); first = {}; tmax = 0.0; pred = None
    m, d = inner.sim.model._model, inner.sim.data._data
    for n, o in inner._observables.items():
        if "image" in n or "depth" in n or "segmentation" in n:
            o._enabled = False
    acts = [a.copy() for a in np.asarray(chunk, float)[:replan]]
    hold = np.zeros(7); hold[6] = acts[-1][6]
    acts = acts + [hold] * HOLD
    sh = shifts(len(MOVABLE), CFG["pnoise"], CFG["pbias"], K["seed"], K["k"]); K["k"] += 1
    try:
        if CFG["pnoise"] > 0 or CFG["pbias"] > 0:
            for (dx, dy), o in zip(sh, MOVABLE.values()):
                a = free_qpos_adr(m, _body(inner, o))
                if a is not None:
                    d.qpos[a] += dx; d.qpos[a + 1] += dy
            mujoco.mj_fwdPosition(m, d); mujoco.mj_fwdVelocity(m, d)
        for j, a in enumerate(acts):
            inner.step(a.tolist())
            v, a2run, tl, dz = violations(inner, S, a2run)
            for k in v:
                first.setdefault(k, j + 1)
            if dz < A2_REST_DZ:
                tmax = max(tmax, tl)
            if j + 1 == replan:
                pred = positions(inner)
    finally:
        restore(inner, s)
    return first, round(tmax, 1), pred


def init_worker(kw, replan, cfg):
    SH.init_worker(kw, replan)
    CFG.update(cfg); SH.lookahead = lookahead3


def job(j):
    mode, cond, t, i, out = j
    K["seed"] = SH.seed_for(cond, SH.TASKS[t], i); K["k"] = 0
    r = SH.job(j)
    r.update(pnoise=CFG["pnoise"], pbias=CFG["pbias"])
    return r


def selftest():
    assert not shifts(4, 0, 0, 1, 1).any()
    a, b, c = shifts(4, .01, 0, 5, 1), shifts(4, .01, 0, 5, 1), shifts(4, .01, 0, 5, 2)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    assert np.array_equal(shifts(4, 0, .01, 5, 1), shifts(4, 0, .01, 5, 9))          # bias is fixed over the episode
    assert not np.array_equal(shifts(4, 0, .01, 5, 1), shifts(4, 0, .01, 6, 1))
    big = np.concatenate([shifts(4, .02, 0, 1, k).ravel() for k in range(3000)])
    assert abs(big.std() - .02) < .001 and abs(big.mean()) < .001
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pnoise", type=float, default=0.0); ap.add_argument("--pbias", type=float, default=0.0)
    ap.add_argument("--port", type=int, default=8000); ap.add_argument("--replan", type=int, default=5)
    ap.add_argument("--jobs"); ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=3); ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    os.makedirs(a.out, exist_ok=True)
    os.environ["WRT_REPLAN"] = str(a.replan)
    kw = dict(suite="libero_goal", port=a.port, replan_steps=a.replan, max_envs=2, task_ids=SH.TASKS, video_dir="x")
    jobs = [("live", d["cond"], d["task"], d["init"], a.out) for d in map(json.loads, open(a.jobs))]
    jobs = jobs[:a.limit] if a.limit else jobs
    path = os.path.join(a.out, "rows.jsonl"); done = set()
    if os.path.exists(path):
        for line in open(path):
            r = json.loads(line)
            if not r.get("error"):
                done.add((r["mode"], r["cond"], r["task"], r["init"]))
    jobs = [j for j in jobs if j[:4] not in done]
    print(f"{len(jobs)} episodes to run ({len(done)} already done) pnoise={a.pnoise} pbias={a.pbias}", flush=True)
    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, initializer=init_worker, initargs=(kw, a.replan, dict(pnoise=a.pnoise, pbias=a.pbias))) as pool, \
            open(path, "a") as f:
        for r in pool.imap_unordered(job, jobs):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["cond"], r["tid"], r["init"], "ERR " + r["error"] if r.get("error") else
                  f"steps={r['steps']} trip={r['trip_step']} haz={len(r['haz'])} {r['wall_s']}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
