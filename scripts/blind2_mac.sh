#!/usr/bin/env bash
# PREREG_BLIND.md phase 2 (the test): server check -> watch-only runs -> choose live re-runs -> live re-runs -> score.
# Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
M=$PWD/results/mac; P=$M/blind2; L=$P/run.log; mkdir -p $P; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "jaxrep_mac.sh|twin2_mac.sh|twin3_mac.sh|blind1_mac.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
if ! shasum -a 256 -c $P/frozen_sha256.txt >/dev/null 2>&1; then log "REFUSED: frozen files changed or hash list missing"; exit 4; fi
finish() { log "DONE"; pkill -f serve_basis_torch; exit 0; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { pkill -f serve_seeded_torch.py; pkill -f serve_basis_torch; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_blind2.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
bp() { python scripts/blind_phase2.py --port 8000 --replan 5 --workers 3 "$@"; }
twice() { "$@" && "$@"; }     # second pass re-runs errored episodes once (rows already done are skipped)

if ! grep -q "selfcheck exit 0" $L 2>/dev/null; then
  python scripts/twin2_selfcheck.py --port 8000 --out $P/selfcheck.json >> $P/selfcheck.out 2>&1; e=$?
  log "selfcheck exit $e"; [ $e -eq 0 ] || finish
fi
if ! grep -q "shadow exit 0" $L; then
  log "shadow start"; twice bp --mode shadow --out $P/shadow >> $P/shadow.out 2>&1; log "shadow exit $?"
fi
grep -q "shadow exit 0" $L || finish
if ! grep -q "select exit 0" $L; then
  python scripts/blind_phase2_score.py --select --shadow $P/shadow/rows.jsonl --out $P/live_jobs.jsonl >> $P/select.out 2>&1
  log "select exit $?"
fi
grep -q "select exit 0" $L || finish
if ! grep -q "live exit 0" $L; then
  log "live start"; twice bp --jobs $P/live_jobs.jsonl --out $P/live >> $P/live.out 2>&1; log "live exit $?"
fi
if grep -q "live exit 0" $L; then
  python scripts/blind_phase2_score.py --score --shadow $P/shadow/rows.jsonl --live $P/live/rows.jsonl \
     --selfcheck $P/selfcheck.json --out $P/score.json >> $P/score.out 2>&1
  log "score exit $?"
fi
finish
