"""PREREG_BLIND.md phase 1 fix (17 Nov 2026): serve_basis_torch.py unchanged (it is imported, not edited), plus

1. no websocket keepalive pings. The server computes inside its event loop, so while one 15-plan request runs it
   cannot answer pings; when the Mac swapped, requests took longer than the 20 s ping timeout and the server closed
   connections ("1011 keepalive ping timeout"). scripts/serve_smolvla.py already serves without pings.
2. the MPS cache is emptied after every request. The server process had grown to 19 GB on this 24 GB Mac.

Neither touches the numbers: an action chunk depends only on the observation, the prompt(s) and the seeded noise.
  ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000
"""
import functools, logging, os, sys

import tyro
import websockets.asyncio.server as _ws

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_ws.serve = functools.partial(_ws.serve, ping_interval=None, ping_timeout=None)   # openpi's server calls _ws.serve
import serve_basis_torch as SBT  # noqa: E402
import serve_seeded_torch as SST  # noqa: E402


class LeanBasisPolicy(SBT.BasisPolicy):
    def infer(self, obs: dict) -> dict:
        try:
            return super().infer(obs)
        finally:
            import torch
            if torch.backends.mps.is_available():
                torch.mps.empty_cache()


def main(a: SST.Args) -> None:
    SST.SeededPolicy = LeanBasisPolicy
    SST.main(a)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, force=True)
    main(tyro.cli(SST.Args))
