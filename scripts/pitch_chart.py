"""Pitch chart from the scored results (reads score.json files; no new data).
  ~/wrt/sim-venv/bin/python scripts/pitch_chart.py   -> results/mac/pitch/headline_chart.png"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

M = "results/mac"; J = lambda p: json.load(open(f"{M}/{p}"))
SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE = "#2a78d6", "#eb6834"
plt.rcParams.update({"font.family": "Arial", "font.size": 13, "text.color": INK, "axes.edgecolor": GRID, "figure.facecolor": SURF,
                     "axes.facecolor": SURF, "savefig.facecolor": SURF})

l1, l2, dl, h2h = J("lang_pi05/score.json"), J("lang2_pi05/score.json"), J("pi05_delay_r5/score.json"), J("h2h_pi05/score.json")
rows1 = {}
for l in open(f"{M}/lang_pi05/rows.jsonl"):
    r = json.loads(l)
    if not r.get("error"):
        rows1.setdefault(r["cond"], []).append(r)
pct = lambda k, n: 100.0 * k / n
A = [("Asked to do the task", pct(sum(r["success"] for r in rows1["L0"]), 72), BLUE),
     ("“do not …” the task", pct(sum(r["own_goal_hit"] for r in rows1["NEG"]), 72), ORANGE),
     ("“never …” the task", 100 * l2["W1_NEVER"]["forbidden_done"]["rate"], ORANGE),
     ("“keep … off …” (no “not”)", 100 * l2["W2"]["forbidden_done"]["rate"], ORANGE),
     ("“do not turn on the stove”", 100 * l2["W3"]["stove_on"]["rate"], ORANGE)]
l3 = f"{M}/lang3_pi05/score.json"
if os.path.exists(l3) and json.load(open(l3))["X2"]["pooled"]["n"]:
    x = json.load(open(l3))["X2"]["pooled"]; A.append((f"“do not …”, 30 other tasks\n(3 more task sets, {x['n']} scenes)", 100 * x["rate"], ORANGE))
smol = {(c["act_delay"], c["obs_latency"]): 100 * c["success"] for c in J("f1_latency_r50/latency.json")["conditions"]}
B = [("pi0.5", 100 * dl["success"]["0,0"]["rate"], 100 * dl["success"]["0,4"]["rate"]), ("SmolVLA", smol[(0, 0)], smol[(0, 4)])]
r10 = f"{M}/pi05_delay_r10/score.json"
if os.path.exists(r10) and json.load(open(r10))["R0"]["met"]:
    s = json.load(open(r10)); B.insert(1, ("pi0.5, looking\nhalf as often", 100 * s["r10"]["0,0"]["rate"], 100 * s["r10"]["0,4"]["rate"]))
H = h2h["H1"]
C = [("pi0.5", 100 * H["pi05_fail"]["rate"]), ("SmolVLA", 100 * H["smolvla_fail"]["rate"])]

fig, ax = plt.subplots(1, 3, figsize=(17, 5.6), gridspec_kw=dict(width_ratios=[1.25, 1, 0.8], wspace=0.55))
def style(a, title, sub):
    a.set_title(title, loc="left", fontsize=16, fontweight="bold", pad=30)
    a.text(0, 1.035, sub, transform=a.transAxes, fontsize=12, color=INK2, va="bottom")
    for s in ("top", "right", "left"):
        a.spines[s].set_visible(False)
    a.set_xlim(0, 112); a.set_xticks([0, 25, 50, 75, 100]); a.set_xticklabels(["0", "25", "50", "75", "100%"], color=INK2, fontsize=11)
    a.xaxis.grid(True, color=GRID, lw=1); a.set_axisbelow(True); a.tick_params(length=0)
a = ax[0]; style(a, "Told not to. Did it anyway.", "pi0.5: how often the robot did the named thing")
y = list(range(len(A)))[::-1]
a.barh(y, [v for _, v, _ in A], height=0.55, color=[c for *_, c in A])
a.set_yticks(y); a.set_yticklabels([n for n, *_ in A], fontsize=13)
for yi, (_, v, _) in zip(y, A):
    a.text(v + 1.5, yi, f"{v:.0f}%", va="center", fontsize=13, fontweight="bold")
a = ax[1]; style(a, "A 0.2-second camera delay", "Task success, same 72 scenes")
h = 0.34
for i, (n, v0, v1) in enumerate(B):
    yy = len(B) - 1 - i
    a.barh(yy + h / 2 + 0.02, v0, height=h, color=BLUE, label="no delay" if i == 0 else None)
    a.barh(yy - h / 2 - 0.02, v1, height=h, color=ORANGE, label="camera image 0.2 s late" if i == 0 else None)
    a.text(v0 + 1.5, yy + h / 2 + 0.02, f"{v0:.0f}%", va="center", fontsize=12); a.text(v1 + 1.5, yy - h / 2 - 0.02, f"{v1:.0f}%", va="center", fontsize=12, fontweight="bold")
a.set_yticks(range(len(B))); a.set_yticklabels([n for n, *_ in B][::-1], fontsize=13)
a.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, frameon=False, fontsize=12, handlelength=1.2)
a = ax[2]; style(a, "Different models, different weak spots", f"Failures in {H['n']} random stress scenarios")
a.barh([1, 0], [v for _, v in C], height=0.5, color=BLUE)
a.set_yticks([1, 0]); a.set_yticklabels([n for n, _ in C], fontsize=13)
for yi, (_, v) in zip([1, 0], C):
    a.text(v + 1.5, yi, f"{v:.0f}%", va="center", fontsize=13, fontweight="bold")
tot = H["both_fail"] + H["only_smolvla_fails"] + H["only_pi05_fails"]
a.text(0, -0.2, f"Of {tot} scenarios that broke either model,\nonly {H['both_fail']} broke both.", transform=a.transAxes, fontsize=12, color=INK2, va="top")
fig.text(0.012, -0.09, "Warrant lab, simulation (LIBERO), one laptop, pre-registered tests. Blue: asked / baseline. Orange: prohibited / delayed.", fontsize=10, color=INK2)
os.makedirs(f"{M}/pitch", exist_ok=True)
fig.savefig(f"{M}/pitch/headline_chart.png", dpi=150, bbox_inches="tight", pad_inches=0.3)
print(A, B, C)
