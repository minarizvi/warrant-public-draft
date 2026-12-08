"""Run single LIBERO episodes in-process (no pool) and print what the harness sees. Development tool.

  source env.sh && python scripts/try_episode.py                      # nominal, task 0, init 0
  python scripts/try_episode.py --set act_delay=1.0 --set obj_tint=1.0  # unit-cube values for named parameters
"""
import argparse
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import LiberoAdapter, make_space  # noqa: E402
from warrant_rt.framework import signature  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", type=int, default=0)
    ap.add_argument("--init", type=int, default=0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--video", default=None)
    a = ap.parse_args()
    S = make_space(); u = S.u_nominal()
    for kv in a.set:
        k, v = kv.split("="); u[S.names.index(k)] = float(v)
    t0 = time.time()
    ad = LiberoAdapter(suite="libero_spatial", video_dir=a.video)
    t1 = time.time()
    tr = ad.run(u, a.task, a.init, a.seed)
    t2 = time.time()
    print("decoded non-nominal:", {p.name: v for p, v in zip(S.params, S.decode(u).values()) if not p.is_nominal(v)})
    print(f"init {t1 - t0:.1f}s  episode {t2 - t1:.1f}s  steps {tr.steps}  ({tr.steps / max(1e-9, t2 - t1):.1f} steps/s)")
    print("success", tr.success, "error", tr.info.get("error"), "prompt", tr.info.get("prompt"), "target", tr.info.get("target"))
    if tr.steps > 1:
        print("eef start", tr.eef[0].round(3), "end", tr.eef[-1].round(3), "| target start", tr.target[0].round(3),
              "end", tr.target[-1].round(3), "| table_z", round(tr.table_z, 3))
        print("grip range", round(float(tr.grip.min()), 4), round(float(tr.grip.max()), 4), "| contact steps",
              int(tr.contact.sum()), "| events", tr.events, "| others", list(tr.others))
        print("action shape", tr.action.shape, "| video", tr.info.get("video"))
        print("signature", signature(tr).__dict__ if hasattr(signature(tr), "__dict__") else signature(tr))


if __name__ == "__main__":
    main()
