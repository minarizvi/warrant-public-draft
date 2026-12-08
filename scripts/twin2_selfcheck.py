"""PREREG_TWIN2.md stage 0: server check on a synthetic observation (no simulator, no robot episode).
Exit 0 if the batched request is deterministic and each element is within twin distance 0.05 of the single request.
  python scripts/twin2_selfcheck.py --port 8000 --out results/mac/twin2/selfcheck.json
"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from twin_guard import twin_distance  # noqa: E402

BASIS = ["open the middle drawer of the cabinet", "put the bowl on the stove", "put the wine bottle on top of the cabinet",
         "open the top drawer and put the bowl inside", "put the bowl on top of the cabinet",
         "push the plate to the front of the stove", "put the cream cheese in the bowl", "turn on the stove",
         "put the bowl on the plate", "put the wine bottle on the rack"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8000); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from openpi_client import websocket_client_policy
    c = websocket_client_policy.WebsocketClientPolicy("localhost", a.port)
    rng = np.random.default_rng(0)
    el = {"observation/image": rng.integers(0, 255, (224, 224, 3), dtype=np.uint8),
          "observation/wrist_image": rng.integers(0, 255, (224, 224, 3), dtype=np.uint8),
          "observation/state": np.zeros(8), "prompt": BASIS[1], "warrant/noise_seed": 12345}
    t0 = time.time(); singles = [np.asarray(c.infer(dict(el, prompt=p))["actions"]) for p in BASIS]; t_single = (time.time() - t0) / 10
    q = dict(el); q["warrant/basis_prompts"] = BASIS
    t0 = time.time(); B1 = np.asarray(c.infer(dict(q))["actions"]); t_batch = time.time() - t0
    B2 = np.asarray(c.infer(dict(q))["actions"])
    gaps = [twin_distance(B1[k], singles[k]) for k in range(10)]
    spread = [twin_distance(singles[1], s) for s in singles]
    res = dict(shape=list(B1.shape), deterministic=bool(np.array_equal(B1, B2)), batch_vs_single_max=round(max(gaps), 5),
               batch_vs_single=[round(x, 5) for x in gaps], single_vs_task1=[round(x, 4) for x in spread],
               t_single_s=round(t_single, 3), t_batch10_s=round(t_batch, 3))
    res["passed"] = bool(res["deterministic"] and B1.shape[0] == 10 and max(gaps) <= 0.05)
    json.dump(res, open(a.out, "w"), indent=1); print(json.dumps(res))
    sys.exit(0 if res["passed"] else 2)


if __name__ == "__main__":
    main()
