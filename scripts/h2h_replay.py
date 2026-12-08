"""PREREG_H2H.md: replay the 300 search scenarios of the Mac's SmolVLA random campaign (F4, seed 201) on another
policy, with the harness's own executor, same (u, task, init, seed). Paired outcomes per scenario.

  WRT_REPLAN=5 WRT_POLICY_ID=pi05_libero@torch_mps WRT_CACHE=results/mac/cache_h2h_pi05 \
  python scripts/h2h_replay.py --campaign results/mac/f4_rnd_s201/campaign.json --ports 8000 --replan 5 --out results/mac/h2h_pi05
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import PoolExecutor  # noqa: E402
import numpy as np  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaign", required=True); ap.add_argument("--ports", type=int, nargs="+", default=[8000])
    ap.add_argument("--replan", type=int, default=5); ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--episode-timeout", type=float, default=900); ap.add_argument("--out", required=True)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    c = json.load(open(a.campaign)); L = c["log"]; tids = c["meta"]["task_ids"]
    jobs = [(np.asarray(e["u"], float), int(e["task"]), int(e["init"]), int(e["seed"])) for e in L]
    run = PoolExecutor(a.workers, episode_timeout_s=a.episode_timeout, suite=c["meta"]["suite"], ports=a.ports, max_envs=3,
                       task_ids=tids, replan_steps=a.replan, video_dir=None)
    t0 = time.time(); trs = run(jobs)
    rows = []
    for k, (e, tr) in enumerate(zip(L, trs)):
        rows.append(dict(idx=k, task=int(e["task"]), init=int(e["init"]), seed=int(e["seed"]), u=e["u"],
                         ref_success=e["success"], ref_error=e["error"], success=bool(tr.success),
                         error=tr.info.get("error"), steps=int(tr.steps), events=tr.events))
    json.dump(dict(campaign=a.campaign, ref_policy=c["meta"]["policy_id"], policy=os.environ.get("WRT_POLICY_ID"),
                   replan=a.replan, wall_s=round(time.time() - t0, 1), rows=rows), open(os.path.join(a.out, "h2h.json"), "w"))
    ok = [r for r in rows if not r["error"] and not r["ref_error"]]
    print(f"valid both {len(ok)}; ref fail {sum(not r['ref_success'] for r in ok)}; this fail {sum(not r['success'] for r in ok)}", flush=True)


if __name__ == "__main__":
    main()
