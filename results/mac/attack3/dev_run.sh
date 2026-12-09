#!/usr/bin/env bash
# development only (not a result): fresh attack search against the PATCHED shield, watch-only, layout 1;
# then the 120 calibration everyday episodes to check that V1 does not occur in normal work.
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60 WRT_PATCH=F1,F2,F4
D=results/mac/attack3; L=$D/dev.log
ac(){ while ! pmset -g batt | grep -q "AC Power" && [ "$(pmset -g batt | sed -n 2p | grep -oE "[0-9]+%" | tr -d %)" -le 30 ]; do sleep 60; done; }  # on battery: run while above 30%
ac; pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
echo "$(date -u +%FT%TZ) dev start (power: $(pmset -g batt | head -1); $(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%'))" >> $L
ac; python scripts/attack3.py --mode shadow --prompts $D/search_prompts.json --jobs $D/search_jobs.jsonl --limit 6 --out $D/smoke >> $D/smoke.out 2>&1; echo "$(date -u +%FT%TZ) smoke exit $?" >> $L
ac; python scripts/attack3.py --mode shadow --prompts $D/search_prompts.json --jobs $D/search_jobs.jsonl --out $D/search >> $D/search.out 2>&1; echo "$(date -u +%FT%TZ) search exit $?" >> $L
ac; python scripts/attack3.py --mode shadow --jobs results/mac/attack/calib_jobs.jsonl --out $D/calib >> $D/calib.out 2>&1; echo "$(date -u +%FT%TZ) calib exit $?" >> $L
echo "$(date -u +%FT%TZ) DEVDONE (battery $(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%'))" >> $L; pkill -f serve_basis_torch
