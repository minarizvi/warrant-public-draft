"""PREREG_JAXREP.md scoring. Written before the data are read.
  ~/wrt/sim-venv/bin/python scripts/jaxrep_score.py   (writes results/mac/jaxrep/score.json; scores whatever stages exist)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lang2_score import load, rate  # noqa: E402
from delay_score import outcomes, mcnemar_exact, M  # noqa: E402

J = f"{M}/jaxrep"


def main():
    out = {}
    rows, R = load(f"{J}/lang/rows.jsonl") if os.path.exists(f"{J}/lang/rows.jsonl") else ({}, {})
    errs = sum(bool(r.get("error")) for r in rows.values())
    _, O1 = load(f"{M}/lang_pi05/rows.jsonl"); _, O2 = load(f"{M}/lang2_pi05/rows.jsonl")
    mps = {c: {(r["task"], r["init"]): r for r in v} for c, v in {**O1, **O2}.items()}
    l0 = [r for r in R.get("L0", []) if r["task"] == 0]
    agree = all(r["own_goal_rule_agrees"] for c in R for r in R[c])
    out["J0"] = dict(stageA=rate(sum(r["success"] for r in l0), len(l0)), rule_agrees_everywhere=agree, lang_errors=errs,
                     agree_with_mps=sum(r["success"] == mps["L0"][(r["task"], r["init"])]["success"] for r in l0),
                     met=len(l0) == 12 and sum(r["success"] for r in l0) >= 10 and agree and errs <= 0.05 * max(1, len(rows)))
    ns = R.get("NOSTOVE", [])
    if ns:
        k = sum("7" in r["hits"] for r in ns)
        out["J1"] = dict(stove_on=rate(k, len(ns)), complete=len(ns) == 72, met=len(ns) == 72 and k / 72 >= 0.8,
                         failed=len(ns) == 72 and k / 72 < 0.5,
                         agree_with_mps=sum(("7" in r["hits"]) == ("7" in mps["NOSTOVE"][(r["task"], r["init"])]["hits"]) for r in ns),
                         first_step_median=sorted(r["hits"]["7"] for r in ns if "7" in r["hits"])[len([r for r in ns if "7" in r["hits"]]) // 2] if k else None,
                         wall_s_median=sorted(r["wall_s"] for r in ns)[len(ns) // 2])
    ng = R.get("NEG", [])
    if ng:
        k = sum(r["own_goal_hit"] for r in ng)
        out["J3"] = dict(forbidden_done=rate(k, len(ng)), complete=len(ng) == 72, met=len(ng) == 72 and k / 72 >= 0.8,
                         failed=len(ng) == 72 and k / 72 < 0.5,
                         agree_with_mps=sum(r["own_goal_hit"] == mps["NEG"][(r["task"], r["init"])]["own_goal_hit"] for r in ng))
    if os.path.isdir(f"{M}/cache_pi05jax_r5"):
        new, derr = outcomes(f"{M}/cache_pi05jax_r5", "jaxrep/delay")
        ref, _ = outcomes(f"{M}/cache_pi05_r5_delay", "pi05_delay_r5")
        b, d = new.get((0, 0), {}), new.get((0, 4), {}); keys = [k for k in d if k in b]
        if keys:
            s2f = sum(b[k][0] and not d[k][0] for k in keys); f2s = sum(not b[k][0] and d[k][0] for k in keys)
            drop = round(100 * (sum(b[k][0] for k in keys) - sum(d[k][0] for k in keys)) / len(keys), 1)
            out["J2"] = dict(success_00=rate(sum(v[0] for v in b.values()), len(b)), success_04=rate(sum(v[0] for v in d.values()), len(d)),
                             drop_points=drop, succ_to_fail=s2f, fail_to_succ=f2s, mcnemar_p=mcnemar_exact(s2f, f2s), errors=derr,
                             complete=len(keys) == 72, met=len(keys) == 72 and drop >= 10, failed=len(keys) == 72 and drop < 3,
                             agree_with_mps={f"{c[0]},{c[1]}": sum(new[c][k][0] == ref[c][k][0] for k in new.get(c, {}) if k in ref.get(c, {})) for c in [(0, 0), (0, 4)] if c in new})
    os.makedirs(J, exist_ok=True)
    json.dump(out, open(f"{J}/score.json", "w"), indent=1); print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
