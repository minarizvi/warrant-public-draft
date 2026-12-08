"""Phase 0 effect checks: does each non-visual perturbation do what it claims, and do model edits NOT accumulate
across resets? (The smoke test only checks that perception parameters change pixels and nothing crashes.)
Runs in one process against whatever policy server is up (the dummy is enough). Writes results/effects.json.

  source env.sh && python scripts/check_effects.py [--max-steps 40]
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import LiberoAdapter, descendant_bodies, make_space  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-steps", type=int, default=40)
    ap.add_argument("--task", type=int, default=0)
    ap.add_argument("--out", default="results/effects.json")
    a = ap.parse_args()
    S = make_space(); un = S.u_nominal()
    ad = LiberoAdapter(suite="libero_spatial", max_steps=a.max_steps)
    T, I, SEED = a.task, 0, 11
    res = {}

    def u_with(**kv):
        u = un.copy()
        for k, v in kv.items():
            u[S.names.index(k)] = v
        return u

    def check(name, ok, **detail):
        res[name] = dict(ok=bool(ok), **{k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in detail.items()})
        print(("PASS " if ok else "FAIL ") + name, detail, flush=True)

    # 1. model edits do not accumulate across resets
    env, _ = ad._env(T)
    env.reset(); m = env.sim.model
    snap = lambda m: dict(light=np.array(m.light_diffuse), mass=np.array(m.body_mass), fric=np.array(m.geom_friction),
                          cam=np.array(m.cam_pos), fovy=np.array(m.cam_fovy), rgba=np.array(m.geom_rgba))
    s0 = snap(m)
    big = S.decode(u_with(light_scale=0.0, mass_scale=1.0, friction_scale=0.0, cam_dx=1.0, fovy_delta=1.0, obj_tint=1.0))
    ad._apply_model(env, big)
    s1 = snap(env.sim.model)
    env.reset()
    s2 = snap(env.sim.model)
    changed = [k for k in s0 if not np.allclose(s0[k], s1[k])]
    leaked = [k for k in s0 if not np.allclose(s0[k], s2[k])]
    check("edits_take_effect", set(changed) >= {"light", "mass", "fric", "cam", "fovy", "rgba"}, changed=changed)
    check("edits_reset_on_reset", not leaked, leaked=leaked, model_rebuilt=bool(env.sim.model is not m))

    # 2. dynamics: mass and friction of the target scale as declared
    env.reset(); inner = env.env; tgt = ad._target_name(inner); m = env.sim.model
    root = inner.obj_body_id[tgt]; bodies = descendant_bodies(m, root)
    gids = [g for g in range(m.ngeom) if int(m.geom_bodyid[g]) in bodies]
    mass0 = float(sum(m.body_mass[b] for b in bodies)); fr0 = float(np.mean([m.geom_friction[g, 0] for g in gids]))
    x = S.decode(u_with(mass_scale=1.0, friction_scale=0.0))
    ad._apply_model(env, x); m = env.sim.model
    mass1 = float(sum(m.body_mass[b] for b in bodies)); fr1 = float(np.mean([m.geom_friction[g, 0] for g in gids]))
    check("mass_scaled", abs(mass1 / mass0 - x["mass_scale"]) < 1e-6, ratio=mass1 / mass0, want=x["mass_scale"])
    check("friction_scaled", abs(fr1 / fr0 - x["friction_scale"]) < 1e-6, ratio=fr1 / fr0, want=x["friction_scale"])

    # 3. episodes: nominal twice (determinism), then one per perturbation
    nom = ad.run(un, T, I, SEED)
    nom2 = ad.run(un, T, I, SEED)
    check("deterministic_same_seed", np.allclose(nom.eef, nom2.eef) and np.allclose(nom.target, nom2.target),
          max_eef_diff=float(np.abs(nom.eef - nom2.eef).max()))
    for k in ("tgt_dx", "tgt_dy"):                  # one end may be an invalid scene (objects interpenetrate)
        rows = []
        for end in (0.0, 1.0):
            want = S.decode(u_with(**{k: end}))[k]
            tr = ad.run(u_with(**{k: end}), T, I, SEED)
            err = tr.info.get("error")
            d = None if err else (tr.target[0, :2] - nom.target[0, :2]).round(4).tolist()
            ok = (err is None and np.allclose(d, [want, 0.0] if k == "tgt_dx" else [0.0, want], atol=0.01)) or \
                 (err is not None and str(err).startswith("invalid_scene"))
            rows.append(dict(end=end, want=want, shift=d, error=err, ok=bool(ok), valid=err is None))
        check(k + "_moves_target", all(r["ok"] for r in rows) and any(r["valid"] for r in rows), ends=rows)
    tr = ad.run(u_with(distractor_shift=1.0), T, I, SEED)
    sh = {n: float(np.linalg.norm(tr.others[n][0, :2] - nom.others[n][0, :2])) for n in nom.others}
    check("distractors_move", max(sh.values()) > 0.005 and max(sh.values()) < 0.05, shift=sh)
    rows = []
    for ang in (0.0, 0.25, 0.5, 0.75):                 # four directions: each slide fires or is skipped toward the goal
        tr = ad.run(u_with(ev_mag=1.0, ev_time=0.0, ev_angle=ang), T, I, SEED)
        disp = float(np.linalg.norm(tr.target[-1, :2] - nom.target[-1, :2]))
        kinds = [e["kind"] for e in tr.events]
        rows.append(dict(angle_u=ang, kinds=kinds, displacement=round(disp, 4), success=bool(tr.success),
                         ok=("interaction" in kinds and disp > 0.04) or kinds == ["interaction_skipped"],
                         skipped_why=[e.get("why") for e in tr.events if e.get("why")]))
    check("interaction_fires_or_skips_toward_goal", all(r["ok"] for r in rows) and
          any("interaction" in r["kinds"] for r in rows), slides=rows)
    for k, v in dict(act_scale=0.0, act_noise=1.0, act_delay=1.0).items():
        tr = ad.run(u_with(**{k: v}), T, I, SEED)
        diff = float(np.abs(tr.eef - nom.eef[: len(tr.eef)]).max())
        check(k + "_changes_motion", diff > 0.005, max_eef_diff=diff,
              commanded_identical=bool(np.allclose(tr.action, nom.action[: len(tr.action)])))
    tr = ad.run(u_with(act_delay=1.0), T, I, SEED)
    lag = int(S.decode(u_with(act_delay=1.0))["act_delay"])
    still = float(np.abs(tr.eef[lag - 1] - tr.eef[0]).max()) if lag > 1 else 0.0
    check("act_delay_holds_first_steps", still < 0.01, delay_steps=lag, eef_motion_during_delay=still)
    tr = ad.run(u_with(paraphrase=1.0, typo_rate=1.0), T, I, SEED)
    check("language_changes_prompt", tr.info["prompt"] != nom.info["prompt"], prompt=tr.info["prompt"])
    res["note_obs_latency"] = "not checkable with the dummy policy (it ignores observations); unit-level only"
    res["PASS"] = all(v["ok"] for v in res.values() if isinstance(v, dict))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    print("PASS" if res["PASS"] else "FAIL")


if __name__ == "__main__":
    main()
