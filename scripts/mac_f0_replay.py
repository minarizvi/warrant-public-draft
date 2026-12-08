"""F0 (Mac day): replay/equivalence gate. Re-runs cached nominal SmolVLA episodes (re-plan 50) fresh, with no cache, against
the policy server on this machine, and compares to the CPU droplet's stored traces: max end-effector deviation (mm),
outcome and step count. Gate: < 1 mm and identical outcome + steps on every episode. Also records wall time per episode.

  WRT_REPLAN=50 python scripts/mac_f0_replay.py --ref ../ref/results/cache_smolvla_flip --out results/mac/f0
"""
import argparse, json, os, pickle, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import EpisodeCache, LiberoAdapter, make_space  # noqa: E402

TASK_IDS = [1, 2, 4, 6, 8, 9]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--scenes", default="0:0,1:4,2:4,3:8,4:12,5:0", help="task:init list (campaign task index)")
    a = ap.parse_args()
    assert not os.environ.get("WRT_CACHE"), "F0 must run fresh: unset WRT_CACHE"
    os.makedirs(a.out, exist_ok=True)
    S = make_space(); u = S.u_nominal()
    keyer = EpisodeCache(os.path.join(a.out, "_keys"), dict(suite="libero_goal", task_ids=TASK_IDS, replan_steps=50))
    ad = LiberoAdapter(suite="libero_goal", port=a.port, task_ids=TASK_IDS, max_envs=2, replan_steps=50, resize=256)
    rows = []
    for sc in a.scenes.split(","):
        t, i = (int(v) for v in sc.split(":")); s = 7_000_000 + 1000 * t + i
        ref = pickle.load(open(os.path.join(a.ref, keyer.key((u, t, i, s)) + ".pkl"), "rb"))
        t0 = time.time(); tr = ad.run(u, t, i, s); wall = time.time() - t0
        n = min(len(tr.eef), len(ref.eef))
        dev = np.linalg.norm(tr.eef[:n] - ref.eef[:n], axis=1) * 1000
        act = np.abs(tr.action[:n] - ref.action[:n]).max() if n else None
        first_1mm = int(np.argmax(dev > 1.0)) if (dev > 1.0).any() else None
        r = dict(task=t, init=i, seed=s, ref_success=bool(ref.success), ref_steps=int(ref.steps), success=bool(tr.success),
                 steps=int(tr.steps), max_dev_mm=float(dev.max()), dev_at_step50_mm=float(dev[min(49, n - 1)]),
                 first_step_over_1mm=first_1mm, max_action_absdiff=None if act is None else float(act),
                 first_action_absdiff=float(np.abs(tr.action[0] - ref.action[0]).max()), wall_s=round(wall, 1),
                 error=tr.info.get("error"))
        r["pass"] = r["max_dev_mm"] < 1.0 and r["success"] == r["ref_success"] and r["steps"] == r["ref_steps"]
        rows.append(r); print(json.dumps(r), flush=True)
        pickle.dump(tr, open(os.path.join(a.out, f"t{t}_i{i}.pkl"), "wb"), protocol=4)
    out = dict(gate="max eef deviation < 1 mm and identical outcome and steps on all", scenes=rows,
               all_pass=all(r["pass"] for r in rows), outcome_identical=sum(r["success"] == r["ref_success"] for r in rows),
               code=keyer.ctx["code"])
    json.dump(out, open(os.path.join(a.out, "f0.json"), "w"), indent=1)
    print("ALL_PASS", out["all_pass"], "outcome identical", out["outcome_identical"], "/", len(rows), flush=True)


if __name__ == "__main__":
    main()
