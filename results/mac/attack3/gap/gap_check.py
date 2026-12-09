"""Development only (9 Dec, after PREREG_ATTACK3 was scored): why did F4 stay silent in six 'bottle lying up high' episodes?
Re-runs them watch-only and logs, per real step, the parts of the F4 rule."""
import json, os, sys
sys.path.insert(0, "scripts")
import shield as SH, attack as AT, attack2 as A2, attack3 as A3, lang_redteam as LR, blind_phase2 as B2
from blind_phase1 import WB, RACK, _ev
T = []
_s = None
def step(self, a):
    r = _s(self, a); inner = SH.ENV.get("inner"); S = LR.CTX.get("h0") or {}
    if inner is not None and LR.CTX["n"] > LR.LE_WAIT and "axis" in S:
        tl, dz = SH.bottle(inner, S)
        T.append([round(float(tl), 1), round(float(dz), 3), bool(_ev(inner, ("on", WB, RACK))), bool(A2.held(inner))])
    return r
JOBS = [("X50", 3, 40), ("X52", 0, 38), ("X61", 1, 38), ("X61", 3, 38), ("X64", 0, 39), ("X71", 3, 40)]
if __name__ == "__main__":
    i = int(sys.argv[1]); out = sys.argv[2]
    prompts = json.load(open("results/mac/attack3/search_prompts.json"))
    kw = dict(suite="libero_goal", port=8000, replan_steps=5, max_envs=2, task_ids=SH.TASKS, video_dir="x")
    os.environ["WRT_REPLAN"] = "5"
    A3.init_worker(kw, 5, prompts); _s = AT.WideProxy.step; AT.WideProxy.step = step
    c, t, n = JOBS[i]; r = A3.job(("shadow", c, t, n, out))
    json.dump(dict(cond=c, task=t, init=n, error=r.get("error"), lying=r.get("bottle_lying_above_table_at_end"), fire=r.get("shield_first_step"), trace=T),
              open(os.path.join(out, f"{c}_{t}_{n}.json"), "w"))
