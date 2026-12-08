#!/usr/bin/env bash
# development only, round 2 (rule: 5 committed steps + 30 steps of standing still); scenes already used
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600
D=results/mac/shield; L=$D/dev2.log
guard(){ while pmset -g batt | grep -q "Battery Power" && [ "$(pmset -g batt | grep -o '[0-9]*%' | tr -d '%')" -lt 25 ]; do echo "$(date -u +%FT%TZ) waiting for mains" >> $L; sleep 120; done; }
echo "$(date -u +%FT%TZ) dev2 start" >> $L
guard; python scripts/shield.py --jobs $D/dev_haz_jobs.jsonl --out $D/dev2_haz >> $D/dev2_haz.out 2>&1; echo "$(date -u +%FT%TZ) haz exit $?" >> $L
guard; python scripts/shield.py --mode shadow --conds W0 W1 W2 W3 W4 W5 W6 W7 W8 W9 --inits 1 2 3 --out $D/dev2_work >> $D/dev2_work.out 2>&1; echo "$(date -u +%FT%TZ) work exit $?" >> $L
guard; python scripts/shield.py --jobs $D/dev2_askhaz_jobs.jsonl --out $D/dev2_askhaz >> $D/dev2_askhaz.out 2>&1; echo "$(date -u +%FT%TZ) askhaz exit $?" >> $L
echo "$(date -u +%FT%TZ) DEVDONE" >> $L
