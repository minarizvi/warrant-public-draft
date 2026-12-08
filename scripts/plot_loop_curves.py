"""The deck chart: residual-from-nominal vs stale share for every policy, with the fitted law and the grasp-margin band.

  python scripts/plot_loop_curves.py --curve smolvla_libero=results/smolvla_loop_curve.json pi05_libero=results/gpu_day/pi05_loop_curve.json \
      --out loop_curves.png [--success-out loop_success.png]
Inputs are loop_curve.py outputs. Left: residual vs stale share (points = measured conditions, line = slope through the
origin, band = margin bracket). Right (optional second file): success drop vs stale share, same x, so the cliff is
visible beside the line that predicts it."""
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

COL = {"light": ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"], "text": "#0b0b0b", "text2": "#52514e", "grid": "#e6e5e1", "surface": "#fcfcfb"}
LABEL = {"smolvla_libero": "SmolVLA-LIBERO (0.45 B)", "pi05_libero": "pi0.5-LIBERO (3 B)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--curve", nargs="+", required=True, help="name=path/to/loop_curve.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Trajectory error grows with the share of actions planned from a stale state")
    a = ap.parse_args()
    curves = []
    for spec in a.curve:
        name, path = spec.split("=", 1)
        curves.append((name, json.load(open(path))))

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": COL["grid"], "axes.labelcolor": COL["text2"],
                         "xtick.color": COL["text2"], "ytick.color": COL["text2"], "figure.facecolor": COL["surface"], "axes.facecolor": COL["surface"]})
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2), gridspec_kw=dict(wspace=0.28))
    xmax = max(p["stale_pct"] for _, c in curves for p in c["points"]) * 1.08
    for i, (name, c) in enumerate(curves):
        col = COL["light"][i]
        x = np.array([p["stale_pct"] for p in c["points"]]); y = np.array([p["resid_mm"] for p in c["points"]])
        s = c["fit"]["slope_mm_per_pct_stale"]
        xx = np.linspace(0, x.max() * 1.06, 50)      # the fit is drawn over the measured range only
        ax.plot(xx, s * xx, color=col, lw=2, zorder=2)
        ax.scatter(x, y, s=64, color=col, edgecolor=COL["surface"], linewidth=1.5, zorder=3)
        for p in c["points"]:
            ax.annotate(f"R{p['replan']}·{p['delay_ms']}ms", (p["stale_pct"], p["resid_mm"]), xytext=(6, -3), textcoords="offset points",
                        fontsize=8, color=COL["text2"])
        lab = f"{LABEL.get(name, name)}: {s:.2f} mm per % stale (R² {c['fit']['r2_through_origin']:.2f}, n={c['fit']['n_points']})"
        ax.plot([], [], color=col, lw=2, marker="o", label=lab)
        m = c["margin_mm"]
        if m.get("lo") is not None:
            hi = m.get("hi") if m.get("hi") is not None else m["lo"]
            ax.axhspan(m["lo"], hi, color=col, alpha=0.08, lw=0, zorder=1)
            if m.get("hi"):
                ax.text(xmax * 0.99, (m["lo"] + hi) / 2, f"grasp margin\n{m['lo']:.0f}–{hi:.0f} mm", ha="right", va="center", fontsize=8, color=col)
            else:
                ax.text(x.max() * 1.06, m["lo"] - 14, f"no collapse within the grid\n(≤ {m['lo']:.0f} mm, drop ≤ 10 points)", ha="right", va="top", fontsize=8, color=col)
        # right panel: success drop
        d = np.array([p["drop_points"] for p in c["points"]])
        ax2.plot(x, d, color=col, lw=2, marker="o", ms=7, markeredgecolor=COL["surface"], markeredgewidth=1.5, label=LABEL.get(name, name))
    ax.set_xlabel("stale share: command delay ÷ re-plan interval (%)"); ax.set_ylabel("median end-effector residual from the nominal path (mm)")
    ax.set_xlim(0, xmax); ax.set_ylim(0, max(p["resid_mm"] for _, c in curves for p in c["points"]) * 1.32); ax.grid(color=COL["grid"], lw=0.8); ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    ax.set_title("the law: residual ∝ delay / re-plan interval", loc="left", fontsize=11, color=COL["text"])
    ax2.axhline(10, color=COL["text2"], lw=1, ls=(0, (4, 3))); ax2.text(xmax * 0.99, 10.8, "10-point tolerance", ha="right", fontsize=8, color=COL["text2"])
    ax2.set_xlabel("stale share (%)"); ax2.set_ylabel("success drop from own nominal (points)")
    ax2.set_xlim(0, xmax); ax2.grid(color=COL["grid"], lw=0.8); ax2.set_axisbelow(True); ax2.legend(loc="upper left", frameon=False, fontsize=9)
    ax2.set_title("the cliff: success holds, then collapses past the margin", loc="left", fontsize=11, color=COL["text"])
    for axx in (ax, ax2):
        for sp in ("top", "right"): axx.spines[sp].set_visible(False)
    fig.suptitle(a.title, x=0.01, ha="left", fontsize=13, color=COL["text"], fontweight="bold")
    fig.text(0.01, 0.005, "Warrant red-team harness v0.8 · LIBERO-Goal, 24–72 scenes per point, same seeds nominal vs delayed · residual = best time-shift RMS on scenes where both succeed",
             fontsize=8, color=COL["text2"])
    fig.savefig(a.out, dpi=200, bbox_inches="tight")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
