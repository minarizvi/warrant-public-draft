"""Compute the registered verdicts V1-V5 (PREREG.md) from finished campaign directories.

  python scripts/verdicts.py --sur results/reg_sur_s101 results/reg_sur_s102 \
      --rnd results/reg_rnd_s101 results/reg_rnd_s102 --eq results/reg_rndeq_s101 results/reg_rndeq_s102 \
      [--reablate results/reablate.json] [--labels results/labels_filled.csv --key results/labels_key.csv] \
      --out results/verdicts.json

Pairs are matched by position (same seed). Pooling for V1 and V5 uses every registered campaign given.
"""
import argparse
import csv
import json
import math
import os
import sys
from collections import Counter

ATTRIBUTABLE = ("single", "overdetermined", "joint", "compound")


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def load(d):
    return json.load(open(os.path.join(d, "campaign.json")))


def attributed(c):
    return [r for r in c["records"] if r["ablated"] and r["record"]["cause_kind"] in ATTRIBUTABLE]


def kappa(a, b):
    labs = sorted(set(a) | set(b)); n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa = Counter(a); pb = Counter(b)
    pe = sum(pa[l] * pb[l] for l in labs) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sur", nargs="+", required=True); ap.add_argument("--rnd", nargs="+", required=True)
    ap.add_argument("--eq", nargs="+", required=True)
    ap.add_argument("--reablate", default=None); ap.add_argument("--labels", default=None); ap.add_argument("--key", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    S = [load(d) for d in a.sur]; R = [load(d) for d in a.rnd]; E = [load(d) for d in a.eq]
    allc = S + R + E
    out = {}
    # Pooled analyses count each distinct failure once: random_eqcost re-runs its random campaign's episodes with
    # the same seed, so the two share failures (same id = same scenario, task and initial state).
    def unique(rs):
        seen, keep = set(), []
        for r in rs:
            if r["record"]["id"] not in seen:
                seen.add(r["record"]["id"]); keep.append(r)
        return keep
    ablated_all = unique([r for c in allc for r in c["records"] if r["ablated"]])
    # V1
    att = unique([r for c in allc for r in attributed(c)])
    unx = sum(r["record"]["family"] == "UNX" for r in att)
    lo, hi = wilson(unx, len(att))
    share = unx / len(att) if att else None
    v1 = "PASS" if hi is not None and hi < 0.35 else ("KILL" if share is not None and share > 0.35 else "INCONCLUSIVE")
    out["V1"] = dict(attributed=len(att), unexplained=unx, share=share, ci95=[lo, hi], verdict=v1,
                     intrinsic=sum(r["record"]["cause_kind"] == "intrinsic" for r in ablated_all),
                     duplicates_removed=sum(len(attributed(c)) for c in allc) - len(att),
                     families=dict(Counter(r["record"]["family"] for r in att)))
    # V2
    if a.labels and a.key:
        key = {r["id"]: r["rule_family"] for r in csv.DictReader(open(a.key))}
        L = list(csv.DictReader(open(a.labels)))
        L = [r for r in L if r.get("adjudicated")]
        rule = [key[r["id"]] for r in L]; adj = [r["adjudicated"].strip().upper() for r in L]
        A = [r["labeler_A"].strip().upper() for r in L]; B = [r["labeler_B"].strip().upper() for r in L]
        k_rule = kappa(rule, adj); k_hh = kappa(A, B)
        v2 = "PASS" if k_rule is not None and k_rule >= 0.6 else ("KILL" if k_rule is not None and k_rule < 0.4 else "INCONCLUSIVE")
        out["V2"] = dict(n=len(L), kappa_rule_vs_adjudicated=k_rule, kappa_human_human=k_hh,
                         agreement_rule=sum(x == y for x, y in zip(rule, adj)) / max(1, len(L)),
                         agreement_human=sum(x == y for x, y in zip(A, B)) / max(1, len(L)),
                         families_ill_defined=bool(k_hh is not None and k_hh < 0.4), verdict=v2)
    else:
        out["V2"] = dict(verdict="NOT RUN (labels missing)")
    # V3
    if a.reablate:
        rb = json.load(open(a.reablate))
        same = sum(x["same"] for x in rb["items"]); n = len(rb["items"])
        f = same / n if n else None
        out["V3"] = dict(n=n, same=same, share=f,
                         verdict="PASS" if f is not None and f >= 0.75 else ("KILL" if f is not None and f < 0.5 else "INCONCLUSIVE"))
    else:
        out["V3"] = dict(verdict="NOT RUN (reablate.json missing)")
    # V4
    rows = []
    for s, r, e in zip(S, R, E):
        es, er = s["summary"]["est_reproducible"] or 0.0, r["summary"]["est_reproducible"] or 0.0
        ts, te = s["summary"]["distinct_types"], e["summary"]["distinct_types"]
        rows.append(dict(seed=s["seed"], est_repro_sur=es, est_repro_rnd=er, ratio=(es / er) if er else None,
                         types_sur=ts, types_eqcost=te, types_ratio=(ts / te) if te else None))
    ratio = sum(x["est_repro_sur"] for x in rows) / max(1e-9, sum(x["est_repro_rnd"] for x in rows))
    tratio = sum(x["types_sur"] for x in rows) / max(1e-9, sum(x["types_eqcost"] for x in rows))
    v4 = "PASS" if ratio >= 2 and tratio >= 0.9 else ("KILL" if ratio < 1 else "INCONCLUSIVE")
    out["V4"] = dict(per_seed=rows, pooled_failure_ratio=ratio, pooled_types_ratio=tratio, verdict=v4)
    # V5 (descriptive with a registered prediction)
    tim = sum("timing" in r["record"]["cause"] for r in att)
    per_param = Counter()
    for r in att:
        if "timing" in r["record"]["cause"]:
            sc = r["record"]["scenario"]
            for p in ("act_delay", "obs_latency"):
                if sc.get(p, 0):
                    per_param[f"{p}={sc[p]}"] += 1
    out["V5"] = dict(timing_cause=tim, share=(tim / len(att)) if att else None, per_param=dict(per_param),
                     prediction_met=bool(att and tim / len(att) >= 0.10))
    # descriptive
    out["descriptive"] = dict(
        nominal_success=[c["calib"]["success"] for c in allc],
        language_cause_share=(sum("language" in r["record"]["cause"] for r in att) / len(att)) if att else None,
        cause_kinds=dict(Counter(r["record"]["cause_kind"] for r in ablated_all)),
        crashed=[c["summary"].get("crashed", 0) for c in allc],
        invalid_scenes=[c["summary"].get("invalid_scenes", 0) for c in allc],
        total_cost=sum(c["summary"]["total_cost"] for c in allc))
    out["rehearsal"] = any(c["meta"].get("fake_success") for c in allc)     # planted outcomes: not evidence
    out["frozen_sha256"] = sorted(set(str((c["meta"].get("frozen") or {}).get("sha256")) for c in allc))
    out["code_hash"] = sorted(set(str(c["meta"].get("code_hash")) for c in allc))
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: v.get("verdict", v) if isinstance(v, dict) else v for k, v in out.items() if k != "descriptive"}, indent=1))


if __name__ == "__main__":
    main()
