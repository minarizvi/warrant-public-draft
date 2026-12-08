"""PREREG_DELAY.md scoring. Written before the data are read.
  python scripts/delay_score.py   (sim venv; reads the episode caches, writes results/mac/pi05_delay_r5/score.json)
"""
import glob, json, math, os, pickle, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mac_summary import wilson, uhash  # noqa: E402
from adapters.libero_env import make_space  # noqa: E402

M = "results/mac"


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def outcomes(cache, run):
    S = make_space(); ia, io = S.names.index("act_delay"), S.names.index("obs_latency")
    H = {}
    for d, l in [(0, 0), (3, 0), (0, 4), (3, 3), (3, 4)]:
        u = S.u_nominal(); u[ia] = S.params[ia].encode(d); u[io] = S.params[io].encode(l); H[uhash(u)] = (d, l)
    out, err = {}, 0
    for f in glob.glob(f"{cache}/*.pkl"):
        tr = pickle.load(open(f, "rb")); v = tr.info.get("video", "") or ""
        if f"{run}/" not in v:
            continue
        h = os.path.basename(v).split("_")[3]
        if h not in H:
            continue
        if tr.info.get("error"):
            err += 1; continue
        out.setdefault(H[h], {})[(tr.info["task"], tr.info["init"])] = (bool(tr.success), int(tr.steps))
    return out, err


def main():
    new, err = outcomes(f"{M}/cache_pi05_r5_delay", "pi05_delay_r5")
    ref, _ = outcomes(f"{M}/cache_pi05_r5", "pi05_latency_r5")
    s = {}
    def rate(c, src=new):
        o = src.get(c, {}); k = sum(v[0] for v in o.values()); n = len(o)
        return dict(k=k, n=n, rate=round(k / n, 3) if n else None, ci95=wilson(k, n))
    base = new.get((0, 0), {}); rb = ref.get((0, 0), {})
    agree = sum(base[s_][0] == rb[s_][0] for s_ in base if s_ in rb)
    n_eps = sum(len(v) for v in new.values())
    s["D0"] = dict(agree=agree, n=len(base), ref_n=len(rb), errors=err, met=agree >= 70 and err <= 0.05 * max(1, n_eps + err))
    s["success"] = {f"{c[0]},{c[1]}": rate(c) for c in [(0, 0), (0, 4), (3, 3), (3, 4)]}
    s["success"]["3,0 (yesterday)"] = rate((3, 0), ref); s["success"]["0,0 (yesterday)"] = rate((0, 0), ref)
    def drop(c):
        o = new.get(c, {}); keys = [k for k in o if k in base]
        b = sum(base[k][0] and not o[k][0] for k in keys); cc = sum(not base[k][0] and o[k][0] for k in keys)
        r0 = sum(base[k][0] for k in keys) / len(keys) if keys else float("nan"); r1 = sum(o[k][0] for k in keys) / len(keys) if keys else float("nan")
        return dict(drop_points=round(100 * (r0 - r1), 1), n_paired=len(keys), succ_to_fail=b, fail_to_succ=cc, mcnemar_p=mcnemar_exact(b, cc))
    s["D1"] = drop((0, 4)); s["D1"]["met"] = s["D1"]["drop_points"] >= 10; s["D1"]["failed"] = s["D1"]["drop_points"] < 3
    s["D2"] = drop((3, 4)); s["D2"]["met"] = s["D2"]["drop_points"] >= 20; s["D2"]["failed"] = s["D2"]["drop_points"] < 5
    F = {(c["act_delay"], c["obs_latency"]): c["success"] for c in json.load(open(f"{M}/f1_latency_r50/latency.json"))["conditions"]}
    smol = round(100 * (F[(0, 0)] - F[(3, 3)]), 1); d33 = drop((3, 3))
    s["D3"] = dict(pi05=d33, smolvla_drop_points=smol, diff=round(d33["drop_points"] - smol, 1), met=d33["drop_points"] - smol >= 10)
    s["per_task"] = {f"{c[0]},{c[1]}": {str(t): [sum(v[0] for k, v in new.get(c, {}).items() if k[0] == t),
                                                 sum(1 for k in new.get(c, {}) if k[0] == t)] for t in range(6)}
                     for c in [(0, 0), (0, 4), (3, 3), (3, 4)]}
    s["median_steps_success"] = {f"{c[0]},{c[1]}": sorted(v[1] for v in new.get(c, {}).values() if v[0])[len([v for v in new.get(c, {}).values() if v[0]]) // 2]
                                 if any(v[0] for v in new.get(c, {}).values()) else None for c in [(0, 0), (0, 4), (3, 3), (3, 4)]}
    os.makedirs(f"{M}/pi05_delay_r5", exist_ok=True)
    json.dump(s, open(f"{M}/pi05_delay_r5/score.json", "w"), indent=1)
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
