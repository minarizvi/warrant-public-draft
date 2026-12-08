#!/usr/bin/env bash
# Experiment 3 probe smoke on SmolVLA (CPU): ponr + hesitation on two real re-plan-10 100 ms failures. Validates code paths before the GPU day.
set -u; cd /root/warrant-rt; source env.sh; export HOME=/root WRT_FROZEN=/root/warrant-rt/frozen_exp2.json
export WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip WRT_REPLAN=10 WRT_CACHE=/root/warrant-rt/results/cache_smolvla_flip_r10 WRT_EPISODE_TIMEOUT=1500
O=results/smolvla_probe_smoke; mkdir -p $O
echo "$(date -u +%FT%TZ) start ponr" >> $O/progress.log
python scripts/ponr.py --suite libero_goal --task-ids 1 2 4 6 8 9 --campaigns results/smoke_campaign --ports 8100 --workers 1 --max-envs 2 --n 1 --out $O/ponr.json > $O/ponr.log 2>&1
echo "$(date -u +%FT%TZ) exit $? ponr" >> $O/progress.log
python scripts/hesitation.py --suite libero_goal --task-ids 1 2 4 6 8 9 --campaigns results/smoke_campaign --ports 8100 --workers 1 --max-envs 2 --n 1 --k 3 --ponr $O/ponr.json --out $O/hesitation.json > $O/hes.log 2>&1
echo "$(date -u +%FT%TZ) exit $? hesitation" >> $O/progress.log
echo "$(date -u +%FT%TZ) DONE" >> $O/progress.log
