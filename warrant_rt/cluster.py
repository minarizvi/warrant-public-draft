"""Group unexplained failures into candidate new families.

Features: the signature vector (manifestation, flags, timing, distances, jerk) plus one-hot cause groups and cause
kind. Agglomerative (Ward) clustering; k chosen by silhouette over 2..min(6, n-1). A cluster becomes a *candidate
family* if it has >= 3 members and >= 60% share one cause set and one manifestation. Candidates go to human review
with their exemplars; they are not added to the taxonomy automatically.
"""
from __future__ import annotations

from collections import Counter
from typing import Dict, List

import numpy as np

from .space import TRIGGER_GROUPS

KINDS = ("single", "overdetermined", "joint", "compound", "intrinsic", "unattributed")


def features(r) -> np.ndarray:
    rec = r["record"]
    f = r["sig"].features()
    c = [1.0 if g in rec.cause else 0.0 for g in TRIGGER_GROUPS]
    k = [1.0 if rec.cause_kind == x else 0.0 for x in KINDS]
    return np.r_[f, c, k]


def cluster_unexplained(records: List[Dict], min_size: int = 3, purity: float = 0.6) -> Dict:
    unx = [r for r in records if r["ablated"] and r["record"].family == "UNX"]
    out = dict(n=len(unx), k=0, clusters=[], candidates=[])
    if len(unx) < 3:
        if unx:
            out["clusters"] = [_describe(unx, list(range(len(unx))), 0, min_size, purity)]
            out["k"] = 1
        return out
    X = np.array([features(r) for r in unx])
    X = (X - X.mean(0)) / (X.std(0) + 1e-9)
    from sklearn.cluster import AgglomerativeClustering
    from sklearn.metrics import silhouette_score
    best, best_lab = -2.0, np.zeros(len(unx), int)
    for k in range(2, min(6, len(unx) - 1) + 1):
        lab = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X)
        if len(set(lab)) < 2:
            continue
        s = silhouette_score(X, lab)
        if s > best:
            best, best_lab = s, lab
    out["k"] = int(len(set(best_lab))); out["silhouette"] = float(best)
    for c in sorted(set(best_lab)):
        d = _describe(unx, list(np.flatnonzero(best_lab == c)), int(c), min_size, purity)
        out["clusters"].append(d)
        if d["candidate"]:
            out["candidates"].append(d)
    return out


def _describe(unx, idx, cid, min_size, purity):
    rs = [unx[j] for j in idx]
    cause = Counter("+".join(sorted(r["record"].cause)) or r["record"].cause_kind for r in rs)
    man = Counter(r["record"].manifestation for r in rs)
    flags = Counter(k for r in rs for k, v in r["record"].flags.items() if v)
    top_c, nc = cause.most_common(1)[0]; top_m, nm = man.most_common(1)[0]
    cand = len(rs) >= min_size and nc / len(rs) >= purity and nm / len(rs) >= purity
    return dict(id=cid, size=len(rs), cause=dict(cause), manifestation=dict(man),
                flags={k: v / len(rs) for k, v in flags.items()}, candidate=bool(cand),
                label=f"{top_c} -> {top_m}", members=[r["record"].id for r in rs])
