"""Time-shift test: is a delayed episode the nominal episode shifted in time, or a different trajectory?

For each (task, init) scene and each latency condition, find the shift s in 0..S that minimises the end-effector
RMSE between the nominal trace and the delayed trace advanced by s steps, over the overlap. Report the best shift,
the residual (mm), and whether the outcome flipped. A pure shift has residual near zero and shift about d+1.
Works on any Trace cache written by warrant-rt (pi0.5 exp2 budget, SmolVLA budget). Conditions are decoded from the
scenario-vector hash in the video filename using the frozen space (same encode as latency_budget.py).
"""
import argparse, collections, glob, hashlib, json, os, pickle, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--traj", required=True, help="directory of Trace .pkl files")
ap.add_argument("--wrt", default="/home/claude/wrt3")
ap.add_argument("--frozen", default=None)
ap.add_argument("--seed-lo", type=int, default=7_000_000); ap.add_argument("--seed-hi", type=int, default=7_100_000)
ap.add_argument("--max-shift", type=int, default=12)
ap.add_argument("--filter", default=None, help="only traces whose video path contains this substring (one run dir out of a shared cache)")
ap.add_argument("--out", required=True)
a = ap.parse_args()
sys.path.insert(0, a.wrt)
if a.frozen: os.environ["WRT_FROZEN"] = a.frozen
from adapters.libero_env import make_space
S = make_space()
ia, io = S.names.index("act_delay"), S.names.index("obs_latency")
pa, po = S.params[ia], S.params[io]
conds = [(0, 0)] + [(d, 0) for d in range(1, int(pa.hi) + 1)] + [(0, l) for l in range(1, int(po.hi) + 1)] + \
        [(k, k) for k in range(1, min(int(pa.hi), int(po.hi)) + 1)]
hmap = {}
for (d, l) in conds:
    u = S.u_nominal(); u[ia] = pa.encode(d); u[io] = po.encode(l)
    hmap[hashlib.sha1(np.round(np.asarray(u, float), 6).tobytes()).hexdigest()[:8]] = (d, l)

scenes = collections.defaultdict(dict)
for f in glob.glob(os.path.join(a.traj, "*.pkl")):
    tr = pickle.load(open(f, "rb"))
    s = tr.info.get("seed", -1)
    if not (a.seed_lo <= s < a.seed_hi) or "video" not in tr.info: continue
    if a.filter and a.filter not in tr.info["video"]: continue
    uh = os.path.basename(tr.info["video"]).split("_")[3]
    if uh in hmap: scenes[(tr.info["task"], tr.info["init"])][hmap[uh]] = tr

rows = []
for k, d in sorted(scenes.items()):
    if (0, 0) not in d: continue
    base = d[(0, 0)]
    for c, tr in sorted(d.items()):
        if c == (0, 0): continue
        best = None
        for s in range(0, a.max_shift + 1):
            n = min(len(base.eef), len(tr.eef) - s)
            if n < 20: continue
            r = float(np.sqrt(((base.eef[:n] - tr.eef[s:s + n]) ** 2).sum(1).mean()) * 1000)
            if best is None or r < best[1]: best = (s, r)
        if best is None: continue
        rows.append(dict(task=k[0], init=k[1], act_delay=c[0], obs_latency=c[1], shift=best[0], resid_mm=round(best[1], 1),
                         nominal_ok=bool(base.success), ok=bool(tr.success), flip=bool(base.success) != bool(tr.success),
                         steps_nominal=int(base.steps), steps=int(tr.steps)))

summ = {}
for c in sorted({(r["act_delay"], r["obs_latency"]) for r in rows}):
    rr = [r for r in rows if (r["act_delay"], r["obs_latency"]) == c]
    ok_rr = [r for r in rr if r["nominal_ok"] and r["ok"]]
    summ[f"cmd{c[0]}_obs{c[1]}"] = dict(n=len(rr), flips=sum(r["flip"] for r in rr), success=round(np.mean([r["ok"] for r in rr]), 3),
                                        median_shift=float(np.median([r["shift"] for r in rr])),
                                        median_resid_mm_both_ok=(round(float(np.median([r["resid_mm"] for r in ok_rr])), 1) if ok_rr else None),
                                        p90_resid_mm_both_ok=(round(float(np.percentile([r["resid_mm"] for r in ok_rr], 90)), 1) if ok_rr else None))
json.dump(dict(traj=a.traj, scenes=len(scenes), summary=summ, rows=rows), open(a.out, "w"), indent=1)
for k, v in summ.items(): print(k, v)
