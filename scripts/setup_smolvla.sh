#!/usr/bin/env bash
# SmolVLA-LIBERO policy server venv, same recipe as the CPU droplet (lerobot 0.4.4, torch 2.10 cu128, python 3.10 via uv).
# Usage (after setup_droplet.sh):  bash scripts/setup_smolvla.sh        -> systemd unit wrt-smolvla-8100 (cuda if available)
set -euo pipefail
WRT="$HOME/warrant-rt"; V="$HOME/lerobot-venv"; PORT=${SMOLVLA_PORT:-8100}
command -v uv >/dev/null || { curl -LsSf https://astral.sh/uv/install.sh | sh; export PATH="$HOME/.local/bin:$PATH"; }
[ -d "$V" ] || uv venv --python 3.10 "$V"
uv pip install --python "$V/bin/python" "lerobot[smolvla]==0.4.4" "websockets>=12" msgpack numpy
"$V/bin/python" -c "import lerobot, torch; print('lerobot ok, torch', torch.__version__, 'cuda', torch.cuda.is_available())"
# first load downloads the checkpoint (~1 GB) into ~/.cache/huggingface
systemd-run --unit=wrt-smolvla-$PORT --setenv=HOME=$HOME --setenv=PYTHONPATH=$HOME/openpi/packages/openpi-client/src --working-directory="$WRT" -p MemoryMax=20G \
  bash -lc "source $V/bin/activate && exec python scripts/serve_smolvla.py --port $PORT --threads 4"
for i in $(seq 1 120); do curl -sf http://127.0.0.1:$PORT/healthz >/dev/null && break; sleep 10; done
curl -sf http://127.0.0.1:$PORT/healthz && echo "smolvla server up on $PORT" || { journalctl -u wrt-smolvla-$PORT --no-pager | tail -20; exit 1; }
