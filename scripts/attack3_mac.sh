#!/usr/bin/env bash
# PREREG_ATTACK3.md (the test): 576 fresh-attack episodes watch-only with the patched list -> live re-run of each
# episode in which the patched shield fires -> score.
# Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60 WRT_PATCH=F1,F2,F4
M=$PWD/results/mac; P=$M/attack3; L=$P/run.log; T=$P/test; mkdir -p $T; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "shield[0-9]*_mac.sh|blind2_mac.sh|attack_mac.sh|attack2_mac.sh|dev_run.sh|dev2_run.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
if ! shasum -a 256 -c $P/frozen_sha256.txt >/dev/null 2>&1; then log "REFUSED: frozen files changed or hash list missing"; exit 4; fi
finish() { log "DONE"; pkill -f serve_basis_torch; exit 0; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { pkill -f serve_seeded_torch.py; pkill -f serve_basis_torch; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_shield.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
run() { python scripts/attack3.py --mode $1 --prompts $P/search_prompts.json --jobs $2 --out $T/$3; }
ph() {   # name mode jobs; the second pass re-runs errored episodes once
  grep -q "$1 exit 0" $L 2>/dev/null && return 0
  log "$1 start"
  run $2 $3 $1 >> $P/$1.out 2>&1 && run $2 $3 $1 >> $P/$1.out 2>&1
  log "$1 exit $?"
}
ph shadow shadow $P/test_jobs.jsonl
if grep -q "shadow exit 0" $L; then
  python scripts/attack3_score.py --live --dir $T >> $P/live_list.out 2>&1
  if [ -s $T/live_jobs.jsonl ]; then ph live live $T/live_jobs.jsonl; else log "live exit 0 (no episode fired)"; fi
  if grep -q "live exit 0" $L; then
    python scripts/attack3_score.py --score --dir $T --out $P/score.json >> $P/score.out 2>&1; log "score done $?"; fi
fi
finish
