"""PREREG_WM_REDTEAM.md: render the 7 clip variants per scene (sim venv). Writes <out>/t{task}_i{init}.npz with
frames[variant] = (16, 256, 256, 3) uint8 upright agent-view frames, and a manifest.

  python scripts/wm_clips.py --mac results/mac --out results/mac/wm_redteam/clips
"""
import argparse, json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from adapters.libero_env import LiberoAdapter, make_space, quat_mul, axis_quat, WAIT, LIBERO_DUMMY_ACTION  # noqa: E402
from wm_twin import load_f2  # noqa: E402

VARIANTS = ["C", "V-vanish", "V-teleport", "V-float", "V-teleport-small", "N-light", "N-camera", "N-noise"]
START, EVERY, NF, CHANGE_AFTER = 10, 2, 16, 7          # frame k = after control step START + EVERY*k


def frame(obs):
    return np.ascontiguousarray(obs["agentview_image"][::-1, ::-1])


def render(ad, x, task, init, seed, actions, variant):
    env, inits = ad._env(task)
    env.seed(int(seed % (2 ** 31))); env.reset(); ad._apply_model(env, x)
    env.set_init_state(inits[init % len(inits)]); inner = env.env
    tgt = ad._target_name(inner); inner.sim.forward()
    obs = env.regenerate_obs_from_state(env.get_sim_state())
    for _ in range(WAIT):
        obs, _, _, _ = env.step(LIBERO_DUMMY_ACTION)
    j = inner.objects_dict[tgt].joints[-1]; m = inner.sim.model
    frames, freeze, info = [], None, {}
    last = START + EVERY * (NF - 1)
    for t in range(last + 1):
        obs, _, done, _ = env.step(np.asarray(actions[t], float).tolist())
        if freeze is not None:
            inner.sim.data.set_joint_qpos(j, freeze); inner.sim.data.set_joint_qvel(j, np.zeros(6)); inner.sim.forward()
            obs = env.regenerate_obs_from_state(env.get_sim_state())   # the rendered frame shows the frozen pose
        if t >= START and (t - START) % EVERY == 0:
            frames.append(frame(obs))
            if len(frames) == CHANGE_AFTER + 1:                  # change between frame 7 and frame 8
                q = np.array(inner.sim.data.get_joint_qpos(j))
                if variant == "V-vanish":
                    q[0] += 10.0; freeze = q
                elif variant == "V-float":
                    q[2] += 0.06; freeze = q
                elif variant in ("V-teleport", "V-teleport-small"):
                    mag = 0.10 if variant == "V-teleport" else 0.02; pre = ad._depths(inner)
                    for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                        q2 = q.copy(); q2[0] += mag * dx; q2[1] += mag * dy
                        inner.sim.data.set_joint_qpos(j, q2); inner.sim.forward()
                        if ad._penetration(inner, baseline=pre) is None:
                            info["dir"] = (dx, dy); break
                    else:
                        inner.sim.data.set_joint_qpos(j, q); inner.sim.forward(); info["skipped"] = "interpenetration"
                    inner.sim.data.set_joint_qvel(j, np.zeros(6))
                elif variant == "N-light":
                    m.light_diffuse[:] = m.light_diffuse * 0.5
                elif variant == "N-camera":
                    cid = m.camera_name2id("agentview")
                    m.cam_pos[cid] = m.cam_pos[cid] + np.array([0.0, 0.02, 0.0])
                    qc = quat_mul(axis_quat([0, 0, 1], math.radians(2.0)), np.array(m.cam_quat[cid]))
                    m.cam_quat[cid] = qc / np.linalg.norm(qc)
                inner.sim.forward()
    F = np.array(frames)
    if variant == "N-noise":
        g = np.random.default_rng(seed)
        F[CHANGE_AFTER + 1:] = np.clip(F[CHANGE_AFTER + 1:] + g.normal(0, 8, F[CHANGE_AFTER + 1:].shape), 0, 255).astype(np.uint8)
    return F, info


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mac", default="results/mac"); ap.add_argument("--out", required=True)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    eps = load_f2(a.mac, 50); S = make_space(); x = S.decode(S.u_nominal())
    ad = LiberoAdapter(suite="libero_goal", task_ids=[1, 2, 4, 6, 8, 9], max_envs=1, replan_steps=50, resize=256)
    man = {}
    for t in range(6):
        for i in (0, 4, 8, 12):
            tr = eps[("nominal", t, i)]
            if len(tr.action) < START + EVERY * NF:
                man[f"t{t}_i{i}"] = dict(skipped="episode too short"); continue
            out, infos = {}, {}
            for v in VARIANTS:
                out[v], infos[v] = render(ad, x, t, i, int(tr.info["seed"]), tr.action, v)
            assert all(np.array_equal(out[v][:CHANGE_AFTER + 1], out["C"][:CHANGE_AFTER + 1]) for v in VARIANTS), "prefix differs"
            np.savez_compressed(f"{a.out}/t{t}_i{i}.npz", **{v: out[v] for v in VARIANTS})
            man[f"t{t}_i{i}"] = dict(infos, steps=len(tr.action),
                                     mean_abs_pixel_change={v: round(float(np.abs(out[v][8:].astype(int) - out["C"][8:].astype(int)).mean()), 2) for v in VARIANTS})
            print(t, i, man[f"t{t}_i{i}"], flush=True)
    json.dump(man, open(f"{a.out}/manifest.json", "w"), indent=1)


if __name__ == "__main__":
    main()
