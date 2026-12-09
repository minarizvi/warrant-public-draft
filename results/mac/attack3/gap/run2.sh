#!/usr/bin/env bash
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60 WRT_PATCH=F1,F2,F4
D=results/mac/attack3/gap
pgrep -f serve_basis_torch_blind.py >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 & disown; }
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
python $D/gap_check.py 3 $D > $D/job3.out 2>&1 & a=$!
python $D/gap_check.py 4 $D > $D/job4.out 2>&1 & b=$!
python $D/gap_check.py 5 $D > $D/job5.out 2>&1 & c=$!
wait $a $b $c; pkill -f serve_basis_torch; echo GAPDONE > $D/done2
