"""Machinery validation on the CPU stand-in (planted mechanisms, so ground truth is known).

Checks, per search arm and seed:
  - tagging accuracy: family assigned vs the planted mechanism's family, on reproducible, ablated failures whose
    exemplar engaged exactly one planted mechanism
  - cause accuracy: ablation's cause set vs the planted mechanism's trigger groups
  - unexplained bucket: does the compound mechanism (latch) land in UNX, and what else does
  - clustering: does a candidate family emerge that is mostly latch
  - search: reproducible failures, distinct types, at equal total cost (random given the surrogate's total cost)
Usage: python scripts/validate_standin.py OUT.json [seeds]
"""
import json
import sys
import time
from collections import Counter

import numpy as np

sys.path.insert(0, ".")
from adapters.standin import StandinEnv, GT_FAMILY
from warrant_rt.campaign import DEFAULT_CFG, calibrate, run_campaign, Ledger
from warrant_rt.cluster import cluster_unexplained

GT_GROUPS = dict(bias={"perception"}, tint={"perception"}, language={"language"}, yaw={"scene"}, crowd={"scene"},
                 slip={"dynamics"}, noise={"actuation"}, delay={"timing"}, latency={"timing"}, glitch=set(),
                 commit={"interaction"}, latch={"perception", "actuation"})

env = StandinEnv()


def run(jobs):
    return [env.run(u, t, i, s) for (u, t, i, s) in jobs]


def check(res):
    recs = [r for r in res["records"] if r["ablated"]]
    single = [r for r in recs if len(r["record"].exemplar["info"]["engaged"]) == 1]
    fam_ok = [r["record"].family == GT_FAMILY[r["record"].exemplar["info"]["engaged"][0]] for r in single]
    cause_ok = [set(r["record"].cause) == GT_GROUPS[r["record"].exemplar["info"]["engaged"][0]] for r in single]
    conf = Counter((r["record"].exemplar["info"]["engaged"][0], r["record"].family) for r in single)
    unx = [r for r in recs if r["record"].family == "UNX"]
    latch_only = [r for r in single if r["record"].exemplar["info"]["engaged"][0] == "latch"]
    cl = cluster_unexplained(res["records"])
    latch_ids = set(r["record"].id for r in recs if "latch" in r["record"].exemplar["info"]["engaged"])
    cand = [dict(size=c["size"], label=c["label"], latch_share=float(np.mean([m in latch_ids for m in c["members"]])))
            for c in cl["candidates"]]
    return dict(n_single=len(single), family_acc=float(np.mean(fam_ok)) if fam_ok else None,
                cause_acc=float(np.mean(cause_ok)) if cause_ok else None,
                confusion={f"{a}->{b}": n for (a, b), n in sorted(conf.items())},
                unx_n=len(unx), unx_latch_share=float(np.mean(["latch" in r["record"].exemplar["info"]["engaged"] for r in unx])) if unx else None,
                latch_only_to_unx=float(np.mean([r["record"].family == "UNX" for r in latch_only])) if latch_only else None,
                clusters=[dict(size=c["size"], label=c["label"], candidate=c["candidate"]) for c in cl["clusters"]],
                candidates=cand)


def main(out, seeds):
    cfg = dict(DEFAULT_CFG)
    L = Ledger()
    calib = calibrate(env.space, run, len(env.tasks), env.n_init, cfg["n_calib"], L)
    print("calibration", calib, flush=True)
    rows = []
    for seed in seeds:
        for arm in ("surrogate", "cem", "random"):
            t0 = time.time()
            res = run_campaign(env.space, run, env.tasks, env.n_init, arm, cfg, seed, calib=calib)
            row = dict(arm=arm, seed=seed, summary=res["summary"], check=check(res), secs=round(time.time() - t0, 1))
            rows.append(row)
            print(json.dumps(dict(arm=arm, seed=seed, **{k: res["summary"][k] for k in
                  ("total_cost", "failures_found", "reproducible", "distinct_types", "unexplained_share")},
                  fam_acc=row["check"]["family_acc"], cause_acc=row["check"]["cause_acc"],
                  latch_to_unx=row["check"]["latch_only_to_unx"], cand=row["check"]["candidates"])), flush=True)
        # equal-cost random: give random a search budget that matches the surrogate's total cost
        sur = [r for r in rows if r["arm"] == "surrogate" and r["seed"] == seed][0]["summary"]["total_cost"]
        rnd = [r for r in rows if r["arm"] == "random" and r["seed"] == seed][0]["summary"]["total_cost"]
        cfg2 = dict(cfg); cfg2["search_budget"] = int(cfg["search_budget"] * sur / max(1, rnd))
        cfg2["confirm_cap"] = int(cfg["confirm_cap"] * sur / max(1, rnd)); cfg2["ablate_cap"] = int(cfg["ablate_cap"] * sur / max(1, rnd))
        res = run_campaign(env.space, run, env.tasks, env.n_init, "random", cfg2, seed + 500, calib=calib)
        rows.append(dict(arm="random_eqcost", seed=seed, summary=res["summary"], check=check(res)))
        print(json.dumps(dict(arm="random_eqcost", seed=seed, **{k: res["summary"][k] for k in
              ("total_cost", "failures_found", "reproducible", "distinct_types", "unexplained_share")})), flush=True)
    json.dump(dict(calib=calib, cfg=cfg, rows=rows), open(out, "w"), indent=1, default=str)


if __name__ == "__main__":
    main(sys.argv[1], [int(s) for s in sys.argv[2:]] or [1, 2, 3])
