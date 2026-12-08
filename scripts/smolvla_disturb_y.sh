#!/usr/bin/env bash
# PREREG_DISTURB.md addendum 1: 6 cm slide along +y at step 1, SmolVLA, re-plan 50 then 10. Waits for the +x unit.
set -u; cd /root/warrant-rt; source env.sh; export HOME=/root WRT_FROZEN=/root/warrant-rt/frozen_exp2.json
while ! grep -q DONE results/smolvla_disturb.log; do sleep 60; done
export WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip
for R in 50 10; do
  export WRT_REPLAN=$R WRT_CACHE=/root/warrant-rt/results/cache_smolvla_flip$( [ $R = 50 ] && echo "" || echo "_r$R" )
  O=results/smolvla_disturb_y_r$R; mkdir -p $O
  echo "$(date -u +%FT%TZ) start y r$R" >> results/smolvla_disturb.log
  python scripts/disturb_test.py --replan $R --ev-mag 0.06 --ev-step 1 --ev-angle 1.5707963 --workers 1 --max-envs 2 --ports 8100 \
     --episode-timeout 900 --out $O > $O/run.log 2>&1
  echo "$(date -u +%FT%TZ) exit $? y r$R" >> results/smolvla_disturb.log
done
echo "$(date -u +%FT%TZ) DONE-Y" >> results/smolvla_disturb.log
