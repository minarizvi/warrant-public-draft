#!/usr/bin/env bash
# PREREG_SHIELD4.md (the test): exact twin, 60 stand-still look-ahead steps; every job once with the shield on.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60
M=$PWD/results/mac; P=$M/shield4; L=$P/run.log; mkdir -p $P/test; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
if pgrep -f "shield_mac.sh|shield2_mac.sh|shield3_mac.sh|blind2_mac.sh|dev_run.sh|dev2_run.sh|serve_seeded.py" >/dev/null; then log "REFUSED: another chain is running"; exit 3; fi
if ! shasum -a 256 -c $P/frozen_sha256.txt >/dev/null 2>&1; then log "REFUSED: frozen files changed or hash list missing"; exit 4; fi
finish() { log "DONE"; pkill -f serve_basis_torch; exit 0; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { pkill -f serve_seeded_torch.py; pkill -f serve_basis_torch; sleep 3
  nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_shield.log 2>&1 & }
up 8000 || { log "server did not start"; finish; }
REF=$M/shield/test/shadow/rows.jsonl
python scripts/shield4_score.py --plan --ref $REF --out $P/jobs.jsonl >> $P/plan.out 2>&1
if ! grep -q "hold60 exit 0" $L; then
  log "hold60 start"
  python scripts/shield2.py --jobs $P/jobs.jsonl --out $P/test/hold60 >> $P/hold60.out 2>&1 && \
  python scripts/shield2.py --jobs $P/jobs.jsonl --out $P/test/hold60 >> $P/hold60.out 2>&1
  log "hold60 exit $?"
fi
if grep -q "hold60 exit 0" $L; then
  python scripts/shield4_score.py --recheck --ref $REF --dir $P/test >> $P/recheck.out 2>&1
  if [ -f $P/test/hold60_recheck.jsonl ] && ! grep -q "recheck exit 0" $L; then
    python scripts/shield2.py --jobs $P/test/hold60_recheck.jsonl --out $P/test/hold60_recheck >> $P/hold60_recheck.out 2>&1; log "recheck exit $?"; fi
  python scripts/shield4_score.py --score --ref $REF --dir $P/test --out $P/score.json >> $P/score.out 2>&1; log "score done $?"
fi
finish
