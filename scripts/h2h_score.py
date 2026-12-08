"""PREREG_H2H.md scoring (written before the pi0.5 data are read).
  python scripts/h2h_score.py --h2h results/mac/h2h_pi05/h2h.json --campaign results/mac/f4_rnd_s201/campaign.json
"""
import argparse, json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mac_summary import wilson  # noqa: E402


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--h2h", required=True); ap.add_argument("--campaign", required=True)
    a = ap.parse_args()
    H = json.load(open(a.h2h)); C = json.load(open(a.campaign)); P = C["meta"]["space"]["params"]
    rows = H["rows"]
    inval = lambda e: bool(e) and "invalid" in str(e)
    ref_inv = {r["idx"] for r in rows if inval(r["ref_error"])}; new_inv = {r["idx"] for r in rows if inval(r["error"])}
    crashed = [r for r in rows if r["error"] and not inval(r["error"])]
    out = dict(H0=dict(ref_invalid=len(ref_inv), new_invalid=len(new_inv), same_set=ref_inv == new_inv, crashed=len(crashed),
                       met=ref_inv == new_inv and len(crashed) <= 0.05 * len(rows)))
    ok = [r for r in rows if not r["error"] and not r["ref_error"]]
    fs = np.array([not r["ref_success"] for r in ok]); fp = np.array([not r["success"] for r in ok]); n = len(ok)
    b = int(np.sum(fs & ~fp)); c = int(np.sum(~fs & fp))
    out["H1"] = dict(n=n, smolvla_fail=dict(k=int(fs.sum()), rate=round(fs.mean(), 3), ci95=wilson(int(fs.sum()), n)),
                     pi05_fail=dict(k=int(fp.sum()), rate=round(fp.mean(), 3), ci95=wilson(int(fp.sum()), n)),
                     only_smolvla_fails=b, only_pi05_fails=c, both_fail=int(np.sum(fs & fp)), neither=int(np.sum(~fs & ~fp)),
                     mcnemar_p=mcnemar_exact(b, c), diff_points=round(100 * (fs.mean() - fp.mean()), 1))
    out["H1"]["met"] = out["H1"]["diff_points"] >= 20 and out["H1"]["mcnemar_p"] < 0.01
    p1 = fp[fs].mean() if fs.any() else float("nan"); p0 = fp[~fs].mean() if (~fs).any() else float("nan")
    out["H2"] = dict(p_pi05_fail_given_smol_fail=round(float(p1), 3), p_pi05_fail_given_smol_ok=round(float(p0), 3),
                     diff_points=round(100 * float(p1 - p0), 1), phi=round(float(np.corrcoef(fs, fp)[0, 1]), 3))
    out["H2"]["met"] = out["H2"]["diff_points"] >= 15

    U = np.array([r["u"] for r in ok], float)            # unit-cube coordinates; decode-free activity test
    groups = sorted({p["group"] for p in P}, key=[p["group"] for p in P].index)
    names = [p["name"] for p in P]

    def active(g):
        if g == "interaction":
            j = names.index("ev_mag"); p = P[j]; return U[:, j] * (p["hi"] - p["lo"]) + p["lo"] > 0.0016
        cols = [j for j, p in enumerate(P) if p["group"] == g and p["requires"] is None]
        m = np.zeros(len(U), bool)
        for j in cols:
            p = P[j]; uu = U[:, j].clip(0, 1)
            if p["kind"] == "cat":        # as warrant_rt.space.Param.decode
                m |= np.minimum(p["n_cat"] - 1, (uu * p["n_cat"]).astype(int)) != int(p["nominal"])
            elif p["kind"] == "int":
                k = int(p["hi"] - p["lo"] + 1)
                m |= (p["lo"] + np.minimum(k - 1, (uu * k).astype(int))).astype(int) != int(p["nominal"])
            else:
                m |= np.abs(p["lo"] + (p["hi"] - p["lo"]) * uu - p["nominal"]) > 0.01 * (p["hi"] - p["lo"])
        return m

    rng = np.random.default_rng(2026)
    def lift(f, m):
        return f[m].mean() - f[~m].mean() if m.any() and (~m).any() else float("nan")
    out["lifts"] = {}
    for g in groups:
        m = active(g); bs = []
        for _ in range(2000):
            i = rng.integers(0, n, n); bs.append((lift(fs[i], m[i]), lift(fp[i], m[i])))
        bs = np.array(bs)
        out["lifts"][g] = dict(n_active=int(m.sum()), smolvla=round(100 * lift(fs, m), 1), pi05=round(100 * lift(fp, m), 1),
                               smolvla_ci=[round(100 * v, 1) for v in np.nanpercentile(bs[:, 0], [2.5, 97.5])],
                               pi05_ci=[round(100 * v, 1) for v in np.nanpercentile(bs[:, 1], [2.5, 97.5])],
                               diff_smol_minus_pi05_ci=[round(100 * v, 1) for v in np.nanpercentile(bs[:, 0] - bs[:, 1], [2.5, 97.5])])
    L = out["lifts"]["language"]
    out["H3"] = dict(smolvla_language_lift=L["smolvla"], pi05_language_lift=L["pi05"], diff=round(L["smolvla"] - L["pi05"], 1),
                     diff_ci=L["diff_smol_minus_pi05_ci"], met=(L["smolvla"] - L["pi05"]) >= 15)
    out["pi05_only_failures"] = [dict(idx=r["idx"], task=r["task"], init=r["init"]) for r in ok if r["ref_success"] and not r["success"]]
    out["wall_s"] = H.get("wall_s")
    json.dump(out, open(os.path.join(os.path.dirname(a.h2h), "score.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({k: v for k, v in out.items() if k != "pi05_only_failures"}, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))


if __name__ == "__main__":
    main()
