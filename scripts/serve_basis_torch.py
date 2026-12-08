"""PREREG_TWIN2.md: serve_seeded_torch.py plus one batched request type. Everything else is unchanged.

A request carrying "warrant/basis_prompts" (a list of K instructions) and "warrant/noise_seed" returns
{"actions": (K, horizon, 7)}: the same observation under each instruction, one forward pass, the same seeded noise for
every element. Requests without the key go through SeededPolicy exactly as before.
  ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch.py --port 8000
"""
import dataclasses, logging, os, sys
import numpy as np
import tyro
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve_seeded_torch as SST  # noqa: E402
from serve_seeded import SeededPolicy  # noqa: E402


class BasisPolicy(SeededPolicy):
    def infer(self, obs: dict) -> dict:
        prompts = obs.pop("warrant/basis_prompts", None)
        if prompts is None:
            return super().infer(obs)
        import jax, torch
        from openpi.models import model as _model
        p = self._p; dev = p._pytorch_device; seed = int(obs.pop("warrant/noise_seed"))
        noise = np.random.default_rng(seed).standard_normal(self._shape).astype(np.float32)
        items = [p._input_transform(dict(jax.tree.map(lambda x: x, obs), prompt=q)) for q in prompts]
        batch = jax.tree.map(lambda *xs: torch.from_numpy(np.stack([np.array(x) for x in xs])).to(dev), *items)
        kw = dict(p._sample_kwargs); kw["noise"] = torch.from_numpy(np.repeat(noise[None], len(prompts), 0)).to(dev)
        with torch.no_grad():
            acts = p._sample_actions(dev, _model.Observation.from_dict(batch), **kw)
        out = [p._output_transform({"state": np.asarray(batch["state"][k].detach().cpu()),
                                    "actions": np.asarray(acts[k].detach().cpu())})["actions"] for k in range(len(prompts))]
        return {"actions": np.stack(out), "warrant/noise_seed": seed}


def main(a: SST.Args) -> None:
    SST.SeededPolicy = BasisPolicy          # serve_seeded_torch builds its policy wrapper from this name
    SST.main(a)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, force=True)
    main(tyro.cli(SST.Args))
