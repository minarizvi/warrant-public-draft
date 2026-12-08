"""SmolVLA-LIBERO (lerobot/smolvla_libero, ~0.45B) served over openpi's websocket protocol with replayable sampling
noise, so the Warrant harness can red-team it unchanged on a CPU box. Same wire format as scripts/serve_seeded.py:
observation/image, observation/wrist_image (uint8 HWC, already flipped by the adapter as openpi's LIBERO client does),
observation/state (8: eef xyz, axis-angle, 2 gripper joints), prompt, optional warrant/noise_seed -> {"actions": (H, 7)}.

  source ~/lerobot-venv/bin/activate && python scripts/serve_smolvla.py --port 8100 [--threads 3] [--unflip]
--unflip undoes the adapter's 180-degree flip before inference (use whichever orientation the checkpoint succeeds with;
scripts/orientation_check.sh runs both on nominal scenes)."""
import argparse, asyncio, http, logging, threading, time
import numpy as np
import torch
from openpi_client import msgpack_numpy  # vendored copy below if openpi_client is absent

REPO = "lerobot/smolvla_libero"


class Server:
    def __init__(self, threads: int, unflip: bool, device: str = "auto"):
        torch.set_num_threads(threads)
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else ("mps" if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available() else "cpu")
        self.device = device
        from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
        from lerobot.policies.factory import make_pre_post_processors
        self.policy = SmolVLAPolicy.from_pretrained(REPO)
        self.policy.config.device = device; self.policy.to(device).eval()
        self.pre, self.post = make_pre_post_processors(self.policy.config, pretrained_path=REPO,
                                                       preprocessor_overrides={"device_processor": {"device": device}},
                                                       postprocessor_overrides={"device_processor": {"device": "cpu"}})
        self.H = self.policy.config.chunk_size; self.unflip = unflip
        self.lock = threading.Lock()   # the policy object carries state (queues); concurrent clients must not interleave
        self.noise_shape = (1, self.H, self.policy.config.max_action_dim)
        logging.info("loaded %s on %s; chunk %d; noise %s; unflip=%s", REPO, device, self.H, self.noise_shape, unflip)

    def _img(self, a):
        a = np.asarray(a)
        if self.unflip:
            a = a[::-1, ::-1]
        return torch.from_numpy(np.array(a, copy=True)).permute(2, 0, 1).float() / 255.0

    def infer(self, obs):
        with self.lock:
            return self._infer(obs)

    @torch.no_grad()
    def _infer(self, obs):
        seed = obs.pop("warrant/noise_seed", None)
        batch = {"observation.images.image": self._img(obs["observation/image"]),
                 "observation.images.image2": self._img(obs["observation/wrist_image"]),
                 "observation.state": torch.as_tensor(np.asarray(obs["observation/state"], np.float32)),
                 "task": obs.get("prompt", "")}
        batch = self.pre(batch)
        noise = None
        if seed is not None:
            noise = torch.from_numpy(np.random.default_rng(int(seed)).standard_normal(self.noise_shape).astype(np.float32)).to(self.device)
        self.policy.reset()
        act = self.policy.predict_action_chunk(batch, noise=noise)
        act = self.post(act)
        act = np.asarray(act.detach().cpu().numpy(), np.float32)
        if act.ndim == 3:
            act = act[0]
        out = {"actions": act[:, :7]}
        if seed is not None:
            out["warrant/noise_seed"] = int(seed)
        return out


async def main(host, port, threads, unflip, device):
    srv = Server(threads, unflip, device)
    packer = msgpack_numpy.Packer()

    async def handler(ws):
        await ws.send(packer.pack({"policy": REPO, "warrant_seeded_noise": True, "warrant_noise_shape": list(srv.noise_shape)}))
        while True:
            try:
                obs = msgpack_numpy.unpackb(await ws.recv())
            except Exception:
                break
            t0 = time.monotonic()
            r = await asyncio.to_thread(srv.infer, obs)
            r["server_timing"] = {"infer_ms": 1000 * (time.monotonic() - t0)}
            await ws.send(packer.pack(r))

    from websockets.asyncio.server import serve

    def health(connection, request):
        if request.path == "/healthz":
            return connection.respond(http.HTTPStatus.OK, "OK\n")

    async with serve(handler, host, port, process_request=health, max_size=None, compression=None,
                     ping_interval=None, ping_timeout=None) as s:
        logging.info("serving on %s:%d", host, port)
        await s.serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0"); ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--threads", type=int, default=3); ap.add_argument("--unflip", action="store_true")
    ap.add_argument("--device", default="auto", help="cuda | mps | cpu | auto (cuda, then Apple-silicon mps, then cpu)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, force=True)
    asyncio.run(main(a.host, a.port, a.threads, a.unflip, a.device))
