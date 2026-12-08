#!/usr/bin/env bash
# PREREG_GATE.md addendum v2: the chunk gate (exact twin, shove/carry split) on every cached SmolVLA disturbance episode (nominal, +x, +y) at re-plan 50 then 10.
# Nominal first (calibration set), then the disturbed conditions; two workers in parallel per re-plan interval.
set -u; cd /root/warrant-rt; source env.sh; export HOME=/root WRT_FROZEN=/root/warrant-rt/frozen_exp2.json WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip
EVERY=${EVERY:-5}; O=results/gate_v2; mkdir -p $O; L=$O/progress.log
run() {  # $1 replan  $2 cache  $3 cond-filter(video dir substring)  $4 name
  [ -f $O/$4.json ] && { echo "$(date -u +%FT%TZ) skip $4" >> $L; return; }
  echo "$(date -u +%FT%TZ) start $4" >> $L
  WRT_REPLAN=$1 python scripts/chunk_gate.py --cache $2 --filter "$3" --replan $1 --every $EVERY --out $O/$4.json > $O/$4.log 2>&1
  echo "$(date -u +%FT%TZ) exit $? $4" >> $L
}
# re-plan 50: the cache holds the nominal (c20d5d0b), +x (c0853400) and +y (40dcae84) episodes; split by run dir
run 50 results/cache_smolvla_flip smolvla_disturb_r50/   r50_x_and_nominal &
run 50 results/cache_smolvla_flip smolvla_disturb_y_r50/ r50_y &
wait
run 10 results/cache_smolvla_flip_r10 smolvla_disturb_r10/   r10_x &
run 10 results/cache_smolvla_flip_r10 smolvla_disturb_y_r10/ r10_y &
wait
run 10 results/cache_smolvla_flip_r10 smolvla_replan10/ r10_nominal
echo "$(date -u +%FT%TZ) DONE" >> $L
