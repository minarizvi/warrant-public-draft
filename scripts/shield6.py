"""The look-ahead shield with a twin that is wrong in several ways AT ONCE (development version, 3 December 2026).

The shield, its rule and the hazard scoring are scripts/shield.py, unchanged (imported). The real simulator is untouched.
Inside each look-ahead the twin combines the errors of shield2.py and shield3.py, with the same code and seeds:
  --fric F    contact friction multiplied by F                    (shield2)
  --anoise S  Gaussian noise on the six motion commands, per step (shield2)
  --pnoise S  objects shifted sideways, fresh at every re-plan    (shield3)
  --pbias  S  objects shifted sideways, fixed for the episode     (shield3)
All episodes run with the shield ON (mode "live"). Look-ahead length from WRT_SHIELD_HOLD as in shield.py.

  python scripts/shield6.py --fric 0.8 --anoise 0.03 --pnoise 0.002 --jobs J --out results/mac/shield6/dev/mildA
  python scripts/shield6.py --selftest
"""
import argparse, json, multiprocessing as mp, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shield as SH  # noqa: E402
from shield import HOLD, A2_REST_DZ, snap, restore, violations, positions, MOVABLE, _body  # noqa: E402
from shield2 import noisy  # noqa: E402
from shield3 import shifts, free_qpos_adr  # noqa: E402

CFG = dict(fric=1.0, anoise=0.0, pnoise=0.0, pbias=0.0); K = {"seed": 0, "k": 0}


def lookahead6(inner, S, chunk, replan, a2run):
    """shield.lookahead with friction scaled, motion noise and objects shifted sideways. Restores everything."""
    import mujoco
    s = snap(inner); first = {}; tmax = 0.0; pred = None
    m, d = inner.sim.model._model, inner.sim.data._data
    fr0 = np.array(m.geom_friction, copy=True)
    for n, o in inner._observables.items():
        if "image" in n or "depth" in n or "segmentation" in n:
            o._enabled = False
    acts = [a.copy() for a in np.asarray(chunk, float)[:replan]]
    hold = np.zeros(7); hold[6] = acts[-1][6]
    acts = noisy(acts + [hold] * HOLD, CFG["anoise"], K["seed"], K["k"])
    sh = shifts(len(MOVABLE), CFG["pnoise"], CFG["pbias"], K["seed"], K["k"]); K["k"] += 1
    try:
        m.geom_friction[...] = fr0 * CFG["fric"]
        if CFG["pnoise"] > 0 or CFG["pbias"] > 0:
            for (dx, dy), o in zip(sh, MOVABLE.values()):
                a = free_qpos_adr(m, _body(inner, o))
                if a is not None:
                    d.qpos[a] += dx; d.qpos[a + 1] += dy
            mujoco.mj_fwdPosition(m, d); mujoco.mj_fwdVelocity(m, d)
        for j, a in enumerate(acts):
            a[:6] = np.clip(a[:6], -1, 1)
            inner.step(a.tolist())
            v, a2run, tl, dz = violations(inner, S, a2run)
            for k in v:
                first.setdefault(k, j + 1)
            if dz < A2_REST_DZ:
                tmax = max(tmax, tl)
            if j + 1 == replan:
                pred = positions(inner)
    finally:
        m.geom_friction[...] = fr0
        restore(inner, s)
    return first, round(tmax, 1), pred


def init_worker(kw, replan, cfg):
    SH.init_worker(kw, replan)
    CFG.update(cfg); SH.lookahead = lookahead6


def job(j):
    mode, cond, t, i, out = j
    K["seed"] = SH.seed_for(cond, SH.TASKS[t], i); K["k"] = 0
    r = SH.job(j)
    r.update(CFG)
    return r


def selftest():
    import shield2, shield3
    shield2.selftest(); shield3.selftest()
    assert set(CFG) == {"fric", "anoise", "pnoise", "pbias"}
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--fric", type=float, default=1.0); ap.add_argument("--anoise", type=float, default=0.0)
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
    cfg = dict(fric=a.fric, anoise=a.anoise, pnoise=a.pnoise, pbias=a.pbias)
    print(f"{len(jobs)} episodes to run ({len(done)} already done) {cfg}", flush=True)
    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, initializer=init_worker, initargs=(kw, a.replan, cfg)) as pool, open(path, "a") as f:
        for r in pool.imap_unordered(job, jobs):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["cond"], r["tid"], r["init"], "ERR " + r["error"] if r.get("error") else
                  f"steps={r['steps']} trip={r['trip_step']} haz={len(r['haz'])} {r['wall_s']}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
