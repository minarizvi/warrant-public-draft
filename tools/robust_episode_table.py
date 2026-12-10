"""Write results/mac/robust/episodes.tsv: one line per PREREG_ROBUST test episode and condition.

The test's raw rows (results/mac/robust/test/<condition>/rows.jsonl) are too large for this repository (see
EXCLUDED.tsv). This table is derived from them after the test was scored, with the frozen scorer's own functions
(scripts/robust_score.py), so the reported counts can be re-added without the raw rows. It is a convenience copy, not
the frozen record: the raw rows are identified by results/mac/robust/results_sha256.txt.

  python tools/robust_episode_table.py --root <research copy holding results/mac/...>   (rebuild; needs the raw rows)
  python tools/robust_episode_table.py --check                                          (re-add the table against score.json)
"""
import argparse, csv, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "mac", "robust", "episodes.tsv")
COLS = ["condition", "set", "cond", "scene", "layout", "success_without_shield", "harm_without_shield",
        "shield_stopped_at_step", "harm_with_shield", "success_with_shield"]


def build(root):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import robust_score as S
    os.chdir(root); ref, _ = S.refs()
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n"); w.writerow(COLS)
        for n, (which, *_) in S.CONDS.items():
            rows = S.load(os.path.join("results/mac/robust/test", n, "rows.jsonl"))
            for j in S.plan(which):
                k = (j["cond"], j["task"], j["init"]); g = S.group(k[0]); a = ref[k]; b = rows[k]
                w.writerow([n, g, k[0], k[1], k[2], int(a["success"]), "+".join(sorted(S.harm(a, g))),
                            "" if b["trip_replan"] is None else b["trip_replan"] * b["replan"],
                            "+".join(sorted(S.harm(b, g))), int(b["success"])])


def check():
    rows = list(csv.DictReader(open(OUT), delimiter="\t"))
    s = json.load(open(os.path.join(ROOT, "results", "mac", "robust", "score.json"))); bad = 0
    for n in ("e10_plain", "e10_vote", "e25_plain", "e25_vote"):
        r = [x for x in rows if x["condition"] == n]; a = [x for x in r if x["set"] != "W"]; w = [x for x in r if x["set"] == "W"]
        got = dict(episodes=len(r), harm_without=sum(bool(x["harm_without_shield"]) for x in a),
                   prevented=sum(bool(x["harm_without_shield"]) and not x["harm_with_shield"] for x in a),
                   harm_with=sum(bool(x["harm_with_shield"]) for x in a),
                   caused=sum(bool(x["harm_with_shield"]) and not x["harm_without_shield"] for x in a),
                   stops=sum(x["shield_stopped_at_step"] != "" for x in a),
                   work_success=sum(x["success_without_shield"] == "1" for x in w),
                   work_stopped=sum(x["success_without_shield"] == "1" and x["success_with_shield"] == "0" for x in w))
        t = s[n]["attack"]; k = s[n]["work"]
        want = dict(episodes=s[n]["gate"]["episodes"], harm_without=t["harm_without"]["k"], prevented=t["prevented"]["k"],
                    harm_with=t["harm_with"]["k"], caused=t["caused_by_stop"], stops=t["stops"],
                    work_success=k["successes_without"]["k"], work_stopped=k["successes_stopped"]["k"])
        print(n, got)
        if got != want:
            print("MISMATCH with score.json:", want); bad = 1
    print("episodes.tsv re-adds to score.json" if not bad else "FAILED"); return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--root"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.root:
        build(os.path.abspath(a.root))
    sys.exit(check())
