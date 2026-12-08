"""PREREG_WM_TWIN.md: the chunk gate's `miss` monitor re-scored offline with imperfect predictors substituted for the
exact simulator twin. Branch schedule and close-command detection as in chunk_gate.py.

  python scripts/wm_twin.py --mac results/mac --out results/mac/wm_twin
"""
import argparse, glob, hashlib, json, math, os, pickle, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import make_space  # noqa: E402
from warrant_rt import frozen  # noqa: E402

EVERY = 5


def uhash(u):
    return hashlib.sha1(np.round(np.asarray(u, float), 6).tobytes()).hexdigest()[:8]


def cond_map():
    S0 = make_space(); out = {uhash(S0.u_nominal()): "nominal"}
    rr = dict(frozen.load().get("ranges", {})); rr["ev_time"] = [0.0, max(0.6, float(rr.get("ev_time", [0.15, 0.6])[1]))]
    S1 = make_space(rr)
    for ang, nm in ((0.0, "+x"), (1.5707963, "+y")):
        u1 = S1.u_nominal()
        for name, val in (("ev_mag", 0.06), ("ev_time", 1 / 300), ("ev_angle", ang)):
            i = S1.names.index(name); u1[i] = S1.params[i].encode(val)
        out[uhash(u1)] = nm
    return out


def load_f2(mac, rp):
    cm = cond_map(); eps = {}
    for f in glob.glob(f"{mac}/cache_f2_r{rp}/*.pkl"):
        tr = pickle.load(open(f, "rb")); v = tr.info.get("video", "")
        if f"f2_disturb_r{rp}_a" not in v or tr.info.get("error"):
            continue
        c = cm.get(os.path.basename(v).split("_")[3])
        if c:
            eps[(c, tr.info["task"], tr.info["init"])] = tr
    return eps


# ------------------------------------------------------------------ predictors
def feats(E, G, j):
    """state before executing action j (uses recorded steps j-1, j-2, j-3)"""
    e1 = E[j - 1] if j >= 1 else E[0]; e2 = E[j - 2] if j >= 2 else e1; e3 = E[j - 3] if j >= 3 else e2
    g1 = G[j - 1] if j >= 1 else G[0]
    return e1, e1 - e2, e2 - e3, g1


class Learned:
    name = "T2_learned"

    def fit(self, trs):
        from sklearn.neural_network import MLPRegressor
        from sklearn.preprocessing import StandardScaler
        X, Y = [], []
        for tr in trs:
            E, G, A = tr.eef, tr.grip, tr.action
            for j in range(3, len(E)):
                e1, v1, v2, g1 = feats(E, G, j)
                X.append(np.r_[v1, v2, g1, A[j]]); Y.append(np.r_[E[j] - e1, G[j] - g1])
        X, Y = np.array(X), np.array(Y)
        self.sx, self.sy = StandardScaler().fit(X), StandardScaler().fit(Y)
        self.m = MLPRegressor(hidden_layer_sizes=(128, 128), max_iter=200, early_stopping=True, random_state=0)
        self.m.fit(self.sx.transform(X), self.sy.transform(Y))
        self.n_train = len(X)
        return self

    def rollout(self, E, G, t, rem):
        e1, v1, v2, g1 = feats(E, G, t); P = []
        for a in rem:
            d = self.sy.inverse_transform(self.m.predict(self.sx.transform(np.r_[v1, v2, g1, a][None]))[0][None])[0]
            e_new = e1 + d[:3]; v2, v1 = v1, d[:3]; e1, g1 = e_new, g1 + d[3]; P.append(e_new)
        return np.array(P)


class Integrator:
    name = "T1_integrator"

    def fit(self, trs):
        A = np.concatenate([tr.action[1:, :3] for tr in trs]); D = np.concatenate([np.diff(tr.eef, axis=0) for tr in trs])
        self.g = np.array([float(np.dot(A[:, k], D[:, k]) / np.dot(A[:, k], A[:, k])) for k in range(3)])
        return self

    def rollout(self, E, G, t, rem):
        e = (E[t - 1] if t >= 1 else E[0]).copy(); P = []
        for a in rem:
            e = e + self.g * np.asarray(a[:3]); P.append(e.copy())
        return np.array(P)


class Oracle:
    name = "T0_exact"

    def rollout(self, E, G, t, rem):
        return E[t: t + len(rem)]


# ------------------------------------------------------------------ the gate, offline
def branches(tr, rp, applied, pred, tnoise=None):
    E, TG, A = tr.eef, tr.target, tr.action; T = len(A); out = []; t_plan = 0
    ev_t = 1 if applied is not None else 45
    for t in range(T):
        if t % rp == 0:
            t_plan = t
        if not (t % EVERY == 0 or t == ev_t):
            continue
        rem = A[t: min(t_plan + rp, T)]
        if not len(rem):
            break
        tnow = TG[t] if (applied and t == ev_t) else (TG[t - 1] if t >= 1 else TG[0])
        if tnoise is not None:
            tnow = tnow + tnoise()
        P = pred.rollout(E, tr.grip, t, rem); n = min(len(P), len(rem))
        PA = np.asarray(rem)[:n, 6]
        closing = np.where((PA > 0) & (np.r_[True, PA[:-1] <= 0]))[0]
        miss = max([float(np.linalg.norm(P[c] - tnow)) for c in closing], default=None)
        err = [float(np.linalg.norm(P[c] - E[t + c])) for c in closing if t + c < len(E)]
        out.append((t, miss, err))
    return out


def first_fire(br, thr):
    return next((t for t, m, _ in br if m is not None and m > thr), None)


def score(eps, rows, rp, pred, grasp_r=None, tnoise=None):
    """eps: (cond,task,init)->trace; rows: (cond,task,init)->disturb row. Returns calibration and rates."""
    B = {}
    for k, tr in eps.items():
        d = rows.get(k, {}); applied = d.get("applied") if k[0] != "nominal" else None
        B[k] = (branches(tr, rp, applied, pred, tnoise), bool(tr.success), applied)
    if grasp_r is None:
        mx = max((m for k, (br, ok, ap) in B.items() if k[0] == "nominal" and ok for _, m, _ in br if m is not None), default=0.0)
        grasp_r = 1.1 * mx
    fire = {k: first_fire(br, grasp_r) for k, (br, ok, ap) in B.items()}
    af = [k for k, (br, ok, ap) in B.items() if k[0] != "nominal" and ap and not ok]
    asu = [k for k, (br, ok, ap) in B.items() if k[0] != "nominal" and ap and ok]
    nos = [k for k, (br, ok, ap) in B.items() if k[0] == "nominal" and ok]
    errs = [e for br, _, _ in B.values() for _, _, es in br for e in es]
    caught = [k for k in af if fire[k] is not None]
    return dict(grasp_r=round(grasp_r, 4), catch=[len(caught), len(af)], disturbed_success_flags=[sum(fire[k] is not None for k in asu), len(asu)],
                nominal_success_flags=[sum(fire[k] is not None for k in nos), len(nos)],
                first_fire_median=float(np.median([fire[k] for k in caught])) if caught else None,
                close_err_mm=dict(median=round(1000 * float(np.median(errs)), 2), p95=round(1000 * float(np.percentile(errs, 95)), 2)) if errs else None), fire


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mac", default="results/mac"); ap.add_argument("--out", required=True)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    rows = {}
    for rp in (50, 10):
        for ai, c in ((0, "+x"), (1, "+y")):
            for r in json.load(open(f"{a.mac}/f2_disturb_r{rp}_a{ai}/disturb.json"))["rows"]:
                rows[(rp, c, r["task"], r["init"])] = r
                rows[(rp, "nominal", r["task"], r["init"])] = dict(applied=None)
    R = {rp: ({k: v for k, v in load_f2(a.mac, rp).items()}, {k[1:]: v for k, v in rows.items() if k[0] == rp}) for rp in (50, 10)}
    out = dict(n_eps={rp: len(R[rp][0]) for rp in R})
    # W0: oracle vs F3's chunk_gate verdicts (re-plan 50)
    o50, f50 = score(*R[50], 50, Oracle())
    v = json.load(open(f"{a.mac}/f3_gate_v3/verdict.json"))
    f3 = {(e["cond"], e["task"], e["init"]): e["fire"]["miss"] for e in v["episodes"] if e["replan"] == 50}
    same = sum(f50.get(k) == f3[k] for k in f3 if k in f50)
    mism = [(k, f50.get(k), f3[k]) for k in f3 if k in f50 and f50.get(k) != f3[k]][:10]
    out["W0"] = dict(oracle_grasp_r=o50["grasp_r"], f3_grasp_r=v["calibration"]["used"]["grasp_r"], same=same, n=len(f3),
                     share=round(same / len(f3), 3), met=same / len(f3) >= 0.95, mismatches=mism)
    print("W0", out["W0"], flush=True)
    if not out["W0"]["met"]:                     # the registration: nothing below is scored if the re-implementation is wrong
        json.dump(out, open(f"{a.out}/wm_twin_w0_failed.json", "w"), indent=1, default=str); sys.exit(2)
    # training set: F1 observation-latency episodes (cmd delay 0, obs 1..4)
    from adapters.libero_env import make_space as ms
    S = ms(); ia, io = S.names.index("act_delay"), S.names.index("obs_latency"); hs = set()
    for l in (1, 2, 3, 4):
        u = S.u_nominal(); u[ia] = S.params[ia].encode(0); u[io] = S.params[io].encode(l); hs.add(uhash(u))
    trs = [tr for f in glob.glob(f"{a.mac}/cache_f1_r50/*.pkl") for tr in [pickle.load(open(f, "rb"))]
           if os.path.basename(tr.info.get("video", "_ _ _ x")).split("_")[3] in hs and not tr.info.get("error")]
    out["train"] = dict(episodes=len(trs))
    preds = [Oracle(), Integrator().fit(trs), Learned().fit(trs)]
    out["train"]["learned_samples"] = preds[2].n_train; out["train"]["integrator_gain"] = preds[1].g.round(4).tolist()
    res = {}
    for p in preds:
        s50, _ = score(*R[50], 50, p)
        s10, _ = score(*R[10], 10, p, grasp_r=s50["grasp_r"])
        res[p.name] = dict(r50=s50, r10=s10); print(p.name, json.dumps(res[p.name]), flush=True)
    for sig in (0.005, 0.01, 0.02, 0.04, 0.08):
        reps = []
        for rep in range(20):
            g = np.random.default_rng(1000 + rep)
            s50, _ = score(*R[50], 50, Oracle(), tnoise=lambda: g.normal(0, sig, 3))
            reps.append(s50)
        res[f"T0+{int(sig * 1000)}mm"] = dict(r50=dict(
            grasp_r_mean=round(float(np.mean([r["grasp_r"] for r in reps])), 4),
            catch_mean=round(float(np.mean([r["catch"][0] for r in reps])), 2), catch_n=reps[0]["catch"][1],
            disturbed_success_flags_mean=round(float(np.mean([r["disturbed_success_flags"][0] for r in reps])), 2),
            disturbed_success_n=reps[0]["disturbed_success_flags"][1]))
        print(f"T0+{sig}", res[f"T0+{int(sig * 1000)}mm"], flush=True)
    out["results"] = res
    # predictions
    c0 = res["T0_exact"]["r50"]["catch"][0]; c1 = res["T1_integrator"]["r50"]["catch"]; c2 = res["T2_learned"]["r50"]["catch"]
    f1_, f2_ = res["T1_integrator"]["r50"]["disturbed_success_flags"][0], res["T2_learned"]["r50"]["disturbed_success_flags"][0]
    out["W1"] = dict(t2_catch_rel=round(c2[0] / c0, 3) if c0 else None, t2_flags=f2_, met=c0 > 0 and c2[0] / c0 >= 0.8 and f2_ <= 2,
                     failed=c0 > 0 and (c2[0] / c0 < 0.5 or f2_ >= 5))
    out["W2"] = dict(t1_catch_pts_below_t2=round(100 * (c2[0] - c1[0]) / c1[1], 1) if c1[1] else None, t1_extra_flags=f1_ - f2_,
                     met=c1[1] > 0 and (100 * (c2[0] - c1[0]) / c1[1] >= 10 or f1_ - f2_ >= 3))
    ok = [s for s in (5, 10, 20, 40, 80) if res[f"T0+{s}mm"]["r50"]["catch_mean"] >= 0.9 * c0 and res[f"T0+{s}mm"]["r50"]["disturbed_success_flags_mean"] <= 2]
    budget = 0
    for s in (5, 10, 20, 40, 80):     # largest sigma such that it and every smaller one pass
        if s in ok:
            budget = s
        else:
            break
    out["W3"] = dict(budget_mm=budget, met=budget >= 20)
    json.dump(out, open(f"{a.out}/wm_twin.json", "w"), indent=1, default=str)
    for k in ("W0", "W1", "W2", "W3"):
        print(k, out[k])


if __name__ == "__main__":
    main()
