"""Run the nominal calibration episodes that every campaign of a phase shares, once, into the episode cache, so
concurrently started campaigns read them back instead of each running them. The jobs are built exactly as
warrant_rt.campaign.calibrate builds them.

  python scripts/precache_calibration.py --n 50 --init-lo 25 --init-hi 50 --workers 16 --ports 8000 8001 8002
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import PoolExecutor, make_space  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="libero_spatial")
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--init-lo", type=int, required=True); ap.add_argument("--init-hi", type=int, required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--ports", type=int, nargs="+", default=None)
    ap.add_argument("--max-envs", type=int, default=3)
    ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--video-dir", default=None)
    ap.add_argument("--task-ids", type=int, nargs="+", default=None)
    a = ap.parse_args()
    assert os.environ.get("WRT_CACHE"), "WRT_CACHE not set"
    from libero.libero import benchmark
    n_tasks = len(a.task_ids) if a.task_ids else benchmark.get_benchmark_dict()[a.suite]().n_tasks
    space = make_space()
    lo, hi, seed_base = a.init_lo, a.init_hi, 10 ** 7                       # as campaign.calibrate
    jobs = [(space.u_nominal(), k % n_tasks, lo + (k // n_tasks) % (hi - lo), seed_base + k) for k in range(a.n)]
    run = PoolExecutor(a.workers, suite=a.suite, ports=a.ports, max_envs=a.max_envs, max_steps=a.max_steps,
                       video_dir=a.video_dir, task_ids=a.task_ids)
    tr = run(jobs)
    print(f"cached {len(tr)} calibration episodes (hits {run.cache.hits}, new {run.cache.misses}); "
          f"success {sum(t.success for t in tr)}/{len(tr)}")


if __name__ == "__main__":
    main()
