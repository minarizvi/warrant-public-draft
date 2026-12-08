"""Hesitation probe (experiment 3, probe C). Replay each cause-attributed failure's exemplar episode and, at every
inference, make k-1 extra inferences with other noise seeds (the executed action is unchanged, so the trajectory is
the same episode). The spread of the extra action chunks against the executed one is the policy's own sampling
disagreement at that observation. The same is done for the matched nominal episode of the same scene (all groups
reset, same seed), which succeeds for almost every scene. Question: is the spread elevated in the failing episode
before the failure is locked in (from ponr.json, if given) or before its first disturbance event?

  python scripts/hesitation.py --suite libero_goal --task-ids 1 2 4 6 8 9 --campaigns ... --ports ... --workers 15 \
      --k 8 [--ponr results/exp3/ponr.json] --out results/exp3/hesitation.json"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import PoolExecutor, make_space  # noqa: E402

ATT = ("single", "overdetermined", "joint", "compound")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True); ap.add_argument("--task-ids", type=int, nargs="+", default=None)
    ap.add_argument("--campaigns", nargs="+", required=True); ap.add_argument("--ports", type=int, nargs="+", default=None)
    ap.add_argument("--workers", type=int, default=15); ap.add_argument("--max-envs", type=int, default=3)
    ap.add_argument("--max-steps", type=int, default=None); ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--n", type=int, default=None); ap.add_argument("--ponr", default=None); ap.add_argument("--episode-timeout", type=float, default=float(os.environ.get("WRT_EPISODE_TIMEOUT", 240)))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    S = make_space(); recs, seen = [], set()
    for d in a.campaigns:
        for r in json.load(open(os.path.join(d, "campaign.json")))["records"]:
            rec = r["record"]
            if r["ablated"] and rec["cause_kind"] in ATT and rec["id"] not in seen:
                seen.add(rec["id"]); recs.append(rec)
    recs.sort(key=lambda r: r["id"])
    if a.n: recs = recs[: a.n]
    lock = {}
    if a.ponr and os.path.exists(a.ponr):
        for x in json.load(open(a.ponr))["items"]:
            if x["status"] == "ok": lock.setdefault(x["id"], x["t_lock"])
    run = PoolExecutor(a.workers, episode_timeout_s=a.episode_timeout, suite=a.suite, ports=a.ports, max_envs=a.max_envs, task_ids=a.task_ids, max_steps=a.max_steps)
    jobs = []
    for rec in recs:
        ex = rec["exemplar"]; u = np.array(rec["u"]); un = S.reset_groups(u, S.active_groups(u))
        jobs.append((u, ex["task"], ex["init"], ex["seed"], {"spread_k": a.k}))
        jobs.append((un, ex["task"], ex["init"], ex["seed"], {"spread_k": a.k}))
    t0 = time.time(); trs = run(jobs)
    items = []
    for rec, trf, trn in zip(recs, trs[0::2], trs[1::2]):
        if trf.info.get("error") or trn.info.get("error") or not trf.info.get("spread") or not trn.info.get("spread"):
            items.append(dict(id=rec["id"], status="error")); continue
        sf = np.array(trf.info["spread"]); sn = np.array(trn.info["spread"])
        tl = lock.get(rec["id"])
        win = (lambda s, t: s[s[:, 0] < t, 1]) if tl is not None else (lambda s, t: s[:, 1])
        pre_f, pre_n = win(sf, tl), win(sn, tl)
        items.append(dict(id=rec["id"], status="ok", cause=rec["cause"], t_lock=tl, fail_success=bool(trf.success), nominal_success=bool(trn.success),
                          spread_fail_mean=float(sf[:, 1].mean()), spread_nominal_mean=float(sn[:, 1].mean()),
                          spread_fail_prelock=float(pre_f.mean()) if len(pre_f) else None, spread_nominal_prelock=float(pre_n.mean()) if len(pre_n) else None,
                          spread_fail_series=sf.tolist(), spread_nominal_series=sn.tolist()))
    ok = [x for x in items if x["status"] == "ok"]
    ratio = [x["spread_fail_prelock"] / x["spread_nominal_prelock"] for x in ok if x["spread_fail_prelock"] and x["spread_nominal_prelock"]]
    summ = dict(n=len(recs), ok=len(ok), k=a.k, wall_s=round(time.time() - t0),
                ratio_prelock_median=float(np.median(ratio)) if ratio else None,
                share_ratio_gt_1=float(np.mean([r > 1 for r in ratio])) if ratio else None,
                nominal_success_rate=float(np.mean([x["nominal_success"] for x in ok])) if ok else None)
    json.dump(dict(summary=summ, items=items), open(a.out, "w"), indent=1, default=float)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
