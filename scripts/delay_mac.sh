#!/usr/bin/env bash
# PREREG_DELAY.md: waits for the PREREG_LANG2 run, then the pi0.5 delay grid on nominal scenes (fresh cache). Resumable.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE
M=$PWD/results/mac; L=$M/delay.log; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
until grep -q "DONE" $M/lang2.log 2>/dev/null; do sleep 30; done
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
curl -s localhost:8000/healthz >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_seeded_torch.py --port 8000 > $M/server_pi05_8000_delay.log 2>&1 & up 8000; }
export WRT_POLICY_ID=pi05_libero@torch_mps WRT_REPLAN=5 WRT_CACHE=$M/cache_pi05_r5_delay
log "delay start"
python scripts/latency_budget.py --suite libero_goal --task-ids 1 2 4 6 8 9 --inits 0 2 4 6 8 10 12 14 16 18 20 22 --workers 3 \
   --ports 8000 --max-envs 3 --replan 5 --conditions 0,0 0,4 3,3 3,4 --episode-timeout 900 --out $M/pi05_delay_r5 > $M/pi05_delay_r5.log 2>&1
log "delay exit $?"
log "DONE"
