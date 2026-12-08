#!/usr/bin/env bash
# PREREG_SHIELD3.md (the test): one shield-on run of every job per position-error level -> re-check -> score.
# Resumable from run.log markers. Refuses to start while another chain is running, or if the frozen files changed.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600; unset WRT_SHIELD_HOLD
M=$PWD/results/mac; P=$M/shield3; L=$P/run.log; J=$M/shield2/jobs.jsonl; mkdir -p $P/test; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "shield_mac.sh|shield2_mac.sh|blind2_mac.sh|dev_run.sh|dev2_run.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
if ! shasum -a 256 -c $P/frozen_sha256.txt >/dev/null 2>&1; then log "REFUSED: frozen files changed or hash list missing"; exit 4; fi
finish() { log "DONE"; pkill -f serve_basis_torch; exit 0; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { pkill -f serve_seeded_torch.py; pkill -f serve_basis_torch; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_shield.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
REF=$M/shield/test/shadow/rows.jsonl
lev() {   # name jitter bias; the second pass re-runs errored episodes once
  grep -q "$1 exit 0" $L 2>/dev/null && return 0
  log "$1 start"
  python scripts/shield3.py --pnoise $2 --pbias $3 --jobs $J --out $P/test/$1 >> $P/$1.out 2>&1 && \
  python scripts/shield3.py --pnoise $2 --pbias $3 --jobs $J --out $P/test/$1 >> $P/$1.out 2>&1
  log "$1 exit $?"
}
re() {    # re-check: episodes whose real run was not identical to the reference are run once more
  [ -f $P/test/$1_recheck.jsonl ] || return 0
  grep -q "$1 recheck exit 0" $L 2>/dev/null && return 0
  python scripts/shield3.py --pnoise $2 --pbias $3 --jobs $P/test/$1_recheck.jsonl --out $P/test/$1_recheck >> $P/$1_recheck.out 2>&1
  log "$1 recheck exit $?"
}
lev pn1 0.001 0; lev pn2 0.002 0; lev pb2 0 0.002; lev pn5 0.005 0; lev pb5 0 0.005; lev pn10 0.01 0; lev pb10 0 0.01
if [ "$(grep -cE '^[^ ]+ p[nb][0-9]+ exit 0' $L)" -ge 7 ]; then
  python scripts/shield3_score.py --recheck --ref $REF --dir $P/test >> $P/recheck.out 2>&1
  re pn1 0.001 0; re pn2 0.002 0; re pb2 0 0.002; re pn5 0.005 0; re pb5 0 0.005; re pn10 0.01 0; re pb10 0 0.01
  python scripts/shield3_score.py --score --ref $REF --dir $P/test --out $P/score.json >> $P/score.out 2>&1; log "score done $?"
fi
finish
