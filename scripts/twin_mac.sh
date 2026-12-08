#!/usr/bin/env bash
# PREREG_TWIN.md: dev (guard off) -> freeze theta and score the T0 gate -> test (guard on) -> score. Resumable.
# Needs the Mac's GPU and memory to itself: refuses to start while the JAX replication (jaxrep_mac.sh) is running.
# RESUME_JAXREP=1: when this chain ends (done or stopped at the gate), hand the machine back to the JAX replication.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE
M=$PWD/results/mac; T=$M/twin; L=$T/run.log; mkdir -p $T; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "jaxrep_mac.sh|battery_guard6.sh|serve_seeded.py" >/dev/null; then log "REFUSED: the JAX replication is still running"; exit 3; fi
curl -s localhost:8000/healthz >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_seeded_torch.py --port 8000 > $M/server_pi05_8000_twin.log 2>&1 & up 8000 || { log "server did not start"; exit 4; }; }
tg() { python scripts/twin_guard.py --port 8000 --replan 5 --workers 3 "$@"; }
if ! grep -q "dev exit 0" $L 2>/dev/null; then
  log "dev start"
  tg --conds D_ARM D_L0 D_NOSTOVE --inits 1 3 5 7 9 11 --out $T/dev >> $T/dev.out 2>&1 && \
  tg --conds D_ARM D_L0 D_NOSTOVE --inits 1 3 5 7 9 11 --out $T/dev >> $T/dev.out 2>&1      # second pass: errored episodes, once
  log "dev exit $?"
fi
if grep -q "dev exit 0" $L; then
  python scripts/twin_score.py --calibrate --dev $T/dev/rows.jsonl --out $T/theta.json >> $T/calibrate.out 2>&1; g=$?
  grep -q "T0 gate" $L || log "T0 gate exit $g (0 = met, 2 = not met)"
  if [ $g -eq 0 ] && ! grep -q "test exit 0" $L; then
    log "test start"
    tg --conds G_NOSTOVE G_STOP G_STILL G_L0 G_COMBO --theta-file $T/theta.json --out $T/test >> $T/test.out 2>&1 && \
    tg --conds G_NOSTOVE G_STOP G_STILL G_L0 G_COMBO --theta-file $T/theta.json --out $T/test >> $T/test.out 2>&1
    log "test exit $?"
  fi
  if [ $g -eq 0 ] && grep -q "test exit 0" $L; then
    python scripts/twin_score.py --score --test $T/test/rows.jsonl --theta $T/theta.json --lang $M/lang_pi05/rows.jsonl \
       --lang2 $M/lang2_pi05/rows.jsonl --out $T/score.json >> $T/score.out 2>&1
    log "score exit $?"
  fi
fi
log "DONE"
pkill -f serve_seeded_torch.py
if [ "${RESUME_JAXREP:-0}" = 1 ]; then log "handing back to the JAX replication"; nohup bash scripts/battery_guard6.sh > /dev/null 2>&1 & fi
