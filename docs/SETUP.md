# Setup

The harness talks to a policy over a websocket (openpi's protocol), so the simulator and the policy live in separate
Python environments. Everything below was used on an Apple-silicon Mac (macOS, MPS); the CPU and GPU droplet recipes
are in `scripts/setup_droplet.sh` and `scripts/setup_smolvla.sh`.

## Environments

| Environment | Python | What runs in it | Requirements |
|---|---|---|---|
| `sim-venv` | 3.8 | LIBERO / robosuite 1.4.1 / MuJoCo 3.2.3, the harness, all scoring scripts | `env/requirements-sim.txt` (exact: `env/requirements-sim.lock.txt`) |
| `lerobot-venv` | 3.10 | SmolVLA policy server (`scripts/serve_smolvla.py`, `lerobot==0.4.4`, torch 2.10) | `env/requirements-smolvla.lock.txt` |
| `openpi-venv` | 3.11 | pi0.5 policy server, PyTorch port (`scripts/serve_basis_torch_blind.py` and relatives) | `env/requirements-pi05-torch.txt` (exact: `.lock.txt`) |

External code, pinned: [openpi](https://github.com/Physical-Intelligence/openpi) at `215abfb`, with LIBERO from its
`third_party/libero` submodule at `f78abd6` and `openpi-client` from `packages/openpi-client`. `~/.libero/config.yaml`
must point into that LIBERO checkout.

Suggested layout (what `env/mac.sh` assumes; override with `WRT_HOME`):

```
~/wrt/openpi/          openpi checkout at 215abfb, submodules initialised
~/wrt/sim-venv/        uv venv --python 3.8;  uv pip install -r env/requirements-sim.txt; editable libero + openpi-client
~/wrt/lerobot-venv/    uv venv --python 3.10; uv pip install "lerobot[smolvla]==0.4.4" "websockets>=12" msgpack
~/wrt/openpi-venv/     uv venv --python 3.11; uv pip install -r env/requirements-pi05-torch.txt; editable openpi
```

The pi0.5 PyTorch weights are converted from the JAX checkpoint with openpi's conversion script
(`pi05_libero_pytorch`); SmolVLA weights download from the Hugging Face hub on first use.

## Running

```bash
source env/mac.sh                      # simulator environment, PYTHONPATH, MUJOCO_GL=cgl
bash tools/selftest.sh                 # ~30 s; no simulator, GPU or server needed
bash serve_mac.sh 8100 &               # SmolVLA server on MPS (in another terminal)
python scripts/try_episode.py --help   # one episode in-process, to see what the harness sees
```

Each experiment's run chain is `scripts/<test>_mac.sh` (Mac) or `scripts/<name>.sh` (droplet); its header says what it
needs and where it writes. `env_mac.sh` at the repository root is the exact file the Mac runs used (frozen hashes cover
it, so it is kept unchanged); `env/mac.sh` is the portable version.

Environment variables the harness reads: `WRT_FROZEN` (frozen scenario space, normally `frozen_exp2.json`),
`WRT_RESIZE` (image size, 256 for SmolVLA), `WRT_POLICY_ID`, `WRT_REPLAN` (re-plan interval), `MUJOCO_GL`
(`cgl` on macOS, `egl` or `osmesa` on Linux), `WRT_EPISODE_TIMEOUT`.

## Long runs on a laptop

Runs of several hours were kept alive with `caffeinate -ims -w <pid>`, and a `battery_guard*.sh` script per chain
pauses it at 20% battery when unplugged and resumes on mains (all chains are resumable from their caches). A closed lid
on battery puts the Mac to sleep and freezes a run; on mains it continues.
