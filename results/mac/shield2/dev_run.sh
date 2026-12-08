#!/usr/bin/env bash
# development only (scenes already used)
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
D=results/mac/shield2; L=$D/dev.log
pgrep -f serve_basis_torch_blind.py >/dev/null || nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 &
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
echo "$(date -u +%FT%TZ) dev start" >> $L
run(){ python scripts/shield2.py --fric $1 --anoise $2 --jobs $D/dev_jobs.jsonl --out $D/dev/$3 >> $D/dev_$3.out 2>&1; echo "$(date -u +%FT%TZ) $3 exit $?" >> $L; }
run 1 0 exact; run 0.5 0 fric0.5; run 2 0 fric2; run 1 0.3 an0.3; run 1 0.1 an0.1
echo "$(date -u +%FT%TZ) DEVDONE" >> $L
