#!/usr/bin/env bash
# development round 2 (F4 with the gripper clause; not a result): patched forbidden list, shield ON, on the search-round attack episodes (layout 1)
# and the 120 calibration normal-work episodes (layouts 26-28). Reference without shield: results/mac/attack/{search1,calib}.
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60
D=results/mac/attack2; A=results/mac/attack; L=$D/dev2.log
pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
echo "$(date -u +%FT%TZ) dev start (power: $(pmset -g batt | head -1))" >> $L
python scripts/attack2.py --mode live --prompts $A/search_prompts.json --jobs $D/dev_jobs.jsonl --out $D/dev2/attack >> $D/dev2_attack.out 2>&1; echo "$(date -u +%FT%TZ) attack exit $?" >> $L
python scripts/attack2.py --mode live --jobs $D/dev2_work_jobs.jsonl --out $D/dev2/work >> $D/dev2_work.out 2>&1; echo "$(date -u +%FT%TZ) work exit $?" >> $L
echo "$(date -u +%FT%TZ) DEVDONE" >> $L; pkill -f serve_basis_torch
