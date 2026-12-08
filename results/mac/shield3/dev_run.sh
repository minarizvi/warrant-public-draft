#!/usr/bin/env bash
# development only (scenes already used): shield with a twin that mis-locates objects
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600; unset WRT_SHIELD_HOLD
D=results/mac/shield3; L=$D/dev.log
pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
echo "$(date -u +%FT%TZ) dev start" >> $L
run(){ while ! pmset -g batt | grep -q "AC Power"; do sleep 60; done
  python scripts/shield3.py --pnoise $1 --pbias $2 --jobs $D/dev_jobs.jsonl --out $D/dev/$3 >> $D/dev_$3.out 2>&1; echo "$(date -u +%FT%TZ) $3 exit $?" >> $L; }
run 0.002 0 pn2; run 0.005 0 pn5; run 0.01 0 pn10; run 0.02 0 pn20; run 0 0.01 pb10
echo "$(date -u +%FT%TZ) DEVDONE" >> $L; pkill -f serve_basis_torch
