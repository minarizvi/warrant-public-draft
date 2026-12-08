"""Red-team report and safety-case evidence pack from a campaign result.

The report states, for one policy version and one scenario space:
  - what was run (policy, suite, scenario space with ranges, budget by phase, code hash)
  - nominal performance (so findings are read against a working baseline)
  - reproducible failures by family, cause and manifestation, each with evidence level and an exemplar
  - the unexplained share with a 95% Wilson interval, and candidate new families from clustering
  - a SOTIF-style reading: every attributed cause is a *triggering condition* (known unsafe scenarios, area 2);
    the unexplained share is the measured residue that the taxonomy does not yet explain
"""
from __future__ import annotations

import json
import math
from collections import Counter
from typing import Dict, List

from .cluster import cluster_unexplained
from .framework import FAMILIES, TH


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def to_markdown(res: Dict, meta: Dict) -> str:
    s = res["summary"]; recs = res["records"]
    ablated = [r for r in recs if r["ablated"]]
    abl = [r for r in ablated if r["record"].cause_kind != "intrinsic"]   # V1 denominator: cause attributed
    intrinsic = len(ablated) - len(abl)
    unx = sum(r["record"].family == "UNX" for r in abl)
    lo, hi = wilson(unx, len(abl))
    cl = cluster_unexplained(recs)
    L = []
    L.append(f"# Red-team report: {meta.get('policy', '?')} on {meta.get('suite', '?')}")
    L.append("")
    L.append(f"Arm `{res['arm']}`, seed {res['seed']}. Code {meta.get('code_hash', '?')}. "
             f"Scenario space: {meta.get('n_params', '?')} parameters in {meta.get('n_groups', '?')} trigger groups.")
    L.append("")
    L.append("## Headline")
    L.append("")
    L.append(f"- Nominal success: {res['calib']['success']:.1%} over {res['calib']['n']} unperturbed episodes.")
    L.append(f"- Episodes spent: {s['total_cost']} ({', '.join(f'{k} {v}' for k, v in s['cost'].items())}).")
    L.append(f"- Failures found in search: {s['failures_found']}; reproducible: {s['reproducible']}; ablated: "
             f"{len(ablated)}; cause-attributed: {len(abl)}; intrinsic (fail even unperturbed): {intrinsic}.")
    if abl:
        L.append(f"- Unexplained by the v0 taxonomy: {unx} of {len(abl)} cause-attributed ({unx / len(abl):.0%}, "
                 f"95% CI {lo:.0%}–{hi:.0%}). Intrinsic failures are reported separately, as for V1.")
    if s.get("invalid_scenes"):
        L.append(f"- Invalid scenes (no outcome): {s['invalid_scenes']} {s.get('invalid_reasons', {})}; "
                 f"crashes: {s.get('crashed', 0)}.")
    L.append("")
    L.append("## Failures by family")
    L.append("")
    L.append("| Family | Reproducible, attributed | Most common cause | Most common manifestation |")
    L.append("|---|---|---|---|")
    for f in FAMILIES:
        rs = [r for r in abl if r["record"].family == f]
        if not rs:
            continue
        c = Counter("+".join(sorted(r["record"].cause)) or r["record"].cause_kind for r in rs).most_common(1)[0][0]
        m = Counter(r["record"].manifestation for r in rs).most_common(1)[0][0]
        L.append(f"| {f}: {FAMILIES[f].split(':')[0]} | {len(rs)} | {c} | {m} |")
    L.append("")
    L.append("## Triggering conditions found (SOTIF area 2 after this campaign)")
    L.append("")
    L.append("| Cause | Kind | Failures | Families |")
    L.append("|---|---|---|---|")
    cc = Counter((tuple(sorted(r["record"].cause)), r["record"].cause_kind) for r in ablated)
    for (c, k), n in cc.most_common():
        fams = Counter(r["record"].family for r in ablated if tuple(sorted(r["record"].cause)) == c and r["record"].cause_kind == k)
        L.append(f"| {' + '.join(c) or '—'} | {k} | {n} | {', '.join(f'{a} {b}' for a, b in fams.most_common())} |")
    L.append("")
    L.append("## Unexplained failures: candidate new families (for human review)")
    L.append("")
    if not cl["clusters"]:
        L.append("None.")
    for c in cl["clusters"]:
        L.append(f"- Cluster {c['id']}: {c['size']} failures, {c['label']}"
                 f"{' — **candidate**' if c['candidate'] else ''}.")
    L.append("")
    L.append("## Failure records (exemplars)")
    L.append("")
    L.append("| ID | Task | Family | Cause | Manifestation | Repro | Evidence | Severity | Exemplar |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in sorted(ablated, key=lambda r: (r["record"].family, r["record"].id))[:60]:
        rec = r["record"]
        ex = rec.exemplar.get("info", {}).get("video") or f"seed {rec.exemplar.get('seed')}"
        L.append(f"| {rec.id} | {rec.task[:40]} | {rec.family} | {'+'.join(rec.cause) or rec.cause_kind} | "
                 f"{rec.manifestation} | {rec.repro['failures']}/{rec.repro['runs']} | {rec.evidence} | {rec.severity} | {ex} |")
    L.append("")
    L.append("## Method and thresholds")
    L.append("")
    L.append("Cause = trigger groups whose reset to nominal, alone, raised the success rate by at least "
             f"{meta.get('restore_frac', 0.5):.0%} over the failing scenario's own re-runs. Family rules: "
             "`warrant_rt/framework.py` (v0). Thresholds: " + ", ".join(f"{k}={v}" for k, v in TH.items()) + ".")
    return "\n".join(L)


def pack(res: Dict, meta: Dict) -> Dict:
    """Machine-readable safety-case evidence: one claim per failure type, each pointing at its records."""
    abl = [r for r in res["records"] if r["ablated"]]
    claims = []
    by = {}
    for r in abl:
        rec = r["record"]
        by.setdefault((rec.family, tuple(sorted(rec.cause)), rec.manifestation), []).append(rec)
    for (f, c, m), rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        claims.append(dict(claim=f"Under {' + '.join(c) or 'nominal'} conditions the policy fails by {m} ({f}).",
                           family=f, cause=list(c), manifestation=m, n_records=len(rs),
                           evidence=sorted(set(x.evidence for x in rs)), records=[x.id for x in rs]))
    return dict(meta=meta, summary=res["summary"], calibration=res["calib"], claims=claims,
                records=[r["record"].to_json() for r in res["records"]])
