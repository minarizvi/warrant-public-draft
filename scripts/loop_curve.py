"""Loop curve: fit the residual law and derive a latency budget per re-plan interval.

Inputs are shift-test outputs (scripts/shift_test.py) tagged with the re-plan interval they were run at. For every
command-delay condition (obs_latency 0, act_delay d > 0) the point is (stale share d/R, median residual mm on
scenes where both nominal and delayed succeed, success drop in points, flips). The fit is residual = slope * (d/R)
through the origin (an intercept fit is reported beside it). The grasp margin is bracketed by the largest residual
whose success drop is within --tol points of nominal and the smallest residual whose drop exceeds it. The budget
for a re-plan interval R is the largest delay d with slope * d/R below the lower margin bound, in steps and ms.

  python scripts/loop_curve.py --point 50:results/smolvla_budget/shift.json 25:results/smolvla_replan25_d2/shift.json \
      10:results/smolvla_replan10_d2/shift.json --out results/smolvla_loop_curve.json
"""
import argparse
import json

import numpy as np

STEP_MS = 50


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--point", nargs="+", required=True, help="R:path/to/shift.json (several files may share an R)")
    ap.add_argument("--tol", type=float, default=10.0, help="success drop (points) that counts as 'within margin'")
    ap.add_argument("--replans", type=int, nargs="+", default=[5, 10, 25, 50])
    ap.add_argument("--policy", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    pts = []
    for spec in a.point:
        R, path = spec.split(":", 1); R = int(R)
        S = json.load(open(path))
        rows = S["rows"]
        nom = {}
        for r in rows:
            nom[(r["task"], r["init"])] = r["nominal_ok"]
        p_nom = float(np.mean(list(nom.values())))
        for d in sorted({r["act_delay"] for r in rows if r["obs_latency"] == 0 and r["act_delay"] > 0}):
            rr = [r for r in rows if r["obs_latency"] == 0 and r["act_delay"] == d]
            both = [r["resid_mm"] for r in rr if r["nominal_ok"] and r["ok"]]
            if not both:
                continue
            pts.append(dict(replan=R, delay_steps=d, delay_ms=d * STEP_MS, stale_pct=round(100.0 * d / R, 2),
                            n=len(rr), nominal_success=round(p_nom, 3), success=round(float(np.mean([r["ok"] for r in rr])), 3),
                            drop_points=round(100 * (p_nom - float(np.mean([r["ok"] for r in rr]))), 1),
                            flips=sum(r["flip"] for r in rr), resid_mm=round(float(np.median(both)), 1),
                            resid_p90_mm=round(float(np.percentile(both, 90)), 1), source=path))
    pts.sort(key=lambda p: p["stale_pct"])
    x = np.array([p["stale_pct"] for p in pts]); y = np.array([p["resid_mm"] for p in pts])
    slope0 = float((x * y).sum() / (x * x).sum())                       # through the origin
    A = np.vstack([x, np.ones_like(x)]).T
    (slope1, icpt), *_ = np.linalg.lstsq(A, y, rcond=None)
    pred0 = slope0 * x
    r2 = float(1 - ((y - pred0) ** 2).sum() / ((y - y.mean()) ** 2).sum()) if len(pts) > 1 else None
    # robust bracket (success at n=24 is noisy and need not be monotone in the residual):
    # lo = largest residual below which EVERY point is within tol; hi = smallest residual above which EVERY point is beyond
    res_sorted = sorted(pts, key=lambda p: p["resid_mm"])
    margin_lo = None
    for p in res_sorted:
        if p["drop_points"] <= a.tol:
            margin_lo = p["resid_mm"]
        else:
            break
    margin_hi = None
    for p in reversed(res_sorted):
        if p["drop_points"] > a.tol:
            margin_hi = p["resid_mm"]
        else:
            break
    budget = {}
    for R in a.replans:
        if margin_lo is None:
            budget[R] = dict(steps=None, ms=None); continue
        stale_max = min(margin_lo / slope0, float(max(x)))               # percent; never beyond the measured stale range
        d = stale_max * R / 100.0
        budget[R] = dict(stale_pct_max=round(stale_max, 1), delay_steps=round(d, 2), delay_ms=round(d * STEP_MS),
                         whole_steps=int(np.floor(d + 1e-9)), whole_steps_ms=int(np.floor(d + 1e-9)) * STEP_MS,
                         measured=any(p["replan"] == R for p in pts),
                         extrapolated=bool(margin_lo / slope0 > max(x) + 1e-9),   # capped to the measured range above
                         crosses_chunk=bool(d >= R))             # a delay longer than the re-plan interval is another regime
    out = dict(policy=a.policy, points=pts, fit=dict(slope_mm_per_pct_stale=round(slope0, 3), r2_through_origin=r2,
                                                      slope_with_intercept=round(float(slope1), 3), intercept_mm=round(float(icpt), 2),
                                                      n_points=len(pts)),
               margin_mm=dict(lo=margin_lo, hi=margin_hi, tol_points=a.tol,
                              note="lo: every point with a smaller residual is within tol of nominal success; hi: every point with a larger residual is beyond it; the collapse lies between"),
               budget_by_replan=budget, step_ms=STEP_MS,
               law="median end-effector residual from the nominal path grows linearly with the share of executed actions "
                   "planned from a stale state (delay / re-plan interval); success collapses once the residual exceeds the "
                   "grasp margin. The budget is derived: delay_max = margin_lo / slope * R.")
    json.dump(out, open(a.out, "w"), indent=1)
    print(f"slope {slope0:.2f} mm per % stale (r2 {r2}); intercept fit {slope1:.2f} x + {icpt:.1f}")
    print(f"margin band {margin_lo}–{margin_hi} mm (tol {a.tol} points)")
    for p in pts:
        print(f"  R={p['replan']:>2} d={p['delay_ms']:>3} ms stale {p['stale_pct']:>5}%  resid {p['resid_mm']:>5} mm  drop {p['drop_points']:>5}  flips {p['flips']}")
    for R, b in budget.items():
        print(f"  budget R={R:>2}: {b.get('delay_ms')} ms (derived; {b.get('whole_steps_ms')} ms in whole steps)"
              + ("" if b.get("measured") else "  [not measured at this R]")
              + ("  [stale share beyond the measured range]" if b.get("extrapolated") else "")
              + ("  [delay exceeds the re-plan interval: untested regime]" if b.get("crosses_chunk") else ""))


if __name__ == "__main__":
    main()
