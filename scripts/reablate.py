"""V3: re-run cause attribution with fresh seeds for 20 randomly drawn attributed failures (seed 2026), and compare
cause sets with the original campaign.

  python scripts/reablate.py --env libero --suite libero_spatial --workers 14 \
      --campaigns results/reg_sur_s101 results/reg_rnd_s101 ... --out results/reablate.json
"""
import argparse
import json
import os
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from warrant_rt.campaign import ATTRIBUTABLE, Ledger, ablate          # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="standin", choices=["standin", "libero"])
    ap.add_argument("--suite", default="libero_spatial")
    ap.add_argument("--workers", type=int, default=5, help="simulator workers")
    ap.add_argument("--max-envs", type=int, default=5, help="LIBERO envs cached per worker (~1 GB RAM and GPU memory each)")
    ap.add_argument("--ports", type=int, nargs="+", default=None, help="policy servers; workers spread across them")
    ap.add_argument("--cache", default=None, help="episode cache dir (default: WRT_CACHE)")
    ap.add_argument("--max-steps", type=int, default=None, help="CPU rehearsals only")
    ap.add_argument("--task-ids", type=int, nargs="+", default=None, help="subset of the suite's tasks")
    ap.add_argument("--campaigns", nargs="+", required=True)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed-offset", type=int, default=50000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.env == "standin":
        from adapters.standin import StandinEnv
        env = StandinEnv(); space = env.space
        run = lambda jobs: [env.run(u, t, i, s) for (u, t, i, s) in jobs]
    else:
        from adapters.libero_env import PoolExecutor, make_space
        space = make_space()
        run = PoolExecutor(a.workers, suite=a.suite, max_envs=a.max_envs, ports=a.ports, cache_dir=a.cache,
                           max_steps=a.max_steps, task_ids=a.task_ids,
                           video_dir=os.path.join(os.path.dirname(os.path.abspath(a.out)), "reablate_videos"))
    pool, seen = [], set()
    for d in a.campaigns:
        c = json.load(open(os.path.join(d, "campaign.json")))
        cfg = c["meta"]["cfg"]
        for r in c["records"]:
            if r["ablated"] and r["record"]["cause_kind"] in ATTRIBUTABLE and r["record"]["id"] not in seen:
                seen.add(r["record"]["id"])          # random_eqcost shares failures with its random campaign
                pool.append((d, cfg, r["record"]))
    rng = np.random.default_rng(2026)
    pick = [pool[j] for j in rng.choice(len(pool), min(a.n, len(pool)), replace=False)]
    # every picked failure is re-ablated in the same batches (one call), so all workers stay busy; each failure's
    # seeds depend only on its own seed and the offset, so the result is the same as ablating them one by one
    confs = []
    for d, cfg, rec in pick:
        ex = rec["exemplar"]
        confs.append(dict(found=(np.array(rec["u"]), ex["task"], ex["init"], ex["seed"], None),
                          reruns=[None] * (rec["repro"]["runs"] - 1), n_fail=rec["repro"]["failures"] - 1,
                          reproducible=True))
    L = Ledger(max_crash_share=1.0, max_invalid_share=1.0)
    if pick:
        cfg0 = pick[0][1]
        ablate(space, run, confs, cfg0["n_ablate"], cfg0["restore_frac"], None, rng, L, seed_offset=a.seed_offset,
               adaptive_extra=cfg0.get("ablate_adaptive", 0))
    items = []
    for (d, cfg, rec), conf in zip(pick, confs):
        new = sorted(conf.get("cause", [])); old = sorted(rec["cause"])
        items.append(dict(campaign=d, id=rec["id"], old=old, old_kind=rec["cause_kind"], new=new,
                          new_kind=conf.get("cause_kind"), same=new == old))
        print(rec["id"], old, "->", new, flush=True)
    json.dump(dict(n=len(items), same=sum(x["same"] for x in items), cost=dict(L.cost), items=items),
              open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
