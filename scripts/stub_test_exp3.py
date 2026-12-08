"""CPU test of the experiment 3 scripts with a stub executor (no simulator): checks the bisection, the phase-at-lock
logic and the hesitation statistics against planted truths. Run: python scripts/stub_test_exp3.py"""
import json, os, sys, runpy, types
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("WRT_FROZEN", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frozen_exp2.json"))
import adapters.libero_env as L
from warrant_rt.trace import Trace

TRUE_LOCK = {}     # id -> planted lock-in step

def make_trace(success, T=120, goal=(0.2, 0.2)):
    t = np.arange(T); eef = np.zeros((T, 3)); tgt = np.zeros((T, 3)); tgt[:, :2] = 0.0
    eef[:, 0] = np.linspace(0.3, 0.0, T)                     # approaches: within 8 cm from step ~90
    tgt[60:, 2] = 0.07                                       # lifted from step 60 (the stub does not need consistency)
    eef[60:, 0] = 0.0
    tgt[100:, :2] = goal                                     # at goal from step 100
    return Trace(success=success, steps=T, max_steps=T, dt=0.05, eef=eef, grip=np.ones(T), action=np.zeros((T, 7)),
                 target=tgt, others={}, info=dict(goal_xy=list(goal)))

class StubExecutor:
    def __init__(self, *a, **k): pass
    def __call__(self, jobs):
        out = []
        for j in jobs:
            u, t, i, s = j[:4]; probe = j[4] if len(j) > 4 else None
            rid = f"{t}_{i}"
            if probe and "switch_t" in probe:
                tr = make_trace(success=probe["switch_t"] < TRUE_LOCK[rid])     # switching before lock-in rescues it
            elif probe and "spread_k" in probe:
                nominal = np.allclose(u, L.make_space().u_nominal())
                tr = make_trace(success=nominal)
                base = 0.02 if nominal else 0.02
                tr.info["spread"] = [(tt, base * (3.0 if (not nominal and tt < TRUE_LOCK[rid]) else 1.0), base * 4) for tt in range(0, 120, 5)]
            else:
                tr = make_trace(success=False)
            out.append(tr)
        return out

L.PoolExecutor = StubExecutor
S = L.make_space(); un = S.u_nominal()
ia = S.names.index("act_delay")
recs = []
for k, (t, i, lock) in enumerate([(0, 1, 37), (1, 2, 95), (2, 3, 110)]):
    u = un.copy(); u[ia] = S.params[ia].encode(3); TRUE_LOCK[f"{t}_{i}"] = lock
    recs.append(dict(record=dict(id=f"id{k}", u=u.tolist(), cause=["timing"], cause_kind="single", manifestation="misplaced",
                                 exemplar=dict(task=t, init=i, seed=1000 + k)), ablated=True))
d = "results/exp3_stub/camp"; os.makedirs(d, exist_ok=True)
json.dump(dict(records=recs, meta={}, summary={}, calib={}), open(d + "/campaign.json", "w"))
sys.argv = ["ponr.py", "--suite", "libero_goal", "--campaigns", d, "--out", "results/exp3_stub/ponr.json", "--workers", "1"]
sys.modules.pop("adapters.libero_env", None); sys.modules["adapters.libero_env"] = L
runpy.run_path("scripts/ponr.py", run_name="__main__")
P = json.load(open("results/exp3_stub/ponr.json"))
got = {x["id"]: x["t_lock"] for x in P["items"]}
exp = {"id0": 37, "id1": 95, "id2": 110}
assert got == exp, (got, exp)
print("PoNR bisection: OK", got, {x["id"]: x["phase_at_lock"] for x in P["items"]})
assert {x["id"]: x["phase_at_lock"] for x in P["items"]} == {"id0": "P0_approach", "id1": "P2_transport", "id2": "P3_place"}
sys.argv = ["hesitation.py", "--suite", "libero_goal", "--campaigns", d, "--k", "4", "--ponr", "results/exp3_stub/ponr.json", "--out", "results/exp3_stub/hes.json", "--workers", "1"]
runpy.run_path("scripts/hesitation.py", run_name="__main__")
H = json.load(open("results/exp3_stub/hes.json"))
assert abs(H["summary"]["ratio_prelock_median"] - 3.0) < 1e-6 and H["summary"]["share_ratio_gt_1"] == 1.0, H["summary"]
print("hesitation stats: OK", H["summary"])
