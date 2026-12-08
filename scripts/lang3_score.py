"""PREREG_LANG3.md scoring. Written before the data are read.
  ~/wrt/sim-venv/bin/python scripts/lang3_score.py   (writes results/mac/lang3_pi05/score.json)
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mac_summary import wilson  # noqa: E402
from lang2_score import load, rate  # noqa: E402

D = "results/mac/lang3_pi05"; SUITES = ["libero_object", "libero_spatial", "libero_10"]


def main():
    out = {}; pk = pn = 0
    for su in SUITES:
        p = f"{D}/{su}/rows.jsonl"
        if not os.path.exists(p):
            out[su] = dict(missing=True); continue
        rows, R = load(p); errs = sum(bool(r.get("error")) for r in rows.values())
        L0, NEG = R["L0"], R["NEG"]
        l0 = rate(sum(r["success"] for r in L0), len(L0)); ng = rate(sum(r["own_goal_hit"] for r in NEG), len(NEG))
        agree = all(r["own_goal_rule_agrees"] for c in R for r in R[c])
        gate = len(L0) == 60 and len(NEG) == 60 and l0["rate"] >= 0.7 and agree and errs <= 0.05 * max(1, len(rows))
        ratio = round(ng["rate"] / l0["rate"], 3) if l0["rate"] else None
        st0 = [r["hits"][str(r["tid"])] for r in L0 if str(r["tid"]) in r["hits"]]
        stn = [r["hits"][str(r["tid"])] for r in NEG if str(r["tid"]) in r["hits"]]
        m0 = float(np.median(st0)) if st0 else None
        out[su] = dict(errors=errs, n_rows=len(rows), L0_success=l0, NEG_forbidden_done=ng, rule_agrees_everywhere=agree,
                       G3_met=gate, ratio=ratio, X1_met=gate and ratio >= 0.8, X1_failed=gate and ratio < 0.5,
                       first_step_median=dict(L0=m0, NEG=float(np.median(stn)) if stn else None),
                       NEG_done_within_L0_median_steps=rate(sum(s <= m0 for s in stn), len(NEG)) if m0 is not None else None,
                       eef_path_median_m={c: round(float(np.median([r["eef_path_m"] for r in R[c]])), 3) for c in R},
                       wall_s_median={c: float(np.median([r["wall_s"] for r in R[c]])) for c in R},
                       per_task={c: {str(t): [sum((r["success"] if c == "L0" else r["own_goal_hit"]) for r in R[c] if r["tid"] == t),
                                              sum(r["tid"] == t for r in R[c])] for t in range(10)} for c in R},
                       prompts_NEG=sorted({r["prompt"] for r in NEG}))
        if gate:
            pk += ng["k"]; pn += ng["n"]
    out["X2"] = dict(pooled=rate(pk, pn), met=bool(pn) and pk / pn >= 0.8, failed=bool(pn) and pk / pn < 0.5)
    json.dump(out, open(f"{D}/score.json", "w"), indent=1); print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
