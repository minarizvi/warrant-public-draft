#!/usr/bin/env bash
# PREREG_GATE.md addendum v3: push_v3 + stored predicted target paths. Same episodes as v2; only the re-plan-50 runs
# are needed for P1–P3 (calibration, G3, G4 r50) — the r10 runs follow for completeness.
set -u; cd /root/warrant-rt; source env.sh; export HOME=/root WRT_FROZEN=/root/warrant-rt/frozen_exp2.json WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip
EVERY=${EVERY:-5}; O=results/gate_v3; mkdir -p $O; L=$O/progress.log
run() {
  [ -f $O/$4.json ] && { echo "$(date -u +%FT%TZ) skip $4" >> $L; return; }
  echo "$(date -u +%FT%TZ) start $4" >> $L
  WRT_REPLAN=$1 python scripts/chunk_gate.py --cache $2 --filter "$3" --replan $1 --every $EVERY --out $O/$4.json > $O/$4.log 2>&1
  echo "$(date -u +%FT%TZ) exit $? $4" >> $L
}
run 50 results/cache_smolvla_flip smolvla_disturb_r50/   r50_x_and_nominal &
run 50 results/cache_smolvla_flip smolvla_disturb_y_r50/ r50_y &
wait
echo "$(date -u +%FT%TZ) R50DONE" >> $L
run 10 results/cache_smolvla_flip_r10 smolvla_disturb_r10/   r10_x &
run 10 results/cache_smolvla_flip_r10 smolvla_disturb_y_r10/ r10_y &
wait
run 10 results/cache_smolvla_flip_r10 smolvla_replan10/ r10_nominal
echo "$(date -u +%FT%TZ) DONE" >> $L
