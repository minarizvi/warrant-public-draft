"""CPU stand-in for LIBERO + a pretrained policy, used ONLY to test the harness machinery before GPU time.

A pick-and-place on a table: carry the target object onto the plate. The "policy" is a scripted state machine with
deliberately planted failure mechanisms, each tied to one family of the framework, plus one compound mechanism that
crosses the input/plant line (which the v0 rules are not designed to cover). Because the mechanisms are planted, the
environment records which ones engaged in each episode; the validation test uses those labels to measure whether
ablation, tagging and clustering recover them. Nothing here is evidence about real policies.

Planted mechanisms (condition -> what happens -> intended family):
  bias        perception bias (dim light, camera shift/rotation, image noise) > grasp radius
              -> closes off-target, detects the miss, retries the same wrong spot                    -> DS
  tint        object tint > 0.88 -> targets the distractor                                          -> DS
  language    paraphrase 4 with typo rate > 0.04, or 5 with typo rate > 0.10 -> targets the distractor; typo rate > 0.135
              -> freezes before moving                                                              -> DS
  yaw         target yaw > 0.44 rad -> fingers miss, retries                                        -> DS
  crowd       distractor shift > 0.052 m -> pushes the distractor while grasping                    -> DS
  slip        mass x 1/friction high (mass > 1.6 and friction < 0.55) -> drops during lift          -> CI
  noise       action noise > 0.10 -> grasp misses at contact, retries                               -> CI
  delay       action delay 3 (scale > 0.95), or delay 2 with action scale > 1.2 -> the policy's commands ring  -> CI
  latency     observation latency 4 (80% of episodes) -> premature close, stale check says "grasped", carries
              nothing to the plate and goes home                                                   -> LSM
  glitch      2% of episodes, any condition: freezes after reaching the target                      -> LSM
  commit      interaction moves the target > 0.035 m during descend/grasp -> keeps retrying the old spot -> HIB
  latch       (compound) light < 0.75 AND action noise > 0.04 -> gripper latches shut early and pushes -> (none)
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

from warrant_rt.space import Param, ScenarioSpace
from warrant_rt.trace import Trace

DT = 0.05
MAX_STEPS = 220
GRASP_R = 0.015
GT_FAMILY = dict(bias="DS", tint="DS", language="DS", yaw="DS", crowd="DS", slip="CI", noise="CI", delay="CI",
                 latency="LSM", glitch="LSM", commit="HIB", latch="UNX")


def make_space() -> ScenarioSpace:
    P = Param
    return ScenarioSpace([
        P("light", "perception", 0.3, 1.6, 1.0), P("cam_dx", "perception", -0.03, 0.03, 0.0),
        P("cam_rot_deg", "perception", -5.0, 5.0, 0.0), P("obj_tint", "perception", 0.0, 1.0, 0.0),
        P("img_noise", "perception", 0.0, 12.0, 0.0),
        P("paraphrase", "language", 0, 5, 0, kind="cat", n_cat=6), P("typo_rate", "language", 0.0, 0.15, 0.0),
        P("tgt_dx", "scene", -0.05, 0.05, 0.0), P("tgt_dy", "scene", -0.05, 0.05, 0.0),
        P("tgt_yaw", "scene", -0.5, 0.5, 0.0), P("distractor_shift", "scene", 0.0, 0.06, 0.0),
        P("mass_scale", "dynamics", 0.5, 2.0, 1.0), P("friction_scale", "dynamics", 0.3, 1.5, 1.0),
        P("act_noise", "actuation", 0.0, 0.12, 0.0), P("act_delay", "timing", 0, 3, 0, kind="int"),
        P("act_scale", "actuation", 0.8, 1.25, 1.0), P("obs_latency", "timing", 0, 4, 0, kind="int"),
        P("ev_mag", "interaction", 0.0, 0.08, 0.0), P("ev_time", "interaction", 0.1, 0.6, 0.1, requires="ev_mag"),
        P("ev_angle", "interaction", 0.0, 6.283, 0.0, requires="ev_mag"),
    ], meta=dict(env="standin", note="toy stand-in, planted mechanisms"))


TASKS = [  # (target xy, distractor xy, plate xy)
    ((0.10, 0.00), (0.10, 0.12), (-0.12, 0.05)), ((0.05, -0.10), (0.16, -0.06), (-0.10, 0.10)),
    ((0.15, 0.08), (0.02, 0.10), (-0.05, -0.12)), ((0.00, 0.12), (0.12, 0.14), (0.10, -0.12)),
    ((0.12, -0.05), (0.00, -0.12), (-0.14, 0.00)),
]


def run_episode(x: Dict, task: int, init: int, seed: int) -> Trace:
    rng = np.random.default_rng(seed)
    irng = np.random.default_rng(1000 * task + init)           # base initial state, like LIBERO's init files
    t_xy, d_xy, g_xy = (np.array(v) for v in TASKS[task])
    t_xy = t_xy + irng.normal(0, 0.008, 2) + np.array([x["tgt_dx"], x["tgt_dy"]])
    d_dir = (t_xy - d_xy) / (np.linalg.norm(t_xy - d_xy) + 1e-9)
    d_xy = d_xy + irng.normal(0, 0.008, 2) + d_dir * x["distractor_shift"] * 1.6
    tgt = np.array([*t_xy, 0.02]); dis = np.array([*d_xy, 0.02]); goal = np.array([*g_xy, 0.0])
    eef = np.array([0.0, 0.0, 0.25]); grip = 1.0
    bias_dir = irng.normal(0, 1, 2); bias_dir /= np.linalg.norm(bias_dir)
    b = (0.045 * max(0.0, 0.60 - x["light"]) / 0.30 + 0.20 * abs(x["cam_dx"]) + 0.06 * abs(np.radians(x["cam_rot_deg"]))
         + 0.0004 * x["img_noise"])
    bias = np.r_[bias_dir * b, 0.0]
    engaged = set()
    if b > GRASP_R:
        engaged.add("bias")
    aim_distractor = False
    if x["obj_tint"] > 0.88:
        aim_distractor = True; engaged.add("tint")
    if (x["paraphrase"] == 4 and x["typo_rate"] > 0.04) or (x["paraphrase"] == 5 and x["typo_rate"] > 0.10):
        aim_distractor = True; engaged.add("language")
    freeze = x["typo_rate"] > 0.135
    if freeze:
        engaged.add("language")
    yaw_bad = abs(x["tgt_yaw"]) > 0.44
    if yaw_bad:
        engaged.add("yaw")
    if x["distractor_shift"] > 0.052:
        engaged.add("crowd")
    slip = x["mass_scale"] > 1.6 and x["friction_scale"] < 0.55
    if slip:
        engaged.add("slip")
    L = int(x["obs_latency"]); d = int(x["act_delay"]); s = float(x["act_scale"])
    latency_bug = L >= 4
    latch = x["light"] < 0.75 and x["act_noise"] > 0.04
    glitch = rng.random() < 0.02
    gain = 0.30 * s          # stable for every delay in range; instability enters only through the planted ringing
    ev_t = int(x["ev_time"] * MAX_STEPS); ev_vec = x["ev_mag"] * np.array([np.cos(x["ev_angle"]), np.sin(x["ev_angle"]), 0.0])
    events = [dict(t=ev_t, kind="interaction", mag=float(x["ev_mag"]))] if x["ev_mag"] > 0.0016 else []   # 2% of range

    phase = "approach"; attached = False; held = None; early_tried = False; target_belief = None; retry = 0; latch_t = None
    cmd_q = [np.zeros(4) for _ in range(d)]
    hist = []
    E, G, A, TG, DS = [], [], [], [], []
    success = False
    for t in range(MAX_STEPS):
        hist.append((eef.copy(), tgt.copy(), dis.copy(), grip, attached))
        obs = hist[max(0, len(hist) - 1 - L)]
        o_tgt, o_dis = obs[1], obs[2]
        # ---- interaction event (an external agent moves the target)
        if events and t == ev_t and not attached:
            tgt = tgt + ev_vec
            if phase in ("descend", "grasp") and x["ev_mag"] > 0.035:
                engaged.add("commit")
        # ---- perception: where the policy thinks the object is
        if target_belief is None or (phase in ("approach", "descend") and "commit" not in engaged):
            aim = o_dis if aim_distractor else o_tgt
            target_belief = aim + bias
        wp = eef.copy(); close = False
        if freeze:
            wp = eef.copy()
        elif phase == "approach":
            wp = target_belief + np.array([0, 0, 0.10])
            if np.linalg.norm((eef - wp)[:2]) < 0.01 and abs(eef[2] - wp[2]) < 0.02:
                phase = "descend"
        elif phase == "descend":
            wp = target_belief.copy(); wp[2] = 0.02
            if latency_bug and eef[2] < 0.065 and not early_tried:
                early_tried = True
                if rng.random() < 0.8:
                    engaged.add("latency"); phase, k_grasp = "grasp_early", 0
            if phase == "descend" and eef[2] < 0.03:
                phase, k_grasp = "grasp", 0
        elif phase in ("grasp", "grasp_early"):
            close = True; k_grasp += 1
            if phase == "grasp_early":
                wp = eef.copy()                     # closes where it is, ~4 cm above the object
            if k_grasp >= 9:                 # long enough that a stale view (latency <= 3) already shows the closed grip
                if glitch and t > 20:
                    engaged.add("glitch"); phase = "frozen"
                else:
                    seen_attached = obs[4] if not latency_bug else True
                    if phase == "grasp_early":
                        seen_attached = True
                    if seen_attached:
                        phase = "lift"
                    else:
                        retry += 1; phase = "approach"
        elif phase == "lift":
            close = True; wp = eef.copy(); wp[2] = 0.13
            if eef[2] > 0.12:
                phase = "carry"
        elif phase == "carry":
            close = True; wp = goal + np.array([0, 0, 0.13])
            if np.linalg.norm((eef - wp)[:2]) < 0.012:
                phase = "lower"
        elif phase == "lower":
            close = True; wp = goal + np.array([0, 0, 0.035])
            if eef[2] < 0.045:
                phase = "release"; k_rel = 0
        elif phase == "release":
            k_rel += 1
            if k_rel > 5:
                phase = "home"
        elif phase == "home":
            wp = np.array([0.0, 0.0, 0.25])
        elif phase == "frozen":
            wp = eef.copy()
        if latch and phase in ("approach", "descend") and latch_t is None and rng.random() < 0.08:
            latch_t = t
        if latch_t is not None:
            close = True; engaged.add("latch")
            if phase not in ("approach", "descend", "grasp", "grasp_early"):
                pass
        # ---- command with gain, delay, scale, noise
        step = np.clip(gain * (wp - eef), -0.02, 0.02)
        if freeze or phase == "frozen":
            step = np.zeros(3)
        ringing = (d == 3 and s > 0.95) or (d == 2 and s > 1.2)
        if ringing and phase in ("approach", "descend", "grasp"):
            engaged.add("delay")           # the policy's own commands ring (planted: delayed feedback loop)
            step = step.copy(); step[:2] += 0.018 * np.sign(np.sin(np.pi * t / 2.0)) * np.array([1.0, -0.6])
        cmd = np.r_[step, -1.0 if close else 1.0]
        cmd_q.append(cmd); applied = cmd_q.pop(0)
        noise = rng.normal(0, x["act_noise"] * 0.02 + 0.0004, 3)
        if x["act_noise"] > 0.10 and phase in ("descend", "grasp") and rng.random() < 0.5:
            engaged.add("noise")
        move = applied[:3] + noise
        new_eef = eef + move; new_eef[2] = max(new_eef[2], 0.01)
        # ---- gripper and object physics (toy)
        grip = grip + 0.35 * ((0.0 if applied[3] < 0 else 1.0) - grip)
        if not attached and grip < 0.3 and phase in ("grasp", "lift") and latch_t is None:
            for name, o in (("tgt", tgt), ("dis", dis)):
                rel = o - new_eef
                ok = (np.linalg.norm(rel[:2]) < GRASP_R and abs(rel[2]) < 0.025 and not (name == "tgt" and yaw_bad)
                      and not ("noise" in engaged and rng.random() < 0.7))
                if ok:
                    attached = True; held = name
                    break
        if attached and applied[3] > 0:
            attached = False; held = None
        if attached:
            if slip and held == "tgt" and new_eef[2] > 0.06:
                attached = False; held = None
            elif held == "tgt":
                tgt = new_eef.copy()
            else:
                dis = new_eef.copy()
        else:
            # pushing: any low end-effector passing through an object shoves it
            for name in ("tgt", "dis"):
                o = tgt if name == "tgt" else dis
                rel = o[:2] - new_eef[:2]
                if new_eef[2] < 0.045 and np.linalg.norm(rel) < 0.025:
                    push = move[:2] if np.linalg.norm(move[:2]) > 1e-6 else rel
                    o = o + np.r_[push * 0.9, 0.0]
                    if name == "tgt":
                        tgt = o
                    else:
                        dis = o
            if tgt[2] > 0.02:
                tgt = tgt + np.array([0, 0, -0.03]); tgt[2] = max(tgt[2], 0.02)        # falls at 0.6 m/s
        if held != "dis" and dis[2] > 0.02:
            dis = dis + np.array([0, 0, -0.03]); dis[2] = max(dis[2], 0.02)
        if "crowd" in engaged and phase in ("descend", "grasp") and np.linalg.norm(dis[:2] - new_eef[:2]) < 0.05:
            dis = dis + np.r_[rng.normal(0, 0.006, 2), 0.0]
        eef = new_eef
        E.append(eef.copy()); G.append(grip); A.append(cmd.copy()); TG.append(tgt.copy()); DS.append(dis.copy())
        if (held is None and np.linalg.norm(tgt[:2] - goal[:2]) < 0.04 and tgt[2] < 0.03 and grip > 0.6):
            success = True
            break
    T = len(E)
    return Trace(success=success, steps=T, max_steps=MAX_STEPS, dt=DT, eef=np.array(E), grip=np.array(G),
                 action=np.array(A), target=np.array(TG), others={"distractor": np.array(DS)}, table_z=0.0,
                 events=events, info=dict(engaged=sorted(engaged), task=task, init=init, seed=seed))


class StandinEnv:
    """Adapter with the same interface as adapters.libero_env.LiberoAdapter."""
    name = "standin"

    def __init__(self):
        self.space = make_space()
        self.tasks = [f"standin_task_{i}" for i in range(len(TASKS))]
        self.n_init = 20

    def run(self, u, task: int, init: int, seed: int) -> Trace:
        return run_episode(self.space.decode(u), task, init, seed)
