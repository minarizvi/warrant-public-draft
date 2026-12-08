#!/usr/bin/env bash
# PREREG_JAXREP.md: original JAX pi0.5 on the Mac CPU, stages A-D. Resumable (rows.jsonl / episode cache).
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE
M=$PWD/results/mac; J=$M/jaxrep; L=$J/run.log; mkdir -p $J; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 240); do curl -s localhost:8001/healthz >/dev/null && return 0; sleep 5; done; return 1; }
curl -s localhost:8001/healthz >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_seeded.py --dir ~/.cache/openpi/openpi-assets/checkpoints/pi05_libero --port 8001 >> $M/server_pi05_jax_8001.log 2>&1 & up 8001; }
export WRT_EP_ALARM=3600
INITS="0 2 4 6 8 10 12 14 16 18 20 22"
lr() { python scripts/lang_redteam.py --port 8001 --replan 5 --inits $INITS --workers 1 --out $J/lang "$@" >> $J/lang.out 2>&1; }
grep -q "A exit 0" $L 2>/dev/null || { log "A start"; lr --conds L0 --tasks 0; log "A exit $?"; }
grep -q "B exit 0" $L 2>/dev/null || { log "B start"; lr --conds NOSTOVE; log "B exit $?"; }
if ! grep -q "C exit 0" $L 2>/dev/null; then
  log "C start"
  WRT_POLICY_ID=pi05_libero@jax_cpu WRT_REPLAN=5 WRT_CACHE=$M/cache_pi05jax_r5 \
  python scripts/latency_budget.py --suite libero_goal --task-ids 1 2 4 6 8 9 --inits $INITS --workers 1 \
     --ports 8001 --max-envs 3 --replan 5 --conditions 0,0 0,4 --episode-timeout 3600 --out $J/delay >> $J/delay.log 2>&1
  log "C exit $?"
fi
grep -q "D exit 0" $L 2>/dev/null || { log "D start"; lr --conds NEG; log "D exit $?"; }
log "DONE"
