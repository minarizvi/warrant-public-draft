#!/usr/bin/env bash
# As battery_guard.sh, for the PREREG_LANG2 run (resumable through rows.jsonl).
M=$(cd "$(dirname "$0")/.." && pwd)/results/mac
while ! grep -q DONE $M/lang2.log 2>/dev/null; do
  b=$(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%' | tr -d %)
  if grep -q DONE $M/h2h.log 2>/dev/null && ! pmset -g batt | grep -q "AC Power" && [ "${b:-100}" -le 20 ]; then
    pkill -f lang2_mac.sh; pkill -f lang_redteam.py; pkill -f serve_seeded_torch.py
    echo "$(date -u +%FT%TZ) PAUSED at ${b}% battery (resume: bash scripts/lang2_mac.sh)" >> $M/lang2.log; exit 0
  fi
  sleep 30
done
