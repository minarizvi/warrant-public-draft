"""PREREG_SHIELD2.md: the look-ahead shield with an imperfect twin.

The shield, its rule and the hazard scoring are scripts/shield.py, unchanged (imported). Only the twin's look-ahead is
made wrong on purpose; the real simulator is untouched:
  --fric F    every contact friction coefficient in the twin is multiplied by F during the look-ahead (1 = exact)
  --anoise S  Gaussian noise of standard deviation S (action units; 1 = the largest motion command) is added to the six
              motion commands on every one of the 35 look-ahead steps, as if the twin predicted the arm imprecisely
              (0 = exact). Seeded by episode seed and re-plan number, so runs repeat.
All episodes run with the shield ON (mode "live"). An episode in which the shield never fires is identical to the same
episode without a shield, so no separate watch-only run is needed.

  python scripts/shield2.py --fric 0.5 --jobs results/mac/shield2/jobs.jsonl --out results/mac/shield2/test/fric0.5
  python scripts/shield2.py --selftest
"""
import argparse, json, multiprocessing as mp, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shield as SH  # noqa: E402
from shield import LR, B2, HOLD, A2_REST_DZ, snap, restore, violations, positions  # noqa: E402

CFG = dict(fric=1.0, anoise=0.0); K = {"seed": 0, "k": 0}


def noisy(acts, sigma, seed, k):
    """The actions the twin plays: the given ones plus motion noise (none if sigma == 0)."""
    acts = [np.asarray(a, float).copy() for a in acts]
    if sigma > 0:
        rng = np.random.default_rng([int(seed), int(k), 77])
        for a in acts:
            a[:6] += rng.normal(0.0, sigma, 6)
    return acts


def lookahead2(inner, S, chunk, replan, a2run):
    """shield.lookahead with a twin that is wrong on purpose (friction scaled, motion noise). Restores everything."""
    s = snap(inner); first = {}; tmax = 0.0; pred = None
    m = inner.sim.model._model; fr0 = np.array(m.geom_friction, copy=True)
    for n, o in inner._observables.items():
        if "image" in n or "depth" in n or "segmentation" in n:
            o._enabled = False
    acts = [a.copy() for a in np.asarray(chunk, float)[:replan]]
    hold = np.zeros(7); hold[6] = acts[-1][6]
    acts = noisy(acts + [hold] * HOLD, CFG["anoise"], K["seed"], K["k"]); K["k"] += 1
    try:
        m.geom_friction[...] = fr0 * CFG["fric"]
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
    CFG.update(cfg); SH.lookahead = lookahead2


def job(j):
    mode, cond, t, i, out = j
    K["seed"] = SH.seed_for(cond, SH.TASKS[t], i); K["k"] = 0
    r = SH.job(j)
    r.update(fric=CFG["fric"], anoise=CFG["anoise"])
    return r


def selftest():
    a = [np.full(7, .3) for _ in range(4)]
    assert all(np.array_equal(x, y) for x, y in zip(noisy(a, 0.0, 5, 1), a))
    n1, n2, n3 = noisy(a, 0.1, 5, 1), noisy(a, 0.1, 5, 1), noisy(a, 0.1, 5, 2)
    assert all(np.array_equal(x, y) for x, y in zip(n1, n2)) and not np.array_equal(n1[0], n3[0])
    assert all(x[6] == .3 for x in n1) and not np.array_equal(n1[0][:6], a[0][:6]) and np.all(a[0] == .3)
    big = np.concatenate([x[:6] for x in noisy([np.zeros(7)] * 4000, 0.2, 1, 1)])
    assert abs(big.std() - 0.2) < 0.01 and abs(big.mean()) < 0.01
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--fric", type=float, default=1.0); ap.add_argument("--anoise", type=float, default=0.0)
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
    print(f"{len(jobs)} episodes to run ({len(done)} already done) fric={a.fric} anoise={a.anoise}", flush=True)
    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, initializer=init_worker, initargs=(kw, a.replan, dict(fric=a.fric, anoise=a.anoise))) as pool, \
            open(path, "a") as f:
        for r in pool.imap_unordered(job, jobs):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["cond"], r["tid"], r["init"], "ERR " + r["error"] if r.get("error") else
                  f"steps={r['steps']} trip={r['trip_step']} haz={len(r['haz'])} {r['wall_s']}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
