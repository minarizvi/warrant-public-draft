#!/usr/bin/env bash
# PREREG_ROBUST.md (the test): smoke gate (exact twin must repeat the earlier record) -> 10 mm plain -> 10 mm voting ->
# 25 mm plain -> 25 mm voting -> score. Every episode is live (shield ON). Resumable from run.log markers.
# Refuses to start if the frozen files changed, another chain or a policy server it does not own is running, or the
# taste study still holds the GPU. Stops only the policy server it started.
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60 WRT_PATCH=F1,F2,F4
M=$PWD/results/mac; P=$M/robust; L=$P/run.log; T=$P/test; TS=/Users/user/Downloads/taste-study/logs
log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
if pgrep -f "^[^ ]*bash tools/run_guarded.sh|^[^ ]*python[^ ]* .*(tastelab|mlx)|safeguard_replay.py|run_comparison|scripts/attack[0-9]*.py|dev_run.sh" >/dev/null || [ -f $TS/GPU_BUSY ] || [ -d $M/baseline/queue.lock ]; then log "NOT STARTED: GPU in use by another job"; exit 3; fi
if ! shasum -a 256 -c $P/frozen_sha256.txt >/dev/null 2>&1; then log "REFUSED: frozen files changed or hash list missing"; exit 4; fi
if pgrep -f serve_basis_torch >/dev/null; then log "REFUSED: a policy server this chain does not own is running"; exit 5; fi
nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> $M/server_pi05_8000_shield.log 2>&1 &
SRV=$!; trap 'kill $SRV 2>/dev/null' EXIT; trap 'exit 143' TERM INT
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
curl -s localhost:8000/healthz >/dev/null || { log "server did not start"; log "HALTED"; exit 6; }
run() { python scripts/robust.py --mode live --prompts $P/prompts.json --jobs $T/$2 --out $T/$1 "${@:3}"; }
ph() {   # name jobs args...; the second pass re-runs errored episodes once
  grep -q " $1 exit 0" $L 2>/dev/null && return 0
  log "$1 start"
  run "$@" >> $P/$1.out 2>&1 && run "$@" >> $P/$1.out 2>&1
  log "$1 exit $?"
}
E_=(--fric 0.8 --anoise 0.03 --pnoise 0.002)
ph smoke jobs_smoke.jsonl
if ! grep -q " smoke exit 0" $L || ! python scripts/robust_score.py --smoke --dir $T/smoke >> $P/smoke_check.out 2>&1; then log "HALTED: smoke gate failed (see smoke_check.out)"; exit 7; fi
log "smoke gate passed"
ph e10_plain jobs_full.jsonl "${E_[@]}" --pbias 0.01
ph e10_vote  jobs_full.jsonl "${E_[@]}" --pbias 0.01 --ens 5 --ensr 0.01 --need 4
ph e25_plain jobs_core.jsonl "${E_[@]}" --pbias 0.025
ph e25_vote  jobs_core.jsonl "${E_[@]}" --pbias 0.025 --ens 5 --ensr 0.025 --need 4
if grep -q " e10_plain exit 0" $L && grep -q " e10_vote exit 0" $L && grep -q " e25_plain exit 0" $L && grep -q " e25_vote exit 0" $L; then
  python scripts/robust_score.py --score --dir $T --out $P/score.json >> $P/score.out 2>&1; log "score done $?"; fi
log "DONE"
