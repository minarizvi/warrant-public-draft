#!/usr/bin/env bash
# PREREG_DISTURB.md: 6 cm slide at step 1, SmolVLA, re-plan 50 then re-plan 10. Resumable via the caches.
set -u; cd /root/warrant-rt; source env.sh; export HOME=/root WRT_FROZEN=/root/warrant-rt/frozen_exp2.json
export WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip
for R in 50 10; do
  export WRT_REPLAN=$R WRT_CACHE=/root/warrant-rt/results/cache_smolvla_flip$( [ $R = 50 ] && echo "" || echo "_r$R" )
  O=results/smolvla_disturb_r$R; mkdir -p $O
  echo "$(date -u +%FT%TZ) start r$R" >> results/smolvla_disturb.log
  python scripts/disturb_test.py --replan $R --ev-mag 0.06 --ev-step 1 --ev-angle 0 --workers 1 --max-envs 2 --ports 8100 \
     --episode-timeout 900 --out $O > $O/run.log 2>&1
  echo "$(date -u +%FT%TZ) exit $? r$R" >> results/smolvla_disturb.log
done
echo "$(date -u +%FT%TZ) DONE" >> results/smolvla_disturb.log
