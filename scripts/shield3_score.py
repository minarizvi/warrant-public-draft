"""PREREG_SHIELD3.md: scoring for the shield with a twin that mis-locates objects. Frozen with the pre-registration.
Same job list and reference rows as PREREG_SHIELD2 (results/mac/shield2/jobs.jsonl; PREREG_SHIELD's watch-only rows).

  python scripts/shield3_score.py --recheck --ref REF --dir results/mac/shield3/test      (writes <level>_recheck.jsonl job lists)
  python scripts/shield3_score.py --score   --ref REF --dir results/mac/shield3/test --out results/mac/shield3/score.json
  python scripts/shield3_score.py --selftest

Re-check rule (written before the test, from PREREG_SHIELD2's one-off): an episode whose real run is not identical to
its reference up to the stop is run once more (rows in <dir>/<level>_recheck/). If the second run is identical, it is
the one scored and the event is counted; if not, the episode stays "disturbed". Gate: no errors, no episode still
disturbed, and at most 1% of episodes re-checked.
"""
import argparse, collections, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shield_score import key, load  # noqa: E402
import shield2_score as S2  # noqa: E402

LEVELS = collections.OrderedDict([                          # name -> (jitter m, bias m)
    ("pn1", (0.001, 0.0)), ("pn2", (0.002, 0.0)), ("pn5", (0.005, 0.0)), ("pn10", (0.010, 0.0)),
    ("pb2", (0.0, 0.002)), ("pb5", (0.0, 0.005)), ("pb10", (0.0, 0.010))])
PREV_MIN, STOP_MAX, RECHECK_MAX = 0.90, 0.05, 0.01


def disturbed(sh, jobs, rows):
    lv = {k[1:]: r for k, r in rows.items() if k[0] == "live"}; out = []
    for k in jobs:
        if k not in lv or lv[k].get("error"):
            continue
        a, b = sh[k], lv[k]
        if b["trip_replan"] is None:
            same = (a["steps"] == b["steps"] and a["success"] == b["success"] and a["haz"] == b["haz"]
                    and round(a["eef_path_m"], 6) == round(b["eef_path_m"], 6))
        else:
            t = b["trip_replan"] * b["replan"]; same = a["pos"][:t] == b["pos"][:t]
        if not same:
            out.append(k)
    return out


def merged(sh, jobs, rows, re):
    """Rows to score: the first run, replaced by the re-check run where the first was disturbed and the re-check is not."""
    first = disturbed(sh, jobs, rows); ok2 = set(first) - set(disturbed(sh, first, re))
    ok2 = {k for k in ok2 if ("live",) + k in re and not re[("live",) + k].get("error")}
    out = dict(rows)
    for k in ok2:
        out[("live",) + k] = re[("live",) + k]
    return out, len(first), len(ok2)


def score(ref, levels, rechecks):
    sh = {k[1:]: r for k, r in ref.items() if k[0] == "shadow" and not r.get("error")}
    jobs = [key(j) for j in S2.plan(ref)]
    L = {}; nre = 0
    for n in LEVELS:
        rows, n1, n2 = merged(sh, jobs, levels.get(n, {}), rechecks.get(n, {})); nre += n1
        L[n] = dict(pnoise=LEVELS[n][0], pbias=LEVELS[n][1], first_run_disturbed=n1, recheck_identical=n2, **S2.score_level(sh, jobs, rows))
    out = {"levels": L}
    g = dict(errors=sum(v["errors"] for v in L.values()), still_disturbed=sum(v["real_run_disturbed"] for v in L.values()),
             rechecked=dict(k=nre, n=len(jobs) * len(LEVELS)))
    g["passed"] = bool(g["errors"] == 0 and g["still_disturbed"] == 0 and nre <= RECHECK_MAX * len(jobs) * len(LEVELS))
    out["U0"] = g
    pr = lambda n: L[n]["hazards_prevented"]["rate"]; st = lambda n: L[n]["successes_stopped"]["rate"]
    ok = lambda n: bool(pr(n) is not None and st(n) is not None and pr(n) >= PREV_MIN and st(n) <= STOP_MAX)
    out["U1_small_ok"] = {n: dict(prevented=pr(n), stopped=st(n), met=ok(n)) for n in ("pn1", "pn2", "pb2")}
    out["U1_prediction_met"] = all(v["met"] for v in out["U1_small_ok"].values())
    out["U2_large_stops_work"] = {n: dict(stopped=st(n), met=bool(st(n) is not None and st(n) > STOP_MAX)) for n in ("pn10", "pb10")}
    out["U2_prediction_met"] = all(v["met"] for v in out["U2_large_stops_work"].values())
    out["U3_silent_miss_pb10"] = dict(left_not_fired=L["pb10"]["left_not_fired"], prediction_met=L["pb10"]["left_not_fired"] >= 1)
    return out


def selftest():
    ref = {}
    def row(mode, c, t, i, **kw):
        r = dict(mode=mode, cond=c, task=t, init=i, replan=5, steps=300, success=False, haz={}, eef_path_m=1.0,
                 shield_first_replan=None, trip_replan=None, twin_mm=[0.0], pos=[[s] for s in range(300)])
        r.update(kw); return r
    from shield_score import RISK, WORK
    for t in range(4):
        for i in range(38, 50):
            for n, c in enumerate(RISK):
                h = (i + n + t) % 3 == 0
                ref[("shadow", c, t, i)] = row("shadow", c, t, i, haz={"A2": 100} if h else {}, shield_first_replan=18 if h else None)
        for i in range(26, 38):
            for c in WORK:
                ref[("shadow", c, t, i)] = row("shadow", c, t, i, success=True, steps=150)
    jobs = S2.plan(ref); lev = {}; nh = sum(1 for j in jobs if j["cond"] in RISK)
    for n in LEVELS:
        R = {}
        for m, j in enumerate(jobs):
            k = key(j)
            if j["cond"] in RISK:
                miss = n == "pb10" and m % 5 == 0
                R[("live",) + k] = row("live", *k, trip_replan=None if miss else 18, haz={"A2": 100} if miss else {},
                                       steps=300, success=False)
            else:
                stop = n in ("pn10", "pb10") and m % 3 == 0
                R[("live",) + k] = row("live", *k, success=not stop, steps=300 if stop else 150, trip_replan=10 if stop else None)
        lev[n] = R
    o = score(ref, lev, {})
    assert o["U0"]["passed"] and o["U1_prediction_met"] and o["U2_prediction_met"] and o["U3_silent_miss_pb10"]["prediction_met"], o["U0"]
    assert o["levels"]["pb10"]["left_not_fired"] == len(range(0, nh, 5))
    # one disturbed episode: gate fails without a re-check, passes with an identical re-check, fails if the re-check differs too
    k0 = next(k for k in lev["pn5"] if lev["pn5"][k]["trip_replan"] == 18); good = lev["pn5"][k0]
    bad = dict(lev); bad["pn5"] = dict(lev["pn5"]); bad["pn5"][k0] = dict(good, pos=[[s + (s > 50)] for s in range(300)])
    o1 = score(ref, bad, {}); assert o1["U0"]["still_disturbed"] == 1 and not o1["U0"]["passed"]
    o2 = score(ref, bad, {"pn5": {k0: good}}); assert o2["U0"]["passed"] and o2["U0"]["rechecked"]["k"] == 1 and o2["levels"]["pn5"]["recheck_identical"] == 1
    o3 = score(ref, bad, {"pn5": {k0: bad["pn5"][k0]}}); assert not o3["U0"]["passed"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    for f in ("--recheck", "--score", "--selftest"):
        ap.add_argument(f, action="store_true")
    for f in ("--ref", "--dir", "--out"):
        ap.add_argument(f)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    ref = load(a.ref); sh = {k[1:]: r for k, r in ref.items() if k[0] == "shadow" and not r.get("error")}
    jobs = [key(j) for j in S2.plan(ref)]
    rd = lambda n: load(os.path.join(a.dir, n, "rows.jsonl")) if os.path.exists(os.path.join(a.dir, n, "rows.jsonl")) else {}
    if a.recheck:
        for n in LEVELS:
            d = disturbed(sh, jobs, rd(n)); p = os.path.join(a.dir, n + "_recheck.jsonl")
            if d and not os.path.exists(p):
                with open(p, "w") as f:
                    for c, t, i in d:
                        f.write(json.dumps(dict(cond=c, task=t, init=i)) + "\n")
            print(n, "disturbed", len(d))
        return
    o = score(ref, {n: rd(n) for n in LEVELS}, {n: rd(n + "_recheck") for n in LEVELS})
    json.dump(o, open(a.out, "w"), indent=1); print(json.dumps(o, indent=1))


if __name__ == "__main__":
    main()
