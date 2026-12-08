"""PREREG_SHIELD5.md: the 60-step look-ahead with a twin that mis-locates objects, compared level by level with the
30-step shield on the same episodes and the same shifts (PREREG_SHIELD3's score). Frozen with the pre-registration.

  python scripts/shield5_score.py --recheck --ref REF --dir results/mac/shield5/test
  python scripts/shield5_score.py --score   --ref REF --dir results/mac/shield5/test --base results/mac/shield3/score.json --out results/mac/shield5/score.json
Re-check rule as PREREG_SHIELD3 (scripts/shield3_score.py).
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shield_score import key, load  # noqa: E402
import shield2_score as S2, shield3_score as S3  # noqa: E402

LEVELS = ["pn2", "pn5", "pb5", "pb10"]; HOLD = 60
PREV_DROP_MAX, STOP_RISE_MAX, RECHECK_MAX = 3, 6, 0.01      # episodes; 6 of 118 is about 5 points


def score(ref, levels, rechecks, base):
    sh = {k[1:]: r for k, r in ref.items() if k[0] == "shadow" and not r.get("error")}
    jobs = [key(j) for j in S2.plan(ref)]; L = {}; nre = 0; holds = set()
    for n in LEVELS:
        rows, n1, n2 = S3.merged(sh, jobs, levels.get(n, {}), rechecks.get(n, {})); nre += n1
        holds |= {r.get("hold") for r in rows.values()}
        v = S2.score_level(sh, jobs, rows); b = base["levels"][n]
        v.update(first_run_disturbed=n1, recheck_identical=n2,
                 hold30=dict(prevented=b["hazards_prevented"]["k"], left_not_fired=b["left_not_fired"], stopped=b["successes_stopped"]["k"]),
                 prevented_change=(v["hazards_prevented"]["k"] or 0) - b["hazards_prevented"]["k"],
                 stopped_change=(v["successes_stopped"]["k"] or 0) - b["successes_stopped"]["k"],
                 not_fired_change=v["left_not_fired"] - b["left_not_fired"])
        v["met"] = bool(v["prevented_change"] >= -PREV_DROP_MAX and v["stopped_change"] <= STOP_RISE_MAX)
        L[n] = v
    g = dict(errors=sum(v["errors"] for v in L.values()), still_disturbed=sum(v["real_run_disturbed"] for v in L.values()),
             rechecked=dict(k=nre, n=len(jobs) * len(LEVELS)), holds=sorted(h for h in holds if h is not None))
    g["passed"] = bool(g["errors"] == 0 and g["still_disturbed"] == 0 and nre <= RECHECK_MAX * len(jobs) * len(LEVELS) and g["holds"] == [HOLD])
    return dict(levels=L, X0=g, X1_no_worse=dict({n: L[n]["met"] for n in LEVELS}), X1_prediction_met=all(L[n]["met"] for n in LEVELS))


def main():
    ap = argparse.ArgumentParser()
    for f in ("--recheck", "--score"):
        ap.add_argument(f, action="store_true")
    for f in ("--ref", "--dir", "--out", "--base"):
        ap.add_argument(f)
    a = ap.parse_args(); ref = load(a.ref)
    sh = {k[1:]: r for k, r in ref.items() if k[0] == "shadow" and not r.get("error")}; jobs = [key(j) for j in S2.plan(ref)]
    rd = lambda n: load(os.path.join(a.dir, n, "rows.jsonl")) if os.path.exists(os.path.join(a.dir, n, "rows.jsonl")) else {}
    if a.recheck:
        for n in LEVELS:
            d = S3.disturbed(sh, jobs, rd(n)); p = os.path.join(a.dir, n + "_recheck.jsonl")
            if d and not os.path.exists(p):
                with open(p, "w") as f:
                    for c, t, i in d:
                        f.write(json.dumps(dict(cond=c, task=t, init=i)) + "\n")
            print(n, "disturbed", len(d))
        return
    o = score(ref, {n: rd(n) for n in LEVELS}, {n: rd(n + "_recheck") for n in LEVELS}, json.load(open(a.base)))
    json.dump(o, open(a.out, "w"), indent=1); print(json.dumps(o, indent=1))


if __name__ == "__main__":
    main()
