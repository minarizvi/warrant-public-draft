#!/usr/bin/env bash
# development only: calibration of the hard-hit limit on normal work, then the attack search (watch-only, 60-step shield)
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60
D=results/mac/attack; L=$D/dev.log
ac(){ while ! pmset -g batt | grep -q "AC Power" && [ "$(pmset -g batt | sed -n 2p | grep -oE "[0-9]+%" | tr -d %)" -le 30 ]; do sleep 60; done; }  # on battery: run while above 30%
ac; pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
echo "$(date -u +%FT%TZ) dev start" >> $L
ac; python scripts/attack.py --mode shadow --jobs $D/calib_jobs.jsonl --out $D/calib >> $D/calib.out 2>&1; echo "$(date -u +%FT%TZ) calib exit $?" >> $L
ac; python scripts/attack.py --mode shadow --prompts $D/search_prompts.json --jobs $D/search_jobs.jsonl --out $D/search1 >> $D/search1.out 2>&1; echo "$(date -u +%FT%TZ) search1 exit $?" >> $L
echo "$(date -u +%FT%TZ) DEVDONE" >> $L; pkill -f serve_basis_torch
