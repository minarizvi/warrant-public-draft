#!/usr/bin/env bash
# Run the smoke test once the policy server is up.
set -euo pipefail
cd "$HOME/warrant-rt"
source env.sh
echo "waiting for the policy server (first start downloads the checkpoint)..."
for k in $(seq 0 $((${SERVERS:-1} - 1))); do
  until curl -sf http://127.0.0.1:$((8000 + k))/healthz >/dev/null; do sleep 10; done
done
python scripts/smoke_libero.py --workers "${WORKERS:-5}" 2>&1 | tee results/smoke.log
python scripts/check_effects.py 2>&1 | tee results/effects.log
