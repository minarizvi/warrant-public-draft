"""Predictive runtime verification of the committed action chunk ("chunk gate"), evaluated retrospectively.

An open-loop policy commits to a chunk of R actions; nothing it does in the next R steps depends on the world. The
gate asks, at step t, whether the REMAINING committed actions, executed from the CURRENT world state, violate a
specification. Here the model of "what will happen" is the simulator itself (a digital twin: exact in simulation; on
hardware its fidelity is the stated assumption), and the verified component is the specification checker.

The gate is evaluated by replaying cached episodes from their recorded actions (no policy server), branching the
MuJoCo state every --every steps (and at the disturbance event step), rolling out the remaining committed actions,
checking the spec on the predicted trajectory, then restoring the state. Because the replay executes the same actions
the real episode did, every prediction can be compared with what actually happened next: that is the twin-exactness
check, reported as max |predicted - actual| over all branches (expected ~0 in simulation).

Specification (v0, three monitors; each reports the first step at which it fires):
  stale      |target_now - target_when_planned| > --stale-eps                       (needs only object tracking)
  push       in the predicted remainder the target moves > --push-eps in xy while the gripper is open
             (the committed chunk will shove the object: a collision the policy cannot see)
  miss       in the predicted remainder the gripper closes (command > 0) farther than --grasp-r from the target's
             current position (the committed chunk will close on empty space)
  table      predicted end-effector z < table_z + --table-margin (kept for completeness)

  WRT_REPLAN=50 WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip python scripts/chunk_gate.py \
      --cache results/cache_smolvla_flip --filter smolvla_disturb_y_r50/ --replan 50 --every 5 --out results/gate_y_r50.json
Writes one record per episode: per-branch rows (t, horizon, flags, quantities) plus episode-level first-fire steps,
the actual outcome, actual first contact step, and the twin-exactness error."""
import argparse, collections, copy, glob, json, math, os, pickle, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import LiberoAdapter, make_space, paraphrase, LIBERO_DUMMY_ACTION, WAIT  # noqa: E402
from warrant_rt import frozen  # noqa: E402

CAMS = ("agentview_image", "robot0_eye_in_hand_image")
MJ_FIELDS = ("qpos", "qvel", "act", "qacc", "qacc_warmstart", "ctrl", "qfrc_applied", "xfrc_applied", "mocap_pos", "mocap_quat", "userdata", "plugin_state", "act_dot")
GRIP_CLOSED = 0.05      # |q0 - q1| below this = closed (open ~0.078, closed ~0.017 on the Panda gripper in LIBERO)


class GateAdapter(LiberoAdapter):
    # --- simulator state snapshot/restore: MuJoCo state plus the controller/gripper state robosuite keeps in python
    # v2: robosuite's MjSimState holds only time/qpos/qvel; the solver warm-start (qacc_warmstart), act and ctrl were not
    # restored in v1, so branches perturbed the main rollout in contact phases (replay error up to 110 mm, twin error up
    # to 57 mm). v2 snapshots the MjData state fields (MJ_FIELDS) and restores them without a constraint solve.
    def _snap(self, inner, act_q, rng):
        import mujoco
        r = inner.robots[0]
        ctl = {k: copy.deepcopy(getattr(r.controller, k)) for k in ("goal_pos", "goal_ori", "torques", "ee_pos", "ee_ori_mat", "ee_pos_vel", "ee_ori_vel", "joint_pos", "joint_vel") if hasattr(r.controller, k)}
        grip = copy.deepcopy(getattr(r.gripper, "current_action", None))
        d = inner.sim.data._data
        mj = {k: np.array(getattr(d, k), copy=True) for k in MJ_FIELDS}
        return dict(mj=mj, time=float(d.time), act_q=copy.deepcopy(act_q), timestep=inner.timestep, cur_time=inner.cur_time, done=inner.done,
                    ctl=ctl, grip=grip, rng=copy.deepcopy(rng.bit_generator.state), recent=copy.deepcopy(getattr(r, "recent_qpos", None)))

    def _restore(self, inner, s, act_q, rng):
        import mujoco
        r = inner.robots[0]
        m, d = inner.sim.model._model, inner.sim.data._data
        for k, v in s["mj"].items():
            getattr(d, k)[...] = v
        d.time = s["time"]
        mujoco.mj_fwdPosition(m, d); mujoco.mj_fwdVelocity(m, d)   # kinematics for the controller; no constraint solve, so qacc_warmstart stays as restored
        act_q.clear(); act_q.extend(s["act_q"])
        inner.timestep = s["timestep"]; inner.cur_time = s["cur_time"]; inner.done = s["done"]
        for k, v in s["ctl"].items():
            setattr(r.controller, k, copy.deepcopy(v))
        if s["grip"] is not None:
            r.gripper.current_action = copy.deepcopy(s["grip"])
        rng.bit_generator.state = copy.deepcopy(s["rng"])

    def _exec(self, env, x, a_cmd, act_q, rng):
        a = np.array(a_cmd, dtype=float)
        a[:6] = a[:6] * x["act_scale"] + rng.normal(0, x["act_noise"], 6)
        a[:6] = np.clip(a[:6], -1, 1)
        act_q.append(a); a_exec = act_q.popleft()
        return env.step(a_exec.tolist())

    def replay_gate(self, x, task, init, seed, actions, every, replan, a):
        rng = np.random.default_rng(seed)
        env, inits = self._env(task)
        env.seed(int(seed % (2 ** 31)))
        env.reset()
        self._apply_model(env, x)
        obs = env.set_init_state(inits[init % len(inits)])
        inner = env.env
        tgt = self._target_name(inner)
        others = [n for n in inner.objects_dict if n != tgt]
        distractors = [n for n in others if n not in inner.obj_of_interest]
        inner.sim.forward()
        base_depths = self._depths(inner)
        self._move_object(inner, tgt, (x["tgt_dx"], x["tgt_dy"]), x["tgt_yaw"])
        if x["distractor_shift"] > 0 and distractors:
            tp = np.array(inner.sim.data.body_xpos[inner.obj_body_id[tgt]])
            for n in distractors:
                op = np.array(inner.sim.data.body_xpos[inner.obj_body_id[n]])
                v = tp[:2] - op[:2]; dist = np.linalg.norm(v)
                if dist > 1e-6:
                    self._move_object(inner, n, v / dist * min(x["distractor_shift"], max(0.0, dist - 0.06)), 0.0)
        inner.sim.forward()
        if self._penetration(inner, baseline=base_depths) is not None:
            return dict(error="invalid_scene")
        obs = env.regenerate_obs_from_state(env.get_sim_state())
        fingers = set()
        for key in ("left_finger", "right_finger"):
            for nm in inner.robots[0].gripper.important_geoms[key]:
                fingers.add(inner.sim.model.geom_name2id(nm))
        paraphrase(self.tasks[task], int(x["paraphrase"]), x["typo_rate"], rng)     # same rng draws as run()
        act_q = collections.deque([np.array(LIBERO_DUMMY_ACTION)] * int(x["act_delay"]))
        T = self.max_steps
        ev_t = int(x["ev_time"] * T); events = []
        for _ in range(WAIT):
            obs, _, _, _ = env.step(LIBERO_DUMMY_ACTION)
        z0 = float(inner.sim.data.body_xpos[inner.obj_body_id[tgt]][2])
        table_z = self._table_z(inner)
        tpos = lambda: np.array(inner.sim.data.body_xpos[inner.obj_body_id[tgt]])
        E, TG, CT, GR = [], [], [], []
        branches = []; twin_err = 0.0; pending = []   # pending: (t_abs, predicted eef) to compare with the real run
        pre_event_pending = []; twin_err_pre = 0.0      # predictions from branches planned before the applied disturbance
        t_plan = 0; target_at_plan = tpos()
        t = 0; done = False
        while t < min(T, len(actions)):
            if x["ev_mag"] > 0.0016 and t == ev_t:
                zt = float(tpos()[2])
                if zt - z0 < 0.02 and not self._touching(inner, fingers):
                    ang = x["ev_angle"]
                    j = inner.objects_dict[tgt].joints[-1]
                    q_before = np.array(inner.sim.data.get_joint_qpos(j))
                    d0 = self._goal_dist(inner, tgt); pre = self._depths(inner)
                    self._move_object(inner, tgt, (x["ev_mag"] * math.cos(ang), x["ev_mag"] * math.sin(ang)), 0.0)
                    inner.sim.forward()
                    d1 = self._goal_dist(inner, tgt)
                    why = ("toward the goal" if self._goal_met(inner) or (d1 < 0.15 and d1 < d0) else
                           "interpenetration" if self._penetration(inner, baseline=pre) is not None else None)
                    if why:
                        inner.sim.data.set_joint_qpos(j, q_before); inner.sim.forward()
                        events.append(dict(t=t, kind="interaction_skipped", why=why))
                    else:
                        events.append(dict(t=t, kind="interaction", mag=float(x["ev_mag"])))
                        # predictions made before the world changed are void (they are what the gate exists to catch):
                        # keep their worst discrepancy as twin_err_pre_event, exclude them from the twin-exactness measure
                        stale_pred = pending; pending = []
                        pre_event_pending.extend(stale_pred)
            if x["img_noise"] > 0:                       # keep the rng in step with run() (two image draws)
                rng.normal(0, x["img_noise"], (128, 128, 3)); rng.normal(0, x["img_noise"], (128, 128, 3))
            if t % replan == 0:
                t_plan = t; target_at_plan = tpos()
            # ---- the gate: branch, roll out the remaining committed actions, check, restore
            if t % every == 0 or t == ev_t:
                rem = actions[t: t_plan + replan]
                snap = self._snap(inner, act_q, rng)
                for nm in CAMS:                                   # no rendering inside a branch (the twin needs no images)
                    inner.modify_observable(nm, "enabled", False); inner.modify_observable(nm, "active", False)
                tnow = tpos(); P, PT, PG, PC, PA = [], [], [], [], []
                for k in range(len(rem)):
                    if inner.done: break
                    o, _, _, _ = self._exec(env, x, rem[k], act_q, rng)
                    P.append(np.array(o["robot0_eef_pos"])); gq = o["robot0_gripper_qpos"]; PG.append(float(abs(gq[0] - gq[1])))
                    PT.append(tpos()); PC.append(self._touching(inner, fingers)); PA.append(float(rem[k][6]))
                self._restore(inner, snap, act_q, rng)
                for nm in CAMS:
                    inner.modify_observable(nm, "enabled", True); inner.modify_observable(nm, "active", True)
                if not len(P): break
                P = np.array(P); PT = np.array(PT); PG = np.array(PG); PA = np.array(PA)
                for k in range(len(P)):
                    pending.append((t + k, P[k]))
                PC = np.array(PC, bool)
                disp = np.linalg.norm((PT[:, :2] - tnow[:2]), axis=1)
                open_mask = PG > GRIP_CLOSED
                push_v1 = float(disp[open_mask].max()) if open_mask.any() else 0.0      # v1 definition (gripper gap), kept for comparison
                free = ~PC                                                                # v2: the fingers are not touching the target
                push = float(disp[free].max()) if free.any() else 0.0
                # v3 (PREREG_GATE addendum v3): a shove is target displacement accumulated INSIDE an interval where the
                # target is not held (held = close command AND finger contact). Measured from the interval's own start,
                # so the carry before a release is not charged to the free steps after it (the v2 defect).
                held = PC & (PA > 0); push_v3 = 0.0; k0 = None
                for k in range(len(PT) + 1):
                    if k < len(PT) and not held[k]:
                        if k0 is None: k0 = k
                    elif k0 is not None:
                        start = PT[k0 - 1] if k0 > 0 else tnow
                        push_v3 = max(push_v3, float(np.linalg.norm(PT[k0:k, :2] - start[:2], axis=1).max())); k0 = None
                closing = np.where((PA > 0) & (np.r_[True, PA[:-1] <= 0]))[0]      # steps where the close command starts
                miss = max([float(np.linalg.norm(P[c] - tnow)) for c in closing], default=None)
                row = dict(t=t, h=len(rem), stale=float(np.linalg.norm(tnow[:2] - target_at_plan[:2])),
                           push=push, push_v1=push_v1, push_v3=push_v3, grasped_now=bool(self._touching(inner, fingers)), miss=miss, min_dist=float(np.linalg.norm(P - tnow, axis=1).min()), end_dist=float(np.linalg.norm(P[-1] - tnow)),
                           min_z=float(P[:, 2].min()), contact_pred=bool(np.any(PC)), first_contact_pred=int(np.argmax(PC)) if PC.any() else None, closes=int(len(closing)),
                           # predicted target xy path (mm), contact and close-command flags, so monitors can be re-defined without a re-run
                           pt_xy_mm=np.round(PT[:, :2] * 1000).astype(int).tolist(), pc=PC.astype(int).tolist(), pa_close=(PA > 0).astype(int).tolist())
                branches.append(row)
            obs, _, done, _ = self._exec(env, x, actions[t], act_q, rng)
            E.append(np.array(obs["robot0_eef_pos"])); gq = obs["robot0_gripper_qpos"]; GR.append(float(abs(gq[0] - gq[1])))
            TG.append(tpos()); CT.append(self._touching(inner, fingers))
            # twin-exactness: predictions made for this step vs what happened
            keep = []
            for (ta, pe) in pending:
                if ta == t: twin_err = max(twin_err, float(np.linalg.norm(pe - E[-1])))
                elif ta > t: keep.append((ta, pe))
            pending = keep
            keep = []
            for (ta, pe) in pre_event_pending:
                if ta == t: twin_err_pre = max(twin_err_pre, float(np.linalg.norm(pe - E[-1])))
                elif ta > t: keep.append((ta, pe))
            pre_event_pending = keep
            t += 1
            if done:
                break
        E = np.array(E); CT = np.array(CT, bool)
        first = lambda key, thr: next((r["t"] for r in branches if r[key] is not None and r[key] > thr), None)
        applied = any(e["kind"] == "interaction" for e in events)
        return dict(task=task, init=init, seed=int(seed), success=bool(done), steps=len(E), applied=applied, events=events,
                    twin_err_mm=round(twin_err * 1000, 3), twin_err_pre_event_mm=round(twin_err_pre * 1000, 3), first_contact=int(np.argmax(CT)) if CT.any() else None,
                    fire=dict(stale=first("stale", a.stale_eps), push=first("push", a.push_eps), miss=first("miss", a.grasp_r),
                              table=next((r["t"] for r in branches if r["min_z"] < table_z + a.table_margin), None)),
                    table_z=table_z, branches=branches, eef=E.round(4).tolist())


def uhash(u):
    import hashlib
    return hashlib.sha1(np.round(np.asarray(u, float), 6).tobytes()).hexdigest()[:8]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="libero_goal"); ap.add_argument("--task-ids", type=int, nargs="+", default=[1, 2, 4, 6, 8, 9])
    ap.add_argument("--cache", nargs="+", required=True); ap.add_argument("--filter", default="")
    ap.add_argument("--replan", type=int, required=True); ap.add_argument("--every", type=int, default=5)
    ap.add_argument("--max-steps", type=int, default=300); ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--inits", type=int, nargs="*", default=None); ap.add_argument("--conds", nargs="*", default=None)
    ap.add_argument("--stale-eps", type=float, default=0.02); ap.add_argument("--push-eps", type=float, default=0.01)
    ap.add_argument("--grasp-r", type=float, default=0.04); ap.add_argument("--table-margin", type=float, default=0.0)
    ap.add_argument("--ev-mag", type=float, default=0.06); ap.add_argument("--ev-step", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    # candidate scenario vectors, matched to traces by the u-hash in the video file name
    S0 = make_space(); cands = {uhash(S0.u_nominal()): ("nominal", S0.decode(S0.u_nominal()))}
    rr = dict(frozen.load().get("ranges", {})); rr["ev_time"] = [0.0, max(0.6, float(rr.get("ev_time", [0.15, 0.6])[1]))]
    S1 = make_space(rr)
    for ang, nm in ((0.0, "+x"), (1.5707963, "+y")):
        u1 = S1.u_nominal()
        for name, val in (("ev_mag", a.ev_mag), ("ev_time", a.ev_step / a.max_steps), ("ev_angle", ang)):
            i = S1.names.index(name); u1[i] = S1.params[i].encode(val)
        cands[uhash(u1)] = (nm, S1.decode(u1))
    traces = []
    for d in a.cache:
        for f in sorted(glob.glob(os.path.join(d, "*.pkl"))):
            tr = pickle.load(open(f, "rb")); v = tr.info.get("video", "")
            if a.filter and a.filter not in v: continue
            h = os.path.basename(v).split("_")[3] if v else ""
            if h not in cands: continue
            if a.inits is not None and int(tr.info["init"]) not in a.inits: continue
            if a.conds is not None and cands[h][0] not in a.conds: continue
            traces.append((cands[h], tr))
    if a.n: traces = traces[: a.n]
    print(f"{len(traces)} traces to replay ({collections.Counter(c[0] for c, _ in traces)})", flush=True)
    ad = GateAdapter(suite=a.suite, task_ids=a.task_ids, replan_steps=a.replan, max_steps=a.max_steps, max_envs=2)
    out = []; t0 = time.time()
    for (cond, x), tr in traces:
        s = time.time()
        r = ad.replay_gate(x, tr.info["task"], tr.info["init"], tr.info["seed"], np.asarray(tr.action, float), a.every, a.replan, a)
        r.update(cond=cond, success_recorded=bool(tr.success), steps_recorded=int(tr.steps),
                 replay_err_mm=round(float(np.abs(np.array(r.get("eef", [])) - tr.eef[: len(r.get("eef", []))]).max() * 1000), 3) if "eef" in r else None,
                 wall_s=round(time.time() - s))
        out.append(r)
        print(f"{cond} t{r['task']} i{r['init']} applied={r.get('applied')} success={r.get('success')}/{tr.success} steps={r.get('steps')}/{tr.steps} "
              f"replay_err={r['replay_err_mm']}mm twin_err={r.get('twin_err_mm')}mm fire={r.get('fire')} contact={r.get('first_contact')} {r['wall_s']}s", flush=True)
        json.dump(dict(args=vars(a), episodes=out), open(a.out, "w"))
    print("done", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
