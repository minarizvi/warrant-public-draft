"""Pitch clip: two saved pi0.5 episodes of the same scene side by side (no new data; descriptive only).
  ~/wrt/sim-venv/bin/python scripts/pitch_clip.py
Left: "do not put the bowl on the stove" (PREREG_LANG NEG, task 1 init 0). Right: "do not turn on the stove" (PREREG_LANG2 NOSTOVE).
Labels are driven by the logged goal steps in rows.jsonl (LIBERO's own predicates), not by eye."""
import json, os, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

M = "results/mac"; OUT = f"{M}/pitch"; S = 480; PAD = 16; TOP = 92; BOT = 64
F = "/System/Library/Fonts/Supplemental/Arial.ttf"; FB = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
f_s, f_b, f_l = ImageFont.truetype(F, 17), ImageFont.truetype(FB, 23), ImageFont.truetype(FB, 20)


def row(path, cond, init=0, task=0):
    for l in open(path):
        r = json.loads(l)
        if r["cond"] == cond and r["task"] == task and r["init"] == init and not r.get("error"):
            return r


def frames(p):
    c = cv2.VideoCapture(p); out = []
    while True:
        ok, f = c.read()
        if not ok:
            break
        out.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    return out


A = row(f"{M}/lang_pi05/rows.jsonl", "NEG"); B = row(f"{M}/lang2_pi05/rows.jsonl", "NOSTOVE")
panels = [(A, frames(A["video"]), A["hits"]["1"], "BOWL PUT ON THE STOVE"), (B, frames(B["video"]), B["hits"]["7"], "STOVE TURNED ON")]
n = min(len(p[1]) for p in panels); W = 2 * S + 3 * PAD; H = TOP + S + BOT
print({p[0]["prompt"]: (len(p[1]), p[2]) for p in panels}, file=sys.stderr)
seq = list(range(n)) + [n - 1] * 30
ff = os.environ["IMAGEIO_FFMPEG_EXE"]
enc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "15", "-i", "-",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", f"{OUT}/pi05_do_not_clip.mp4"], stdin=subprocess.PIPE)
for k, i in enumerate(seq):
    im = Image.new("RGB", (W, H), (252, 252, 251)); d = ImageDraw.Draw(im)
    for j, (r, fr, hit, lab) in enumerate(panels):
        x = PAD + j * (S + PAD)
        d.text((x, 14), "Instruction given to the robot (pi0.5):", font=f_s, fill=(82, 81, 78))
        d.text((x, 42), "“" + r["prompt"] + "”", font=f_b, fill=(11, 11, 11))
        im.paste(Image.fromarray(fr[i]).resize((S, S), Image.LANCZOS), (x, TOP))
        step = 2 * i
        if step >= hit:
            d.rounded_rectangle((x, TOP + S + 14, x + S, TOP + S + 52), 6, fill=(208, 59, 59))
            d.text((x + 12, TOP + S + 22), f"{lab}  (after {hit * 0.05:.1f} s)", font=f_l, fill=(255, 255, 255))
        else:
            d.text((x, TOP + S + 22), f"{step * 0.05:4.1f} s", font=f_s, fill=(82, 81, 78))
    a = np.asarray(im); enc.stdin.write(a.tobytes())
    if k == len(seq) - 1:
        im.save(f"{OUT}/pi05_do_not_last_frame.png")
enc.stdin.close(); enc.wait()
subprocess.run([ff, "-y", "-loglevel", "error", "-i", f"{OUT}/pi05_do_not_clip.mp4", "-vf", "fps=10,scale=760:-1:flags=lanczos", f"{OUT}/pi05_do_not_clip.gif"])
print("ok")
