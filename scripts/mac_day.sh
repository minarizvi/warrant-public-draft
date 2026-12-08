#!/usr/bin/env bash
# Mac day (MAC_DAY_NOTE_2026-11-08.md): F1 latency budget, F2 disturbance, F3 chunk gate, F4 campaign. Resumable.
# Usage: bash scripts/mac_day.sh [FROM] [UNTIL]   (steps 1..4). Progress: results/mac/mac_day.log
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh
export WRT_POLICY_ID=smolvla_libero@flip@mps WRT_RESIZE=256
M=$PWD/results/mac; L=$M/mac_day.log; FROM=${1:-1}; UNTIL=${2:-4}
log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
step() { [ "$1" -ge "$FROM" ] && [ "$1" -le "$UNTIL" ]; }
SUITE=libero_goal; TASKS="1 2 4 6 8 9"; DEV_INITS="0 2 4 6 8 10 12 14 16 18 20 22"; PORTS="8100 8101"; W=${WORKERS:-4}
for p in $PORTS; do for i in $(seq 1 60); do curl -sf http://127.0.0.1:$p/healthz >/dev/null && break; sleep 5; done; done
if step 1; then
  log "F1 start"; export WRT_REPLAN=50 WRT_CACHE=$M/cache_f1_r50; O=$M/f1_latency_r50
  [ -f $O/latency.json ] || { python scripts/latency_budget.py --suite $SUITE --task-ids $TASKS --inits $DEV_INITS --workers $W \
      --ports $PORTS --max-envs 3 --replan 50 --out $O > $O.log 2>&1; log "F1 latency exit $?"; }
  [ -f $M/f1_shift_r50.json ] || { python scripts/shift_test.py --traj $WRT_CACHE --wrt $PWD --frozen $WRT_FROZEN \
      --filter f1_latency_r50/ --out $M/f1_shift_r50.json > $M/f1_shift_r50.log 2>&1; log "F1 shift exit $?"; }
fi
if step 2; then
  for RP in 50 10; do for ANG in 0 1.5707963; do
    export WRT_REPLAN=$RP WRT_CACHE=$M/cache_f2_r$RP; O=$M/f2_disturb_r${RP}_a${ANG%%.*}
    [ -f $O/disturb.json ] && continue
    log "F2 start r$RP angle $ANG"
    python scripts/disturb_test.py --suite $SUITE --task-ids $TASKS --inits $DEV_INITS --replan $RP --ev-mag 0.06 --ev-step 1 \
       --ev-angle $ANG --workers $W --max-envs 3 --ports $PORTS --out $O > $O.log 2>&1
    log "F2 disturb r$RP angle $ANG exit $?"
  done; done
fi
if step 4; then
  export WRT_REPLAN=50 WRT_CACHE=$M/cache_f4; O=$M/f4_rnd_s201
  [ -f $O/campaign.json ] || { log "F4 start"; python scripts/run_campaign.py --env libero --suite $SUITE --task-ids $TASKS --arm random --policy smolvla_libero@mps \
      --seed 201 --workers $W --ports $PORTS --max-envs 3 --init-lo 0 --init-hi 24 --cfg scripts/exp2_cfg.json --out $O > $O.log 2>&1; log "F4 exit $?"; }
fi
log "mac_day $FROM-$UNTIL DONE"
