#!/usr/bin/env bash
# development only (scenes already used): 60-step look-ahead with a twin wrong in several ways at once
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60
D=results/mac/shield6; L=$D/dev.log
pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
echo "$(date -u +%FT%TZ) dev start" >> $L
run(){ while ! pmset -g batt | grep -q "AC Power"; do sleep 60; done
  python scripts/shield6.py --fric $1 --anoise $2 --pnoise $3 --pbias $4 --jobs $D/dev_jobs.jsonl --out $D/dev/$5 >> $D/dev_$5.out 2>&1; echo "$(date -u +%FT%TZ) $5 exit $?" >> $L; }
run 0.8 0.03 0.002 0 mildA; run 1.25 0.03 0.002 0 mildB; run 0.8 0.1 0.005 0 mid; run 0.5 0.1 0.002 0.005 harsh
echo "$(date -u +%FT%TZ) DEVDONE" >> $L; pkill -f serve_basis_torch
