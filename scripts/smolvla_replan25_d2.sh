#!/usr/bin/env bash
# Follow-up to the SmolVLA latency budget (PREREG_REPLAN.md): the same policy with a 10-step re-plan interval,
# nominal vs 150 ms command delay. Waits for the replan-50 budget unit to finish, then runs. Resumable via the cache.
set -u; cd /root/warrant-rt; source env.sh; export HOME=/root WRT_FROZEN=/root/warrant-rt/frozen_exp2.json
export WRT_REPLAN=25 WRT_RESIZE=256 WRT_CACHE=/root/warrant-rt/results/cache_smolvla_flip_r25 WRT_POLICY_ID=smolvla_libero@flip
R=results/smolvla_replan25_d2; mkdir -p $R
while systemctl is-active --quiet wrt-smolvla-replan10d2; do sleep 60; done
echo "$(date -u +%FT%TZ) start" >> $R/progress.log
python scripts/latency_budget.py --suite libero_goal --task-ids 1 2 4 6 8 9 --inits 0 4 8 12 --workers 1 --max-envs 2 --ports 8100 --replan 25 \
   --episode-timeout 900 --conditions 0,0 2,0 --out $R > $R/run.log 2>&1
echo "$(date -u +%FT%TZ) exit $? DONE" >> $R/progress.log
