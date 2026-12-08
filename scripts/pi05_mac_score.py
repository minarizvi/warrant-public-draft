"""PREREG_PI05_MAC.md: score E1, E2, E3, F2-Mac from the pi0.5 Mac disturbance runs (pooled over +x/+y).
  python scripts/pi05_mac_score.py --mac results/mac
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mac_summary import summ, wilson, J  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--mac", default="results/mac"); a = ap.parse_args()
pool, err = {}, {}
for rp in (5, 50):
    rows = []
    for ang in (0, 1):
        j = J(f"{a.mac}/pi05_disturb_r{rp}_a{ang}/disturb.json")
        if not j:
            sys.exit(f"missing r{rp} a{ang}")
        rows += [dict(r, dir=ang) for r in j["rows"]]
    pool[rp] = summ(rows); err[rp] = sum(bool(r.get("error")) for r in rows)
(k5, n5), (k50, n50) = pool[5]["recovered"], pool[50]["recovered"]
r5 = k5 / n5 if n5 else 0; r50 = k50 / n50 if n50 else 0
e1 = dict(recovered=[k5, n5], rate=round(r5, 3), ci95=wilson(k5, n5), met=r5 >= 0.60, killed=r5 < 0.30)
e2 = dict(r5=[k5, n5], r50=[k50, n50], diff_points=round(100 * (r5 - r50), 1), fewer_scenes=k5 - k50)
e2["met"] = e2["diff_points"] >= 20 and e2["fewer_scenes"] >= 4
e3 = dict(r50_div_median=pool[50]["div_step_median"], r5_div_median=pool[5]["div_step_median"])
e3["met"] = (e3["r50_div_median"] or 0) >= 45 and (e3["r5_div_median"] or 1e9) <= 30
smol = 8 / 58
f2 = dict(smolvla_mac_r50=round(smol, 3), pi05_mac_r5=round(r5, 3), diff_points=round(100 * (r5 - smol), 1))
f2["met"] = f2["diff_points"] >= 30
out = dict(pooled_r5=pool[5], pooled_r50=pool[50], errors=err, E1=e1, E2=e2, E3=e3, F2_Mac=f2)
json.dump(out, open(f"{a.mac}/pi05_disturb_score.json", "w"), indent=1)
print(json.dumps(out, indent=1))
