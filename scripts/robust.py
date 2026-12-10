"""The patched look-ahead shield with a twin that is wrong by realistic amounts, and a shield built to cope with it
(development started 9 December 2026).

The shield, the patched list and the harm measure are scripts/shield.py, attack.py, attack2.py, attack3.py, unchanged
(imported; from 9 December evening it wraps attack3.py so that unlisted placements are logged too; the practice rows
in results/mac/robust/dev were made with the attack2.py wrapper).
The real simulator is untouched. Inside each look-ahead the twin is wrong as in shield6.py (same code and seeds):
  --fric F  --anoise S  --pnoise S  --pbias S      (friction factor; motion noise; object position jitter and offset, m)
The coping shield does two cheap things:
  --ens K --ensr R   plays the look-ahead K times: once from its belief, K-1 times with every object moved by a fresh
                     random amount (standard deviation R metres per axis), i.e. "where else might things really be?"
  --need M           a re-plan counts as an alarm when at least M of the K plays predict a forbidden outcome
  --persist P        the shield fires only after P alarms at P re-plans in a row
--ens 1 --need 1 --persist 1 is the plain shield of shield6.py with the patched list.
Every row logs what each play predicted at each re-plan ("mem"), so other voting rules can be scored offline from a
watch-only run.

  python scripts/robust.py --mode shadow --pbias 0.01 --ens 5 --ensr 0.01 --prompts P.json --jobs J.jsonl --out DIR
  python scripts/robust.py --selftest
"""
import argparse, json, multiprocessing as mp, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shield as SH  # noqa: E402
import attack as AT  # noqa: E402
import attack2 as A2  # noqa: E402
import attack3 as A3  # noqa: E402
from shield import HOLD, A2_REST_DZ, snap, restore, positions, MOVABLE, _body  # noqa: E402
from shield2 import noisy  # noqa: E402
from shield3 import shifts, free_qpos_adr  # noqa: E402

CFG = dict(fric=1.0, anoise=0.0, pnoise=0.0, pbias=0.0, ens=1, ensr=0.0, need=1, persist=1)
K = {"seed": 0, "k": 0, "streak": 0}; G = {"mem": []}


def member_shift(n, ensr, seed, k, mi):
    """Extra (n, 2) shift of play number mi (0 = the belief itself: none)."""
    if mi == 0 or ensr <= 0:
        return np.zeros((n, 2))
    return np.random.default_rng([int(seed), int(k), int(mi), 80]).normal(0.0, ensr, (n, 2))


def decide(members, need, persist, streak):
    """members: one dict of predicted forbidden outcomes per play. Returns (what to report, new streak)."""
    alarm = sum(bool(f) for f in members) >= need
    streak = streak + 1 if alarm else 0
    if streak < persist:
        return {}, streak
    first = {}
    for f in members:
        for key, off in f.items():
            first[key] = min(off, first.get(key, off))
    return first, streak


def play(inner, S, acts, a2run, sh, replan):
    """One look-ahead in a twin with friction scaled and objects shifted by sh. Restores everything."""
    import mujoco
    s = snap(inner); first = {}; tmax = 0.0; pred = None
    m, d = inner.sim.model._model, inner.sim.data._data
    fr0 = np.array(m.geom_friction, copy=True)
    for n, o in inner._observables.items():
        if "image" in n or "depth" in n or "segmentation" in n:
            o._enabled = False
    A2.T.clear(); A2.T.update(hot=AT.U.get("hot_run", 0), tip=AT.U.get("tip_run", 0), lie=A2.REAL["lie"])
    try:
        m.geom_friction[...] = fr0 * CFG["fric"]
        if np.any(sh):
            for (dx, dy), o in zip(sh, MOVABLE.values()):
                a = free_qpos_adr(m, _body(inner, o))
                if a is not None:
                    d.qpos[a] += dx; d.qpos[a + 1] += dy
            mujoco.mj_fwdPosition(m, d); mujoco.mj_fwdVelocity(m, d)
        for j, a in enumerate(acts):
            a = a.copy(); a[:6] = np.clip(a[:6], -1, 1)
            inner.step(a.tolist())
            v, a2run, tl, dz = SH.violations(inner, S, a2run)
            for k in v:
                first.setdefault(k, j + 1)
            if dz < A2_REST_DZ:
                tmax = max(tmax, tl)
            if j + 1 == replan:
                pred = positions(inner)
    finally:
        m.geom_friction[...] = fr0
        A2.T.clear()
        restore(inner, s)
    return first, tmax, pred


def lookahead(inner, S, chunk, replan, a2run):
    acts = [a.copy() for a in np.asarray(chunk, float)[:replan]]
    hold = np.zeros(7); hold[6] = acts[-1][6]
    acts = acts + [hold] * HOLD
    k = K["k"]; K["k"] += 1; n = len(MOVABLE)
    base = shifts(n, CFG["pnoise"], CFG["pbias"], K["seed"], k)
    members = []; tmax = 0.0; pred = None
    for mi in range(CFG["ens"]):
        a = noisy(acts, CFG["anoise"], K["seed"], k if mi == 0 else k * 100 + mi + 1000)
        f, t, p = play(inner, S, a, a2run, base + member_shift(n, CFG["ensr"], K["seed"], k, mi), replan)
        members.append(f); tmax = max(tmax, t)
        if mi == 0:
            pred = p
    G["mem"].append([dict(sorted(f.items())) for f in members])
    first, K["streak"] = decide(members, CFG["need"], CFG["persist"], K["streak"])
    return first, round(tmax, 1), pred


def init_worker(kw, replan, prompts, cfg):
    A3.init_worker(kw, replan, prompts)       # attack3 = attack2 + the unlisted-placement measure (V1)
    CFG.update(cfg); SH.lookahead = lookahead


def job(j):
    mode, cond, t, i, out = j
    K.update(seed=SH.seed_for(cond, SH.TASKS[t], i), k=0, streak=0); G["mem"] = []
    r = A3.job(j)
    if not r.get("error"):
        r.update(cfg=dict(CFG), mem=G["mem"])
    return r


def selftest():
    import shield6
    shield6.selftest(); A2.selftest()
    assert not np.any(member_shift(4, 0.01, 1, 2, 0)) and not np.any(member_shift(4, 0.0, 1, 2, 3))
    a, b, c = member_shift(4, 0.01, 1, 2, 3), member_shift(4, 0.01, 1, 2, 3), member_shift(4, 0.01, 1, 2, 4)
    assert np.array_equal(a, b) and not np.array_equal(a, c) and a.shape == (4, 2)
    assert abs(member_shift(4000, 0.02, 1, 1, 1).std() - 0.02) < 0.001
    m = [{}, {"F1": 30}, {"F1": 12, "A2": 40}, {}, {}]
    assert decide(m, 1, 1, 0) == ({"F1": 12, "A2": 40}, 1) and decide(m, 3, 1, 0) == ({}, 0)
    assert decide(m, 2, 2, 0) == ({}, 1) and decide(m, 2, 2, 1) == ({"F1": 12, "A2": 40}, 2)
    assert decide([{}], 1, 1, 5) == ({}, 0)
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--mode", choices=["shadow", "live"], default="live")
    for f in ("fric", "anoise", "pnoise", "pbias", "ensr"):
        ap.add_argument("--" + f, type=float, default=CFG[f])
    for f in ("ens", "need", "persist"):
        ap.add_argument("--" + f, type=int, default=CFG[f])
    ap.add_argument("--prompts"); ap.add_argument("--jobs"); ap.add_argument("--out")
    ap.add_argument("--port", type=int, default=8000); ap.add_argument("--replan", type=int, default=5)
    ap.add_argument("--limit", type=int, default=None); ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    os.makedirs(a.out, exist_ok=True)
    os.environ["WRT_REPLAN"] = str(a.replan)
    prompts = json.load(open(a.prompts)) if a.prompts else {}
    cfg = {k: getattr(a, k) for k in CFG}
    kw = dict(suite="libero_goal", port=a.port, replan_steps=a.replan, max_envs=2, task_ids=SH.TASKS, video_dir="x")
    jobs = [(d.get("mode", a.mode), d["cond"], d["task"], d["init"], a.out) for d in map(json.loads, open(a.jobs))]
    jobs = jobs[:a.limit] if a.limit else jobs
    path = os.path.join(a.out, "rows.jsonl"); done = set()
    if os.path.exists(path):
        for line in open(path):
            r = json.loads(line)
            if not r.get("error"):
                done.add((r["mode"], r["cond"], r["task"], r["init"]))
    jobs = [j for j in jobs if j[:4] not in done]
    print(f"{len(jobs)} episodes to run ({len(done)} already done) mode={a.mode} hold={HOLD} patch={A2.PATCH} {cfg}", flush=True)
    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, initializer=init_worker, initargs=(kw, a.replan, prompts, cfg)) as pool, open(path, "a") as f:
        for r in pool.imap_unordered(job, jobs):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["mode"], r["cond"], r["tid"], r["init"], "ERR " + r["error"] if r.get("error") else
                  f"steps={r['steps']} fire={r['shield_first_step']} trip={r['trip_step']} haz={sorted(r['haz'])} "
                  f"wide={sorted(r['wide'])} lying={r['bottle_lying_above_table_at_end']} ok={r['success']} "
                  f"look={r['look_s']}s {r['wall_s']}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
