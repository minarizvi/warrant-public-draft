"""After a CPU rehearsal (WRT_FAKE_SUCCESS=1, planted outcomes): does cause attribution recover the planted cause?
For each attributed failure, the expected cause follows from the planted rule (adapters/libero_env.planted_causes):
  one planted single group                -> single, that group
  several planted single groups           -> overdetermined, their union
  only a planted joint set (e.g. perception AND language) -> joint, that set
  singles plus a joint set                -> the singles (the joint set is not sufficient alone)
  python scripts/rehearsal_check.py results/rehearsal/*_s1
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import make_space, planted_causes  # noqa: E402


def expected(x):
    L = planted_causes(x)
    singles = set().union(*[c for c in L if len(c) == 1]) if any(len(c) == 1 for c in L) else set()
    if singles:
        return sorted(singles), ("single" if len(singles) == 1 else "overdetermined")
    if len(L) == 1:
        return sorted(L[0]), "joint"
    return sorted(set().union(*L)) if L else [], "joint" if L else "none"


def main():
    S = make_space({})
    rows = []
    for d in sys.argv[1:]:
        p = os.path.join(d, "campaign.json")
        if not os.path.exists(p):
            continue
        c = json.load(open(p))
        for r in c["records"]:
            rec = r["record"]
            if not r["ablated"]:
                continue
            x = S.decode(rec["u"])
            cause, kind = expected(x)
            rows.append(dict(campaign=os.path.basename(d), id=rec["id"], kind=rec["cause_kind"], cause=sorted(rec["cause"]),
                             want_kind=kind, want=cause, ok=sorted(rec["cause"]) == cause and rec["cause_kind"] == kind))
    n = len(rows); ok = sum(r["ok"] for r in rows)
    for r in rows:
        if not r["ok"]:
            print("MISMATCH", r)
    print(f"cause recovered for {ok}/{n} ablated failures")
    json.dump(dict(n=n, ok=ok, rows=rows), open("results/rehearsal_check.json", "w"), indent=1)


if __name__ == "__main__":
    main()
