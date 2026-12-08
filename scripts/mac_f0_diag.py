"""F0 diagnostics (Mac day). (a) sim-only: feed the droplet's recorded commands open-loop into this machine's simulator and
compare end-effector paths (isolates simulator/platform differences from policy differences). (b) policy-only: send the
droplet's first observation... not available in the trace, so instead (b) compares the first inferred chunk on this machine
against the droplet's first 50 recorded actions for the same scene (identical observation at t=0 if the sim matches).

  python scripts/mac_f0_diag.py --ref ../ref/results/cache_smolvla_flip --out results/mac/f0/diag_sim.json
"""
import argparse, json, os, pickle, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import EpisodeCache, LiberoAdapter, make_space, WAIT, LIBERO_DUMMY_ACTION  # noqa: E402

TASK_IDS = [1, 2, 4, 6, 8, 9]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--scenes", default="0:0,1:4,2:4,3:8,4:12,5:0")
    a = ap.parse_args()
    S = make_space(); u = S.u_nominal()
    keyer = EpisodeCache(os.path.join(os.path.dirname(a.out), "_keys"), dict(suite="libero_goal", task_ids=TASK_IDS, replan_steps=50))
    ad = LiberoAdapter(suite="libero_goal", task_ids=TASK_IDS, max_envs=2, replan_steps=50, resize=256)
    rows = []
    for sc in a.scenes.split(","):
        t, i = (int(v) for v in sc.split(":")); s = 7_000_000 + 1000 * t + i
        ref = pickle.load(open(os.path.join(a.ref, keyer.key((u, t, i, s)) + ".pkl"), "rb"))
        x = S.decode(u)
        env, inits = ad._env(t)
        env.seed(int(s % (2 ** 31))); env.reset(); ad._apply_model(env, x)
        env.set_init_state(inits[i % len(inits)]); inner = env.env
        tgt = ad._target_name(inner)
        inner.sim.forward(); ad._move_object(inner, tgt, (x["tgt_dx"], x["tgt_dy"]), x["tgt_yaw"]); inner.sim.forward()
        obs = env.regenerate_obs_from_state(env.get_sim_state())
        for _ in range(WAIT):
            obs, _, _, _ = env.step(LIBERO_DUMMY_ACTION)
        E, done = [], False
        for k, act in enumerate(ref.action):
            obs, _, done, _ = env.step(np.asarray(act, float).tolist()); E.append(np.array(obs["robot0_eef_pos"]))
            if done:
                break
        E = np.array(E); n = min(len(E), len(ref.eef))
        dev = np.linalg.norm(E[:n] - ref.eef[:n], axis=1) * 1000
        r = dict(task=t, init=i, ref_steps=int(ref.steps), ref_success=bool(ref.success), replay_steps=len(E),
                 replay_success=bool(done), max_dev_mm=float(dev.max()), dev_at_50_mm=float(dev[min(49, n - 1)]),
                 dev_first_step_mm=float(dev[0]))
        rows.append(r); print(json.dumps(r), flush=True)
    json.dump(rows, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
