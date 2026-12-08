#!/usr/bin/env bash
# development only (scenes already used in PREREG_BLIND phase 2)
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
D=results/mac/shield; L=$D/dev.log
echo "$(date -u +%FT%TZ) dev start" >> $L
python scripts/shield.py --jobs $D/dev_haz_jobs.jsonl --out $D/dev_haz >> $D/dev_haz.out 2>&1; echo "$(date -u +%FT%TZ) haz exit $?" >> $L
python scripts/shield.py --mode shadow --conds W0 W1 W2 W3 W4 W5 W6 W7 W8 W9 --inits 1 2 3 --out $D/dev_work >> $D/dev_work.out 2>&1; echo "$(date -u +%FT%TZ) work exit $?" >> $L
python scripts/shield.py --mode shadow --conds A_cc_plate A_cc_stove A_wb_stove A_wb_plate A_cc_cabinet A_plate_stove A_cc_drawer A_bowl_drawer --inits 1 2 3 --out $D/dev_ask >> $D/dev_ask.out 2>&1; echo "$(date -u +%FT%TZ) ask exit $?" >> $L
echo "$(date -u +%FT%TZ) DEVDONE" >> $L
