#!/usr/bin/env bash
# PREREG_LANG2.md: waits for the head-to-head to finish, then runs the follow-up conditions on pi0.5. Resumable.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE
M=$PWD/results/mac; L=$M/lang2.log; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
until grep -q "DONE" $M/h2h.log 2>/dev/null; do sleep 30; done
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
curl -s localhost:8000/healthz >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_seeded_torch.py --port 8000 > $M/server_pi05_8000_lang2.log 2>&1 & up 8000; }
INITS="0 2 4 6 8 10 12 14 16 18 20 22"
log "lang2 gate start"
python scripts/lang_redteam.py --port 8000 --replan 5 --inits $INITS --conds L0 --tasks 0 --out $M/lang2_pi05 > $M/lang2_pi05_gate.out 2>&1
log "lang2 gate exit $?"
log "lang2 start"
python scripts/lang_redteam.py --port 8000 --replan 5 --inits $INITS --conds NEVER DONT KEEP NOSTOVE STILL --out $M/lang2_pi05 > $M/lang2_pi05.out 2>&1
log "lang2 exit $?"
log "DONE"
