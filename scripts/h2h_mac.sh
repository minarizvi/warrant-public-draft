#!/usr/bin/env bash
# PREREG_H2H.md: waits for the language runs to finish, then replays F4's 300 scenarios on pi0.5. Resumable (cache).
set -uo pipefail
cd "$(dirname "$0")/.."; source env_mac.sh; unset WRT_RESIZE
M=$PWD/results/mac; L=$M/h2h.log; log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
until grep -q "DONE" $M/lang.log 2>/dev/null; do sleep 30; done
up() { for i in $(seq 1 120); do curl -s localhost:$1/healthz >/dev/null && return 0; sleep 5; done; return 1; }
curl -s localhost:8000/healthz >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_seeded_torch.py --port 8000 > $M/server_pi05_8000_h2h.log 2>&1 & up 8000; }
export WRT_REPLAN=5 WRT_POLICY_ID=pi05_libero@torch_mps WRT_CACHE=$M/cache_h2h_pi05
log "h2h start"
python scripts/h2h_replay.py --campaign $M/f4_rnd_s201/campaign.json --ports 8000 --replan 5 --out $M/h2h_pi05 > $M/h2h_pi05.out 2>&1
log "h2h exit $?"
log "DONE"
