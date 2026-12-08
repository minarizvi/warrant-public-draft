"""How many of LIBERO's own (unedited) initial states would the interpenetration rule reject? Should be zero with the
baseline-relative rule. Also lists the deepest pre-settle overlap per task. No policy needed.
  source env.sh && WRT_SUITE=libero_object python scripts/check_init_states.py
"""
import json
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


SUITE = os.environ.get("WRT_SUITE", "libero_spatial")


def one(task):
    from adapters.libero_env import LiberoAdapter
    ad = LiberoAdapter(suite=SUITE)
    env, inits = ad._env(task)
    x = ad.space.decode(ad.space.u_nominal())
    absolute, relative, deepest = [], [], 0.0
    for i in range(len(inits)):
        env.reset(); ad._apply_model(env, x); env.set_init_state(inits[i]); inner = env.env; inner.sim.forward()
        base = ad._depths(inner)
        if base:
            deepest = min(deepest, min(base.values()))
        if any(v < -0.005 for v in base.values()):
            absolute.append(i)
        if ad._penetration(inner, baseline=base) is not None:
            relative.append(i)
    return task, dict(n=len(inits), target=ad._target_name(inner), goal_objects=[n for n in inner.obj_of_interest
                      if n != ad._target_name(inner)], rejected_by_absolute_rule=absolute,
                      rejected_by_relative_rule=relative, deepest_overlap_m=round(deepest, 4))


if __name__ == "__main__":
    with mp.get_context("spawn").Pool(int(os.environ.get("WRT_PROCS", "10"))) as p:
        res = dict(p.map(one, range(10)))
    for t, r in res.items():
        print(t, r, flush=True)
    os.makedirs("results", exist_ok=True)
    json.dump(res, open(f"results/init_states_check_{SUITE}.json", "w"), indent=1)
