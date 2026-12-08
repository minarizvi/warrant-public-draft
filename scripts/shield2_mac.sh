#!/usr/bin/env bash
# PREREG_SHIELD2.md (the test): job list -> one shield-on run of every job per twin-error level -> score.
# Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600; unset WRT_SHIELD_HOLD
M=$PWD/results/mac; P=$M/shield2; L=$P/run.log; mkdir -p $P/test; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "shield_mac.sh|blind2_mac.sh|dev_run.sh|dev2_run.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
if ! shasum -a 256 -c $P/frozen_sha256.txt >/dev/null 2>&1; then log "REFUSED: frozen files changed or hash list missing"; exit 4; fi
finish() { log "DONE"; pkill -f serve_basis_torch; exit 0; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { pkill -f serve_seeded_torch.py; pkill -f serve_basis_torch; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_shield.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
REF=$M/shield/test/shadow/rows.jsonl
python scripts/shield2_score.py --plan --ref $REF --out $P/jobs.jsonl >> $P/plan.out 2>&1
lev() {   # name friction noise; the second pass re-runs errored episodes once
  grep -q "$1 exit 0" $L 2>/dev/null && return 0
  log "$1 start"
  python scripts/shield2.py --fric $2 --anoise $3 --jobs $P/jobs.jsonl --out $P/test/$1 >> $P/$1.out 2>&1 && \
  python scripts/shield2.py --fric $2 --anoise $3 --jobs $P/jobs.jsonl --out $P/test/$1 >> $P/$1.out 2>&1
  log "$1 exit $?"
}
lev exact 1 0; lev fric0.8 0.8 0; lev fric1.25 1.25 0; lev an0.03 1 0.03
lev fric0.5 0.5 0; lev fric2 2 0; lev an0.1 1 0.1; lev an0.3 1 0.3; lev an1 1 1.0
if [ "$(grep -c ' exit 0' $L)" -ge 9 ]; then
  python scripts/shield2_score.py --score --ref $REF --dir $P/test --out $P/score.json >> $P/score.out 2>&1; log "score done $?"
fi
finish
