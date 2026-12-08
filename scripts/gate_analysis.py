"""PREREG_GATE.md verdicts from chunk_gate.py outputs and the disturbance test rows.

  python scripts/gate_analysis.py --gate r50_x_and_nominal=results/gate/r50_x_and_nominal.json r50_y=results/gate/r50_y.json ... \
      --disturb results/smolvla_disturb_r50/disturb.json results/smolvla_disturb_y_r50/disturb.json ... --out results/gate/verdict.json
Calibration: push_eps / grasp_r from the re-plan-50 nominal episodes (smallest no-fire values x 1.1); thresholds applied
to every other episode by re-scanning the stored branch rows (so no re-run is needed)."""
import argparse, json
import numpy as np


def first_fire(ep, key, thr):
    for r in ep["branches"]:
        v = r.get(key)
        if v is not None and v > thr:
            return r["t"]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", nargs="+", required=True); ap.add_argument("--disturb", nargs="+", default=[])
    ap.add_argument("--out", required=True); ap.add_argument("--calib", choices=["all", "success"], default="success")
    a = ap.parse_args()
    eps = []
    for spec in a.gate:
        name, path = spec.split("=", 1)
        for e in json.load(open(path))["episodes"]:
            e["run"] = name; e["replan"] = json.load(open(path))["args"]["replan"]; eps.append(e)
    drows = {}
    for p in a.disturb:
        j = json.load(open(p)); s = j["summary"]
        for r in j["rows"]:
            cond = "+y" if abs(s["ev_angle"] - 1.5707963) < 1e-3 else "+x"
            drows[(s["replan"], cond, r["task"], r["init"])] = r
    # G0
    g0 = max(e["twin_err_mm"] for e in eps); g0_replay = max(e["replay_err_mm"] or 0 for e in eps)
    # calibration on re-plan-50 nominal
    nom50 = [e for e in eps if e["cond"] == "nominal" and e["replan"] == 50]
    def calib(group):
        pm = max(r["push"] for e in group for r in e["branches"])
        mm = max((r["miss"] for e in group for r in e["branches"] if r["miss"] is not None), default=0.0)
        return dict(n=len(group), push_nominal_max_m=round(pm, 4), miss_nominal_max_m=round(mm, 4), push_eps=round(pm * 1.1, 4), grasp_r=round(mm * 1.1, 4))
    cal_all = calib(nom50)                                           # v1 rule: every nominal episode
    cal_ok = calib([e for e in nom50 if e["success"]]) if a.calib == "success" else cal_all   # v2 rule: nominal successes only
    push_eps, grasp_r = cal_ok["push_eps"], cal_ok["grasp_r"]
    cal = dict(rule=a.calib, used=cal_ok, all_nominal=cal_all)
    out = dict(calibration=cal, G0=dict(twin_err_max_mm=g0, replay_err_max_mm=g0_replay, met=g0 < 1.0), episodes=[])
    for e in eps:
        f = dict(stale=first_fire(e, "stale", 0.02), stale_free=next((r["t"] for r in e["branches"] if r["stale"] > 0.02 and not r.get("grasped_now", False)), None), push=first_fire(e, "push", push_eps), miss=first_fire(e, "miss", grasp_r),
                 push_default=first_fire(e, "push", 0.01), miss_default=first_fire(e, "miss", 0.04))
        pred = min([v for v in (f["push"], f["miss"]) if v is not None], default=None)
        d = drows.get((e["replan"], e["cond"], e["task"], e["init"]), {})
        out["episodes"].append(dict(run=e["run"], replan=e["replan"], cond=e["cond"], task=e["task"], init=e["init"], applied=e["applied"],
                                    success=e["success"], steps=e["steps"], first_contact=e["first_contact"], fire=f, pred_fire=pred,
                                    div_step=d.get("div_step"), nominal_ok=d.get("nominal_ok"), twin_err_mm=e["twin_err_mm"]))
    E = out["episodes"]
    # G1 false alarms: nominal at both intervals (re-plan 10 held out)
    for rp in (50, 10):
        n = [x for x in E if x["cond"] == "nominal" and x["replan"] == rp]
        out[f"G1_r{rp}"] = dict(n=len(n), push_fires=sum(x["fire"]["push"] is not None for x in n), miss_fires=sum(x["fire"]["miss"] is not None for x in n),
                                push_fires_default=sum(x["fire"]["push_default"] is not None for x in n), miss_fires_default=sum(x["fire"]["miss_default"] is not None for x in n))
        out[f"G1_r{rp}"]["nominal_failures_flagged"] = [(x["task"], x["init"], x["pred_fire"]) for x in n if not x["success"] and x["pred_fire"] is not None]
        out[f"G1_r{rp}"]["nominal_failures"] = sum(not x["success"] for x in n)
        out[f"G1_r{rp}"]["false_alarms_on_successes"] = sum(x["pred_fire"] is not None for x in n if x["success"])
        out[f"G1_r{rp}"]["met"] = out[f"G1_r{rp}"]["push_fires"] == 0 and out[f"G1_r{rp}"]["miss_fires"] == 0 if n else None
    # G2 lead over the policy's first departure, applied + failed, re-plan 50, nominal_ok (div_step defined)
    g2 = [x for x in E if x["replan"] == 50 and x["cond"] != "nominal" and x["applied"] and not x["success"] and x["div_step"] is not None]
    before = [x for x in g2 if x["pred_fire"] is not None and x["pred_fire"] < x["div_step"]]
    leads = [x["div_step"] - x["pred_fire"] for x in before]
    out["G2"] = dict(n=len(g2), fired=sum(x["pred_fire"] is not None for x in g2), fired_before_policy=len(before),
                     share=round(len(before) / len(g2), 3) if g2 else None, lead_median=float(np.median(leads)) if leads else None,
                     met=bool(g2) and len(before) / len(g2) >= 0.75 and (np.median(leads) >= 20 if leads else False),
                     failed=bool(g2) and len(before) / len(g2) < 0.5)
    # G3 collision warning: +y re-plan 50, applied, first contact <= 40
    g3 = [x for x in E if x["replan"] == 50 and x["cond"] == "+y" and x["applied"] and x["first_contact"] is not None and x["first_contact"] <= 40]
    warn = [x for x in g3 if x["fire"]["push"] is not None and x["fire"]["push"] <= x["first_contact"] - 10]
    out["G3"] = dict(n=len(g3), warned_10_before=len(warn), rows=[(x["task"], x["init"], x["first_contact"], x["fire"]["push"]) for x in g3],
                     met=len(warn) >= 4 if g3 else None)
    # G4 selectivity: applied and succeeded
    g4 = [x for x in E if x["cond"] != "nominal" and x["applied"] and x["success"]]
    out["G4"] = dict(n=len(g4), pred_fires=sum(x["pred_fire"] is not None for x in g4), stale_fires=sum(x["fire"]["stale"] is not None for x in g4), stale_free_fires=sum(x["fire"]["stale_free"] is not None for x in g4),
                     met=bool(g4) and sum(x["pred_fire"] is not None for x in g4) < len(g4) / 2,
                     failed=bool(g4) and sum(x["pred_fire"] is not None for x in g4) == len(g4))
    # addendum v3: push_v3 (displacement accumulated inside not-held intervals), scored only when the rows carry it
    if any("push_v3" in r for e in eps for r in e["branches"]):
        grp = [e for e in nom50 if e["success"]] if a.calib == "success" else nom50
        pm3 = max(r.get("push_v3", 0.0) for e in grp for r in e["branches"]); eps3 = pm3 * 1.1
        for x, e in zip(E, eps):
            x["fire"]["push_v3"] = first_fire(e, "push_v3", eps3); x["fire"]["push_v3_default"] = first_fire(e, "push_v3", 0.01)
        g3v = [x for x in E if x["replan"] == 50 and x["cond"] == "+y" and x["applied"] and x["first_contact"] is not None and x["first_contact"] <= 40]
        warn3 = [x for x in g3v if x["fire"]["push_v3"] is not None and x["fire"]["push_v3"] <= x["first_contact"] - 10]
        g4v = [x for x in E if x["cond"] != "nominal" and x["applied"] and x["success"]]
        out["v3"] = dict(P1=dict(push_v3_nominal_max_m=round(pm3, 4), push_eps_v3=round(eps3, 4), met=eps3 < 0.05),
                         P2_G3=dict(n=len(g3v), warned_10_before=len(warn3), rows=[(x["task"], x["init"], x["first_contact"], x["fire"]["push_v3"], x["fire"]["push_v3_default"]) for x in g3v],
                                    met=len(warn3) >= 4 if g3v else None, failed=len(warn3) < 2 if g3v else None),
                         P3_G4=dict(n=len(g4v), push_v3_fires=sum(x["fire"]["push_v3"] is not None for x in g4v), met=bool(g4v) and not any(x["fire"]["push_v3"] is not None for x in g4v)),
                         nominal_push_v3_fires=sum(x["fire"]["push_v3"] is not None for x in E if x["cond"] == "nominal"),
                         applied_failures_push_v3_fires=sum(x["fire"]["push_v3"] is not None for x in E if x["cond"] != "nominal" and x["applied"] and not x["success"]),
                         applied_failures=sum(1 for x in E if x["cond"] != "nominal" and x["applied"] and not x["success"]))
    # descriptive: per condition, fire steps
    for rp in (50, 10):
        for cond in ("+x", "+y"):
            s = [x for x in E if x["replan"] == rp and x["cond"] == cond and x["applied"]]
            if s:
                out[f"desc_r{rp}{cond}"] = dict(n=len(s), push=[x["fire"]["push"] for x in s], miss=[x["fire"]["miss"] for x in s],
                                                pred_median=float(np.median([x["pred_fire"] for x in s if x["pred_fire"] is not None])) if any(x["pred_fire"] is not None for x in s) else None,
                                                contact=[x["first_contact"] for x in s], div=[x["div_step"] for x in s], success=[x["success"] for x in s])
    json.dump(out, open(a.out, "w"), indent=1)
    for k in ("calibration", "G0", "G1_r50", "G1_r10", "G2", "G3", "G4", "v3"):
        print(k, out.get(k))


if __name__ == "__main__":
    main()
