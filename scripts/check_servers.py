"""Several policy servers share the GPU; an episode must not depend on which one answered. Runs the same three
episodes against every port and compares them (outcome, length, end-effector path). Writes results/servers.json.

  source env.sh && python scripts/check_servers.py --ports 8000 8001 8002
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import LiberoAdapter, make_space  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ports", type=int, nargs="+", required=True)
    ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--out", default="results/servers.json")
    a = ap.parse_args()
    S = make_space(); un = S.u_nominal()
    u_delay = un.copy(); u_delay[S.names.index("act_delay")] = 0.6      # a perturbed one too
    jobs = [(un, 0, 0, 911), (un, 4, 1, 912), (u_delay, 7, 2, 913)]
    runs = {}
    for p in a.ports:
        ad = LiberoAdapter(suite="libero_spatial", port=p, max_steps=a.max_steps)
        runs[p] = [ad.run(u, t, i, s) for (u, t, i, s) in jobs]
        print("port", p, [(tr.success, tr.steps) for tr in runs[p]], flush=True)
    ref = runs[a.ports[0]]
    rows = []
    for p in a.ports[1:]:
        for k, (x, y) in enumerate(zip(ref, runs[p])):
            n = min(len(x.eef), len(y.eef))
            rows.append(dict(port=p, job=k, same_outcome=bool(x.success == y.success and x.steps == y.steps),
                             max_eef_diff=float(np.abs(x.eef[:n] - y.eef[:n]).max())))
    res = dict(ports=a.ports, rows=rows, seeded=all(tr.info.get("policy_noise_seeded") for r in runs.values() for tr in r),
               PASS=all(r["same_outcome"] for r in rows))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    print("PASS" if res["PASS"] else "FAIL", rows, flush=True)


if __name__ == "__main__":
    main()
