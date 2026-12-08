#!/usr/bin/env bash
# The whole GPU session, unattended, in order, stopping at the first failed gate:
#   1. setup (SERVERS policy servers on one GPU)       2. Phase 0 smoke + effect checks on the final code
#   3. policy servers agree (same episode, any server) 4. development check (reduced surrogate campaign, inits 0-24)
#   5. Amendment 1 (frozen settings + code sha256, appended to PREREG.md)   6. Phase 2 (+ LIBERO-Object replication)
# Progress: results/gpu_run.log.   Usage (as root, repo at ~/warrant-rt):  bash scripts/gpu_run.sh
#   FROM=N / UNTIL=N run only steps N.. / ..N (e.g. UNTIL=4 to stop before Amendment 1, then FROM=5)
set -uo pipefail
cd "$HOME/warrant-rt"
export SERVERS=${SERVERS:-3} SERVER_MODE=systemd
mkdir -p results; L=results/gpu_run.log
step() { echo "$(date -u +%FT%TZ) $*" | tee -a "$L"; }
gate() { python3 -c "import json,sys; sys.exit(0 if json.load(open('$1')).get('PASS') else 1)" 2>/dev/null; }
FROM=${FROM:-1}; UNTIL=${UNTIL:-6}
do_step() { [ "$1" -ge "$FROM" ] && [ "$1" -le "$UNTIL" ]; }

if do_step 1; then
  step "1 setup ($SERVERS servers)"
  bash scripts/setup_droplet.sh > results/setup.log 2>&1 || { step "setup FAILED (results/setup.log)"; exit 1; }
fi
grep -q WRT_FROZEN env.sh || echo "export WRT_FROZEN=$HOME/warrant-rt/frozen.json" >> env.sh
grep -q WRT_CACHE env.sh || echo "export WRT_CACHE=\${WRT_CACHE:-$HOME/warrant-rt/results/cache}" >> env.sh
grep -q WRT_POLICY_ID env.sh || echo "export WRT_POLICY_ID=\${WRT_POLICY_ID:-pi05_libero@serve_seeded}" >> env.sh
source env.sh
PORTS=$(seq -s " " 8000 $((8000 + SERVERS - 1)))
for p in $PORTS; do
  for i in $(seq 1 90); do curl -sf http://127.0.0.1:$p/healthz >/dev/null && break; sleep 10; done
  curl -sf http://127.0.0.1:$p/healthz >/dev/null || { step "server $p never came up"; exit 1; }
done
HW="$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | head -1), $(nproc --all) vCPU, $SERVERS policy servers, 16 simulator workers"
step "servers up: $PORTS | $HW"

if do_step 2; then
  step "2 Phase 0 smoke + effect checks"
  WORKERS=10 SERVERS=1 bash scripts/smoke.sh > results/smoke_all.log 2>&1
  gate results/smoke.json || { step "smoke FAILED (results/smoke.json)"; exit 1; }
  gate results/effects.json || { step "effect checks FAILED (results/effects.json)"; exit 1; }
fi
if do_step 3; then
  step "3 servers agree"
  python scripts/check_servers.py --ports $PORTS > results/servers.log 2>&1
  gate results/servers.json || { step "servers DISAGREE (results/servers.json)"; exit 1; }
fi
if do_step 4; then
  step "4 development check"
  python scripts/run_campaign.py --env libero --arm surrogate --seed 1 --workers 16 --ports $PORTS --max-envs 3 \
      --init-lo 0 --init-hi 25 --cfg scripts/dev_cfg.json --out results/dev/check_s1 > results/dev_check.log 2>&1 \
      || { step "development check FAILED (results/dev_check.log)"; exit 1; }
fi
if do_step 5; then
  step "5 Amendment 1"
  python scripts/amendment1.py --dev results/dev/check_s1 --hardware "$HW" >> "$L" 2>&1 || { step "Amendment 1 FAILED"; exit 1; }
fi
if do_step 6; then
  step "6 Phase 2"
  PORTS="$PORTS" WORKERS=4 REPLICATE=${REPLICATE:-1} bash scripts/phase2.sh > results/phase2.log 2>&1
fi
step "steps $FROM-$UNTIL DONE"
