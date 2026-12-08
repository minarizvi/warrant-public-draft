"""LIBERO adapter: runs one perturbed episode of a LIBERO task against a policy served over websocket (openpi's
protocol: pi0.5-LIBERO via `scripts/serve_policy.py --env LIBERO`; any other policy behind the same protocol works).

Written against LIBERO (Lifelong-Robot-Learning/LIBERO @ master), robosuite 1.4.1 and openpi's examples/libero/main.py.
First run 2 Nov 2026 on a CPU droplet (OSMesa) against scripts/dummy_server.py: see results/cpu_smoke.json. The smoke test
(scripts/smoke_libero.py) exercises every perturbation once and checks the nominal success rate before any
registered run. Python 3.8 compatible (the LIBERO client venv is 3.8, numpy 1.22).

Perturbations, by trigger group (ranges are the DEV defaults; the development phase may narrow them, see prereg):
  perception   light_scale, light_dx, cam_dx/dy/dz, cam_pan_deg, cam_tilt_deg, fovy_delta, obj_tint and table_tint
               (texture replaced by a flat colour, so the change is visible even on a dark object),
               img_noise (applied to both camera images before the policy sees them)
  language     paraphrase (rule-based rewrites of the instruction), typo_rate
  scene        tgt_dx, tgt_dy, tgt_yaw (the manipulated object), distractor_shift (other movable objects)
  dynamics     mass_scale, friction_scale (manipulated object)
  actuation    act_noise, act_scale
  timing       act_delay (commands executed k steps late), obs_latency (the policy sees the frame from k steps ago)
  interaction  ev_mag, ev_time, ev_angle (an external agent slides the object mid-episode, if it is not lifted or
               held, and never toward the goal or into another body: a slide that satisfies the goal, ends
               within GOAL_R of the goal object and closer than before, or interpenetrates > 5 mm is undone and
               logged as skipped)
Invalid scenes (no outcome, not a failure): the edits make objects interpenetrate > 5 mm deeper than in LIBERO's
unedited initial state (which can itself overlap by several mm before objects settle), or the goal is already
satisfied when the policy starts.
"""
from __future__ import annotations

import collections
import math
import os
import pathlib
from typing import Dict, List, Optional

import numpy as np

from warrant_rt.space import Param, ScenarioSpace
from warrant_rt.trace import Trace

LIBERO_DUMMY_ACTION = [0.0] * 6 + [-1.0]
RES = 256
MAX_STEPS = dict(libero_spatial=220, libero_object=280, libero_goal=300, libero_10=520, libero_90=400)
WAIT = 10
GOAL_R = 0.15          # m: an interaction slide may not bring the target this close to the goal object


def make_space(ranges: Optional[Dict] = None) -> ScenarioSpace:
    """The 26-parameter space. `ranges` ({name: [lo, hi]}) overrides the development defaults; when None, the
    frozen ranges from WRT_FROZEN apply if set (Amendment 1)."""
    from warrant_rt import frozen
    sp = _default_space()
    rr = frozen.load().get("ranges", {}) if ranges is None else ranges
    for p in sp.params:
        if p.name in rr:
            p.lo, p.hi = (int(v) for v in rr[p.name]) if p.kind == "int" else (float(v) for v in rr[p.name])
            assert p.lo <= p.nominal <= p.hi or p.kind == "cat", p.name
    return sp


def _default_space() -> ScenarioSpace:
    P = Param
    return ScenarioSpace([
        P("light_scale", "perception", 0.3, 1.25, 1.0), P("light_dx", "perception", -1.5, 1.5, 0.0),
        P("cam_dx", "perception", -0.04, 0.04, 0.0), P("cam_dy", "perception", -0.04, 0.04, 0.0),
        P("cam_dz", "perception", -0.04, 0.04, 0.0), P("cam_pan_deg", "perception", -6.0, 6.0, 0.0),
        P("cam_tilt_deg", "perception", -6.0, 6.0, 0.0), P("fovy_delta", "perception", -6.0, 6.0, 0.0),
        P("obj_tint", "perception", 0.0, 1.0, 0.0), P("table_tint", "perception", 0.0, 1.0, 0.0),
        P("img_noise", "perception", 0.0, 12.0, 0.0),
        P("paraphrase", "language", 0, 5, 0, kind="cat", n_cat=6), P("typo_rate", "language", 0.0, 0.15, 0.0),
        P("tgt_dx", "scene", -0.04, 0.04, 0.0), P("tgt_dy", "scene", -0.04, 0.04, 0.0),
        P("tgt_yaw", "scene", -0.6, 0.6, 0.0), P("distractor_shift", "scene", 0.0, 0.04, 0.0),
        P("mass_scale", "dynamics", 0.5, 2.5, 1.0), P("friction_scale", "dynamics", 0.3, 1.5, 1.0),
        P("act_noise", "actuation", 0.0, 0.15, 0.0), P("act_scale", "actuation", 0.8, 1.25, 1.0),
        P("act_delay", "timing", 0, 3, 0, kind="int"), P("obs_latency", "timing", 0, 4, 0, kind="int"),
        P("ev_mag", "interaction", 0.0, 0.08, 0.0),
        P("ev_time", "interaction", 0.15, 0.6, 0.15, requires="ev_mag"),
        P("ev_angle", "interaction", 0.0, 6.283, 0.0, requires="ev_mag"),
    ] + ([P("replan_steps", "timing", 5, 50, int(os.environ.get("WRT_REPLAN", 5)), kind="int")]
         if os.environ.get("WRT_SWEEP_REPLAN") == "1" else []), meta=dict(env="libero"))


# ----------------------------------------------------------------------------------------------- rehearsal only
def planted_causes(x) -> List[frozenset]:
    """TEST MODE (WRT_FAKE_SUCCESS=1, never in a real run): the outcome is decided by planted triggering conditions,
    not by the policy, so the whole pipeline can be rehearsed on real LIBERO episodes without a GPU and checked for
    whether ablation recovers the planted cause. Each entry is a set of groups that together cause failure."""
    out = []
    if x["act_delay"] >= 2:
        out.append(frozenset({"timing"}))
    if abs(x["tgt_dx"]) > 0.025 or abs(x["tgt_dy"]) > 0.025:
        out.append(frozenset({"scene"}))
    if x["act_noise"] > 0.1:
        out.append(frozenset({"actuation"}))
    if x["light_scale"] < 0.5 and int(x["paraphrase"]) in (3, 4, 5):     # a joint cause: perception AND language
        out.append(frozenset({"perception", "language"}))
    return out


def planted_success(x) -> bool:
    return not planted_causes(x)


# ----------------------------------------------------------------------------------------------- language
SYN = [("pick up", "grab"), ("place", "put"), ("put", "place"), ("turn on", "switch on"), ("open", "pull open"),
       ("close", "shut"), ("push", "slide")]


def paraphrase(text: str, k: int, typo_rate: float, rng: np.random.Generator) -> str:
    t = text.strip()
    if k == 1:
        for a, b in SYN:
            if a in t:
                t = t.replace(a, b, 1); break
    elif k == 2:
        t = "please " + t + " for me"
    elif k == 3:
        t = "your task: " + t
    elif k == 4:
        t = t + " carefully"
    elif k == 5:
        t = "Robot, " + t[:1].upper() + t[1:] + "."
    if typo_rate > 0:
        words = t.split(" ")
        for i, w in enumerate(words):
            if len(w) > 3 and rng.random() < typo_rate:
                j = int(rng.integers(0, len(w) - 1))
                words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
        t = " ".join(words)
    return t


# ----------------------------------------------------------------------------------------------- geometry helpers
def quat_mul(a, b):
    w1, x1, y1, z1 = a; w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def axis_quat(axis, ang):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    return np.r_[math.cos(ang / 2), math.sin(ang / 2) * axis]


def quat2axisangle(quat):
    q = np.array(quat, float)
    q[3] = min(1.0, max(-1.0, q[3]))
    den = np.sqrt(1.0 - q[3] * q[3])
    if math.isclose(den, 0.0):
        return np.zeros(3)
    return (q[:3] * 2.0 * math.acos(q[3])) / den


def descendant_bodies(model, root_id):
    par = np.asarray(model.body_parentid)
    out = {root_id}
    changed = True
    while changed:
        changed = False
        for b in range(len(par)):
            if b not in out and par[b] in out:
                out.add(b); changed = True
    return sorted(out)


# ----------------------------------------------------------------------------------------------- adapter
class LiberoAdapter:
    name = "libero"

    def __init__(self, suite: str = "libero_spatial", host: str = "127.0.0.1", port: int = 8000,
                 video_dir: Optional[str] = None, replan_steps: int = 5, resize: int = 224,
                 max_steps: Optional[int] = None, max_envs: Optional[int] = None, ranges: Optional[Dict] = None,
                 task_ids: Optional[List[int]] = None):
        from libero.libero import benchmark
        self.suite_name = suite
        self.suite = benchmark.get_benchmark_dict()[suite]()
        # campaign task index k -> the suite's task task_ids[k] (a subset, e.g. LIBERO-Goal's pick-and-place tasks)
        self.task_ids = [int(t) for t in task_ids] if task_ids else list(range(self.suite.n_tasks))
        self.tasks = [self.suite.get_task(i).language for i in self.task_ids]
        self.n_init = 50
        self.space = make_space(ranges)
        self.host, self.port = host, port
        self.video_dir = video_dir
        # WRT_REPLAN / WRT_RESIZE override the client-side re-plan interval and image size for policies that differ
        # from pi0.5-LIBERO (e.g. SmolVLA: 50-step open-loop chunks, 256-px images); both are in the cache key
        self.replan = int(os.environ.get("WRT_REPLAN", replan_steps)); self.resize = int(os.environ.get("WRT_RESIZE", resize))
        self._envs = collections.OrderedDict()      # task -> (env, init states), least recently used first
        self.max_envs = max_envs                      # each LIBERO env holds ~1 GB (measured under OSMesa)
        self._client = None
        self._seeded = False
        self.max_steps = int(max_steps or MAX_STEPS[suite])     # override only for CPU adapter tests

    # lazily created per process (the executor forks workers)
    def _env(self, task_id):
        if task_id in self._envs:
            self._envs.move_to_end(task_id)
            return self._envs[task_id]
        while self.max_envs and len(self._envs) >= self.max_envs:     # evict the least recently used env
            _, (old, _) = self._envs.popitem(last=False)
            try:
                old.close()
            except Exception:
                pass
            import gc
            gc.collect()
        from libero.libero import get_libero_path
        from libero.libero.envs import OffScreenRenderEnv
        tid = self.task_ids[task_id]
        task = self.suite.get_task(tid)
        bddl = pathlib.Path(get_libero_path("bddl_files")) / task.problem_folder / task.bddl_file
        env = OffScreenRenderEnv(bddl_file_name=str(bddl), camera_heights=RES, camera_widths=RES)
        self._envs[task_id] = (env, self.suite.get_task_init_states(tid))
        return self._envs[task_id]

    def _policy(self):
        if self._client is None:
            from openpi_client import websocket_client_policy
            self._client = websocket_client_policy.WebsocketClientPolicy(self.host, self.port)
            md = self._client.get_server_metadata() or {}
            self._seeded = bool(md.get("warrant_seeded_noise"))      # scripts/serve_seeded.py: replayable noise
        return self._client

    # ---- perturbations that edit the loaded model (re-applied after every reset; hard_reset rebuilds the model)
    def _apply_model(self, env, x):
        sim = env.sim; m = sim.model
        inner = env.env
        tgt = self._target_name(inner)
        # lighting
        if m.nlight > 0:
            m.light_diffuse[:] = np.clip(m.light_diffuse * x["light_scale"], 0, 1)
            m.light_pos[:, 0] += x["light_dx"]
        # camera (agentview)
        cid = m.camera_name2id("agentview")
        m.cam_pos[cid] = m.cam_pos[cid] + np.array([x["cam_dx"], x["cam_dy"], x["cam_dz"]])
        q = np.array(m.cam_quat[cid])
        q = quat_mul(axis_quat([0, 0, 1], math.radians(x["cam_pan_deg"])), q)       # pan about world z
        q = quat_mul(q, axis_quat([1, 0, 0], math.radians(x["cam_tilt_deg"])))      # tilt about camera x
        m.cam_quat[cid] = q / np.linalg.norm(q)
        m.cam_fovy[cid] = m.cam_fovy[cid] + x["fovy_delta"]
        # object appearance and dynamics
        root = inner.obj_body_id[tgt]
        bodies = descendant_bodies(m, root)
        gids = [g for g in range(m.ngeom) if int(m.geom_bodyid[g]) in bodies]
        self._tgt_geoms = set(gids)
        if x["obj_tint"] > 0.05:                 # replace the texture with a flat colour, grey -> orange with tint
            col = (1 - x["obj_tint"]) * np.array([0.35, 0.35, 0.35]) + x["obj_tint"] * np.array([0.95, 0.45, 0.1])
            self._flat_colour(m, gids, col)
        for g in gids:
            m.geom_friction[g, 0] = m.geom_friction[g, 0] * x["friction_scale"]
            try:                                 # MuJoCo uses the higher-priority geom's friction in a contact
                m.geom_priority[g] = 5
            except Exception:
                pass
        for b in bodies:
            m.body_mass[b] = m.body_mass[b] * x["mass_scale"]
            m.body_inertia[b] = m.body_inertia[b] * x["mass_scale"]
        try:
            import mujoco
            mujoco.mj_setConst(m._model, sim.data._data)
        except Exception:
            pass
        if x["table_tint"] > 0.05:
            tg = [g for g in range(m.ngeom) if "table" in (m.geom_id2name(g) or "")]
            col = (1 - x["table_tint"]) * np.array([0.6, 0.6, 0.6]) + x["table_tint"] * np.array([0.2, 0.45, 0.85])
            self._flat_colour(m, tg, col)

    @staticmethod
    def _flat_colour(m, gids, rgb):
        for g in gids:
            mid = int(m.geom_matid[g])
            if mid >= 0:
                tex = np.asarray(m.mat_texid)
                if tex.ndim == 2:
                    m.mat_texid[mid, :] = -1
                else:
                    m.mat_texid[mid] = -1
                m.mat_rgba[mid, :3] = rgb
            m.geom_rgba[g, :3] = rgb

    def _target_name(self, inner):
        for n in inner.obj_of_interest:
            if n in inner.objects_dict:
                return n
        return list(inner.objects_dict)[0]

    def _move_object(self, inner, name, dxy, dyaw):
        sim = inner.sim
        j = inner.objects_dict[name].joints[-1]
        qp = np.array(sim.data.get_joint_qpos(j))
        qp[0] += dxy[0]; qp[1] += dxy[1]
        if dyaw:
            qp[3:7] = quat_mul(axis_quat([0, 0, 1], dyaw), qp[3:7])
        sim.data.set_joint_qpos(j, qp)
        try:
            sim.data.set_joint_qvel(j, np.zeros(6))
        except Exception:
            pass

    # ---- one episode
    def run(self, u, task: int, init: int, seed: int, probe: Optional[Dict] = None) -> Trace:
        """probe (experiment 3, optional): {"switch_t": t, "switch_u": u'}: from step t on, the per-step parameters
        (timing, actuation, image noise) are those of u' (scene, dynamics and camera edits are fixed at reset and do not
        switch). {"spread_k": k}: at each inference, k-1 extra inferences with other noise seeds are made and the
        spread of their action chunks against the executed one is logged in info["spread"]; nothing else changes."""
        from openpi_client import image_tools
        x = self.space.decode(u)
        replan = int(x.get("replan_steps", self.replan))         # v0.8: re-plan interval as a scenario axis (WRT_SWEEP_REPLAN=1)
        probe = probe or {}
        switch_t = probe.get("switch_t"); x_sw = self.space.decode(np.asarray(probe["switch_u"], float)) if switch_t is not None else None
        spread_k = int(probe.get("spread_k", 0)); spread_log = []
        rng = np.random.default_rng(seed)
        env, inits = self._env(task)
        env.seed(int(seed % (2 ** 31)))
        env.reset()
        self._apply_model(env, x)
        obs = env.set_init_state(inits[init % len(inits)])
        inner = env.env
        tgt = self._target_name(inner)
        others = [n for n in inner.objects_dict if n != tgt]
        distractors = [n for n in others if n not in inner.obj_of_interest]    # never move the goal object
        # scene perturbations
        inner.sim.forward()
        base_depths = self._depths(inner)        # overlap already present in LIBERO's unedited initial state
        self._move_object(inner, tgt, (x["tgt_dx"], x["tgt_dy"]), x["tgt_yaw"])
        if x["distractor_shift"] > 0 and distractors:
            tp = np.array(inner.sim.data.body_xpos[inner.obj_body_id[tgt]])
            for n in distractors:
                op = np.array(inner.sim.data.body_xpos[inner.obj_body_id[n]])
                v = tp[:2] - op[:2]; dist = np.linalg.norm(v)
                if dist > 1e-6:
                    self._move_object(inner, n, v / dist * min(x["distractor_shift"], max(0.0, dist - 0.06)), 0.0)
        inner.sim.forward()
        bad = self._penetration(inner, baseline=base_depths)
        if bad is not None:                      # a perturbation pushed objects into each other: invalid scenario
            return self._invalid(task, init, seed, "invalid_scene: " + bad)
        obs = env.regenerate_obs_from_state(env.get_sim_state())
        fingers = set()
        for key in ("left_finger", "right_finger"):
            for nm in inner.robots[0].gripper.important_geoms[key]:
                fingers.add(inner.sim.model.geom_name2id(nm))
        prompt = paraphrase(self.tasks[task], int(x["paraphrase"]), x["typo_rate"], rng)
        client = self._policy()
        plan = collections.deque()
        act_q = collections.deque([np.array(LIBERO_DUMMY_ACTION)] * int(x["act_delay"]))
        frames = collections.deque(maxlen=int(x["obs_latency"]) + 1)
        T = self.max_steps
        ev_t = int(x["ev_time"] * T); events = []
        E, G, A, TG, CT = [], [], [], [], []
        O = {n: [] for n in others}
        video = []
        done = False
        t = 0
        for _ in range(WAIT):
            obs, _, _, _ = env.step(LIBERO_DUMMY_ACTION)
        if self._goal_met(inner):                 # a scene edit solved the task before the policy acted
            return self._invalid(task, init, seed, "invalid_scene: goal satisfied at start")
        z0 = float(inner.sim.data.body_xpos[inner.obj_body_id[tgt]][2])
        gxy = self._goal_xy(inner, tgt)
        while t < T:
            if x_sw is not None and t == switch_t:            # per-step parameters switch to the probe's u'
                x = dict(x, act_delay=x_sw["act_delay"], obs_latency=x_sw["obs_latency"], act_noise=x_sw["act_noise"],
                         act_scale=x_sw["act_scale"], img_noise=x_sw["img_noise"])
                k = int(x["act_delay"]); q = list(act_q)[-k:] if k else []
                act_q = collections.deque(q)                  # the newest k pending commands remain delayed
                frames = collections.deque(list(frames)[-(int(x["obs_latency"]) + 1):], maxlen=int(x["obs_latency"]) + 1)
                events.append(dict(t=t, kind="switch", to=dict(act_delay=k, obs_latency=int(x["obs_latency"]))))
            # interaction event: slide the target if it is not lifted
            if x["ev_mag"] > 0.0016 and t == ev_t:      # 2% of the range, as the scenario space's nominal test
                zt = float(inner.sim.data.body_xpos[inner.obj_body_id[tgt]][2])
                if zt - z0 < 0.02 and not self._touching(inner, fingers):
                    a = x["ev_angle"]
                    j = inner.objects_dict[tgt].joints[-1]
                    q_before = np.array(inner.sim.data.get_joint_qpos(j))
                    d0 = self._goal_dist(inner, tgt)
                    pre = self._depths(inner)
                    self._move_object(inner, tgt, (x["ev_mag"] * math.cos(a), x["ev_mag"] * math.sin(a)), 0.0)
                    inner.sim.forward()
                    d1 = self._goal_dist(inner, tgt)
                    # the external agent must not do the task: no slide that satisfies the goal, or that brings the
                    # target within GOAL_R of a goal object and closer than it was (it would settle onto it)
                    # nor teleport it into another body (the contact solver would then fling it)
                    why = ("toward the goal" if self._goal_met(inner) or (d1 < GOAL_R and d1 < d0) else
                           "interpenetration" if self._penetration(inner, baseline=pre) is not None else None)
                    if why:
                        inner.sim.data.set_joint_qpos(j, q_before); inner.sim.forward()
                        events.append(dict(t=t, kind="interaction_skipped", why=why,
                                           goal_dist=(round(d0, 3), round(d1, 3))))
                    else:
                        events.append(dict(t=t, kind="interaction", mag=float(x["ev_mag"])))
            img = np.ascontiguousarray(obs["agentview_image"][::-1, ::-1])
            wimg = np.ascontiguousarray(obs["robot0_eye_in_hand_image"][::-1, ::-1])
            if x["img_noise"] > 0:
                img = np.clip(img + rng.normal(0, x["img_noise"], img.shape), 0, 255).astype(np.uint8)
                wimg = np.clip(wimg + rng.normal(0, x["img_noise"], wimg.shape), 0, 255).astype(np.uint8)
            state = np.concatenate((obs["robot0_eef_pos"], quat2axisangle(obs["robot0_eef_quat"]), obs["robot0_gripper_qpos"]))
            frames.append((img, wimg, state))
            seen = frames[0]                                  # oldest kept frame = obs_latency steps old
            if not plan:
                el = {"observation/image": image_tools.convert_to_uint8(image_tools.resize_with_pad(seen[0], self.resize, self.resize)),
                      "observation/wrist_image": image_tools.convert_to_uint8(image_tools.resize_with_pad(seen[1], self.resize, self.resize)),
                      "observation/state": seen[2], "prompt": prompt}
                if self._seeded:                                  # policy noise fixed by (episode seed, step)
                    el["warrant/noise_seed"] = (int(seed) * 1000003 + t) % (2 ** 62)
                chunk = client.infer(el)["actions"]
                if spread_k > 1 and self._seeded:
                    base = np.asarray(chunk)[: replan, :6]; devs = []
                    for j in range(1, spread_k):
                        el_j = dict(el); el_j["warrant/noise_seed"] = (el["warrant/noise_seed"] + 7919 * j) % (2 ** 62)
                        cj = np.asarray(client.infer(el_j)["actions"])[: replan, :6]
                        devs.append(np.abs(cj - base).mean())
                    spread_log.append((t, float(np.mean(devs)), float(np.max(devs))))
                plan.extend(np.asarray(chunk)[: replan])
            a_cmd = np.array(plan.popleft(), dtype=float)          # what the policy commanded (logged)
            a = a_cmd.copy()
            a[:6] = a[:6] * x["act_scale"] + rng.normal(0, x["act_noise"], 6)
            a[:6] = np.clip(a[:6], -1, 1)
            act_q.append(a); a_exec = act_q.popleft()
            obs, _, done, _ = env.step(a_exec.tolist())
            E.append(np.array(obs["robot0_eef_pos"])); gq = obs["robot0_gripper_qpos"]; G.append(float(abs(gq[0] - gq[1])))
            A.append(a_cmd); TG.append(np.array(inner.sim.data.body_xpos[inner.obj_body_id[tgt]]))
            CT.append(self._touching(inner, fingers))
            for n in others:
                O[n].append(np.array(inner.sim.data.body_xpos[inner.obj_body_id[n]]))
            if self.video_dir and t % 2 == 0:
                video.append(img)
            t += 1
            if done:
                break
        info = dict(task=task, init=init, seed=int(seed), prompt=prompt, target=tgt, suite=self.suite_name,
                    rss_mb=_rss_mb(), n_envs=len(self._envs), policy_noise_seeded=self._seeded, port=self.port,
                    suite_task_id=self.task_ids[task], goal_xy=None if gxy is None else [float(v) for v in gxy])
        if probe:
            info["probe"] = probe
        if spread_log:
            info["spread"] = spread_log
        if os.environ.get("WRT_FAKE_SUCCESS") == "1":          # CPU rehearsal only: outcome from planted causes
            done = planted_success(x)
            info["fake_success"] = True
        if self.video_dir:
            import hashlib
            import imageio
            os.makedirs(self.video_dir, exist_ok=True)
            uh = hashlib.sha1(np.round(np.asarray(u, float), 6).tobytes()).hexdigest()[:8]
            p = os.path.join(self.video_dir, f"t{task}_i{init}_s{seed}_{uh}_{'ok' if done else 'fail'}.mp4")
            imageio.mimwrite(p, video, fps=10)
            info["video"] = p
        return Trace(success=bool(done), steps=len(E), max_steps=T, dt=0.05, eef=np.array(E), grip=np.array(G),
                     action=np.array(A), target=np.array(TG), others={n: np.array(v) for n, v in O.items()},
                     table_z=self._table_z(inner), events=events, contact=np.array(CT, bool), info=info)

    # ---- helpers for validity, contact and the table height
    def _touching(self, inner, fingers) -> bool:
        d = inner.sim.data
        for k in range(int(d.ncon)):
            c = d.contact[k]
            g1, g2 = int(c.geom1), int(c.geom2)
            if (g1 in fingers and g2 in self._tgt_geoms) or (g2 in fingers and g1 in self._tgt_geoms):
                return True
        return False

    @staticmethod
    def _goal_xy(inner, tgt):
        """xy of the goal: another object of interest, or the fixture a goal region belongs to (LIBERO-Goal)."""
        for n in inner.obj_of_interest:
            if n == tgt:
                continue
            if n in inner.obj_body_id:
                return np.array(inner.sim.data.body_xpos[inner.obj_body_id[n]])[:2]
            f = [k for k in inner.obj_body_id if n.startswith(k + "_")]
            if f:
                return np.array(inner.sim.data.body_xpos[inner.obj_body_id[max(f, key=len)]])[:2]
        return None

    @staticmethod
    def _goal_dist(inner, tgt) -> float:
        """xy distance from the target to the nearest goal: another object of interest (e.g. the plate), or the
        fixture a goal region belongs to (e.g. 'flat_stove_1_cook_region' -> the stove), as in LIBERO-Goal."""
        p = np.array(inner.sim.data.body_xpos[inner.obj_body_id[tgt]])[:2]
        bodies = []
        for n in inner.obj_of_interest:
            if n == tgt:
                continue
            if n in inner.obj_body_id:
                bodies.append(inner.obj_body_id[n])
            else:                                  # a region: use the fixture whose name prefixes it
                f = [k for k in inner.obj_body_id if n.startswith(k + "_")]
                if f:
                    bodies.append(inner.obj_body_id[max(f, key=len)])
        if not bodies:
            return float("inf")
        return float(min(np.linalg.norm(np.array(inner.sim.data.body_xpos[b])[:2] - p) for b in bodies))

    @staticmethod
    def _goal_met(inner) -> bool:
        try:
            return bool(inner._check_success())
        except Exception:
            return False

    def _depths(self, inner) -> Dict:
        """Deepest penetration (most negative contact distance) per geom pair involving a movable object."""
        d, m = inner.sim.data, inner.sim.model
        movable = set()
        for n in inner.objects_dict:
            movable |= set(g for g in range(m.ngeom)
                           if int(m.geom_bodyid[g]) in descendant_bodies(m, inner.obj_body_id[n]))
        out = {}
        for k in range(int(d.ncon)):
            c = d.contact[k]
            g1, g2 = int(c.geom1), int(c.geom2)
            if g1 in movable or g2 in movable:
                key = (min(g1, g2), max(g1, g2))
                out[key] = min(out.get(key, 0.0), float(c.dist))
        return out

    def _penetration(self, inner, tol: float = 0.005, baseline: Optional[Dict] = None):
        """A geom pair penetrating more than tol BEYOND the baseline state (LIBERO's own initial states can overlap by
        several mm before objects settle; only overlap our edits add counts), else None."""
        m = inner.sim.model
        base = baseline or {}
        for key, dist in self._depths(inner).items():
            if dist < min(0.0, base.get(key, 0.0)) - tol:
                return f"{m.geom_id2name(key[0])}|{m.geom_id2name(key[1])}|{dist:.3f}|base {base.get(key, 0.0):.3f}"
        return None

    def _table_z(self, inner) -> float:
        """Top of the table: LIBERO's workspace_offset z (e.g. 0.90 kitchen, 0.41 coffee table) when available, else the
        lowest object start minus 3 cm. The smoke test prints it against object start heights as a check."""
        try:
            return float(inner.workspace_offset[2])
        except Exception:
            zs = [float(inner.sim.data.body_xpos[inner.obj_body_id[n]][2]) for n in inner.objects_dict]
            return min(zs) - 0.03

    def _invalid(self, task, init, seed, why):
        return Trace(success=False, steps=1, max_steps=1, dt=0.05, eef=np.zeros((1, 3)), grip=np.ones(1),
                     action=np.zeros((1, 7)), target=np.zeros((1, 3)),
                     info=dict(error=why, task=task, init=init, seed=int(seed)))


# ----------------------------------------------------------------------------------------------- parallel executor
def _rss_mb() -> float:
    try:
        return int(open("/proc/self/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1e6
    except Exception:
        return -1.0


_W = None


def _init_worker(kw):
    global _W
    os.environ.setdefault("MUJOCO_GL", "egl")
    _W = LiberoAdapter(**kw)


def _job(job):
    u, t, i, s = job[:4]; probe = job[4] if len(job) > 4 else None
    try:
        return _W.run(np.asarray(u), int(t), int(i), int(s), probe=probe)
    except Exception as e:                     # a crashed episode is logged, never silently dropped or counted
        _W._client = None                      # reconnect to the policy server on the next episode
        return _W._invalid(t, i, s, "crash: " + repr(e)[:300])


def _crashed(t, i, s, why):
    return Trace(success=False, steps=1, max_steps=1, dt=0.05, eef=np.zeros((1, 3)), grip=np.ones(1),
                 action=np.zeros((1, 7)), target=np.zeros((1, 3)), info=dict(error=why, task=t, init=i, seed=int(s)))


def _code_sha() -> str:
    import hashlib
    h = hashlib.sha256()
    here = pathlib.Path(__file__).resolve().parent.parent
    for f in ("adapters/libero_env.py", "warrant_rt/space.py", "warrant_rt/trace.py"):
        h.update((here / f).read_bytes())
    return h.hexdigest()[:16]


class EpisodeCache:
    """Traces stored on disk by everything that determines an episode: the scenario vector, task, initial state and
    seed, plus the suite, episode length, ranges, policy identity (WRT_POLICY_ID), test mode and adapter code.
    Episodes are deterministic given these (smoke part E checks replay), so a cached episode is the same episode,
    not an approximation; reusing it changes no result. Crashes and timeouts are never cached."""

    def __init__(self, root: str, adapter_kw: Dict):
        from warrant_rt import frozen
        self.root = root
        os.makedirs(root, exist_ok=True)
        rr = adapter_kw.get("ranges")
        self.ctx = dict(suite=adapter_kw.get("suite", "libero_spatial"), max_steps=adapter_kw.get("max_steps"),
                        replan=int(os.environ.get("WRT_REPLAN", adapter_kw.get("replan_steps", 5))),
                        resize=int(os.environ.get("WRT_RESIZE", adapter_kw.get("resize", 224))),
                        ranges=sorted((k, list(v)) for k, v in rr.items()) if rr is not None else frozen.sha256(),
                        policy=os.environ.get("WRT_POLICY_ID", "unknown"),
                        fake=os.environ.get("WRT_FAKE_SUCCESS") == "1", code=_code_sha(),
                        **({"task_ids": [int(t) for t in adapter_kw["task_ids"]]} if adapter_kw.get("task_ids") else {}))
        self.hits = self.misses = 0

    def key(self, job) -> str:
        import hashlib
        import json
        u, t, i, s = job[:4]; probe = job[4] if len(job) > 4 and job[4] else None
        k = json.dumps([np.round(np.asarray(u, float), 9).tolist(), int(t), int(i), int(s), self.ctx] +
                       ([json.loads(json.dumps(probe, default=float, sort_keys=True))] if probe else []), default=str)
        return hashlib.sha1(k.encode()).hexdigest()

    def get(self, job):
        import pickle
        p = os.path.join(self.root, self.key(job) + ".pkl")
        if os.path.exists(p):
            try:
                tr = pickle.load(open(p, "rb"))
                tr.info = dict(tr.info, cache_hit=True)
                self.hits += 1
                return tr
            except Exception:
                pass
        self.misses += 1
        return None

    def put(self, job, tr):
        import pickle
        e = str(tr.info.get("error") or "")
        if e.startswith("crash") or e.startswith("timeout"):
            return
        p = os.path.join(self.root, self.key(job) + ".pkl")
        tmp = p + ".tmp%d" % os.getpid()
        pickle.dump(tr, open(tmp, "wb"), protocol=4)
        os.replace(tmp, p)


class PoolExecutor:
    """Simulator workers (spawned) against one or more policy servers (`ports`; worker k uses ports[k % len]).
    Each batch is spread so every worker gets about the same number of episodes, preferring a worker that already
    holds the episode's task env (building one takes seconds and ~1 GB; `max_envs` caps how many each worker keeps).
    With `cache_dir` (or WRT_CACHE), episodes already run are read back instead of re-run (EpisodeCache).
    Results come back in job order. A worker that exceeds its time limit (hung or segfaulted) has its unfinished
    episodes returned as crashed, and is rebuilt."""

    REBUILD_COST = 0.5          # an env build, in episodes, when choosing between equally loaded workers

    def __init__(self, n_workers: int, episode_timeout_s: float = 240.0, ports: Optional[List[int]] = None,
                 cache_dir: Optional[str] = None, **adapter_kw):
        self.n, self.kw, self.timeout = n_workers, adapter_kw, episode_timeout_s
        self.ports = list(ports) if ports else [int(adapter_kw.get("port", 8000))]
        self.max_envs = adapter_kw.get("max_envs")
        cd = cache_dir or os.environ.get("WRT_CACHE")
        self.cache = EpisodeCache(cd, adapter_kw) if cd else None
        self.pools = [self._new(k) for k in range(self.n)]
        self.cached = [collections.OrderedDict() for _ in range(self.n)]   # mirrors each worker's env cache

    def _new(self, k):
        import multiprocessing as mp
        kw = dict(self.kw, port=self.ports[k % len(self.ports)])
        return mp.get_context("spawn").Pool(1, initializer=_init_worker, initargs=(kw,), maxtasksperchild=500)

    def _assign(self, tasks):
        load = [0.0] * self.n
        owner = []
        for t in tasks:
            w = min(range(self.n), key=lambda k: (load[k] + (0.0 if t in self.cached[k] else self.REBUILD_COST), k))
            c = self.cached[w]
            if t in c:
                c.move_to_end(t)
            else:
                c[t] = True
                while self.max_envs and len(c) > self.max_envs:
                    c.popitem(last=False)
            load[w] += 1.0
            owner.append(w)
        return owner

    def __call__(self, jobs):
        J = [(np.asarray(j[0]), int(j[1]), int(j[2]), int(j[3])) + ((j[4],) if len(j) > 4 and j[4] else ()) for j in jobs]
        out = [self.cache.get(j) if self.cache else None for j in J]
        todo = [k for k, tr in enumerate(out) if tr is None]
        if todo:
            fresh = self._run([J[k] for k in todo])       # each episode is cached as it completes (resumable)
            for k, tr in zip(todo, fresh):
                out[k] = tr
        return out

    def _run(self, J):
        import multiprocessing as mp
        import time
        owner = self._assign([j[1] for j in J])
        res = [self.pools[w].apply_async(_job, (j,)) for j, w in zip(J, owner)]
        load = collections.Counter(owner)
        deadline = {w: time.time() + self.timeout * (load[w] + 2) for w in load}
        out, dead = [], set()
        for k, (r, w) in enumerate(zip(res, owner)):
            _, t, i, s = J[k][:4]
            if w in dead:
                out.append(_crashed(t, i, s, "timeout: worker exceeded its limit")); continue
            try:
                tr = r.get(timeout=max(1.0, deadline[w] - time.time()))
                out.append(tr)
                if self.cache:
                    self.cache.put(J[k], tr)
            except mp.TimeoutError:
                dead.add(w)
                self.pools[w].terminate(); self.pools[w] = self._new(w); self.cached[w] = collections.OrderedDict()
                out.append(_crashed(t, i, s, "timeout: worker exceeded its limit"))
        return out
