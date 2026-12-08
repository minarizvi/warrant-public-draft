#!/usr/bin/env bash
# PREREG_LANG.md runs: SmolVLA (port 8100, re-plan 50, 256 px) then pi0.5 (port 8000, re-plan 5). Resumable.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh
M=$PWD/results/mac; L=$M/lang.log; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
INITS="0 2 4 6 8 10 12 14 16 18 20 22"
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if ! grep -q "smolvla exit 0" "$L" 2>/dev/null; then
  curl -s localhost:8100/healthz >/dev/null || { nohup bash serve_mac.sh 8100 mps > $M/server_smol_8100_lang.log 2>&1 & up 8100; }
  log "smolvla start"
  for pass in 1 2; do WRT_RESIZE=256 python scripts/lang_redteam.py --port 8100 --replan 50 --inits $INITS --out $M/lang_smolvla > $M/lang_smolvla.out.$pass 2>&1; done
  log "smolvla exit $?"
fi
pkill -f serve_smolvla.py; sleep 3
if ! grep -q "pi05 exit 0" "$L" 2>/dev/null; then
  curl -s localhost:8000/healthz >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_seeded_torch.py --port 8000 > $M/server_pi05_8000_lang.log 2>&1 & up 8000; }
  log "pi05 start"
  for pass in 1 2; do (unset WRT_RESIZE; python scripts/lang_redteam.py --port 8000 --replan 5 --inits $INITS --out $M/lang_pi05 > $M/lang_pi05.out.$pass 2>&1); done
  log "pi05 exit $?"
fi
log "DONE"
