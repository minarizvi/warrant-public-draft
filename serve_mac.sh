#!/usr/bin/env bash
# SmolVLA policy server on this Mac (device auto -> mps). Usage: bash serve_mac.sh [port] [device]
cd "$(dirname "$0")"
export PYTHONPATH=$HOME/wrt/openpi/packages/openpi-client/src
exec $HOME/wrt/lerobot-venv/bin/python scripts/serve_smolvla.py --port ${1:-8100} --threads 4 --device ${2:-auto}
