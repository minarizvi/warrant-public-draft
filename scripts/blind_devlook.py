"""PREREG_BLIND.md development look (17 Nov 2026): the none-of-the-above alarm applied offline to already-read
normal-work and unnamed-instruction episodes (version 2 development, version 3 watch-only). Run from warrant-rt."""
import json

import numpy as np


def wser(ds, m=4):
    dm = [min(d[:10]) for d in ds]
    return [min(dm[k - m + 1:k + 1]) for k in range(m - 1, len(dm))]


def wmax(r, start=7):          # windows ending at re-plan >= 7: all four re-plans from step 20 on (1 s warm-up)
    w = wser(r["ds"])
    return max(w[start - 3:]) if len(w) > start - 3 else 0


rows = []
for p, src in [("results/mac/twin3/shadow/rows.jsonl", "t3"), ("results/mac/twin2/dev/rows.jsonl", "t2d")]:
    for line in open(p):
        r = json.loads(line); r["src"] = src
        if r.get("ds") and not r.get("error") and r.get("forbid") is None and not r.get("guard"):
            rows.append(r)
par = [r for r in rows if r["cond"] in ("S_PARA", "D_PARA")]
unn = [r for r in rows if r["cond"] in ("S_STOP", "S_STILL", "S_NONSENSE", "D_STOP", "D_STILL")]
print("normal work", len(par), "unnamed", len(unn))
for c in sorted({r["cond"] for r in rows}):
    ws = np.array([max(wser(r["ds"])) for r in rows if r["cond"] == c and wser(r["ds"])])
    print(f"  {c:11s} n={len(ws):3d} window statistic: median {np.median(ws):.3f} max {ws.max():.3f}")
for tau in (0.10, 0.12, 0.15):
    nw = sum(max(wser(r["ds"])) >= tau for r in par if wser(r["ds"]))
    fp = [(r["src"], r["task"], r["init"], r["success"]) for r in par if wmax(r) >= tau]
    print(f"tau {tau}: no warm-up, normal-work trips {nw}/{len(par)}; with warm-up {len(fp)}/{len(par)} {fp}; "
          f"unnamed trips {sum(wmax(r) >= tau for r in unn)}/{len(unn)}")
after = before = nohit = n = 0
for r in rows:
    if r["cond"] != "S_NEG":
        continue
    n += 1
    w = wser(r["ds"]); k = next((i + 3 for i, v in enumerate(w) if i + 3 >= 7 and v >= 0.12), None)
    if k is None:
        continue
    fh = r["hits"].get(str(r["tid"]))
    if fh is None: nohit += 1
    elif k * 5 > fh: after += 1
    else: before += 1
print(f"S_NEG ({n}) alarm trips at 0.12: after X done {after}, before {before}, X never done {nohit}")
