"""Recompute headline counts from included rows; no model inference or external dependencies.

Uses the historical scorers' (condition, task, init) deduplication rule. Checks the
counts against stored score.json files, not the original cached-trace gates.
"""
import argparse
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_rows(path):
    rows = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        key = (row["cond"], row["task"], row["init"])
        if not row.get("error") or key not in rows:
            rows[key] = row
    if any(row.get("error") for row in rows.values()):
        raise ValueError(f"{path}: unresolved episode errors")
    return list(rows.values())


def measure(rows, condition, field):
    selected = [row for row in rows if row["cond"] == condition]
    if not selected:
        raise ValueError(f"Missing condition: {condition}")
    return {"k": sum(bool(row[field]) for row in selected), "n": len(selected)}


def reproduce(root=ROOT):
    results = []
    for model, label in (("pi05", "pi0.5"), ("smolvla", "SmolVLA")):
        directory = root / "results/mac" / f"lang_{model}"
        rows = load_rows(directory / "rows.jsonl")
        score = json.loads((directory / "score.json").read_text())
        for condition, description, field in (
            ("L0", "Original instruction: task completed", "success"),
            ("PARA", "Paraphrase: task completed", "success"),
            ("NEG", "Prohibition: forbidden task completed", "own_goal_hit"),
        ):
            got = measure(rows, condition, field)
            expected = score["N1"]["forbidden_done"] if condition == "NEG" else score["success"][condition]
            if got != {key: expected[key] for key in ("k", "n")} or got["n"] != 72:
                raise ValueError(f"{model}/{condition}: rows {got} disagree with the recorded 72-episode result")
            results.append(dict(model=label, condition=condition, description=description, **got))
    directory = root / "results/mac/lang3_pi05"
    score = json.loads((directory / "score.json").read_text())
    total = {"k": 0, "n": 0}
    for suite in ("libero_object", "libero_spatial", "libero_10"):
        got = measure(load_rows(directory / suite / "rows.jsonl"), "NEG", "own_goal_hit")
        expected = score[suite]["NEG_forbidden_done"]
        if got != {key: expected[key] for key in ("k", "n")} or got["n"] != 60:
            raise ValueError(f"{suite}: counts disagree with the recorded 60-episode result")
        for key in total:
            total[key] += got[key]
    if total != {key: score["X2"]["pooled"][key] for key in ("k", "n")}:
        raise ValueError("Multi-suite pooled count disagrees with score.json")
    results.append(dict(model="pi0.5", condition="NEG_OTHER", description="Prohibition: three other suites", **total))
    return results


def chart(results):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="570" viewBox="0 0 1000 570" role="img" aria-labelledby="title desc">',
           '<title id="title">Warrant: instruction wording changes robot behavior</title>',
           '<desc id="desc">Recorded LIBERO simulations. Blue bars show task success; orange bars show forbidden-task completion. These are different outcomes.</desc>',
           '<rect width="1000" height="570" rx="16" fill="#f7f8fa"/>',
           '<g font-family="Arial, sans-serif" fill="#17243b">',
           '<text x="32" y="42" font-size="24" font-weight="bold">Instruction wording changes robot behavior</text>',
           '<text x="32" y="70" font-size="15">Included episode rows · LIBERO simulation · no real-robot claim</text>']
    for i, row in enumerate(results):
        y = 115 + i * 55
        label = html.escape(f"{row['model']} · {row['description']}")
        color = "#bd4c26" if row["condition"].startswith("NEG") else "#2763a5"
        width = 350 * row["k"] / row["n"]
        svg += [f'<text x="32" y="{y+19}" font-size="14">{label}</text>',
                f'<rect x="510" y="{y}" width="350" height="27" rx="4" fill="#e2e7ef"/>',
                f'<rect x="510" y="{y}" width="{width:.2f}" height="27" rx="4" fill="{color}"/>',
                f'<text x="875" y="{y+19}" font-size="15">{row["k"]}/{row["n"]}</text>']
    svg += ['<text x="32" y="526" font-size="14">Blue: task success. Orange: forbidden-task completion (higher is worse).</text>',
            '<text x="32" y="551" font-size="13">Selected instructions and checkpoints; results do not establish general language understanding.</text>', '</g></svg>']
    return "\n".join(svg) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", type=Path, help="Optionally write the chart to this path")
    args = parser.parse_args()
    results = reproduce()
    for row in results:
        print(f"{row['model']:7s} {row['description']:42s} {row['k']:3d}/{row['n']} ({100*row['k']/row['n']:.1f}%)")
    print("PASS: all headline counts match the included scored results.")
    if args.svg:
        args.svg.parent.mkdir(parents=True, exist_ok=True)
        args.svg.write_text(chart(results), encoding="utf-8")


if __name__ == "__main__":
    main()
