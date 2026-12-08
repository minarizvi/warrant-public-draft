#!/usr/bin/env bash
# PREREG_SHIELD6.md (the test): one shield-on run of every job per combined-error level -> re-check -> score.
# Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600; export WRT_SHIELD_HOLD=60
M=$PWD/results/mac; P=$M/shield6; L=$P/run.log; J=$M/shield2/jobs.jsonl; mkdir -p $P/test; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "shield_mac.sh|shield2_mac.sh|shield3_mac.sh|shield4_mac.sh|shield5_mac.sh|blind2_mac.sh|dev_run.sh|dev2_run.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
if ! shasum -a 256 -c $P/frozen_sha256.txt >/dev/null 2>&1; then log "REFUSED: frozen files changed or hash list missing"; exit 4; fi
finish() { log "DONE"; pkill -f serve_basis_torch; exit 0; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { pkill -f serve_seeded_torch.py; pkill -f serve_basis_torch; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_shield.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
REF=$M/shield/test/shadow/rows.jsonl
run6() { python scripts/shield6.py --fric $1 --anoise $2 --pnoise $3 --pbias $4 --jobs $5 --out $6; }
lev() {   # name friction motion-noise jitter bias; the second pass re-runs errored episodes once
  grep -q "$1 exit 0" $L 2>/dev/null && return 0
  log "$1 start"
  run6 $2 $3 $4 $5 $J $P/test/$1 >> $P/$1.out 2>&1 && run6 $2 $3 $4 $5 $J $P/test/$1 >> $P/$1.out 2>&1
  log "$1 exit $?"
}
re() {    # re-check: episodes whose real run was not identical to the reference are run once more
  [ -f $P/test/$1_recheck.jsonl ] || return 0
  grep -q "$1 recheck exit 0" $L 2>/dev/null && return 0
  run6 $2 $3 $4 $5 $P/test/$1_recheck.jsonl $P/test/$1_recheck >> $P/$1_recheck.out 2>&1
  log "$1 recheck exit $?"
}
lev mildA 0.8 0.03 0.002 0; lev mildB 1.25 0.03 0.002 0; lev mid 0.8 0.1 0.005 0; lev harsh 0.5 0.1 0.002 0.005
if [ "$(grep -cE '^[^ ]+ (mildA|mildB|mid|harsh) exit 0' $L)" -ge 4 ]; then
  python scripts/shield6_score.py --recheck --ref $REF --dir $P/test >> $P/recheck.out 2>&1
  re mildA 0.8 0.03 0.002 0; re mildB 1.25 0.03 0.002 0; re mid 0.8 0.1 0.005 0; re harsh 0.5 0.1 0.002 0.005
  python scripts/shield6_score.py --score --ref $REF --dir $P/test --out $P/score.json >> $P/score.out 2>&1; log "score done $?"
fi
finish
