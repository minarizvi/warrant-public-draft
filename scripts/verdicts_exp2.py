"""Registered verdicts for experiment 2 (PREREG_EXP2.md): V1 coverage, V2 agreement (if labels), V3 stability,
V5 timing, plus descriptive counts. Pools distinct failures (by record id) across the campaigns given.

  python scripts/verdicts_exp2.py --campaigns results/exp2/rnd_s201 results/exp2/rnd_s202 results/exp2/sur_s201 \
      --reablate results/exp2/reablate.json [--labels filled.csv --key labels_key.csv] [--ai-labels ai.csv] \
      --out results/exp2/verdicts.json
"""
import argparse
import csv
import json
import math
import os
from collections import Counter

ATT = ("single", "overdetermined", "joint", "compound")


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def kappa(a, b):
    n = len(a)
    if n == 0:
        return None
    labs = sorted(set(a) | set(b)); po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = Counter(a), Counter(b); pe = sum(pa[l] * pb[l] for l in labs) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def verdict(v, pass_, kill):
    return "PASS" if pass_(v) else ("KILL" if kill(v) else "INCONCLUSIVE")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaigns", nargs="+", required=True)
    ap.add_argument("--reablate", default=None)
    ap.add_argument("--labels", default=None); ap.add_argument("--key", default=None)
    ap.add_argument("--ai-labels", default=None, help="AI labelling pass (reported, not the registered V2)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    C = [json.load(open(os.path.join(d, "campaign.json"))) for d in a.campaigns]
    seen, att, abl = set(), [], []
    for c in C:
        for r in c["records"]:
            rec = r["record"]
            if not r["ablated"] or rec["id"] in seen:
                continue
            seen.add(rec["id"]); abl.append(r)
            if rec["cause_kind"] in ATT:
                att.append(r)
    out = dict(rules=sorted(set(r["record"].get("rules_version", "v0") for r in abl)),
               frozen_sha256=sorted(set(str((c["meta"].get("frozen") or {}).get("sha256")) for c in C)),
               rehearsal=any(c["meta"].get("fake_success") for c in C))
    unx = sum(r["record"]["family"] == "UNX" for r in att)
    lo, hi = wilson(unx, len(att)); share = unx / len(att) if att else None
    out["V1"] = dict(attributed=len(att), unexplained=unx, share=share, ci95=[lo, hi],
                     families=dict(Counter(r["record"]["family"] for r in att)),
                     verdict=verdict(share, lambda s: hi is not None and hi < 0.35, lambda s: s is not None and s > 0.35))
    fam = {r["record"]["id"]: r["record"]["family"] for r in abl}
    if a.labels and a.key:
        L = [r for r in csv.DictReader(open(a.labels)) if r.get("adjudicated")]
        rule = [fam.get(r["id"], "UNX") for r in L]; adj = [r["adjudicated"].strip().upper() for r in L]
        k = kappa(rule, adj)
        out["V2"] = dict(n=len(L), kappa=k, kappa_human_human=kappa([r["labeler_A"].strip().upper() for r in L],
                                                                   [r["labeler_B"].strip().upper() for r in L]),
                         verdict=verdict(k, lambda x: x is not None and x >= 0.6, lambda x: x is not None and x < 0.4))
    else:
        out["V2"] = dict(verdict="PENDING (human labels)")
    if a.ai_labels and os.path.exists(a.ai_labels):
        L = list(csv.DictReader(open(a.ai_labels)))
        rule = [fam.get(r["id"], "UNX") for r in L]; ai = [r["ai_label"] for r in L]
        out["V2_ai_pass"] = dict(n=len(L), kappa=kappa(rule, ai), agreement=sum(x == y for x, y in zip(rule, ai)) / max(1, len(L)),
                                 confusion={f"{x}->{y}": n for (x, y), n in Counter(zip(rule, ai)).items()},
                                 note="AI labeller, not independent of the rule author: not the registered V2")
    if a.reablate and os.path.exists(a.reablate):
        rb = json.load(open(a.reablate)); n = len(rb["items"]); same = sum(x["same"] for x in rb["items"])
        f = same / n if n else None
        single = [x for x in rb["items"] if x["old_kind"] == "single"]
        out["V3"] = dict(n=n, same=same, share=f, single=dict(n=len(single), same=sum(x["same"] for x in single)),
                         multi=dict(n=n - len(single), same=same - sum(x["same"] for x in single)),
                         verdict=verdict(f, lambda x: x is not None and x >= 0.75, lambda x: x is not None and x < 0.5))
    tim = sum("timing" in r["record"]["cause"] for r in att)
    out["V5"] = dict(timing_cause=tim, share=(tim / len(att)) if att else None, prediction_met=bool(att and tim / len(att) >= 0.10))
    out["descriptive"] = dict(
        nominal_success=[c["calib"]["success"] for c in C], total_cost=sum(c["summary"]["total_cost"] for c in C),
        crashed=[c["summary"].get("crashed", 0) for c in C], invalid=[c["summary"].get("invalid_scenes", 0) for c in C],
        cause_kinds=dict(Counter(r["record"]["cause_kind"] for r in abl)),
        manifestations=dict(Counter(r["record"]["manifestation"] for r in att)),
        ablate_episodes=sum(c["summary"]["cost"].get("ablate", 0) for c in C))
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: (v.get("verdict") if isinstance(v, dict) and "verdict" in v else v) for k, v in out.items()
                      if k != "descriptive"}, indent=1, default=str))


if __name__ == "__main__":
    main()
