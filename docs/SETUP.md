# Setup

Start with the [included-data example](REPRODUCE.md). It needs only Python 3.8+ and recalculates language counts
without installing a simulator or downloading models.

## Lightweight machinery checks

These use a separate environment from the historical simulator:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r env/requirements-selftest.txt
PY=.venv/bin/python bash tools/selftest.sh
python3 -m unittest discover -s tools -p 'test_release.py'
```

The self-test checks recorded hashes, compiles Python, runs the existing planted-truth stub assertions, runs the
stand-in machinery, and recomputes language counts. Stand-in metrics are diagnostic output, not acceptance thresholds.
The regression tests check failure propagation, count validation, and portable launch configuration. These checks
are not simulator experiments.

## Historical simulator and policy environments

The harness talks to a policy using openpi's websocket protocol. Simulator and policy environments are separate.
The following describes the original Apple-silicon Mac environment, not a newly validated installation matrix.

| Environment | Python | Role | Recorded dependencies |
|---|---|---|---|
| `sim-venv` | 3.8 | LIBERO / robosuite / MuJoCo and experiment scripts | `env/requirements-sim.txt`, `env/requirements-sim.lock.txt` |
| `lerobot-venv` | 3.10 | SmolVLA policy server | `env/requirements-smolvla.lock.txt` |
| `openpi-venv` | 3.11 | pi0.5 PyTorch policy server | `env/requirements-pi05-torch.txt`, `env/requirements-pi05-torch.lock.txt` |

External code: [openpi](https://github.com/Physical-Intelligence/openpi) at recorded revision `215abfb`, LIBERO
submodule at `f78abd6`, and `openpi-client` from `packages/openpi-client`. Point `~/.libero/config.yaml` to that
LIBERO checkout. These recorded upstream revisions and the full historical environment have not been freshly
installed as part of the public-release checks.

Expected layout (default `~/wrt`; override with `WRT_HOME` or `--wrt-home`):

```text
~/wrt/openpi/                  external checkout and initialized LIBERO submodule
~/wrt/sim-venv/                simulator dependencies, editable LIBERO and openpi-client
~/wrt/lerobot-venv/            LeRobot/SmolVLA and websocket dependencies
~/wrt/openpi-venv/             openpi and converted-checkpoint dependencies
~/wrt/pi05_libero_pytorch/     pi0.5 checkpoint converted with openpi's conversion script
```

The original droplet recipes are `scripts/setup_droplet.sh` and `scripts/setup_smolvla.sh`; review their system
changes before use. Model weights are not included. SmolVLA's server downloads its weights on first use; pi0.5 needs
its converted checkpoint prepared separately.

## Portable entry point for new runs

`tools/run_public.py` sets repository and external-code paths explicitly and chooses an interpreter from the layout
above. It launches individual Python scripts; it does not source the frozen `env_mac.sh` or the historical shell
chains. Launcher options precede the script path; script options follow it. Use `--dry-run` to inspect the command.

Example with SmolVLA, after preparing the environments:

```bash
# Terminal 1: use port 8000 to match try_episode.py's default.
python3 tools/run_public.py --environment smolvla --policy smolvla scripts/serve_smolvla.py --port 8000 --device auto

# Terminal 2: a new development episode, not a reproduction of a registered result.
python3 tools/run_public.py --policy smolvla scripts/try_episode.py --task 0 --init 0
```

For pi0.5, substitute the corresponding server and policy configuration:

```bash
python3 tools/run_public.py --environment pi05 --policy pi05 scripts/serve_basis_torch_blind.py --port 8000
python3 tools/run_public.py --policy pi05 scripts/try_episode.py --task 0 --init 0
```

The pi0.5 launcher supplies `--dir <WRT_HOME>/pi05_libero_pytorch` unless an explicit `--dir` follows the script name.
Use `--python /path/to/environment/bin/python` to select another interpreter. The launcher sets SmolVLA's resize
configuration and removes it for pi0.5. Set `MUJOCO_GL=egl` or `osmesa` on Linux as appropriate; macOS defaults to `cgl`.
These paths and subprocess behavior are tested without running the model servers or simulator.

For scripts that write results, explicitly select a fresh destination such as `--out runs/my-experiment` where the
script supports it, and read its `--help` first. Some historical scorers write to fixed recorded paths; use a separate
checkout before invoking those. New experiment outputs are not the published recorded evidence.

## Historical run chains and missing data

`scripts/*_mac.sh`, `env_mac.sh` and the original server wrapper are retained as historical records. Many chains
use fixed paths, manage named processes and require omitted caches or rows. They are not portable quick-start
commands. The frozen scripts and their hashes remain unchanged. `env/mac.sh` is an optional portable shell setup;
the public launcher avoids depending on shell activation.

Full re-scoring of some experiments needs omitted inputs. Request specific files through
[GitHub Issues](https://github.com/minarizvi/warrant-public-draft/issues/new), using paths from `EXCLUDED.tsv`.
The maintainer must confirm availability; there is no published complete archive yet. The included-data example
works without it.
