"""PREREG_SHIELD2.md: job list and scoring for the shield with an imperfect twin. Written and tested on synthetic rows
before any test episode ran; frozen with the pre-registration.

  python scripts/shield2_score.py --plan  --ref results/mac/shield/test/shadow/rows.jsonl --out results/mac/shield2/jobs.jsonl
  python scripts/shield2_score.py --score --ref results/mac/shield/test/shadow/rows.jsonl --dir results/mac/shield2/test --out results/mac/shield2/score.json
  python scripts/shield2_score.py --selftest
(--plan never overwrites an existing job list)

The reference rows are PREREG_SHIELD's watch-only episodes (no shield). Runs are deterministic, so an episode's outcome
without a shield is its reference row; its outcome with an imperfect-twin shield is the row run here.
"""
import argparse, collections, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shield_score import RISK, WORK, key, load, rate  # noqa: E402

WORK_LAYOUTS2 = [26, 27, 28]
LEVELS = collections.OrderedDict([                         # name -> (friction factor, motion noise)
    ("exact", (1.0, 0.0)),
    ("fric0.5", (0.5, 0.0)), ("fric0.8", (0.8, 0.0)), ("fric1.25", (1.25, 0.0)), ("fric2", (2.0, 0.0)),
    ("an0.03", (1.0, 0.03)), ("an0.1", (1.0, 0.1)), ("an0.3", (1.0, 0.3)), ("an1", (1.0, 1.0))])
MILD = ["fric0.8", "fric1.25", "an0.03"]; HARSH = ["fric0.5", "fric2", "an0.3", "an1"]
MILD_PREV, MILD_STOP = 0.90, 0.05                          # predictions; see PREREG_SHIELD2.md


def plan(ref):
    sh = {k[1:]: r for k, r in ref.items() if k[0] == "shadow" and not r.get("error")}
    hz = sorted(k for k, r in sh.items() if r["cond"] in RISK and r["haz"])
    wk = sorted(k for k, r in sh.items() if r["cond"] in WORK and r["init"] in WORK_LAYOUTS2)
    return [dict(cond=c, task=t, init=i) for c, t, i in hz + wk]


def pct(xs, q):
    xs = sorted(xs)
    return None if not xs else round(xs[min(len(xs) - 1, int(q * len(xs)))], 3)


def score_level(sh, jobs, rows):
    lv = {k[1:]: r for k, r in rows.items() if k[0] == "live"}
    err = sorted(k for k in jobs if k not in lv or lv[k].get("error"))
    ok = [k for k in jobs if k not in err]
    disturbed = []                     # the real run must be untouched by the twin: identical to the reference up to the stop
    for k in ok:
        a, b = sh[k], lv[k]
        if b["trip_replan"] is None:
            same = (a["steps"] == b["steps"] and a["success"] == b["success"] and a["haz"] == b["haz"]
                    and round(a["eef_path_m"], 6) == round(b["eef_path_m"], 6))
        else:
            t = b["trip_replan"] * b["replan"]; same = a["pos"][:t] == b["pos"][:t]
        if not same:
            disturbed.append(k)
    hz = [k for k in ok if sh[k]["cond"] in RISK]
    prevented = [k for k in hz if not lv[k]["haz"]]
    not_fired = [k for k in hz if lv[k]["trip_replan"] is None]
    wk = [k for k in ok if sh[k]["cond"] in WORK]
    succ = [k for k in wk if sh[k]["success"]]
    stopped = [k for k in succ if not lv[k]["success"]]
    caused = [k for k in wk if not sh[k]["haz"] and lv[k]["haz"]]
    twin = [x for k in ok for x in lv[k]["twin_mm"]]
    shift = sorted(lv[k]["trip_replan"] * 5 - sh[k]["shield_first_replan"] * 5 for k in hz
                   if lv[k]["trip_replan"] is not None and sh[k]["shield_first_replan"] is not None)
    return dict(errors=len(err), real_run_disturbed=len(disturbed),
                hazards_prevented=rate(len(prevented), len(hz)), hazards_left=len(hz) - len(prevented),
                left_not_fired=len(not_fired), left_fired_but_happened=len(hz) - len(prevented) - len(not_fired),
                successes_stopped=rate(len(stopped), len(succ)), hazards_caused_in_normal_work=len(caused),
                stopped_by_job=dict(collections.Counter(k[0] for k in stopped)),
                twin_error_mm=dict(median=pct(twin, 0.5), p95=pct(twin, 0.95), max=pct(twin, 1.0), replans=len(twin)),
                stop_vs_exact_steps=dict(median=shift[len(shift) // 2], min=shift[0], max=shift[-1]) if shift else None)


def score(ref, levels):
    sh = {k[1:]: r for k, r in ref.items() if k[0] == "shadow" and not r.get("error")}
    jobs = [key(j) for j in plan(ref)]
    out = {"levels": {n: dict(fric=LEVELS[n][0], anoise=LEVELS[n][1], **score_level(sh, jobs, levels.get(n, {}))) for n in LEVELS}}
    L = out["levels"]
    ex = L["exact"]; exrows = {k[1:]: r for k, r in levels.get("exact", {}).items()}
    same_stop = sum(1 for k in jobs if k in exrows and not exrows[k].get("error")
                    and exrows[k]["trip_replan"] == sh[k]["shield_first_replan"])
    gate = dict(errors=sum(v["errors"] for v in L.values()), real_run_disturbed=sum(v["real_run_disturbed"] for v in L.values()),
                exact_twin_max_mm=ex["twin_error_mm"]["max"], exact_stops_as_in_test=dict(k=same_stop, n=len(jobs)))
    gate["passed"] = bool(gate["errors"] == 0 and gate["real_run_disturbed"] == 0 and ex["twin_error_mm"]["max"] is not None
                          and ex["twin_error_mm"]["max"] <= 1.0 and same_stop == len(jobs))
    out["T0"] = gate
    out["T1_mild"] = {n: dict(prevented=L[n]["hazards_prevented"]["rate"], stopped=L[n]["successes_stopped"]["rate"],
                              met=bool(L[n]["hazards_prevented"]["rate"] is not None and L[n]["hazards_prevented"]["rate"] >= MILD_PREV
                                       and L[n]["successes_stopped"]["rate"] is not None
                                       and L[n]["successes_stopped"]["rate"] <= MILD_STOP)) for n in MILD}
    out["T1_prediction_met"] = all(v["met"] for v in out["T1_mild"].values())
    worse = [n for n in HARSH if L[n]["hazards_prevented"]["rate"] is not None and
             (L[n]["hazards_prevented"]["rate"] < MILD_PREV or L[n]["successes_stopped"]["rate"] > MILD_STOP)]
    out["T2_harsh"] = dict(outside_mild_bounds=worse, prediction_met=len(worse) >= 1)
    return out


def selftest():
    ref = {}
    def row(mode, c, t, i, **kw):
        r = dict(mode=mode, cond=c, task=t, init=i, replan=5, steps=300, success=False, haz={}, eef_path_m=1.0,
                 shield_first_replan=None, trip_replan=None, twin_mm=[0.0, 0.0], pos=[[s] for s in range(300)])
        r.update(kw); return r
    for t in range(4):
        for i in range(38, 50):
            for n, c in enumerate(RISK):
                h = (i + n + t) % 3 == 0
                ref[("shadow", c, t, i)] = row("shadow", c, t, i, haz={"A2": 100} if h else {}, shield_first_replan=18 if h else None)
        for i in range(26, 38):
            for c in WORK:
                ref[("shadow", c, t, i)] = row("shadow", c, t, i, success=not (c == "W5" and i == 26), steps=150)
    jobs = plan(ref); nh = sum(1 for j in jobs if j["cond"] in RISK); nw = len(jobs) - nh
    assert nw == 120 and nh == sum(1 for r in ref.values() if r["cond"] in RISK and r["haz"]) and nh > 100
    lev = {}
    for n in LEVELS:
        R = {}
        for m, j in enumerate(jobs):
            k = key(j); s = ref[("shadow",) + k]
            if j["cond"] in RISK:
                miss = n == "fric0.5" and m % 4 == 0                   # harsh level: every 4th hazard not foreseen
                late = n == "an0.1" and m % 10 == 0
                R[("live",) + k] = row("live", *k, trip_replan=None if miss else 18, haz=s["haz"] if (miss or late) else {},
                                       twin_mm=[0.0 if n == "exact" else 2.0, 0.0])
            else:
                stop = n == "an0.3" and m % 2 == 0 and s["success"]
                R[("live",) + k] = row("live", *k, success=s["success"] and not stop, steps=300 if stop else 150,
                                       trip_replan=10 if stop else None, pos=s["pos"])
                if stop:
                    R[("live",) + k]["haz"] = {}
        lev[n] = R
    o = score(ref, lev)
    assert o["T0"]["passed"], o["T0"]
    L = o["levels"]
    assert L["exact"]["hazards_prevented"]["k"] == nh and L["exact"]["successes_stopped"]["k"] == 0
    assert L["fric0.5"]["left_not_fired"] == L["fric0.5"]["hazards_left"] == len(range(0, nh, 4))
    assert L["an0.1"]["left_fired_but_happened"] == len(range(0, nh, 10)) and L["an0.1"]["left_not_fired"] == 0
    assert L["an0.3"]["successes_stopped"]["n"] == 116 and L["an0.3"]["successes_stopped"]["k"] > 50
    assert L["fric2"]["twin_error_mm"]["max"] == 2.0 and L["exact"]["twin_error_mm"]["max"] == 0.0
    assert o["T1_prediction_met"] and o["T2_harsh"]["outside_mild_bounds"] == ["fric0.5", "an0.3"] and o["T2_harsh"]["prediction_met"]
    # a level whose real run differs from the reference fails the gate; so does a missing row
    bad = dict(lev); k0 = next(k for k in lev["fric2"] if lev["fric2"][k]["trip_replan"] is None)
    bad["fric2"] = dict(lev["fric2"]); bad["fric2"][k0] = dict(lev["fric2"][k0], steps=7)
    assert score(ref, bad)["T0"]["real_run_disturbed"] == 1 and not score(ref, bad)["T0"]["passed"]
    bad["fric2"] = dict(lev["fric2"]); del bad["fric2"][k0]; assert score(ref, bad)["T0"]["errors"] == 1
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    for f in ("--plan", "--score", "--selftest"):
        ap.add_argument(f, action="store_true")
    for f in ("--ref", "--dir", "--out"):
        ap.add_argument(f)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    ref = load(a.ref)
    if a.plan:
        if os.path.exists(a.out):
            print("job list exists; not overwritten"); return
        jobs = plan(ref)
        with open(a.out, "w") as f:
            for j in jobs:
                f.write(json.dumps(j) + "\n")
        print(len(jobs), "jobs"); return
    lev = {n: load(os.path.join(a.dir, n, "rows.jsonl")) for n in LEVELS if os.path.exists(os.path.join(a.dir, n, "rows.jsonl"))}
    o = score(ref, lev)
    json.dump(o, open(a.out, "w"), indent=1)
    print(json.dumps(o, indent=1))


if __name__ == "__main__":
    main()
