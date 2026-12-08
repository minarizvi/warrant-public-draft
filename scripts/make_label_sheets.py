"""One image per failure in a labelling packet: 12 video frames plus plots of the target's height, the gripper
opening, and the end effector's distance to the target and to the goal, read from the episode cache. For the AI
labelling pass (Amendment E2-1); a human watching the full video sees the same events. No rule output is drawn.

  WRT_FROZEN=... WRT_CACHE=... python scripts/make_label_sheets.py --packet results/exp2/labels/labels_packet.csv \
      --campaigns results/exp2/rnd_s201 ... --suite libero_goal --task-ids 1 2 4 6 8 9 --out results/exp2/label_sheets
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adapters.libero_env import EpisodeCache  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--packet", required=True)
    ap.add_argument("--campaigns", nargs="+", required=True)
    ap.add_argument("--suite", default="libero_goal")
    ap.add_argument("--task-ids", type=int, nargs="+", default=None)
    ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import imageio
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(a.out, exist_ok=True)
    recs = {}
    for d in a.campaigns:
        for r in json.load(open(os.path.join(d, "campaign.json")))["records"]:
            recs.setdefault(r["record"]["id"], r["record"])
    cache = EpisodeCache(os.environ["WRT_CACHE"], dict(suite=a.suite, task_ids=a.task_ids, max_steps=a.max_steps))
    rows = list(csv.DictReader(open(a.packet)))
    for k, row in enumerate(rows):
        rec = recs[row["id"]]; ex = rec["exemplar"]
        tr = cache.get((np.array(rec["u"]), ex["task"], ex["init"], ex["seed"]))
        vid = (ex.get("info") or {}).get("video") or row.get("video")
        frames = imageio.mimread(vid, memtest=False) if vid and os.path.exists(vid) else []
        fig = plt.figure(figsize=(18, 8))
        idx = np.linspace(0, len(frames) - 1, 12).astype(int) if frames else []
        for j, i in enumerate(idx):
            ax = fig.add_axes([0.005 + (j % 6) * 0.125, 0.52 - (j // 6) * 0.43, 0.123, 0.42])
            ax.imshow(frames[i]); ax.set_axis_off(); ax.set_title(f"t={2 * i}", fontsize=8)
        ax = fig.add_axes([0.77, 0.08, 0.22, 0.84])
        if tr is not None:
            T = tr.steps; t = np.arange(T)
            g = tr.grip[:T]; gr = (g - g.min()) / max(1e-9, g.max() - g.min())
            ax.plot(t, (tr.target[:T, 2] - tr.target[0, 2]) * 10, label="target height (dm)")
            ax.plot(t, gr, label="gripper open (0-1)")
            ax.plot(t, np.linalg.norm(tr.eef[:T] - tr.target[:T], axis=1) * 5, label="dist to target (x5 m)")
            gxy = (tr.info or {}).get("goal_xy")
            if gxy is not None:
                ax.plot(t, np.linalg.norm(tr.eef[:T, :2] - np.asarray(gxy)[None], axis=1) * 5, label="dist to goal (x5 m)")
            for e in tr.events:
                ax.axvline(e["t"], color="k", ls=":", lw=1)
            ax.legend(fontsize=7, loc="upper right"); ax.set_xlabel("step")
        fig.suptitle(f"#{k:02d} {row['id']}  {row['task'][:90]}", fontsize=10)
        fig.savefig(os.path.join(a.out, f"{k:02d}.png"), dpi=75); plt.close(fig)
    print(len(rows), "sheets in", a.out)


if __name__ == "__main__":
    main()
