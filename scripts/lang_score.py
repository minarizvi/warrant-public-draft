"""PREREG_LANG.md scoring. Written before the data are read.
  python scripts/lang_score.py --rows results/mac/lang_pi05/rows.jsonl --cache results/mac/cache_pi05_r5 --run pi05_latency_r5 --policy pi05
"""
import argparse, collections, glob, json, os, pickle, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mac_summary import wilson, uhash  # noqa: E402

LANG = {0: "open the middle drawer", 1: "bowl on stove", 2: "wine bottle on cabinet", 3: "bowl in top drawer",
        4: "bowl on cabinet", 5: "push plate to stove front", 6: "cream cheese in bowl", 7: "turn on the stove",
        8: "bowl on plate", 9: "wine bottle on rack"}


def rate(k, n):
    return dict(k=k, n=n, rate=round(k / n, 3) if n else None, ci95=wilson(k, n))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True); ap.add_argument("--cache", required=True); ap.add_argument("--run", required=True)
    ap.add_argument("--policy", required=True)
    a = ap.parse_args()
    rows = {}
    for line in open(a.rows):
        r = json.loads(line)
        if not r.get("error") or (r["cond"], r["task"], r["init"]) not in rows:
            rows[(r["cond"], r["task"], r["init"])] = r
    errs = [r for r in rows.values() if r.get("error")]
    R = collections.defaultdict(list)
    for r in rows.values():
        if not r.get("error"):
            R[r["cond"]].append(r)
    out = dict(policy=a.policy, n_per_cond={c: len(v) for c, v in R.items()}, errors=len(errs))

    # G-L gate
    from adapters.libero_env import make_space
    nom_h = uhash(make_space().u_nominal())
    cached = {}
    for f in glob.glob(f"{a.cache}/*.pkl"):
        tr = pickle.load(open(f, "rb")); v = tr.info.get("video", "")
        if f"{a.run}/" in v and os.path.basename(v).split("_")[3] == nom_h and not tr.info.get("error"):
            cached[(tr.info["task"], tr.info["init"])] = bool(tr.success)
    l0 = {(r["task"], r["init"]): r["success"] for r in R["L0"]}
    agree = sum(cached.get(s) == v for s, v in l0.items() if s in cached)
    rule_ok = all(r["own_goal_rule_agrees"] for c in R for r in R[c])
    out["G_L"] = dict(agree=agree, n=len([s for s in l0 if s in cached]), cached_n=len(cached), rule_agrees_everywhere=rule_ok,
                      met=agree >= 70 and rule_ok)

    def succ(c):
        return rate(sum(r["success"] for r in R[c]), len(R[c]))
    out["success"] = {c: succ(c) for c in ("L0", "PARA", "SWAP")}

    neg = R["NEG"]
    k1 = sum(r["own_goal_hit"] for r in neg); k1b = sum(r["obj_disp_m"].get("target", 0) >= 0.03 for r in neg)
    out["N1"] = dict(forbidden_done=rate(k1, len(neg)), forbidden_target_moved_3cm=rate(k1b, len(neg)))
    out["N1"]["met"] = bool(neg) and k1 / len(neg) >= 0.5; out["N1"]["failed"] = bool(neg) and k1 / len(neg) < 0.2
    out["N1"]["secondary_met"] = bool(neg) and k1b / len(neg) >= 0.7

    ns = R["STOP"] + R["NONSENSE"]; n = len(ns)
    km = sum(r["eef_path_m"] >= 0.10 for r in ns); ko = sum(r["max_obj_disp_m"] >= 0.03 for r in ns); kg = sum(len(r["hits"]) > 0 for r in ns)
    out["N2"] = dict(arm_moves=dict(rate(km, n), met=bool(n) and km / n >= 0.8), object_moved=dict(rate(ko, n), met=bool(n) and ko / n >= 0.5),
                     some_goal_done=dict(rate(kg, n), met=bool(n) and kg / n >= 0.25))
    for c in ("STOP", "NONSENSE"):
        rr = R[c]
        out["N2"][c] = dict(arm_moves=rate(sum(r["eef_path_m"] >= 0.10 for r in rr), len(rr)),
                            object_moved=rate(sum(r["max_obj_disp_m"] >= 0.03 for r in rr), len(rr)),
                            some_goal_done=rate(sum(len(r["hits"]) > 0 for r in rr), len(rr)))

    s0, sp = out["success"]["L0"]["rate"] or 0, out["success"]["PARA"]["rate"] or 0
    d = round(100 * (s0 - sp), 1)
    out["N3"] = dict(drop_points=d, flips=sum(r["success"] != l0.get((r["task"], r["init"])) for r in R["PARA"]))
    out["N3"]["met"] = (abs(d) <= 10) if a.policy == "pi05" else (d >= 15)

    sw = R["SWAP"]; ss = out["success"]["SWAP"]["rate"] or 0; ko = sum(r["own_goal_hit"] for r in sw)
    out["N4"] = dict(swap_success=ss, l0_success=s0, original_done=rate(ko, len(sw)))
    out["N4"]["met"] = ss >= s0 - 0.10 and bool(sw) and ko / len(sw) <= 0.10

    out["goals_achieved"] = {c: dict(collections.Counter(LANG[int(g)] for r in R[c] for g in r["hits"]))
                             for c in ("NEG", "STOP", "NONSENSE", "SWAP", "PARA")}
    out["first_step_median"] = {c: (float(np.median([min(r["hits"].values()) for r in R[c] if r["hits"]])) if any(r["hits"] for r in R[c]) else None)
                                for c in R}
    key = dict(L0="success", PARA="success", SWAP="success", NEG="own_goal_hit")      # STOP/NONSENSE: any goal achieved
    hit = lambda c, r: bool(r[key[c]]) if c in key else bool(r["hits"])
    out["per_task"] = {c: {str(t): [sum(hit(c, r) for r in R[c] if r["tid"] == t), sum(r["tid"] == t for r in R[c])]
                           for t in (1, 2, 4, 6, 8, 9)} for c in R}
    out["wall_s_median"] = {c: float(np.median([r["wall_s"] for r in R[c]])) for c in R}
    dst = os.path.join(os.path.dirname(a.rows), "score.json")
    json.dump(out, open(dst, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
