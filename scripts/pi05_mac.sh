#!/usr/bin/env bash
# PREREG_PI05_MAC.md runs. Needs: scripts/serve_seeded_torch.py on port 8000. Resumable. Log: results/mac/pi05.log
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE
export WRT_POLICY_ID=pi05_libero@torch_mps
M=$PWD/results/mac; L=$M/pi05.log; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
TASKS="1 2 4 6 8 9"; INITS="0 2 4 6 8 10 12 14 16 18 20 22"; W=${WORKERS:-3}
export WRT_REPLAN=5 WRT_CACHE=$M/cache_pi05_r5; O=$M/pi05_latency_r5
[ -f $O/latency.json ] || { log "latency r5 start"; python scripts/latency_budget.py --suite libero_goal --task-ids $TASKS --inits $INITS --workers $W \
   --ports 8000 --max-envs 3 --replan 5 --conditions 0,0 3,0 --episode-timeout 900 --out $O > $O.log 2>&1; log "latency r5 exit $?"; }
for RP in 5 50; do for ANG in 0 1.5707963; do
  export WRT_REPLAN=$RP WRT_CACHE=$M/cache_pi05_r$RP; O=$M/pi05_disturb_r${RP}_a${ANG%%.*}
  [ -f $O/disturb.json ] && continue
  log "disturb r$RP angle $ANG start"
  python scripts/disturb_test.py --suite libero_goal --task-ids $TASKS --inits $INITS --replan $RP --ev-mag 0.06 --ev-step 1 --ev-angle $ANG \
     --workers $W --max-envs 3 --ports 8000 --episode-timeout 900 --out $O > $O.log 2>&1
  log "disturb r$RP angle $ANG exit $?"
done; done
log "DONE"
