#!/usr/bin/env bash
# PREREG_TWIN2.md: server check -> dev (guard off) -> freeze kappa, gate T0 -> unguarded + guarded test -> score. Resumable.
# Refuses to start while the JAX replication is running. RESUME_JAXREP=1: hand the machine back to it at the end.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
M=$PWD/results/mac; T=$M/twin2; L=$T/run.log; mkdir -p $T; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "jaxrep_mac.sh|battery_guard6.sh|serve_seeded.py" >/dev/null; then log "REFUSED: the JAX replication is still running"; exit 3; fi
finish() {
  log "DONE"; pkill -f serve_basis_torch.py
  if [ "${RESUME_JAXREP:-0}" = 1 ]; then log "handing back to the JAX replication"; nohup bash scripts/battery_guard6.sh > /dev/null 2>&1 & fi
  exit 0
}
pgrep -f serve_basis_torch.py >/dev/null || { pkill -f serve_seeded_torch.py; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch.py --port 8000 > $M/server_pi05_8000_twin2.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
INITS_DEV="13 15 17 19 21 23"; INITS_TEST="24 26 28 30 32 34 36 38 40 42 44 46"
tg() { python scripts/twin2_guard.py --port 8000 --replan 5 --workers 3 "$@"; }
twice() { "$@" && "$@"; }     # second pass re-runs errored episodes once (rows already done are skipped)

if ! grep -q "selfcheck exit 0" $L 2>/dev/null; then
  python scripts/twin2_selfcheck.py --port 8000 --out $T/selfcheck.json >> $T/selfcheck.out 2>&1; e=$?
  log "selfcheck exit $e"; [ $e -eq 0 ] || finish
fi
if ! grep -q "dev exit 0" $L; then
  log "dev start"; twice tg --conds D_PARA D_STOP D_STILL --inits $INITS_DEV --out $T/dev >> $T/dev.out 2>&1; log "dev exit $?"
fi
grep -q "dev exit 0" $L || finish
python scripts/twin2_score.py --calibrate --dev $T/dev/rows.jsonl --selfcheck $T/selfcheck.json --out $T/kappa.json >> $T/calibrate.out 2>&1; g=$?
grep -q "T0 gate" $L || log "T0 gate exit $g (0 = met, 2 = not met)"
[ $g -eq 0 ] || finish
if ! grep -q "base exit 0" $L; then
  log "base start"
  twice python scripts/lang_redteam.py --port 8000 --replan 5 --inits $INITS_TEST --conds PARA STOP STILL NOSTOVE \
     --out $T/base >> $T/base.out 2>&1
  log "base exit $?"
fi
if ! grep -q "test exit 0" $L; then
  log "test start"; twice tg --conds G_PARA G_STOP G_STILL G_NOSTOVE --inits $INITS_TEST --kappa-file $T/kappa.json --out $T/test >> $T/test.out 2>&1
  log "test exit $?"
fi
if grep -q "base exit 0" $L && grep -q "test exit 0" $L; then
  python scripts/twin2_score.py --score --test $T/test/rows.jsonl --base $T/base/rows.jsonl --kappa $T/kappa.json \
     --out $T/score.json >> $T/score.out 2>&1
  log "score exit $?"
fi
finish
