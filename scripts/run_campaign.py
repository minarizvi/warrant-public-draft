"""Run one red-team campaign and write the report.

  stand-in (CPU, for testing):
    python scripts/run_campaign.py --env standin --arm surrogate --seed 1 --out results/standin_s1
  LIBERO (GPU droplet; start the policy server first, see scripts/setup_droplet.sh):
    python scripts/run_campaign.py --env libero --suite libero_spatial --arm surrogate --seed 101 \
        --workers 14 --init-lo 25 --init-hi 50 --cfg '{"search_budget": 300}' --out results/reg_sur_s101
  equal-cost random (search budget raised so its total cost matches a finished surrogate campaign):
    python scripts/run_campaign.py ... --arm random --eqcost results/reg_sur_s101 results/reg_rnd_s101 \
        --out results/reg_rndeq_s101

Outputs in --out: campaign.json (summary, records, search log), report.md, evidence_pack.json, schema.json.
"""
import argparse
import hashlib
import json
import os
import pathlib
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from warrant_rt.campaign import DEFAULT_CFG, run_campaign          # noqa: E402
from warrant_rt.framework import write_schema                      # noqa: E402
from warrant_rt.report import pack, to_markdown                     # noqa: E402
from warrant_rt import frozen                                        # noqa: E402
from warrant_rt.framework import TH                                  # noqa: E402


def code_hash():
    h = hashlib.sha256()
    for p in sorted(list((HERE / "warrant_rt").glob("*.py")) + list((HERE / "adapters").glob("*.py"))):
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="standin", choices=["standin", "libero"])
    ap.add_argument("--suite", default="libero_spatial")
    ap.add_argument("--policy", default="pi05_libero")
    ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--arm", default="surrogate", choices=["random", "cem", "surrogate"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=5, help="simulator workers")
    ap.add_argument("--max-envs", type=int, default=5, help="LIBERO envs cached per worker (~1 GB RAM and GPU memory each)")
    ap.add_argument("--ports", type=int, nargs="+", default=None, help="policy servers; workers spread across them")
    ap.add_argument("--cache", default=None, help="episode cache dir (default: WRT_CACHE)")
    ap.add_argument("--task-ids", type=int, nargs="+", default=None, help="subset of the suite's tasks")
    ap.add_argument("--max-steps", type=int, default=None, help="CPU adapter tests only: shorter episodes")
    ap.add_argument("--no-video", action="store_true", help="LIBERO saves a video of every episode unless set")
    ap.add_argument("--init-lo", type=int, default=None); ap.add_argument("--init-hi", type=int, default=None)
    ap.add_argument("--ablate-seed-offset", type=int, default=0, help="fresh seeds for re-ablation (V3)")
    ap.add_argument("--eqcost", nargs=2, default=None, metavar=("SURROGATE_DIR", "RANDOM_DIR"),
                    help="raise the search budget by the total-cost gap between two finished campaigns")
    ap.add_argument("--cfg", default=None, help="JSON overrides of DEFAULT_CFG (a JSON string or a file)")
    ap.add_argument("--calib", default=None, help="reuse a calibration from an earlier campaign.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cfg = dict(DEFAULT_CFG)
    if a.cfg:
        cfg.update(json.load(open(a.cfg)) if os.path.exists(a.cfg) else json.loads(a.cfg))
    if a.init_lo is not None:
        cfg["init_range"] = [a.init_lo, a.init_hi]
    cfg["ablate_seed_offset"] = a.ablate_seed_offset
    if a.eqcost:
        cs = json.load(open(os.path.join(a.eqcost[0], "campaign.json")))["summary"]["total_cost"]
        cr = json.load(open(os.path.join(a.eqcost[1], "campaign.json")))["summary"]["total_cost"]
        cfg["search_budget"] = int(cfg["search_budget"] + max(0, cs - cr))
        cfg["eqcost_from"] = dict(surrogate_total=cs, random_total=cr)
    os.makedirs(a.out, exist_ok=True)
    if a.env == "standin":
        from adapters.standin import StandinEnv
        env = StandinEnv()
        run = lambda jobs: [env.run(u, t, i, s) for (u, t, i, s) in jobs]
        space, tasks, n_init = env.space, env.tasks, env.n_init
    else:
        from adapters.libero_env import LiberoAdapter, PoolExecutor, make_space
        from libero.libero import benchmark
        suite = benchmark.get_benchmark_dict()[a.suite]()
        tids = a.task_ids or list(range(suite.n_tasks))
        tasks = [suite.get_task(i).language for i in tids]
        space, n_init = make_space(), 50
        run = PoolExecutor(a.workers, suite=a.suite, host=a.host, port=a.port, max_envs=a.max_envs,
                           ports=a.ports, cache_dir=a.cache, task_ids=a.task_ids,
                           max_steps=a.max_steps,
                           video_dir=None if a.no_video else os.path.join(a.out, "videos"))
    calib = json.load(open(a.calib))["calib"] if a.calib else None
    if calib and isinstance(calib.get("ref", {}).get("jerk"), list):
        calib["ref"] = {k: tuple(v) for k, v in calib["ref"].items()}
    t0 = time.time()
    res = run_campaign(space, run, tasks, n_init, a.arm, cfg, a.seed, calib=calib)
    meta = dict(env=a.env, suite=a.suite if a.env == "libero" else "standin", policy=a.policy if a.env == "libero" else "standin",
                arm=a.arm, seed=a.seed, cfg=cfg, code_hash=code_hash(), n_params=space.dim, n_groups=len(space.groups),
                restore_frac=cfg["restore_frac"], space=space.to_json(), wall_s=round(time.time() - t0, 1),
                frozen=dict(path=frozen.path(), sha256=frozen.sha256()), thresholds=dict(TH),
                cache=(dict(hits=run.cache.hits, misses=run.cache.misses) if getattr(run, "cache", None) else None),
                fake_success=os.environ.get("WRT_FAKE_SUCCESS") == "1", policy_id=os.environ.get("WRT_POLICY_ID"),
                task_ids=a.task_ids)
    out = dict(meta=meta, arm=res["arm"], seed=res["seed"], calib=res["calib"], summary=res["summary"], log=res["log"],
               records=[dict(record=r["record"].to_json(), stability=r["stability"], ablated=r["ablated"],
                             ablation=r["conf"].get("ablation"), signature=dict(
                                 manifestation=r["sig"].manifestation, flags=r["sig"].flags,
                                 approach_min=r["sig"].approach_min, jerk=r["sig"].jerk)) for r in res["records"]])
    json.dump(out, open(os.path.join(a.out, "campaign.json"), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    open(os.path.join(a.out, "report.md"), "w").write(to_markdown(res, meta))
    json.dump(pack(res, meta), open(os.path.join(a.out, "evidence_pack.json"), "w"), indent=1, default=str)
    write_schema(os.path.join(a.out, "schema.json"))
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    main()
