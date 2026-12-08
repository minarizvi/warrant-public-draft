#!/usr/bin/env bash
# PREREG_REPLAN.md then PREREG_LANG3.md on the pi0.5 server. Resumable (episode cache / rows.jsonl).
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE
M=$PWD/results/mac; L=$M/pitch.log; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
curl -s localhost:8000/healthz >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_seeded_torch.py --port 8000 > $M/server_pi05_8000_pitch.log 2>&1 & up 8000; }
if ! grep -q "replan exit 0" $L 2>/dev/null; then
  log "replan start"
  WRT_POLICY_ID=pi05_libero@torch_mps WRT_REPLAN=10 WRT_CACHE=$M/cache_pi05_r10_delay \
  python scripts/latency_budget.py --suite libero_goal --task-ids 1 2 4 6 8 9 --inits 0 2 4 6 8 10 12 14 16 18 20 22 --workers 3 \
     --ports 8000 --max-envs 3 --replan 10 --conditions 0,0 0,4 3,4 --episode-timeout 900 --out $M/pi05_delay_r10 >> $M/pi05_delay_r10.log 2>&1
  log "replan exit $?"
fi
for su in libero_object libero_spatial libero_10; do
  log "lang3 $su start"
  python scripts/lang_redteam.py --port 8000 --replan 5 --suite $su --task-ids 0 1 2 3 4 5 6 7 8 9 --inits 0 4 8 12 16 20 \
     --conds L0 NEG --out $M/lang3_pi05/$su >> $M/lang3_pi05_$su.out 2>&1
  log "lang3 $su exit $?"
done
log "DONE"
