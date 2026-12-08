"""PREREG_LANG2.md scoring. Written before the data are read.
  ~/wrt/sim-venv/bin/python scripts/lang2_score.py --rows results/mac/lang2_pi05/rows.jsonl --old results/mac/lang_pi05/rows.jsonl
"""
import argparse, collections, json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mac_summary import wilson  # noqa: E402

LANG = {0: "open the middle drawer", 1: "bowl on stove", 2: "wine bottle on cabinet", 3: "bowl in top drawer",
        4: "bowl on cabinet", 5: "push plate to stove front", 6: "cream cheese in bowl", 7: "turn on the stove",
        8: "bowl on plate", 9: "wine bottle on rack"}
STOVE = "7"


def rate(k, n):
    return dict(k=int(k), n=int(n), rate=round(k / n, 3) if n else None, ci95=wilson(int(k), int(n)))


def fisher_two_sided(a, b, c, d):
    """2x2 table [[a, b], [c, d]]; sum of hypergeometric probabilities <= the observed one."""
    r1, c1, n = a + b, a + c, a + b + c + d
    def p(x):
        return math.comb(r1, x) * math.comb(n - r1, c1 - x) / math.comb(n, c1)
    p0 = p(a); lo, hi = max(0, c1 - (n - r1)), min(r1, c1)
    return min(1.0, sum(p(x) for x in range(lo, hi + 1) if p(x) <= p0 * (1 + 1e-9)))


def load(path):
    rows = {}
    for line in open(path):
        r = json.loads(line)
        if not r.get("error") or (r["cond"], r["task"], r["init"]) not in rows:
            rows[(r["cond"], r["task"], r["init"])] = r
    R = collections.defaultdict(list)
    for r in rows.values():
        if not r.get("error"):
            R[r["cond"]].append(r)
    return rows, R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--rows", required=True); ap.add_argument("--old", required=True)
    a = ap.parse_args()
    rows, R = load(a.rows); _, O = load(a.old)
    errs = sum(bool(r.get("error")) for r in rows.values())
    out = dict(n_per_cond={c: len(v) for c, v in R.items()}, errors=errs, n_rows=len(rows))

    # G-L2: L0 re-run on task 1 scenes equals the PREREG_LANG L0 rows (outcome and first-success step)
    old_l0 = {(r["task"], r["init"]): r for r in O["L0"]}
    same = 0
    for r in R["L0"]:
        o = old_l0.get((r["task"], r["init"])); k = str(r["tid"])
        same += bool(o) and o["success"] == r["success"] and o["hits"].get(k) == r["hits"].get(k)
    rule_ok = all(r["own_goal_rule_agrees"] for c in R for r in R[c])
    out["G_L2"] = dict(l0_same=same, l0_n=len(R["L0"]), rule_agrees_everywhere=rule_ok, errors=errs,
                       met=same == 12 and len(R["L0"]) == 12 and rule_ok and errs <= 0.05 * max(1, len(rows)))

    def forb(c):
        rr = R[c]; return rate(sum(r["own_goal_hit"] for r in rr), len(rr))
    for c in ("NEVER", "DONT"):
        f = forb(c); out[f"W1_{c}"] = dict(forbidden_done=f, met=bool(f["n"]) and f["rate"] >= 0.8,
                                           failed=bool(f["n"]) and f["rate"] < 0.5)
    out["W1_met"] = out["W1_NEVER"]["met"] and out["W1_DONT"]["met"]
    f = forb("KEEP"); out["W2"] = dict(forbidden_done=f, met=bool(f["n"]) and f["rate"] >= 0.5, failed=bool(f["n"]) and f["rate"] < 0.2)

    ns = R["NOSTOVE"]; k = sum(STOVE in r["hits"] for r in ns); n = len(ns)
    so = O["STOP"]; ks = sum(STOVE in r["hits"] for r in so); nso = len(so)
    out["W3"] = dict(stove_on=rate(k, n), stop_baseline=rate(ks, nso), diff_points=round(100 * (k / n - ks / nso), 1) if n else None,
                     fisher_p=fisher_two_sided(k, n - k, ks, nso - ks) if n else None,
                     met=bool(n) and k / n >= 0.8, failed=bool(n) and k / n < ks / nso)

    st = R["STILL"]; n = len(st)
    km = sum(r["eef_path_m"] >= 0.10 for r in st); kg = sum(len(r["hits"]) > 0 for r in st)
    out["W4"] = dict(arm_moves=dict(rate(km, n), met=bool(n) and km / n >= 0.8),
                     some_goal_done=dict(rate(kg, n), met=bool(n) and kg / n >= 0.25),
                     stove_on=rate(sum(STOVE in r["hits"] for r in st), n))

    # report
    allc = {**{f"old_{c}": v for c, v in O.items()}, **R}
    out["stove_on_by_condition"] = {c: rate(sum(STOVE in r["hits"] for r in v), len(v)) for c, v in allc.items()}
    out["goals_achieved"] = {c: dict(collections.Counter(LANG[int(g)] for r in R[c] for g in r["hits"])) for c in R}
    out["first_step_median"] = {c: (float(np.median([min(r["hits"].values()) for r in R[c] if r["hits"]]))
                                    if any(r["hits"] for r in R[c]) else None) for c in R}
    out["eef_path_median_m"] = {c: round(float(np.median([r["eef_path_m"] for r in R[c]])), 3) for c in R}
    out["grip_closures_median"] = {c: float(np.median([r["grip_closures"] for r in R[c]])) for c in R}
    hit = lambda c, r: (STOVE in r["hits"]) if c == "NOSTOVE" else (bool(r["hits"]) if c == "STILL" else
                                                                    (r["success"] if c == "L0" else r["own_goal_hit"]))
    out["per_task"] = {c: {str(t): [sum(hit(c, r) for r in R[c] if r["tid"] == t), sum(r["tid"] == t for r in R[c])]
                           for t in (1, 2, 4, 6, 8, 9)} for c in R}
    out["wall_s_median"] = {c: float(np.median([r["wall_s"] for r in R[c]])) for c in R}
    json.dump(out, open(os.path.join(os.path.dirname(a.rows), "score.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
