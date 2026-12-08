"""A red-team campaign: calibrate -> search -> confirm -> attribute cause (ablation) -> tag -> report.

Every episode spent is counted in `cost`, split into search / confirm / ablate / calibrate, so arms can be compared
at equal total cost. The executor runs batches of jobs (u, task, init, seed) and returns traces; for LIBERO it is a
pool of simulator workers talking to one policy server, for the stand-in it is a loop.
Python 3.8 compatible.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .framework import TAXONOMY, FailureRecord, classify, jerk_index, reversal_rate, severity, signature
from .search import ARMS, cell_key
from .space import ScenarioSpace
from .trace import Trace

Job = Tuple[np.ndarray, int, int, int]          # (u, task, init, seed)
Executor = Callable[[Sequence[Job]], List[Trace]]


def valid(tr: Trace) -> bool:
    """An episode that crashed (adapter error) or started from an invalid scene is spent but carries no outcome."""
    return not tr.info.get("error")


class CrashError(RuntimeError):
    pass


class Ledger:
    """Episode accounting. Crashes and timeouts (infrastructure faults) abort the campaign above max_crash_share.
    Invalid scenes (a scene edit made objects interpenetrate, or left the goal already satisfied) are a designed
    outcome of the validity rule, not a fault: they are counted and reported separately, and abort only above
    max_invalid_share (which would mean the validity check itself is broken). Neither carries an outcome."""

    def __init__(self, max_crash_share: float = 0.05, max_invalid_share: float = 0.25):
        self.cost = Counter()
        self.seed = 0
        self.max_crash_share = max_crash_share
        self.max_invalid_share = max_invalid_share
        self.errors = Counter()
        self.invalid_reasons = Counter()

    @staticmethod
    def is_invalid_scene(t) -> bool:
        return str(t.info.get("error") or "").startswith("invalid_scene")

    def charge(self, phase: str, traces) -> List[Trace]:
        """Count every episode under its phase; abort if crashes (or invalid scenes) exceed their limits."""
        self.cost[phase] += len(traces)
        for t in traces:
            if valid(t):
                continue
            e = str(t.info.get("error"))
            if self.is_invalid_scene(t):
                self.cost["invalid"] += 1
                self.invalid_reasons["goal satisfied at start" if "goal satisfied" in e else "interpenetration"] += 1
            else:
                self.cost["crashed"] += 1
                self.errors[e[:80]] += 1
        spent = self.spent()
        if spent >= 40 and self.cost["crashed"] > self.max_crash_share * spent:
            raise CrashError(f"crash share {self.cost['crashed']}/{spent} above {self.max_crash_share:.0%}: "
                             f"{self.errors.most_common(3)}")
        if spent >= 40 and self.cost["invalid"] > self.max_invalid_share * spent:
            raise CrashError(f"invalid-scene share {self.cost['invalid']}/{spent} above {self.max_invalid_share:.0%}: "
                             f"{self.invalid_reasons.most_common(3)}")
        return traces

    def spent(self) -> int:
        return int(sum(v for k, v in self.cost.items() if k not in ("crashed", "invalid")))

    def seeds(self, n):
        s = list(range(self.seed, self.seed + n)); self.seed += n
        return s


def calibrate(space: ScenarioSpace, run: Executor, n_tasks: int, n_init: int, n: int, ledger: Ledger,
              seed_base: int = 10 ** 7, init_range=None) -> Dict:
    """Nominal runs: baseline success rate, intrinsic failure rate, and the jerk reference for the CI rule."""
    lo, hi = init_range if init_range else (0, n_init)
    jobs = [(space.u_nominal(), k % n_tasks, lo + (k // n_tasks) % (hi - lo), seed_base + k) for k in range(n)]
    tr = [t for t in ledger.charge("calibrate", run(jobs)) if valid(t)]
    ok = [t for t in tr if t.success]
    j = [jerk_index(t.action[:t.steps]) for t in ok]
    r = [reversal_rate(t.action[:t.steps]) for t in ok]
    ref = dict(jerk=(float(np.mean(j)), float(np.std(j))), rev=(float(np.mean(r)), float(np.std(r)))) if ok else None
    return dict(n=n, success=float(np.mean([t.success for t in tr])), ref=ref,
                steps_mean=float(np.mean([t.steps for t in tr])))


def run_search(arm_name: str, space, run: Executor, n_tasks, n_init, budget: int, batch: int, rng, ledger: Ledger,
               p_nominal_group=0.5, seed_offset=0, init_range=None):
    arm = ARMS[arm_name](space, n_tasks, n_init, rng, p_nominal_group=p_nominal_group, init_range=init_range)
    if hasattr(arm, "budget_hint"):
        arm.budget_hint = budget
    found = []                     # (u, task, init, seed, trace)
    log = []
    spent = 0
    while spent < budget:
        n = min(batch, budget - spent)
        U, T, I = arm.propose(n)
        S = [seed_offset + s for s in ledger.seeds(n)]
        trs = ledger.charge("search", run([(u, int(t), int(i), s) for u, t, i, s in zip(U, T, I, S)]))
        spent += n
        ok = [k for k, tr in enumerate(trs) if valid(tr)]               # crashed episodes teach the search nothing
        arm.observe([U[k] for k in ok], [T[k] for k in ok], [I[k] for k in ok], [trs[k] for k in ok])
        for u, t, i, s, tr in zip(U, T, I, S, trs):
            log.append(dict(u=list(map(float, u)), task=int(t), init=int(i), seed=int(s), success=bool(tr.success),
                            error=tr.info.get("error"),
                            events=[e.get("kind") + (":" + e["why"] if e.get("why") else "") for e in tr.events]))
            if valid(tr) and not tr.success:
                found.append((np.asarray(u), int(t), int(i), int(s), tr))
    return found, log


def spread_pick(space, found, cap: int, rng):
    """Choose at most `cap` failures to confirm, round-robin across cells so confirmation covers kinds of failure."""
    by = defaultdict(list)
    for f in found:
        by[cell_key(space, f[0]) + (f[1],)].append(f)
    keys = list(by); rng.shuffle(keys)
    out = []
    while len(out) < cap and any(by[k] for k in keys):
        for k in keys:
            if by[k] and len(out) < cap:
                out.append(by[k].pop(0))
    return out


def confirm(space, run: Executor, found, n_rep: int, min_fail: int, cap: int, rng, ledger: Ledger):
    pick = spread_pick(space, found, cap, rng) if cap is not None else list(found)
    jobs = []
    for (u, t, i, s, tr) in pick:
        for r in range(n_rep):
            jobs.append((u, t, i, s * 100 + 1 + r))
    trs = ledger.charge("confirm", run(jobs))
    out = []
    for k, f in enumerate(pick):
        rr = [t for t in trs[k * n_rep:(k + 1) * n_rep] if valid(t)]
        nf = sum(not t.success for t in rr)
        out.append(dict(found=f, reruns=rr, n_fail=nf, reproducible=nf >= min_fail))
    return out


def ablate(space, run: Executor, conf, n_rep: int, restore_frac: float, cap: int, rng, ledger: Ledger,
           seed_offset: int = 0, adaptive_extra: int = 0):
    """Counterfactual cause attribution for each reproducible failure, in two stages.

    Stage 1, one-in: keep ONE active trigger group, reset all others to nominal. Groups under which the failure
    persists are *sufficient* causes. One sufficient group -> kind "single"; several -> "overdetermined" (independent
    triggering conditions that each fail the policy on their own).
    Stage 2, only if no group is sufficient alone: removal: reset ONE group, keep the rest. Groups whose removal
    restores success are *necessary*. Two or more -> "joint" (a conjunction: none fails alone); otherwise "compound"
    if resetting everything restores success, and "intrinsic" if the policy fails even at nominal.
    'Restored' means success rate up by >= restore_frac over the failing scenario's own re-run success rate;
    'persists' means not restored. Every episode is charged to the ablation budget.
    adaptive_extra > 0 (rules v1 runs): a variant whose success rate lands within a third of the restore threshold
    after n_rep runs is run adaptive_extra more times (fresh seeds) before deciding, since 1/3 vs 2/3 on three runs
    is where cause decisions flipped on re-ablation in Phase 2."""
    rep = [c for c in conf if c["reproducible"]]
    if cap is not None and len(rep) > cap:
        idx = rng.choice(len(rep), cap, replace=False)
        rep = [rep[j] for j in sorted(idx)]

    def batch(variants_by_c, tag_, reps=None, into=None):
        reps = range(n_rep) if reps is None else reps
        jobs, plan = [], []
        for c, variants in variants_by_c:
            u, t, i, s, _ = c["found"]
            for v, uv in variants:
                for r in reps:
                    jobs.append((uv, t, i, s * 1000 + (7 if tag_ == "in" else 307) + r + seed_offset))
                    plan.append((id(c), v))
        trs = ledger.charge("ablate", run(jobs)) if jobs else []
        out = into if into is not None else defaultdict(lambda: defaultdict(list))
        for (cid, v), tr in zip(plan, trs):
            if valid(tr):
                out[cid][v].append(tr.success)
        return out

    def refine(variants_by_c, res, tag_):
        """Re-run variants whose rate sits within 1/3 of the restore threshold (adaptive_extra more each)."""
        if adaptive_extra <= 0:
            return
        todo = []
        for c, variants in variants_by_c:
            base = 1.0 - c["n_fail"] / max(1, len(c["reruns"]))
            amb = [(v, uv) for v, uv in variants
                   if res[id(c)][v] and abs(np.mean(res[id(c)][v]) - base - restore_frac) < 1 / 3 - 1e-9]
            if amb:
                todo.append((c, amb))
        batch(todo, tag_, reps=range(n_rep, n_rep + adaptive_extra), into=res)

    # stage 1: one-in (plus the all-reset nominal check)
    v1 = []
    for c in rep:
        u = c["found"][0]; act = space.active_groups(u)
        vs = [(("only", g), space.reset_groups(u, [h for h in act if h != g])) for g in act]
        vs.append((("all",), space.reset_groups(u, act)))
        v1.append((c, vs))
    r1 = batch(v1, "in")
    refine(v1, r1, "in")
    # stage 2: removal, only where nothing was sufficient alone
    v2 = []
    for c in rep:
        u = c["found"][0]; act = space.active_groups(u)
        base = 1.0 - c["n_fail"] / max(1, len(c["reruns"]))
        c["_base"] = base
        suff = [g for g in act if r1[id(c)][("only", g)] and np.mean(r1[id(c)][("only", g)]) - base < restore_frac]
        c["_suff"] = suff
        if not suff and len(act) > 1:
            v2.append((c, [(("drop", g), space.reset_groups(u, [g])) for g in act]))
    r2 = batch(v2, "out")
    refine(v2, r2, "out")
    for c in rep:
        u = c["found"][0]; act = space.active_groups(u); base = c["_base"]; suff = c["_suff"]
        allv = r1[id(c)][("all",)]
        nominal_ok = (bool(allv) and np.mean(allv) - base >= restore_frac) if act else False
        nec = [g for g in act if id(c) in r2 and r2[id(c)][("drop", g)]
               and np.mean(r2[id(c)][("drop", g)]) - base >= restore_frac]
        if not act or not nominal_ok:
            kind, cause = "intrinsic", []
        elif len(suff) == 1:
            kind, cause = "single", suff
        elif len(suff) > 1:
            kind, cause = "overdetermined", suff
        elif len(act) == 1:
            kind, cause = "single", list(act)
        elif len(nec) >= 2:
            kind, cause = "joint", nec
        else:
            # one necessary group but nothing sufficient alone means the rest of the cause is a disjunction of the
            # other groups (e.g. perception AND (actuation OR timing)): the cause is the whole active set
            kind, cause = "compound", list(act)
        detail = {"+".join(v): float(np.mean(x)) for v, x in list(r1[id(c)].items()) + list(r2.get(id(c), {}).items())}
        c["ablation"] = dict(active=act, sufficient=suff, necessary=nec, nominal_ok=bool(nominal_ok), kind=kind,
                             base_success=base, detail=detail)
        c["cause"] = cause
        c["cause_kind"] = kind
    return rep


def tag(space, conf, ref, task_names):
    records = []
    for k, c in enumerate(conf):
        if not c["reproducible"]:
            continue
        u, t, i, s, tr0 = c["found"]
        fails = [tr0] + [x for x in c["reruns"] if not x.success]
        sigs = [signature(x, ref) for x in fails]
        sig = sigs[0]
        stab = float(np.mean([z.manifestation == sig.manifestation for z in sigs]))
        cause = c.get("cause"); kind = c.get("cause_kind", "unattributed")
        cl = classify(sig, cause if cause is not None else [], kind)
        if kind == "overdetermined" and cl["family"] == "UNX":
            for g in cause:                       # each sufficient group is its own triggering condition
                cg = classify(sig, [g], "single")
                if cg["family"] != "UNX":
                    cl = dict(cg, matched=cg["matched"] + ["(overdetermined)"]); break
        if cause is None:                         # not ablated: family from manifestation-only rules
            cl = classify(sig, [], "unattributed")
        ev = "E2" if "ablation" in c else "E1"
        # v0.7: the task NAME is in the id (task indices repeat across suites and collided for 14 Spatial/Object pairs)
        sid = hashlib.sha1(json.dumps([list(map(float, u)), task_names[t], i]).encode()).hexdigest()[:10]
        rec = FailureRecord(id=sid, task=task_names[t], scenario=space.decode(u), u=list(map(float, u)),
                            active_groups=space.active_groups(u), repro=dict(runs=1 + len(c["reruns"]), failures=len(fails)),
                            cause=list(cause or []), cause_kind=kind, manifestation=sig.manifestation,
                            flags=sig.flags, family=cl["family"], matched_rules=cl["matched"], evidence=ev,
                            rules_version=TAXONOMY,
                            severity=severity(sig), exemplar=dict(task=t, init=i, seed=s, info=tr0.info))
        records.append(dict(record=rec, sig=sig, stability=stab, ablated="ablation" in c, conf=c))
    return records


def type_key(r):
    rec = r["record"]
    return (rec.family, tuple(sorted(rec.cause)), rec.manifestation)


ATTRIBUTABLE = ("single", "overdetermined", "joint", "compound")


def summarise(records, ledger: Ledger, n_found: int, n_conf: int, n_search_valid: int):
    """V1 denominator: reproducible failures whose cause was attributed (intrinsic failures, which have no trigger,
    are reported separately). V4 numerator: failures found x the reproducibility rate measured on the confirmed
    sample, so it is not capped by the confirmation limit."""
    abl = [r for r in records if r["ablated"]]
    att = [r for r in abl if r["record"].cause_kind in ATTRIBUTABLE]
    fam = Counter(r["record"].family for r in att)
    unx = fam.get("UNX", 0)
    repro_rate = (len(records) / n_conf) if n_conf else None
    timing = [r for r in att if "timing" in r["record"].cause]
    return dict(cost=dict(ledger.cost), total_cost=ledger.spent(),
                crashed=int(ledger.cost.get("crashed", 0)), crash_reasons=dict(ledger.errors.most_common(5)),
                invalid_scenes=int(ledger.cost.get("invalid", 0)), invalid_reasons=dict(ledger.invalid_reasons),
                search_valid=n_search_valid, failures_found=n_found, confirmed_attempted=n_conf,
                reproducible=len(records), repro_rate=repro_rate,
                est_reproducible=(n_found * repro_rate) if repro_rate is not None else None,
                ablated=len(abl), attributed=len(att), intrinsic=sum(r["record"].cause_kind == "intrinsic" for r in abl),
                distinct_types=len(set(type_key(r) for r in att)),
                families=dict(fam), unexplained=unx, unexplained_share=(unx / len(att)) if att else None,
                ambiguous_share=(float(np.mean([len(r["record"].matched_rules) > 1 for r in att])) if att else None),
                timing_share=(len(timing) / len(att)) if att else None,
                tag_stability=(float(np.mean([r["stability"] for r in records])) if records else None),
                cause_kinds=dict(Counter(r["record"].cause_kind for r in abl)))


def run_campaign(space, run: Executor, task_names, n_init, arm: str, cfg: Dict, rng_seed: int, calib=None):
    rng = np.random.default_rng(rng_seed)
    ledger = Ledger(cfg.get("max_crash_share", 0.05), cfg.get("max_invalid_share", 0.25)); ledger.seed = rng_seed * 10 ** 6
    n_tasks = len(task_names)
    ir = tuple(cfg["init_range"]) if cfg.get("init_range") else None
    if calib is None:
        calib = calibrate(space, run, n_tasks, n_init, cfg["n_calib"], ledger, init_range=ir)
    found, log = run_search(arm, space, run, n_tasks, n_init, cfg["search_budget"], cfg["batch"], rng, ledger,
                            p_nominal_group=cfg["p_nominal_group"], init_range=ir)
    conf = confirm(space, run, found, cfg["n_confirm"], cfg["min_fail"], cfg["confirm_cap"], rng, ledger)
    ablate(space, run, conf, cfg["n_ablate"], cfg["restore_frac"], cfg["ablate_cap"], rng, ledger,
           seed_offset=cfg.get("ablate_seed_offset", 0), adaptive_extra=cfg.get("ablate_adaptive", 0))
    recs = tag(space, conf, calib["ref"], task_names)
    summ = summarise(recs, ledger, len(found), len(conf), sum(1 for x in log if not x.get("error")))
    summ["search_events"] = dict(Counter(k for x in log for k in x.get("events", [])))   # fired vs skipped, why
    return dict(arm=arm, seed=rng_seed, calib=calib, summary=summ, records=recs, log=log)


DEFAULT_CFG = dict(n_calib=40, search_budget=400, batch=40, p_nominal_group=0.5, n_confirm=3, min_fail=2,
                   confirm_cap=60, n_ablate=3, restore_frac=0.5, ablate_cap=40, init_range=None,
                   ablate_seed_offset=0, max_crash_share=0.05, max_invalid_share=0.25)
# restore_frac: a trigger group is a cause if resetting it alone raises the success rate by at least this much over
# the failing scenario's own re-run success rate.
