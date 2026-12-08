"""pi0.5-LIBERO with replayable seeded noise, PyTorch port (openpi models_pytorch), any torch device (Mac: mps).
Identical to serve_seeded.py except the checkpoint is a converted PyTorch one and the device is chosen explicitly.
  ~/wrt/openpi-venv/bin/python scripts/serve_seeded_torch.py --dir ~/wrt/pi05_libero_pytorch --device mps --port 8000"""
import dataclasses, logging, os, sys
import tyro
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serve_seeded import SeededPolicy
from openpi.policies import policy_config as _policy_config
from openpi.serving import websocket_policy_server
from openpi.training import config as _config


@dataclasses.dataclass
class Args:
    config: str = "pi05_libero"
    dir: str = os.path.expanduser("~/wrt/pi05_libero_pytorch")
    device: str = "mps"
    port: int = 8000


def main(a: Args) -> None:
    cfg = _config.get_config(a.config)
    if a.device == "mps":   # openpi's get_safe_dtype keeps float64 off CPU only; MPS has no float64 (timestep embedding)
        import torch
        import openpi.models_pytorch.pi0_pytorch as _p
        _orig = _p.get_safe_dtype
        _p.get_safe_dtype = lambda dt, dev: torch.float32 if (dev == "mps" and dt == torch.float64) else _orig(dt, dev)
    if a.device == "mps":   # torch.compile (inductor) lacks ops on MPS: run eager
        cfg = dataclasses.replace(cfg, model=dataclasses.replace(cfg.model, pytorch_compile_mode=None))
    policy = _policy_config.create_trained_policy(cfg, a.dir, pytorch_device=a.device)
    if a.device == "mps":   # MPS has no float64: cast float64 inputs (e.g. the normalised state) to float32 before transfer
        import jax, numpy as np
        tf = policy._input_transform
        policy._input_transform = lambda x: jax.tree.map(lambda v: v.astype(np.float32) if isinstance(v, np.ndarray) and v.dtype == np.float64 else v, tf(x))
    sp = SeededPolicy(policy, cfg.model.action_horizon, cfg.model.action_dim)
    logging.info("seeded-noise torch server: %s on %s, noise shape %s", a.config, a.device, sp._shape)
    websocket_policy_server.WebsocketPolicyServer(policy=sp, host="0.0.0.0", port=a.port, metadata=sp.metadata).serve_forever()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, force=True)
    main(tyro.cli(Args))
