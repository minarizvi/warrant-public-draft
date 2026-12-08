"""Mac day summary: scores F0–F4 as registered (MAC_DAY_NOTE_2026-11-08.md) and puts the CPU droplet numbers beside them.
Writes results/mac/summary.json and prints a plain table. Read-only on all inputs.

  python scripts/mac_summary.py --mac results/mac --ref ../ref/results
"""
import argparse, glob, hashlib, json, math, os, pickle, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUB24 = {0, 4, 8, 12}


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - h), 3), round(min(1, c + h), 3)]


def J(p):
    return json.load(open(p)) if os.path.exists(p) else None


def uhash(u):
    return hashlib.sha1(np.round(np.asarray(u, float), 6).tobytes()).hexdigest()[:8]


# ------------------------------------------------------------------ F1
def f1(mac, ref):
    from adapters.libero_env import make_space
    lat = J(f"{mac}/f1_latency_r50/latency.json")
    if not lat:
        return None
    S = make_space(); ia, io = S.names.index("act_delay"), S.names.index("obs_latency")
    cond_of = {}
    for c in lat["conditions"]:
        u = S.u_nominal(); u[ia] = S.params[ia].encode(c["act_delay"]); u[io] = S.params[io].encode(c["obs_latency"])
        cond_of[uhash(u)] = (c["act_delay"], c["obs_latency"])
    out = {}  # (d,l) -> {(t,i): success}
    for f in glob.glob(f"{mac}/cache_f1_r50/*.pkl"):
        tr = pickle.load(open(f, "rb")); v = os.path.basename(tr.info.get("video", ""))
        if "f1_latency_r50/" not in tr.info.get("video", "") or tr.info.get("error"):
            continue
        h = v.split("_")[3]
        if h in cond_of:
            out.setdefault(cond_of[h], {})[(tr.info["task"], tr.info["init"])] = bool(tr.success)
    nom = out.get((0, 0), {})
    rows = []
    for c in lat["conditions"]:
        k = (c["act_delay"], c["obs_latency"]); o = out.get(k, {})
        s24 = [v for (t, i), v in o.items() if i in SUB24]
        flips = sum(o[s] != nom[s] for s in o if s in nom); flips24 = sum(o[s] != nom[s] for s in o if s in nom and s[1] in SUB24)
        rows.append(dict(cmd_ms=50 * k[0], obs_ms=50 * k[1], success72=c["success"], n72=c["n"], ci95=c["ci95"], flips72=flips,
                         success24=round(np.mean(s24), 3) if s24 else None, n24=len(s24), flips24=flips24))
    by = {(r["cmd_ms"], r["obs_ms"]): r for r in rows}
    n0, n3 = by[(0, 0)]["success72"], by[(150, 0)]["success72"]
    pf1 = dict(nominal=n0, cmd150=n3, drop_points=round(100 * (n0 - n3), 1), met=abs(n0 - n3) <= 0.10)
    pr4 = dict(flips24_obs100=by[(0, 100)]["flips24"], flips24_obs200=by[(0, 200)]["flips24"],
               met=by[(0, 100)]["flips24"] <= 3 and by[(0, 200)]["flips24"] <= 3)
    # CPU per-scene nominal outcomes at re-plan 50 on the 24 scenes (from the droplet's disturbance rows)
    cpu = {(r["task"], r["init"]): r["nominal_ok"] for r in J(f"{ref}/smolvla_disturb_r50/disturb.json")["rows"]}
    agree = sum(nom.get(s) == v for s, v in cpu.items() if s in nom)
    cpu_lat = J(f"{ref}/smolvla_budget/latency.json")
    cpu_rows = {(50 * c["act_delay"], 50 * c["obs_latency"]): c["success"] for c in cpu_lat["conditions"]}
    for r in rows:
        r["cpu_success24"] = cpu_rows.get((r["cmd_ms"], r["obs_ms"]))
    return dict(rows=rows, P_F1=pf1, P_R4_desc=pr4, F0b_nominal_agreement_24=dict(agree=agree, n=len([s for s in cpu if s in nom]),
                met=agree >= 22), wall_s=lat.get("wall_s"), errors=lat.get("crashed_or_invalid"),
                shift=(J(f"{mac}/f1_shift_r50.json") or {}).get("summary"))


# ------------------------------------------------------------------ F2
def summ(rows):
    ok = [r for r in rows if not r.get("error")]; app = [r for r in ok if r["applied"]]; an = [r for r in app if r["nominal_ok"]]
    k = sum(r["ok"] for r in an)
    med = lambda v: float(np.median(v)) if v else None
    return dict(n=len(ok), applied=len(app), nominal_success=round(np.mean([r["nominal_ok"] for r in ok]), 3) if ok else None,
                recovered=[k, len(an)], recovered_rate=round(k / len(an), 3) if an else None, ci95=wilson(k, len(an)),
                div_step_median=med([r["div_step"] for r in app if r["div_step"] is not None]),
                rms_mm_median=med([r["rms_mm_first_window"] for r in app if r["rms_mm_first_window"] is not None]))


def pdis(R):
    """R[(replan, dir)] -> rows. PREREG_DISTURB P-D1..P-D4, pooled over directions (addendum 1)."""
    pool = {rp: [dict(r, dir=d) for (p, d), rows in R.items() if p == rp for r in rows] for rp in (50, 10)}
    s50, s10 = summ(pool[50]), summ(pool[10])
    d1 = dict(r50_div_median=s50["div_step_median"], r50_rms_median=s50["rms_mm_median"], r10_div_median=s10["div_step_median"])
    d1["met"] = (d1["r50_div_median"] or 0) >= 45 and (d1["r50_rms_median"] or 1e9) < 20 and (d1["r10_div_median"] or 1e9) <= 25
    d1["failed"] = (d1["r50_div_median"] or 0) < 35 or (d1["r10_div_median"] or 0) > 40
    (k50, n50), (k10, n10) = s50["recovered"], s10["recovered"]
    diff = 100 * ((k10 / n10 if n10 else 0) - (k50 / n50 if n50 else 0))
    d2 = dict(r50=[k50, n50], r10=[k10, n10], diff_points=round(diff, 1), more_scenes=k10 - k50, underpowered=min(n50, n10) < 12)
    d2["met"] = diff >= 20 and (k10 - k50) >= 4; d2["killed"] = diff <= 5 and (k10 - k50) <= 1
    by = lambda rp: {(r["dir"], r["task"], r["init"]): r for r in pool[rp] if not r.get("error") and r["applied"]}
    b50, b10 = by(50), by(10)
    both = [s for s in b50 if s in b10 and b50[s]["ok"] and b10[s]["ok"]]
    d3 = dict(n=len(both), extra_vs_own_nominal=float(np.median([b50[s]["steps"] - b50[s]["steps_nominal"] for s in both])) if both else None,
              extra_vs_r10=float(np.median([b50[s]["steps"] - b10[s]["steps"] for s in both])) if both else None)
    d3["met"] = bool(both) and d3["extra_vs_own_nominal"] >= 20 and d3["extra_vs_r10"] >= 10
    lo = wilson(k10, n10)[0]
    d4 = dict(r10_recovery=round(k10 / n10, 3) if n10 else None, wilson_lo=lo, met=bool(n10) and k10 / n10 >= 0.25 and (lo or 0) > 0.05,
              policy_property=bool(n10) and k10 / n10 <= 0.10)
    return dict(pooled_r50=s50, pooled_r10=s10, P_D1=d1, P_D2=d2, P_D3=d3, P_D4=d4)


def f2(mac, ref):
    R, R24, per = {}, {}, {}
    for rp in (50, 10):
        for a, d in ((0, "+x"), (1, "+y")):
            j = J(f"{mac}/f2_disturb_r{rp}_a{a}/disturb.json")
            if not j:
                return None
            R[(rp, d)] = j["rows"]; R24[(rp, d)] = [r for r in j["rows"] if r["init"] in SUB24]
            per[f"r{rp}{d}"] = dict(all72=summ(j["rows"]), sub24=summ(R24[(rp, d)]), wall_s=j["summary"]["wall_s"],
                                    skipped_why=j["summary"]["skipped_why"])
    C = {}
    for rp in (50, 10):
        for nm, d in (("smolvla_disturb", "+x"), ("smolvla_disturb_y", "+y")):
            C[(rp, d)] = J(f"{ref}/{nm}_r{rp}/disturb.json")["rows"]
            per[f"r{rp}{d}"]["cpu24"] = summ(C[(rp, d)])
    return dict(per_run=per, mac72=pdis(R), mac24=pdis(R24), cpu24=pdis(C), P_F2="not run (needs pi0.5 block E, CUDA only)")


# ------------------------------------------------------------------ F3, F4
def f3(mac, ref):
    v = J(f"{mac}/f3_gate_v3/verdict.json")
    if not v:
        return None
    keep = lambda d: {k: d.get(k) for k in ("calibration", "G0", "G1_r50", "G1_r10", "G2", "G3", "G4", "v3")}
    E = v["episodes"]
    fail = [x for x in E if x["cond"] != "nominal" and x["applied"] and not x["success"] and x["replan"] == 50]
    succ = [x for x in E if x["success"] and x["replan"] == 50]
    m = dict(miss_on_r50_failures=[sum(x["fire"]["miss"] is not None for x in fail), len(fail)],
             pred_on_r50_successes=[sum(x["pred_fire"] is not None for x in succ), len(succ)])
    c = J(f"{ref}/gate_v3/verdict_r50.json") or {}
    return dict(mac=keep(v), mac_headline=m, cpu=keep(c))


def f4(mac):
    c = J(f"{mac}/f4_rnd_s201/campaign.json")
    if not c:
        return None
    from collections import Counter
    R = [r["record"] for r in c["records"]]
    single = [r for r in R if r.get("cause_kind") == "single"]
    att = [r for r in R if r.get("cause_kind") in ("single", "overdetermined", "joint", "compound")]
    ts = sum(list(r["cause"]) == ["timing"] for r in single)
    pf3 = dict(single_cause_failures=len(single), timing_only=ts, share=round(ts / len(single), 3) if single else None,
               ci95=wilson(ts, len(single)), met=bool(single) and ts / len(single) < 0.5, failed=bool(single) and ts / len(single) >= 0.7)
    v5 = dict(attributed=len(att), timing_in_cause=sum("timing" in r["cause"] for r in att))
    return dict(summary=c["summary"], P_F3=pf3, exp2_style_V5=v5, records=len(R),
                cause_counts=dict(Counter("+".join(r["cause"]) or r.get("cause_kind", "?") for r in R)),
                families=dict(Counter(r.get("family") for r in R)), kinds=dict(Counter(r.get("cause_kind") for r in R)),
                nominal_success=c["calib"].get("success") if isinstance(c.get("calib"), dict) else None, wall_s=c["meta"]["wall_s"])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mac", default="results/mac"); ap.add_argument("--ref", default="../ref/results")
    a = ap.parse_args()
    out = dict(F0=J(f"{a.mac}/f0/f0.json"), F0_diag_sim=J(f"{a.mac}/f0/diag_sim.json"), F0_cpu_policy=J(f"{a.mac}/f0_cpu/f0.json"),
               F1=f1(a.mac, a.ref), F2=f2(a.mac, a.ref), F3=f3(a.mac, a.ref), F4=f4(a.mac))
    json.dump(out, open(f"{a.mac}/summary.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k not in ("F0", "F0_diag_sim", "F0_cpu_policy")}, indent=1, default=str)[:20000])


if __name__ == "__main__":
    main()
