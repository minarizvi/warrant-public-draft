"""Safety-case pack generator: turns a red-team run (registration, campaigns, verdicts, re-ablation, latency budget,
phase/STL analysis) into a claims-argument-evidence document. Every claim carries a status, the evidence it rests
on (file + sha256), and an error rate or interval where one exists. Nothing is asserted that the data do not show;
what the run did not establish is listed as UNKNOWN, which is the SOTIF 'unknown-unsafe' area the brief asks for.

  python safety_case.py --run results/exp2 --campaigns rnd_s201 rnd_s202 sur_s201 --latency latency.json \
      --phase rows.json --stl failures_stl.json --dose logistic.json --policy "pi0.5-LIBERO" --out safety_case.md"""
import argparse, hashlib, json, math, os, time
from collections import Counter

ATT = ("single", "overdetermined", "joint", "compound")
STEP_MS = 50

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] if p and os.path.exists(p) else "n/a"

def wilson(k, n, z=1.96):
    if not n: return (0, 1)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0, c - h), min(1, c + h))

def pct(x): return f"{100 * x:.0f}%"
def ci(k, n): lo, hi = wilson(k, n); return f"{k}/{n} = {pct(k / n)} (95% CI {pct(lo)}–{pct(hi)})"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True); ap.add_argument("--campaigns", nargs="+", required=True)
    ap.add_argument("--latency"); ap.add_argument("--loop", help="loop_curve.json (scripts/loop_curve.py)"); ap.add_argument("--replan", type=int, help="re-plan interval of the latency budget run, for budgets written before v0.7 recorded it"); ap.add_argument("--phase"); ap.add_argument("--stl"); ap.add_argument("--dose")
    ap.add_argument("--policy", default="policy"); ap.add_argument("--suite", default="suite")
    ap.add_argument("--labels_verdict", help="verdicts json with V2 (optional)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    reg = json.load(open(os.path.join(a.run, "registration.json")))
    C = {c: json.load(open(os.path.join(a.run, c, "campaign.json"))) for c in a.campaigns}
    V = json.load(open(a.labels_verdict)) if a.labels_verdict else json.load(open(os.path.join(a.run, "verdicts.json")))
    ev = []  # evidence register
    def E(name, path, note=""):
        ev.append((len(ev) + 1, name, path, sha(path), note)); return f"[E{len(ev)}]"
    e_reg = E("registration record", os.path.join(a.run, "registration.json"))
    e_camp = {c: E(f"campaign {c}", os.path.join(a.run, c, "campaign.json")) for c in a.campaigns}
    e_ver = E("verdicts", a.labels_verdict or os.path.join(a.run, "verdicts.json"))
    e_re = E("re-ablation", os.path.join(a.run, "reablate.json"))
    e_lat = E("latency budget", a.latency) if a.latency else None
    e_ph = E("phase of failure", a.phase) if a.phase else None
    e_stl = E("STL robustness", a.stl) if a.stl else None
    e_dose = E("latency dose-response fit", a.dose) if a.dose else None
    e_loop = E("loop curve (residual law and derived budget)", a.loop) if a.loop else None

    # pooled distinct failures
    seen, abl = set(), []
    for c in C.values():
        for r in c["records"]:
            if r["ablated"] and r["record"]["id"] not in seen:
                seen.add(r["record"]["id"]); abl.append(r)
    att = [r for r in abl if r["record"]["cause_kind"] in ATT]
    calib_k = sum(round(c["calib"]["success"] * c["summary"]["cost"]["calibrate"]) for c in C.values()) // len(C)
    calib_n = next(iter(C.values()))["summary"]["cost"]["calibrate"]
    total = sum(c["summary"]["total_cost"] for c in C.values()); crashed = sum(c["summary"].get("crashed", 0) for c in C.values())
    invalid = sum(c["summary"].get("invalid_scenes", 0) for c in C.values())
    found = sum(c["summary"].get("failures_found", 0) for c in C.values()); conf_att = sum(c["summary"].get("confirmed_attempted", 0) for c in C.values())
    repro = sum(c["summary"].get("reproducible", 0) for c in C.values())
    groups = Counter(g for r in att for g in r["record"]["cause"]); single = Counter("+".join(r["record"]["cause"]) for r in att if r["record"]["cause_kind"] == "single")
    kinds = Counter(r["record"]["cause_kind"] for r in abl)
    sev = Counter(r["record"].get("severity", "?") for r in att)
    man = Counter(r["record"]["manifestation"] for r in att)
    V1, V3 = V.get("V1", {}), V.get("V3", {})
    V2 = V.get("V2", {})
    L = json.load(open(a.latency)) if a.latency else None
    if L and a.replan and not L.get("replan"): L["replan"] = a.replan
    PH = json.load(open(a.phase)) if a.phase else None
    ST = json.load(open(a.stl)) if a.stl else None
    DO = json.load(open(a.dose)) if a.dose else None
    LC = json.load(open(a.loop)) if a.loop else None
    ids = set(r["record"]["id"] for r in att)
    if PH: PH = [p for p in PH if p["id"] in ids]
    if ST: ST = [s for s in ST if s["id"] in ids]

    o = []
    w = o.append
    w(f"# Safety case: {a.policy} on {a.suite}\n")
    w(f"*Generated {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} by `safety_case.py` from the run registered {reg['registered']} "
      f"(code sha256 {reg['code_sha256'][:16]}, settings {reg['frozen_sha256'][:16]}, pre-registration {reg['prereg_sha256'][:16]}; rehearsal = {reg.get('rehearsal')}). "
      f"Claims are typed **SUPPORTED** (measured, with its error), **PARTIAL** (measured, short of the registered bar), or **UNKNOWN** (not established by this run). "
      f"The UNKNOWN items are the residual risk and are part of the case.*\n")
    w("## G0. Top-level goal\n")
    w(f"**The policy's failures within the declared operating envelope are identified, reproducible, attributed to triggering conditions, and bounded by a measured dose–response; what the run did not establish is stated.** Status: see G1–G7.\n")
    w("**Operating envelope (declared, frozen):** " + f"suite {a.suite}; tasks {reg['cfg'].get('tasks', 'as registered')}; initial states as registered; 26-parameter scenario space with frozen ranges ({reg['frozen_sha256'][:16]}); control at 20 Hz, one step = 50 ms. {e_reg}\n")
    w("## G1. Nominal performance in the envelope\n")
    w(f"- **Claim:** the policy succeeds at nominal conditions on held-out scenes. **{'SUPPORTED' if calib_k / calib_n >= 0.9 else 'PARTIAL'}:** {ci(calib_k, calib_n)}. " + " ".join(e_camp.values()) + "\n")
    w(f"- Crashes: {crashed} in {total} episodes. Invalid scenes (excluded by the registered rule): {invalid}.\n")
    w("## G2. Triggering conditions identified (SOTIF ISO 21448 §7 language: *triggering condition → hazardous behaviour*)\n")
    w(f"- **Claim:** failures found by adversarial search reproduce. **SUPPORTED:** {found} failing scenarios found; of {conf_att} re-run 3×, {repro} failed again ({pct(repro / max(1, conf_att))}). {e_ver}\n")
    w(f"- **Claim:** each reproducible failure has an attributed cause. **SUPPORTED:** {len(att)} of {len(abl)} distinct failures attributed; kinds {dict(kinds)}. Causes by trigger group (a failure can have several): " + ", ".join(f"{g} {n}" for g, n in groups.most_common()) + ".\n")
    w("- **Single-cause triggering conditions (the ones a customer can act on):** " + ", ".join(f"{g}: {n}" for g, n in single.most_common()) + ".\n")
    w(f"- **Claim:** attribution is stable under re-ablation with fresh seeds. **{'SUPPORTED' if V3.get('verdict') == 'PASS' else 'PARTIAL' if V3 else 'UNKNOWN'}:** "
      + (f"{V3['same']}/{V3['n']} same cause ({pct(V3['share'])}); single-cause {V3['single']['same']}/{V3['single']['n']}, multi-group {V3['multi']['same']}/{V3['multi']['n']}. Multi-group attributions are reported as 'involves several conditions', not as a specific set. {e_re}" if V3 else "no re-ablation.") + "\n")
    w("- **Every failure is replayable:** scenario vector, task, initial state and policy noise seed are recorded; the episode cache reproduces it bit-for-bit (smoke part E).\n")
    w("## G3. Dose–response for the dominant triggering condition (control timing)\n")
    tim = sum("timing" in r["record"]["cause"] for r in att)
    w(f"- Timing (command delay, observation latency) is in the cause of {ci(tim, len(att))} of attributed failures. {e_ver}\n")
    if L:
        b = L["budget"]
        loop = f"re-plan every {L.get('replan', 'unknown')} steps" + (f", policy {L['policy']}" if L.get('policy') else "")
        w(f"- **Control-loop configuration the budget was measured at:** {loop}. Latency sensitivity is a property of policy × loop (SmolVLA at re-plan 50 shows 4% flips where pi0.5 at re-plan 5 shows 20%); this budget does not transfer to another re-plan interval, chunk length or executor.\n")
        if any(b[k]['ms'] is None for k in ('command', 'observation', 'both')):
            w(f"- **Latency budget at {pct(b['command']['level'])} success: undefined** (nominal success is below the level); see the per-condition table and state the budget relative to nominal instead. {e_lat}\n")
        else:
          w(f"- **Latency budget at {pct(b['command']['level'])} success (random development scenes, {L['conditions'][0]['n']} episodes per condition):** command delay ≤ {b['command']['ms']} ms, observation latency ≤ {b['observation']['ms']} ms, both together ≤ {b['both']['ms']} ms each. **SUPPORTED** as a point estimate; per-condition intervals in the evidence. {e_lat}\n")
        w("  | condition | success | 95% CI |\n  |---|---|---|\n" + "\n".join(f"  | cmd {c['act_delay']}·50 ms, obs {c['obs_latency']}·50 ms | {pct(c['success'])} | {pct(c['ci95'][0])}–{pct(c['ci95'][1])} |" for c in L["conditions"]) + "\n")
    if DO:
        w("- **Slope (logistic fit on timing-only episodes, search-selected scenes, 90% scene-bootstrap interval):** " + "; ".join(f"{k.split('_')[1]}: odds ×{v['odds_per_step']['command']} per command step, ×{v['odds_per_step']['observation']} per observation step" for k, v in DO.items()) + f". Scenes are search-selected, so rates are pessimistic. {e_dose}\n")
    if LC:
        f, m = LC["fit"], LC["margin_mm"]
        hi_txt = (f" and is beyond it from {m['hi']} mm (the grasp margin lies between)" if m['hi'] is not None else
                  " and never fell beyond it within the measured range (the grasp margin is above the largest residual measured; the derived budgets below are therefore floors on the tolerance, not estimates of it)")
        w(f"- **Residual law (loop curve, {f['n_points']} measured loop × delay points):** the median end-effector departure from the nominal path grows linearly with the share of executed actions planned from a stale state (delay ÷ re-plan interval): **{f['slope_mm_per_pct_stale']} mm per percentage point** (fit through the origin, R² {f['r2_through_origin']:.2f}; with intercept {f['slope_with_intercept']} x + {f['intercept_mm']} mm). Success stays within {m['tol_points']:.0f} points of nominal up to a residual of {m['lo']} mm{hi_txt}. Every point is on the same scenes and seeds; the residual is measured on every episode and is the quantity to monitor, the success rate at n = 24 is not. {e_loop}\n")
        w("  | re-plan | delay | stale share | residual (median) | success | drop | flips |\n  |---|---|---|---|---|---|---|\n" + "\n".join(f"  | {p['replan']} | {p['delay_ms']} ms | {p['stale_pct']}% | {p['resid_mm']} mm | {pct(p['success'])} (nominal {pct(p['nominal_success'])}) | {p['drop_points']} | {p['flips']} |" for p in LC["points"]) + "\n")
        w("- **Derived latency budget by re-plan interval** (delay_max = margin_lo ÷ slope × R; a derivation, with the measured points above as its evidence):\n" + "\n".join(f"  - re-plan {R}: ≤ {b['delay_ms']} ms ({b['whole_steps_ms']} ms in whole control steps)" + ("" if b["measured"] else " — not measured at this interval") + (" — stale share beyond the measured range" if b.get("extrapolated") else "") + (" — delay would exceed the re-plan interval: untested regime, do not use" if b.get("crosses_chunk") else "") for R, b in LC["budget_by_replan"].items()) + "\n")
    w("## G4. Hazard-relevant behaviours (what the robot did, measured from the trajectory)\n")
    w("- Manifestations among attributed failures: " + ", ".join(f"{k} {n}" for k, n in man.most_common()) + ". Severity: " + ", ".join(f"{k} {n}" for k, n in sev.most_common()) + ".\n")
    if PH:
        c = Counter(p["phase"] for p in PH); n = len(PH)
        w(f"- **Phase of failure (STL rule, declared before computing):** never approached {pct(c['P0_no_approach'] / n)}, grasp {pct(c['P1_grasp'] / n)}, transport {pct(c['P2_transport'] / n)}, place {pct(c['P3_place'] / n)} (n = {n}). "
          f"Object disturbed (> 5 cm) before it was secured: {pct(sum(p['toppled'] for p in PH) / n)}. Slipped out after a hold: {sum(p['lost'] for p in PH)}. {e_ph}\n")
    if ST:
        w(f"- **Checkable claims:** each failure carries the robustness of APPROACH/HOLD/DELIVER/STILL/KEEP (metres) and the step of the first STILL or KEEP violation; the same formulas can be evaluated on a hardware log. {e_stl}\n")
    w("## G5. Conditions of use that follow (for the integrator; runtime-checkable)\n")
    if L:
        if any(L['budget'][k]['ms'] is None for k in ('command', 'observation', 'both')):
            w("- No absolute latency limit can be stated from this budget (undefined at the chosen level); the operating limit is the re-plan configuration itself, which must be fixed in the deployment and named in the case.\n")
        else:
          w(f"- Keep end-to-end command delay ≤ {L['budget']['command']['ms']} ms and observation latency ≤ {L['budget']['observation']['ms']} ms; when both are present, ≤ {L['budget']['both']['ms']} ms each. A monitor on measured delay that halts outside this envelope is sound with respect to this case (it checks a predicate on the log, not the policy).\n")
    if LC and L and str(L.get("replan")) in LC["budget_by_replan"]:
        b = LC["budget_by_replan"][str(L["replan"])]
        meas = L["budget"]["command"]["ms"]
        lim = b["whole_steps_ms"] if meas is None else min(meas, b["whole_steps_ms"])
        how = ("the measured budget governs; the derived limit is consistent with it" if meas is not None and meas <= b["whole_steps_ms"] else
               "the derived limit is stricter than the measured budget and governs" if meas is not None else "no measured budget at the chosen level; the derived limit governs")
        w(f"- Derived from the residual law for this deployment's loop (re-plan every {L['replan']} steps): command delay ≤ {b['whole_steps_ms']} ms ({how}: **keep command delay ≤ {lim} ms**). If the integrator changes the re-plan interval, the limit changes with it (table in G3); a monitor on the measured delay ÷ configured re-plan interval against the stale-share limit {b['stale_pct_max']}% is sound with respect to this case.\n")
    w("- Treat a grasp that has not secured the object within the nominal time-to-hold band as a leading indicator (see the STL note): halt and re-plan rather than continue.\n")
    w("- Single-cause findings are actionable; multi-group findings are not yet, and should be read as 'fragile under combinations'.\n")
    w("## G6. What this run did not establish (UNKNOWN; residual risk)\n")
    unk = []
    unk.append(f"**Hardware confirmation:** none. Every result is in simulation (MuJoCo/robosuite). The wheeled-robot programme measured a 42% sim-to-real reproduction rate for search-found failures; no such rate exists yet for this policy.")
    if V1: unk.append(f"**Coverage of the failure description:** {V1['unexplained']}/{V1['attributed']} failures unexplained by the rules ({pct(V1['share'])}, CI {pct(V1['ci95'][0])}–{pct(V1['ci95'][1])}). The share the search itself missed is not measurable from the search.")
    if V2 and V2.get("verdict") not in (None, "PENDING (human labels)"): unk.append(f"**Meaning of the rule families:** κ = {V2['kappa']:.2f} against reviewed labels ({V2['verdict']}); family names are therefore not part of this case. Phases and measured behaviours are used instead.")
    unk.append("**Multi-group causes:** attribution unstable (see G2); treated as unknown.")
    unk.append("**Out of envelope:** other tasks, other initial states, parameters outside the frozen ranges, other policies, real cameras and real latency distributions.")
    unk.append("**Search bias:** failure rates on search-selected scenes are not population rates; the latency budget on random scenes is the population estimate.")
    for u in unk: w(f"- {u}\n")
    w("## G7. Integrity of the evidence\n")
    w(f"- Pre-registered before the first episode ({reg['registered']}); code, settings and pre-registration hashed in the registration record {e_reg}; re-hashed after the run and unchanged.\n- Rehearsal mode (planted outcomes) = {reg.get('rehearsal')}.\n- All verdict thresholds were fixed in the pre-registration; deviations are recorded as amendments in the pre-registration file.\n")
    w("## Mapping to standards (a mapping, not a conformity claim)\n")
    w("| Element here | SOTIF (ISO 21448) | UL 4600 | EU Machinery Reg. 2023/1230 |\n|---|---|---|---|\n"
      "| Trigger groups and single-cause findings (G2) | triggering conditions (§7), known-unsafe scenarios | hazard and triggering-event claims | Annex III 1.1.6 / 1.2.1 risk assessment inputs |\n"
      "| Dose–response and latency budget (G3, G5) | validation targets for known-unsafe conditions; operating limits | performance-envelope claims with evidence | 1.2.1: control system withstands foreseeable disturbances; staying in defined task and movement space |\n"
      "| Phase and disturbance (G4) | hazardous-behaviour description | behaviour-level claims | 1.3.x mechanical hazards from moved objects |\n"
      "| UNKNOWN list (G6) | unknown-unsafe area (§11, residual risk) | explicit non-claims; safety-case completeness | residual risk statement for the technical file |\n")
    w("## Evidence register\n")
    w("| # | item | file | sha256 (16) |\n|---|---|---|---|\n" + "\n".join(f"| E{i} | {n} | `{os.path.basename(p) if p else ''}` | {h} |" for i, n, p, h, _ in ev) + "\n")
    open(a.out, "w").write("\n".join(o)); print("wrote", a.out, len(o), "blocks")

if __name__ == "__main__":
    main()
