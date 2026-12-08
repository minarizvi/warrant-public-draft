#!/usr/bin/env bash
# PREREG_BLIND.md phase 1 (development): server check -> 1a relabel the PREREG_TWIN3 episodes -> 1b new jobs -> summary.
# Resumable from run.log markers. Refuses to start while another chain or the JAX server is running.
# 17 Nov 2026 fix (see the phase 1 log): the server is serve_basis_torch_blind.py (no keepalive pings, MPS cache
# emptied after each request); a second server self-check; two 1b episodes re-run afterwards as a determinism check.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
M=$PWD/results/mac; B=$M/blind; L=$B/run.log; mkdir -p $B; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "jaxrep_mac.sh|twin2_mac.sh|twin3_mac.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
finish() { log "DONE"; pkill -f serve_basis_torch; exit 0; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { pkill -f serve_seeded_torch.py; pkill -f serve_basis_torch; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_blind1.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
bp() { python scripts/blind_phase1.py --port 8000 --replan 5 --workers 3 "$@"; }
twice() { "$@" && "$@"; }     # second pass re-runs errored episodes once (rows already done are skipped)

if ! grep -q "selfcheck exit 0" $L 2>/dev/null; then
  python scripts/twin2_selfcheck.py --port 8000 --out $B/selfcheck.json >> $B/selfcheck.out 2>&1; e=$?
  log "selfcheck exit $e"; [ $e -eq 0 ] || finish
fi
if ! grep -q "1a exit 0" $L; then
  log "1a start"; twice bp --relabel --shadow $M/twin3/shadow/rows.jsonl --out $B/p1a >> $B/p1a.out 2>&1; log "1a exit $?"
fi
grep -q "1a exit 0" $L || finish
if ! grep -q "selfcheck2 exit 0" $L; then
  python scripts/twin2_selfcheck.py --port 8000 --out $B/selfcheck2.json >> $B/selfcheck2.out 2>&1; e=$?
  log "selfcheck2 exit $e"; [ $e -eq 0 ] || finish
fi
if ! grep -q "1b exit 0" $L; then
  log "1b start"; twice bp --newjobs --inits 25 37 --out $B/p1b >> $B/p1b.out 2>&1; log "1b exit $?"
fi
if grep -q "1b exit 0" $L && ! grep -q "1b recheck exit 0" $L; then
  # the 6.8-hour episode from the slow server, and one episode from before the slowdown, re-run on the fixed server
  log "1b recheck start"
  { python scripts/blind_phase1.py --port 8000 --replan 5 --workers 1 --newjobs --tasks 1 --news N2 --conds NEW_NEG \
      --inits 25 --out $B/p1b_recheck/a & python scripts/blind_phase1.py --port 8000 --replan 5 --workers 1 --newjobs \
      --tasks 0 --news N1 --conds NEW_L0 --inits 25 --out $B/p1b_recheck/b & wait; } >> $B/p1b_recheck.out 2>&1
  n=$(cat $B/p1b_recheck/a/rows.jsonl $B/p1b_recheck/b/rows.jsonl 2>/dev/null | grep -vc '"error"')
  log "1b recheck exit $([ "$n" = 2 ] && echo 0 || echo 1)"
fi
if grep -q "1b exit 0" $L; then
  python scripts/blind_phase1_report.py --shadow $M/twin3/shadow/rows.jsonl --p1a $B/p1a/rows.jsonl --p1b $B/p1b/rows.jsonl \
     --recheck $B/p1b_recheck/a/rows.jsonl $B/p1b_recheck/b/rows.jsonl --out $B/phase1.json >> $B/report.out 2>&1
  log "report exit $?"
fi
finish
