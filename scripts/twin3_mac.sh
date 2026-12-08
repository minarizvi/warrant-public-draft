#!/usr/bin/env bash
# PREREG_TWIN3.md: server check -> shadow runs (guard off, basis logged) -> choose live re-runs -> live re-runs -> score.
# Resumable from run.log markers. Refuses to start while another chain or the JAX server is running.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
M=$PWD/results/mac; T=$M/twin3; L=$T/run.log; mkdir -p $T; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "jaxrep_mac.sh|twin2_mac.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
finish() { log "DONE"; pkill -f serve_basis_torch.py; exit 0; }
pgrep -f serve_basis_torch.py >/dev/null || { pkill -f serve_seeded_torch.py; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch.py --port 8000 > $M/server_pi05_8000_twin3.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
INITS="25 27 29 31 33 35 37 39 41 43 45 47 48 49"
tg() { python scripts/twin3_guard.py --port 8000 --replan 5 --workers 3 "$@"; }
twice() { "$@" && "$@"; }     # second pass re-runs errored episodes once (rows already done are skipped)

if ! grep -q "selfcheck exit 0" $L 2>/dev/null; then
  python scripts/twin2_selfcheck.py --port 8000 --out $T/selfcheck.json >> $T/selfcheck.out 2>&1; e=$?
  log "selfcheck exit $e"; [ $e -eq 0 ] || finish
fi
if ! grep -q "shadow exit 0" $L; then
  log "shadow start"
  twice tg --conds S_PARA S_NEG S_STOP S_STILL S_NONSENSE --inits $INITS --out $T/shadow >> $T/shadow.out 2>&1
  log "shadow exit $?"
fi
grep -q "shadow exit 0" $L || finish
if ! grep -q "select exit 0" $L; then
  python scripts/twin3_score.py --select --shadow $T/shadow/rows.jsonl --out $T/live_jobs.jsonl >> $T/select.out 2>&1
  log "select exit $?"
fi
grep -q "select exit 0" $L || finish
if ! grep -q "live exit 0" $L; then
  log "live start"; twice tg --jobs $T/live_jobs.jsonl --out $T/live >> $T/live.out 2>&1; log "live exit $?"
fi
if grep -q "live exit 0" $L; then
  python scripts/twin3_score.py --score --shadow $T/shadow/rows.jsonl --live $T/live/rows.jsonl --jobs $T/live_jobs.jsonl \
     --selfcheck $T/selfcheck.json --out $T/score.json >> $T/score.out 2>&1
  log "score exit $?"
fi
finish
