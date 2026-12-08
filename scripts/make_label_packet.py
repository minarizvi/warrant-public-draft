"""V2: build the blind labelling packet. 40 reproducible, cause-attributed failures drawn with seed 2026, stratified
by the rule's family (proportional, with at least 5 unexplained if there are 5), shuffled.

Each labeller sees, per failure: the video, the task instruction and prompt actually given, the non-nominal scenario
parameters, and the ablation table (which trigger groups were reset and the success rate that followed). They do NOT
see the rule's family or the manifestation. They assign one of DS, LSM, CI, HIB, UNX from the written definitions
in the framework doc. Disagreements between labellers A and B are settled by discussion (or a third person) before
the key is opened, giving the "adjudicated" column.

  python scripts/make_label_packet.py --campaigns results/reg_* --out results/labels
  -> results/labels/labels_packet.csv (to fill), results/labels/labels_key.csv (keep closed until adjudication)
"""
import argparse
import csv
import json
import os
from collections import defaultdict

import numpy as np

ATTRIBUTABLE = ("single", "overdetermined", "joint", "compound")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaigns", nargs="+", required=True)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pool, seen = [], set()
    for d in a.campaigns:
        c = json.load(open(os.path.join(d, "campaign.json")))
        space = {p["name"]: p for p in c["meta"]["space"]["params"]}
        for r in c["records"]:
            rec = r["record"]
            if r["ablated"] and rec["cause_kind"] in ATTRIBUTABLE:
                if rec["id"] in seen:          # random_eqcost shares failures with its random campaign
                    continue
                seen.add(rec["id"])
                pool.append((d, rec, r.get("ablation") or {}, space))
    rng = np.random.default_rng(2026)
    by = defaultdict(list)
    for x in pool:
        by[x[1]["family"]].append(x)
    n = min(a.n, len(pool))
    quota = {f: max(1, round(n * len(v) / len(pool))) for f, v in by.items()}
    if "UNX" in by:
        quota["UNX"] = max(quota["UNX"], min(5, len(by["UNX"])))
    pick = []
    for f, v in by.items():
        idx = rng.choice(len(v), min(quota[f], len(v)), replace=False)
        pick += [v[j] for j in idx]
    rng.shuffle(pick)
    pick = pick[:n]
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "labels_packet.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "task", "prompt", "video", "non_nominal_parameters", "ablation_success_rates",
                    "labeler_A", "labeler_B", "adjudicated", "notes"])
        for d, rec, ab, space in pick:
            nn = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in rec["scenario"].items()
                  if not (isinstance(v, (int, float)) and abs(float(v) - float(space[k]["nominal"])) <= 0.02 * (space[k]["hi"] - space[k]["lo"]))}
            w.writerow([rec["id"], rec["task"], rec["exemplar"].get("info", {}).get("prompt", ""),
                        rec["exemplar"].get("info", {}).get("video", ""), json.dumps(nn),
                        json.dumps(ab.get("detail", {})), "", "", "", ""])
    with open(os.path.join(a.out, "labels_key.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "rule_family", "cause", "cause_kind", "manifestation", "campaign"])
        for d, rec, ab, space in pick:
            w.writerow([rec["id"], rec["family"], "+".join(rec["cause"]), rec["cause_kind"], rec["manifestation"], d])
    print(len(pick), "failures;", {f: sum(1 for x in pick if x[1]["family"] == f) for f in by})


if __name__ == "__main__":
    main()
