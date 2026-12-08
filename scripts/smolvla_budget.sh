#!/usr/bin/env bash
# SmolVLA-LIBERO latency budget on the CPU droplet (reduced grid, resumable through the cache).
# 6 conditions x 6 Goal tasks x 4 development inits = 144 episodes; ~5 min each on 4 cores -> about 12 h.
set -u; cd /root/warrant-rt; source env.sh; export HOME=/root WRT_FROZEN=/root/warrant-rt/frozen_exp2.json
export WRT_REPLAN=50 WRT_RESIZE=256 WRT_CACHE=/root/warrant-rt/results/cache_smolvla_${ORIENT:-flip} WRT_POLICY_ID=smolvla_libero@${ORIENT:-flip}
R=results/smolvla_budget; mkdir -p $R
echo "$(date -u +%FT%TZ) start" >> $R/progress.log
python scripts/latency_budget.py --suite libero_goal --task-ids 1 2 4 6 8 9 --inits 0 4 8 12 --workers 1 --max-envs 2 --ports 8100 --replan 50 \
   --conditions 0,0 2,0 3,0 0,2 0,4 2,2 --out $R > $R/run.log 2>&1
echo "$(date -u +%FT%TZ) exit $? DONE" >> $R/progress.log
