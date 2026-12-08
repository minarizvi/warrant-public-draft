#!/usr/bin/env bash
# development only (scenes already used): exact twin, longer look-ahead (stand-still steps 30 -> 60, 100)
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
D=results/mac/shield4; L=$D/dev.log
pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
echo "$(date -u +%FT%TZ) dev start" >> $L
run(){ while ! pmset -g batt | grep -q "AC Power"; do sleep 60; done
  WRT_SHIELD_HOLD=$1 python scripts/shield2.py --jobs $D/$2_jobs.jsonl --out $D/dev/$2_hold$1 >> $D/dev_$2_hold$1.out 2>&1; echo "$(date -u +%FT%TZ) $2 hold$1 exit $?" >> $L; }
run 60 missed; run 100 missed; run 60 dev; run 100 dev
echo "$(date -u +%FT%TZ) DEVDONE" >> $L; pkill -f serve_basis_torch
