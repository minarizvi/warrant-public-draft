#!/bin/bash
# Runs alongside exp2.sh: as soon as the three campaigns are written, build the V2 packet, the label sheets and
# V1/V5 verdicts (without V3), so they don't wait for the re-ablation. Same commands and seeds as exp2.sh.
cd /root/warrant-rt; source env.sh
export WRT_FROZEN=/root/warrant-rt/frozen_exp2.json WRT_CACHE=/root/warrant-rt/results/cache2 WRT_POLICY_ID=pi05_libero@serve_seeded
R=results/exp2; ALL="$R/rnd_s201 $R/rnd_s202 $R/sur_s201"
until [ -f $R/rnd_s201/campaign.json ] && [ -f $R/rnd_s202/campaign.json ] && [ -f $R/sur_s201/campaign.json ]; do sleep 10; done
echo "$(date -u +%FT%TZ) campaigns written" >> $R/after.log
python scripts/make_label_packet.py --campaigns $ALL --n 40 --out $R/labels >> $R/after.log 2>&1
python scripts/verdicts_exp2.py --campaigns $ALL --out $R/verdicts_noV3.json >> $R/after.log 2>&1
python scripts/make_label_sheets.py --packet $R/labels/labels_packet.csv --campaigns $ALL --suite libero_goal \
    --task-ids 1 2 4 6 8 9 --out $R/label_sheets >> $R/after.log 2>&1
echo "$(date -u +%FT%TZ) after DONE" >> $R/after.log
