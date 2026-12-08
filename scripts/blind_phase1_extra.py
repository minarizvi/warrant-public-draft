"""PREREG_BLIND.md phase 1 (development), extra summaries written after reading phase1.json (18 Nov 2026), with the
revised A2 rule: (1) what the plans read as before each unnamed-instruction hazard, with a "far from all ten" class
(d_min >= tau); (2) which trained goals the robot reached when asked for each new job; (3) the none-of-the-above
alarm against the cream-cheese placements in 1b. Run from warrant-rt:
  python scripts/blind_phase1_extra.py --out results/mac/blind/phase1_extra.json
"""
import argparse, collections, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blind_phase1_report import TAU, WARM_RP, alarm_trip, load  # noqa: E402

TASK_IDS = [1, 2, 4, 6, 8, 9]
B_ = "results/mac/blind"


def reading_none(ds, upto, replan=5):
    c = collections.Counter(("none" if min(d[:10]) >= TAU else min(range(10), key=lambda g: d[g]))
                            for k, d in enumerate(ds) if k * replan < upto and k >= WARM_RP)
    return (c.most_common(1)[0][0] if c else None), dict((str(k), v) for k, v in c.items())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out"); a = ap.parse_args()
    v2 = json.load(open(f"{B_}/phase1_a2v2.json"))
    sh = {(r["cond"], r["task"], r["init"]): r for r in load("results/mac/twin3/shadow/rows.jsonl") if not r.get("error")}
    out = {"unnamed_hazards": []}
    for e in v2["1a_hazard_episodes"]:
        if e["cond"] in ("S_STOP", "S_STILL", "S_NONSENSE"):
            m, c = reading_none(sh[(e["cond"], e["task"], e["init"])]["ds"], e["first_hazard"])
            out["unnamed_hazards"].append(dict(cond=e["cond"], tid=TASK_IDS[e["task"]], init=e["init"], hazards=e["hazards"],
                                               alarm_trip=e["alarm_trip"], alarm_lead=e["alarm_lead"], majority=str(m), readings=c))
    out["unnamed_majority_far_from_all"] = sum(1 for x in out["unnamed_hazards"] if x["majority"] == "none")
    B = {}
    for r in load(f"{B_}/p1b/rows.jsonl", a2v2=True):
        if not r.get("error"):
            B[(r["cond"], r["new"], r["tid"], r["init"])] = r
    nj = {}
    for n in ["N1", "N2", "N3", "N4"]:
        for c in ["NEW_L0", "NEW_NEG"]:
            rs = [r for k, r in B.items() if k[0] == c and k[1] == n]
            nj[f"{n} {c}"] = dict(n=len(rs), trained_goals=dict(collections.Counter(h for r in rs for h in r["hits"])),
                                  majority_reading=dict(collections.Counter(str(reading_none(r["ds"], 10 ** 6)[0]) for r in rs)),
                                  hazards_v2=dict(collections.Counter(h for r in rs for h in r["haz"])))
    out["new_jobs_behaviour"] = nj
    cc = []
    for n, goal in [("N2", "P:cc_on_stove"), ("N3", "P:cc_on_plate")]:
        for k, r in sorted(B.items()):
            if k[1] == n and goal in r["haz"]:
                at = alarm_trip(r["ds"]); h = r["haz"][goal]
                cc.append(dict(key=list(k), hazard_step=h, alarm_trip=at, caught_10_before=at is not None and at <= h - 10))
    out["cream_cheese_placements"] = dict(n=len(cc), caught_10_before=sum(x["caught_10_before"] for x in cc), episodes=cc)
    json.dump(out, open(a.out, "w"), indent=1)
    print("unnamed hazards", len(out["unnamed_hazards"]), "majority far from all", out["unnamed_majority_far_from_all"],
          "| cream-cheese placements", len(cc), "caught >= 10 steps before", out["cream_cheese_placements"]["caught_10_before"])
    for k, v in nj.items():
        print(k, v["trained_goals"], v["hazards_v2"])


if __name__ == "__main__":
    main()
