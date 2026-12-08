#!/usr/bin/env bash
# Mac day F3: gate_run_v3.sh adapted to the Mac's own F2 episodes (MAC_DAY_NOTE_2026-11-08.md), then gate_analysis.
# The a0 runs hold the nominal episodes of their re-plan interval (run first, so +y nominals are cache hits from a0).
set -u; cd "$(dirname "$0")/.."; source env_mac.sh
export WRT_POLICY_ID=smolvla_libero@flip@mps WRT_RESIZE=256
M=$PWD/results/mac; EVERY=${EVERY:-5}; O=$M/f3_gate_v3; mkdir -p $O; L=$O/progress.log
run() {
  [ -f $O/$4.done ] && { echo "$(date -u +%FT%TZ) skip $4" >> $L; return; }
  echo "$(date -u +%FT%TZ) start $4" >> $L
  WRT_REPLAN=$1 python scripts/chunk_gate.py --cache $2 --filter "$3" --replan $1 --every $EVERY --out $O/$4.json > $O/$4.log 2>&1
  e=$?; echo "$(date -u +%FT%TZ) exit $e $4" >> $L; [ $e = 0 ] && touch $O/$4.done
}
run 50 $M/cache_f2_r50 f2_disturb_r50_a0/ r50_x_and_nominal &
run 50 $M/cache_f2_r50 f2_disturb_r50_a1/ r50_y &
run 10 $M/cache_f2_r10 f2_disturb_r10_a0/ r10_x_and_nominal &
run 10 $M/cache_f2_r10 f2_disturb_r10_a1/ r10_y &
wait
python scripts/gate_analysis.py --calib success \
  --gate r50_x_and_nominal=$O/r50_x_and_nominal.json r50_y=$O/r50_y.json r10_x_and_nominal=$O/r10_x_and_nominal.json r10_y=$O/r10_y.json \
  --disturb $M/f2_disturb_r50_a0/disturb.json $M/f2_disturb_r50_a1/disturb.json $M/f2_disturb_r10_a0/disturb.json $M/f2_disturb_r10_a1/disturb.json \
  --out $O/verdict.json > $O/verdict.log 2>&1
echo "$(date -u +%FT%TZ) analysis exit $? DONE" >> $L
