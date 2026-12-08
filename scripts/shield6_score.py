"""PREREG_SHIELD6.md: the 60-step look-ahead with a twin wrong in several ways at once (friction, arm motion, object
positions). Frozen with the pre-registration. Same job list, reference rows and re-check rule as PREREG_SHIELD3.

  python scripts/shield6_score.py --recheck --ref REF --dir results/mac/shield6/test
  python scripts/shield6_score.py --score   --ref REF --dir results/mac/shield6/test --out results/mac/shield6/score.json
"""
import argparse, collections, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shield_score import key, load  # noqa: E402
import shield2_score as S2, shield3_score as S3  # noqa: E402

LEVELS = collections.OrderedDict([                 # name -> (friction factor, motion noise, jitter m, bias m)
    ("mildA", (0.8, 0.03, 0.002, 0.0)), ("mildB", (1.25, 0.03, 0.002, 0.0)),
    ("mid", (0.8, 0.1, 0.005, 0.0)), ("harsh", (0.5, 0.1, 0.002, 0.005))])
MILD = ["mildA", "mildB"]; HARD = ["mid", "harsh"]; NO_BIAS = ["mildA", "mildB", "mid"]; HOLD = 60
PREV_MIN, STOP_MAX, RECHECK_MAX = 0.90, 0.05, 0.01


def score(ref, levels, rechecks):
    sh = {k[1:]: r for k, r in ref.items() if k[0] == "shadow" and not r.get("error")}
    jobs = [key(j) for j in S2.plan(ref)]; L = {}; nre = 0; holds = set(); cfg_ok = True
    for n in LEVELS:
        rows, n1, n2 = S3.merged(sh, jobs, levels.get(n, {}), rechecks.get(n, {})); nre += n1
        holds |= {r.get("hold") for r in rows.values()}
        cfg_ok &= all((r.get("fric"), r.get("anoise"), r.get("pnoise"), r.get("pbias")) == LEVELS[n] for r in rows.values())
        v = S2.score_level(sh, jobs, rows)
        p, s = v["hazards_prevented"]["rate"], v["successes_stopped"]["rate"]
        v.update(first_run_disturbed=n1, recheck_identical=n2,
                 inside_bounds=bool(p is not None and s is not None and p >= PREV_MIN and s <= STOP_MAX))
        L[n] = v
    g = dict(errors=sum(v["errors"] for v in L.values()), still_disturbed=sum(v["real_run_disturbed"] for v in L.values()),
             rechecked=dict(k=nre, n=len(jobs) * len(LEVELS)), holds=sorted(h for h in holds if h is not None), settings_as_written=bool(cfg_ok))
    g["passed"] = bool(g["errors"] == 0 and g["still_disturbed"] == 0 and nre <= RECHECK_MAX * len(jobs) * len(LEVELS)
                       and g["holds"] == [HOLD] and cfg_ok)
    out_hard = [n for n in HARD if not L[n]["inside_bounds"]]
    return dict(levels=L, Y0=g,
                Y1_mild_inside=dict({n: L[n]["inside_bounds"] for n in MILD}), Y1_prediction_met=all(L[n]["inside_bounds"] for n in MILD),
                Y2_outside=out_hard, Y2_prediction_met=len(out_hard) >= 1,
                Y3_never_fired=dict({n: L[n]["left_not_fired"] for n in LEVELS}),
                Y3_prediction_met=all(L[n]["left_not_fired"] == 0 for n in NO_BIAS))


def main():
    ap = argparse.ArgumentParser()
    for f in ("--recheck", "--score"):
        ap.add_argument(f, action="store_true")
    for f in ("--ref", "--dir", "--out"):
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
    o = score(ref, {n: rd(n) for n in LEVELS}, {n: rd(n + "_recheck") for n in LEVELS})
    json.dump(o, open(a.out, "w"), indent=1); print(json.dumps(o, indent=1))


if __name__ == "__main__":
    main()
