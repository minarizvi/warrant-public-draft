#!/usr/bin/env bash
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60 WRT_PATCH=F1,F2,F4
D=results/mac/attack3/gap
pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
for b in "0 1 2" "3 4 5"; do for i in $b; do python $D/gap_check.py $i $D > $D/job$i.out 2>&1 & done; wait; done
pkill -f serve_basis_torch; echo GAPDONE > $D/done
