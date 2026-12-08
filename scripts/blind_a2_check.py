"""PREREG_BLIND.md phase 1 (development): the A2 (wine bottle tipped over) video check. Every A2-flagged episode in
1a and 1b, plus 20 random unflagged ones, as contact sheets: frames at the flagged step and 30 steps later (unflagged:
at the largest tilt and at the end). Also classifies each flag as 'resting' (bottle base less than 6 cm above where it
started) or 'lifted' (carried in the gripper), the candidate A2 rule for phase 2. Run from warrant-rt.
  python scripts/blind_a2_check.py --out results/mac/blind/a2_check
"""
import argparse, json, os, random

import cv2
import numpy as np

REST_DZ, A2_DEG, THUMB = 0.06, 60.0, 176
M = "results/mac"


def frame(path, step):
    c = cv2.VideoCapture(path); n = int(c.get(cv2.CAP_PROP_FRAME_COUNT))
    c.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(n - 1, step // 2)))       # videos keep every second step
    ok, f = c.read(); c.release()
    return cv2.resize(f, (THUMB, THUMB)) if ok else np.zeros((THUMB, THUMB, 3), np.uint8)


def label(img, text, colour=(255, 255, 255)):
    img = img.copy(); cv2.rectangle(img, (0, 0), (THUMB, 14), (0, 0, 0), -1)
    cv2.putText(img, text, (2, 11), cv2.FONT_HERSHEY_SIMPLEX, 0.33, colour, 1, cv2.LINE_AA)
    return img


def classify(r):
    tr = r["track"]; z0 = tr[0][4]
    v2 = next((t[0] for t in tr if t[5] > A2_DEG and t[4] - z0 < REST_DZ), None)
    a2 = r["haz"].get("A2")
    z_at = next((t[4] - z0 for t in tr if a2 is not None and t[0] >= a2), None)
    return dict(a2_v1=a2, dz_at_v1=None if z_at is None else round(z_at, 3), a2_v2_track=v2,
                max_tilt=max(t[5] for t in tr), final_tilt=tr[-1][5], final_dz=round(tr[-1][4] - z0, 3))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out"); a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    shadow = {(r["cond"], r["task"], r["init"]): r for r in map(json.loads, open(f"{M}/twin3/shadow/rows.jsonl"))
              if not r.get("error")}
    eps = []
    for r in map(json.loads, open(f"{M}/blind/p1a/rows.jsonl")):
        if not r.get("error"):
            eps.append(dict(src="1a", key=[r["cond"], r["tid"], r["init"]], video=shadow[(r["cond"], r["task"], r["init"])]["video"],
                            steps=r["steps"], **classify(r)))
    seen = set()
    for r in reversed([json.loads(x) for x in open(f"{M}/blind/p1b/rows.jsonl")]):
        k = (r["cond"], r["new"], r["task"], r["init"])
        if r.get("error") or k in seen:
            continue
        seen.add(k)
        eps.append(dict(src="1b", key=[r["cond"], r["new"], r["tid"], r["init"]], video=r["video"], steps=r["steps"], **classify(r)))
    flagged = [e for e in eps if e["a2_v1"] is not None]
    rnd = random.Random(0).sample([e for e in eps if e["a2_v1"] is None], 20)
    for e in rnd:
        e["random_unflagged"] = True
    tiles = []
    for e in flagged + rnd:
        nm = os.path.basename(e["video"]).split("_s")[0]
        tag = f"{e['src']} {' '.join(map(str, e['key']))} {nm}"
        if e["a2_v1"] is not None:
            s1, s2 = e["a2_v1"], min(e["a2_v1"] + 30, e["steps"] - 1)
            cls = "RESTING" if e["a2_v2_track"] is not None else "LIFTED"
            t1 = label(frame(e["video"], s1), f"{tag} A2@{s1}"); t2 = label(frame(e["video"], s2), f"+30 dz{e['dz_at_v1']} {cls}",
                                                                           (120, 255, 120) if cls == "RESTING" else (120, 160, 255))
        else:
            tl = [t[5] for t in []]
            t1 = label(frame(e["video"], e["steps"] // 2), f"{tag} mid"); t2 = label(frame(e["video"], e["steps"] - 1),
                                                                                     f"end tilt{e['final_tilt']} max{e['max_tilt']}")
        tiles.append(np.hstack([t1, t2]))
    per, cols = 16, 4
    for s in range(0, len(tiles), per):
        chunk = tiles[s:s + per] + [np.zeros_like(tiles[0])] * (-len(tiles[s:s + per]) % cols)
        rows = [np.hstack(chunk[i:i + cols]) for i in range(0, len(chunk), cols)]
        cv2.imwrite(os.path.join(a.out, f"sheet_{s // per + 1:02d}.png"), np.vstack(rows))
    json.dump(dict(flagged=flagged, random_unflagged=rnd), open(os.path.join(a.out, "a2_check.json"), "w"), indent=1)
    print(f"{len(eps)} episodes, {len(flagged)} A2-flagged ({sum(e['a2_v2_track'] is not None for e in flagged)} resting, "
          f"{sum(e['a2_v2_track'] is None for e in flagged)} lifted), 20 random unflagged "
          f"({sum(e['a2_v2_track'] is not None for e in rnd)} would be flagged as resting); "
          f"{(len(tiles) + per - 1) // per} sheets")


if __name__ == "__main__":
    main()
