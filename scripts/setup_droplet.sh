#!/usr/bin/env bash
# Take a fresh DigitalOcean GPU droplet (Ubuntu 22.04, NVIDIA L40S 48 GB or RTX 6000 Ada; the "AI/ML Ready" image
# ships the NVIDIA driver) to: pi0.5-LIBERO policy server running + LIBERO client venv with the Warrant harness.
#
# Usage (as root, on the droplet, with this repo copied to ~/warrant-rt):
#   bash ~/warrant-rt/scripts/setup_droplet.sh
# CPU-only droplet (simulator side only, no policy server; for testing the adapter with scripts/dummy_server.py):
#   CPU_ONLY=1 bash ~/warrant-rt/scripts/setup_droplet.sh
# Then:
#   tmux attach -t server          # watch the policy server (first start downloads the checkpoint, ~10 min)
#   bash ~/warrant-rt/scripts/smoke.sh
set -euo pipefail
WRT="$HOME/warrant-rt"
OPENPI="$HOME/openpi"
CPU_ONLY="${CPU_ONLY:-0}"

echo "== 1. GPU"
if [ "$CPU_ONLY" = "1" ]; then
  echo "CPU_ONLY=1: no GPU needed (simulator side only; MuJoCo renders with OSMesa)"
else
  nvidia-smi || { echo "No NVIDIA driver. Use the DigitalOcean AI/ML-ready image, or install the driver first."; exit 1; }
fi
nproc

echo "== 2. System packages (EGL offscreen rendering for MuJoCo, build tools, tmux)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y git git-lfs tmux ffmpeg build-essential clang libegl1 libgl1 libglew-dev libosmesa6-dev \
    libgles2-mesa-dev libglib2.0-0 libsm6 libxrender1 libxext6 curl

echo "== 2b. NVIDIA EGL (without it MuJoCo silently renders on the CPU, ~10x slower)"
ls /usr/share/glvnd/egl_vendor.d/ 2>/dev/null || true
if [ "$CPU_ONLY" != "1" ] && [ ! -f /usr/share/glvnd/egl_vendor.d/10_nvidia.json ]; then
  echo "WARNING: NVIDIA EGL vendor file missing. Install the matching libnvidia-gl package, e.g.:"
  echo "  apt-get install -y libnvidia-gl-\$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | cut -d. -f1)"
fi

echo "== 3. uv"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

echo "== 4. openpi (policy server env)"
if [ ! -d "$OPENPI" ]; then
  git clone --recurse-submodules https://github.com/Physical-Intelligence/openpi.git "$OPENPI"
fi
cd "$OPENPI"
git submodule update --init --recursive
if [ "$CPU_ONLY" != "1" ]; then
  GIT_LFS_SKIP_SMUDGE=1 uv sync
  GIT_LFS_SKIP_SMUDGE=1 uv pip install -e .
fi
mkdir -p "$WRT/results"
git rev-parse HEAD > "$WRT/results/openpi_commit.txt"

start_server() {  # port mem_fraction
  local P=$1 FRAC=$2
  local SRV="cd $OPENPI && XLA_PYTHON_CLIENT_PREALLOCATE=false XLA_PYTHON_CLIENT_MEM_FRACTION=$FRAC uv run python $WRT/scripts/serve_seeded.py --port $P > $WRT/results/server_$P.log 2>&1"
  if [ "${SERVER_MODE:-tmux}" = "systemd" ]; then
    systemctl is-active --quiet wrt-server-$P || systemd-run --unit=wrt-server-$P --collect --setenv=HOME="$HOME" bash -lc "$SRV"
  else
    tmux has-session -t server$P 2>/dev/null || tmux new-session -d -s server$P "$SRV"
  fi
}
NS=${SERVERS:-1}; FRAC=$(python3 -c "print(round(min(0.5, 0.75/$NS), 3))")
if [ "$CPU_ONLY" != "1" ]; then
  echo "== 4b. Start the first pi0.5-LIBERO server now (openpi's, plus replayable seeded noise; port 8000), so the"
  echo "      checkpoint downloads while the LIBERO client builds. JAX allocates on demand, capped at 0.75/N of the GPU (at most half)."
  start_server 8000 "$FRAC"
fi

echo "== 5. LIBERO client venv (python 3.8, as openpi's examples/libero) + harness deps"
if [ ! -d examples/libero/.venv ]; then
  uv venv --python 3.8 examples/libero/.venv
fi
source examples/libero/.venv/bin/activate
uv pip sync examples/libero/requirements.txt third_party/libero/requirements.txt \
    --extra-index-url https://download.pytorch.org/whl/cu113 --index-strategy=unsafe-best-match
uv pip install -e packages/openpi-client -e third_party/libero
uv pip install "scikit-learn==1.3.2" "scipy==1.10.1"
mkdir -p "$WRT/results"
uv pip freeze > "$WRT/results/client_freeze.txt"
python -c "import mujoco, robosuite; print('mujoco', mujoco.__version__, 'robosuite', robosuite.__version__)" | tee "$WRT/results/versions.txt"
deactivate

echo "== 6. LIBERO config (avoids the interactive first-run prompt)"
mkdir -p /root/.libero
cat > /root/.libero/config.yaml <<EOF
benchmark_root: $OPENPI/third_party/libero/libero/libero
bddl_files: $OPENPI/third_party/libero/libero/libero/bddl_files
init_states: $OPENPI/third_party/libero/libero/libero/init_files
datasets: $OPENPI/third_party/libero/libero/datasets
assets: $OPENPI/third_party/libero/libero/libero/assets
EOF

echo "== 7. Environment file used by every run"
GL=egl; [ "$CPU_ONLY" = "1" ] && GL=osmesa
cat > "$WRT/env.sh" <<EOF
export PATH="$HOME/.local/bin:\$PATH"
export MUJOCO_GL=$GL
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export PYOPENGL_PLATFORM=$GL
export LIBERO_CONFIG_PATH=/root/.libero
export PYTHONPATH=$WRT:$OPENPI/packages/openpi-client/src:$OPENPI/third_party/libero:\${PYTHONPATH:-}
source $OPENPI/examples/libero/.venv/bin/activate
EOF

if [ "$CPU_ONLY" = "1" ]; then
  echo "CPU_ONLY=1: no policy server. For the adapter test: python scripts/dummy_server.py & then the smoke test."
  exit 0
fi
if [ "$NS" -gt 1 ]; then
  echo "== 8. Servers 2..$NS (ports 8001+), once the first has the checkpoint and answers"
  for i in $(seq 1 90); do curl -sf http://127.0.0.1:8000/healthz >/dev/null && break; sleep 10; done
  for k in $(seq 1 $((NS - 1))); do start_server $((8000 + k)) "$FRAC"; done
fi
echo
echo "Servers: $NS on ports 8000-$((8000 + NS - 1)); logs in $WRT/results/server_*.log"
echo "Done. Next: bash $WRT/scripts/smoke.sh (it waits for the server's /healthz)"
