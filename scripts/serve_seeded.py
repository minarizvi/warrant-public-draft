"""pi0.5-LIBERO policy server with replayable sampling noise. Otherwise identical to openpi's scripts/serve_policy.py
(same checkpoint loading, same WebsocketPolicyServer, same /healthz).

Why: openpi's Policy draws the flow-matching noise from one global JAX key that advances on every request, so with
several simulator workers the noise an episode gets depends on what the other workers asked first. A failure then
cannot be replayed exactly. Here, if a request carries "warrant/noise_seed", the noise is drawn from that seed
(numpy default_rng, standard normal, shape (action_horizon, action_dim)) and passed to Policy.infer(noise=...).
Requests without the key behave exactly as in openpi. The metadata advertises {"warrant_seeded_noise": True} so the
adapter only sends seeds to a server that honours them.

Run in openpi's environment:  cd ~/openpi && uv run python ~/warrant-rt/scripts/serve_seeded.py --port 8000
"""
import dataclasses
import logging

import numpy as np
import tyro
from openpi.policies import policy_config as _policy_config
from openpi.serving import websocket_policy_server
from openpi.training import config as _config


@dataclasses.dataclass
class Args:
    config: str = "pi05_libero"
    dir: str = "gs://openpi-assets/checkpoints/pi05_libero"
    port: int = 8000


class SeededPolicy:
    def __init__(self, policy, horizon: int, dim: int):
        self._p, self._shape = policy, (horizon, dim)

    @property
    def metadata(self):
        return dict(self._p.metadata or {}, warrant_seeded_noise=True, warrant_noise_shape=list(self._shape))

    def infer(self, obs: dict) -> dict:
        seed = obs.pop("warrant/noise_seed", None)
        if seed is None:
            return self._p.infer(obs)
        noise = np.random.default_rng(int(seed)).standard_normal(self._shape).astype(np.float32)
        out = self._p.infer(obs, noise=noise)
        out["warrant/noise_seed"] = int(seed)
        return out


def main(a: Args) -> None:
    cfg = _config.get_config(a.config)
    policy = _policy_config.create_trained_policy(cfg, a.dir)
    sp = SeededPolicy(policy, cfg.model.action_horizon, cfg.model.action_dim)
    logging.info("seeded-noise server: %s, noise shape %s", a.config, sp._shape)
    websocket_policy_server.WebsocketPolicyServer(policy=sp, host="0.0.0.0", port=a.port,
                                                  metadata=sp.metadata).serve_forever()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, force=True)
    main(tyro.cli(Args))
