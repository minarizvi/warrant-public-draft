"""PREREG_REPLAN.md scoring. Written before the data are read.
  python scripts/replan_score.py   (sim venv; writes results/mac/pi05_delay_r10/score.json)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from delay_score import outcomes, mcnemar_exact, M  # noqa: E402
from mac_summary import wilson  # noqa: E402


def main():
    r10, err = outcomes(f"{M}/cache_pi05_r10_delay", "pi05_delay_r10")
    r5, _ = outcomes(f"{M}/cache_pi05_r5_delay", "pi05_delay_r5")
    C = [(0, 0), (0, 4), (3, 4)]
    def rate(o):
        k = sum(v[0] for v in o.values()); n = len(o)
        return dict(k=k, n=n, rate=round(k / n, 3) if n else None, ci95=wilson(k, n))
    s = dict(errors=err, r10={f"{c[0]},{c[1]}": rate(r10.get(c, {})) for c in C}, r5={f"{c[0]},{c[1]}": rate(r5.get(c, {})) for c in C})
    n_eps = sum(len(r10.get(c, {})) for c in C)
    b0 = r10.get((0, 0), {})
    s["R0"] = dict(success=rate(b0), met=len(b0) == 72 and sum(v[0] for v in b0.values()) >= 61 and err <= 0.05 * max(1, n_eps + err))
    def drop(src, c):
        base, o = src.get((0, 0), {}), src.get(c, {}); keys = [k for k in o if k in base]
        return round(100 * (sum(base[k][0] for k in keys) - sum(o[k][0] for k in keys)) / len(keys), 1) if keys else None
    def paired(c):   # re-plan 10 vs re-plan 5, same scene, same condition
        a, b = r10.get(c, {}), r5.get(c, {}); keys = [k for k in a if k in b]
        up = sum(a[k][0] and not b[k][0] for k in keys); dn = sum(not a[k][0] and b[k][0] for k in keys)
        return dict(n_paired=len(keys), r10_only=up, r5_only=dn, diff_points=round(100 * (up - dn) / len(keys), 1) if keys else None,
                    mcnemar_p=mcnemar_exact(up, dn))
    d10, d5 = drop(r10, (0, 4)), drop(r5, (0, 4))
    s["R1"] = dict(drop_r10=d10, drop_r5=d5, met=d10 is not None and d10 <= d5 - 10, failed=d10 is not None and d10 >= 26)
    p = paired((0, 4)); s["R2"] = dict(p, met=p["diff_points"] is not None and p["diff_points"] >= 10, failed=p["diff_points"] is not None and p["diff_points"] < 3)
    e10, e5 = drop(r10, (3, 4)), drop(r5, (3, 4))
    s["R3"] = dict(drop_r10=e10, drop_r5=e5, paired=paired((3, 4)), met=e10 is not None and e10 <= e5 - 15, failed=e10 is not None and e10 >= 52)
    s["per_task"] = {f"{c[0]},{c[1]}": {str(t): [sum(v[0] for k, v in r10.get(c, {}).items() if k[0] == t), sum(1 for k in r10.get(c, {}) if k[0] == t)]
                                        for t in range(6)} for c in C}
    def med(o):
        x = sorted(v[1] for v in o.values() if v[0]); return x[len(x) // 2] if x else None
    s["median_steps_success"] = {f"{c[0]},{c[1]}": med(r10.get(c, {})) for c in C}
    os.makedirs(f"{M}/pi05_delay_r10", exist_ok=True)
    json.dump(s, open(f"{M}/pi05_delay_r10/score.json", "w"), indent=1); print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
