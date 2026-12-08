#!/usr/bin/env bash
R=/Users/user/Downloads/warrant/warrant-rt; D=$R/results/mac/shield
until pmset -g batt | grep -q "AC Power"; do sleep 30; done
echo "$(date -u +%FT%TZ) RESUMED on mains" >> $D/dev2.log
cd $R
pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
nohup $D/dev2_run.sh > /dev/null 2>&1 &
sleep 3; caffeinate -ims -w $(pgrep -f dev2_run.sh | head -1) &
