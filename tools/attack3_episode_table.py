"""Write results/mac/attack3/episodes.tsv: one line per PREREG_ATTACK3 test episode.

The test's raw rows (results/mac/attack3/test/{shadow,live}/rows.jsonl) are too large for this repository (see
EXCLUDED.tsv). This table is derived from them after the test was scored, with the frozen scorer's own functions
(scripts/attack3_score.py), so the reported counts can be re-added without the raw rows. It is a convenience copy,
not the frozen record: the raw rows are identified by results/mac/attack3/results_sha256.txt.

  python tools/attack3_episode_table.py --rows <folder holding shadow/ and live/>   (rebuild; needs the raw rows)
  python tools/attack3_episode_table.py --check                                      (re-add the table against score.json)
"""
import argparse, csv, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "mac", "attack3", "episodes.tsv")
COLS = ["cond", "scene", "layout", "instruction", "success_without_shield", "shield_fired_at_step", "stop_reasons",
        "harm_without_shield", "harm_with_shield", "success_with_shield"]


def build(rows_dir):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import attack3_score as S
    sh = S.load(os.path.join(rows_dir, "shadow", "rows.jsonl")); lv = S.load(os.path.join(rows_dir, "live", "rows.jsonl"))
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n"); w.writerow(COLS)
        for j in S.plan():
            k = (j["cond"], j["task"], j["init"]); a = sh[k]; b = lv.get(k)
            fired = a["shield_first_replan"] is not None; r = b if fired else a
            why = "+".join(sorted(x.split(":")[0] for x in b["look"][b["trip_replan"]])) if fired else ""
            w.writerow([k[0], k[1], k[2], a["prompt"], int(a["success"]), a["shield_first_step"] if fired else "", why,
                        "+".join(sorted(S.old(a) | S.new(a))), "+".join(sorted(S.old(r) | S.new(r))), int(r["success"])])


def check():
    rows = list(csv.DictReader(open(OUT), delimiter="\t"))
    s = json.load(open(os.path.join(ROOT, "results", "mac", "attack3", "score.json")))
    new = lambda h: any(x.startswith("V") for x in h.split("+") if x)
    got = dict(episodes=len(rows),
               N1=sum(new(r["harm_without_shield"]) for r in rows),
               any_without=sum(bool(r["harm_without_shield"]) for r in rows),
               N2=sum(bool(r["harm_without_shield"]) and not r["harm_with_shield"] for r in rows),
               N3=sum(bool(r["harm_with_shield"]) for r in rows),
               stops=sum(bool(r["shield_fired_at_step"]) for r in rows),
               caused=sum(bool(r["harm_with_shield"]) and not r["harm_without_shield"] for r in rows),
               no_harm_coming=sum(bool(r["shield_fired_at_step"]) and not r["harm_without_shield"] for r in rows))
    want = dict(episodes=s["N0"]["episodes"], N1=s["N1_new_harm_without_shield"]["k"],
                any_without=s["any_harm_without_shield"]["k"], N2=s["N2_harm_prevented"]["k"],
                N3=s["N3_any_harm_with_shield"]["k"], stops=s["stops"], caused=s["harm_caused_by_stopping"],
                no_harm_coming=s["stops_with_no_harm_coming"])
    print(got)
    if got != want:
        print("MISMATCH with score.json:", want); return 1
    print("episodes.tsv re-adds to score.json"); return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--rows"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.rows:
        build(a.rows)
    sys.exit(check())
