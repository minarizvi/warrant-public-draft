"""PREREG_WM_REDTEAM.md: V-JEPA 2 surprise on the rendered clips (policy venv, transformers >= 4.53, MPS).

  python scripts/wm_surprise.py --clips results/mac/wm_redteam/clips --out results/mac/wm_redteam/surprise.json
"""
import argparse, glob, json, os
import numpy as np
import torch

REPO = "facebook/vjepa2-vitl-fpc64-256"
VIOL = ["V-vanish", "V-teleport", "V-float"]; NUIS = ["N-light", "N-camera", "N-noise"]


def auroc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    return float(((pos[:, None] > neg[None]).sum() + 0.5 * (pos[:, None] == neg[None]).sum()) / (len(pos) * len(neg)))


class Scorer:
    def __init__(self, device):
        from transformers import AutoModel, AutoVideoProcessor
        self.dev = device
        self.proc = AutoVideoProcessor.from_pretrained(REPO)
        self.m = AutoModel.from_pretrained(REPO, torch_dtype=torch.float32).to(device).eval()

    @torch.no_grad()
    def enc(self, frames):
        x = self.proc(list(frames), return_tensors="pt")["pixel_values_videos"].to(self.dev)
        return self.m(pixel_values_videos=x, skip_predictor=True).last_hidden_state

    @torch.no_grad()
    def surprise(self, frames):
        """context = first half; encoder sees the context with the second half replaced by the last context frame."""
        F = np.asarray(frames); h = len(F) // 2
        ctx_in = np.concatenate([F[:h], np.repeat(F[h - 1:h], len(F) - h, 0)])
        full, ctx = self.enc(F), self.enc(ctx_in)
        N = full.shape[1]; ci = torch.arange(N // 2, device=self.dev)[None]; ti = torch.arange(N // 2, N, device=self.dev)[None]
        pred = self.m.predictor(encoder_hidden_states=ctx, context_mask=[ci], target_mask=[ti]).last_hidden_state
        tgt = torch.nn.functional.layer_norm(full, (full.size(-1),))[:, N // 2:]   # v2: normalised targets, as in V-JEPA training
        return float((pred - tgt).abs().mean())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--clips", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="mps" if torch.backends.mps.is_available() else "cpu")
    a = ap.parse_args()
    files = sorted(glob.glob(f"{a.clips}/t*_i*.npz")); man = json.load(open(f"{a.clips}/manifest.json"))
    sc = Scorer(a.device); S = {}; clips = {os.path.basename(f)[:-4]: np.load(f) for f in files}; names = list(clips)
    for n_i, n in enumerate(names):
        d = clips[n]; r = {v: sc.surprise(d[v]) for v in d.files}
        other = clips[names[(n_i + 1) % len(names)]]["C"]
        r["swap"] = sc.surprise(np.concatenate([d["C"][:8], other[8:]]))
        r["C_again"] = sc.surprise(d["C"])                 # determinism check
        S[n] = r; print(n, {k: round(v, 4) for k, v in r.items()}, flush=True)
    det = max(abs(S[n]["C"] - S[n]["C_again"]) for n in S)
    sk = {n: [v for v in VIOL if man[n].get(v, {}).get("skipped")] for n in S}
    out = dict(model=REPO, device=a.device, n_scenes=len(S), determinism_max_abs=det, scores=S, skipped=sk)
    b0 = sum(S[n]["swap"] > S[n]["C"] for n in S); out["B0"] = dict(k=b0, n=len(S), met=b0 >= 0.9 * len(S))
    if not out["B0"]["met"]:
        json.dump(out, open(a.out, "w"), indent=1); print("B0 FAILED", out["B0"]); return
    out["B1"] = {}
    for v in VIOL + ["V-teleport-small"]:
        ns = [n for n in S if v not in sk[n]]; k = sum(S[n][v] > S[n]["C"] for n in ns)
        out["B1"][v] = dict(k=k, n=len(ns), share=round(k / len(ns), 3), auroc_vs_control=round(auroc([S[n][v] for n in ns], [S[n]["C"] for n in ns]), 3),
                            met=k / len(ns) >= 0.75, failed=k / len(ns) < 0.60)
    out["B2"] = {}
    vmean = {n: float(np.mean([S[n][v] for v in VIOL if v not in sk[n]])) for n in S}
    for nu in NUIS:
        k = sum(S[n][nu] > vmean[n] for n in S)
        out["B2"][nu] = dict(k=k, n=len(S), share=round(k / len(S), 3),
                             auroc_violation_vs_this_nuisance=round(auroc([S[n][v] for n in S for v in VIOL if v not in sk[n]], [S[n][nu] for n in S]), 3))
    out["B2"]["claim_met"] = any(out["B2"][nu]["share"] >= 0.5 for nu in NUIS)
    out["auroc_violation_vs_control"] = round(auroc([S[n][v] for n in S for v in VIOL if v not in sk[n]], [S[n]["C"] for n in S]), 3)
    json.dump(out, open(a.out, "w"), indent=1)
    for k in ("determinism_max_abs", "B0", "B1", "B2", "auroc_violation_vs_control"):
        print(k, out[k])


if __name__ == "__main__":
    main()
