#!/usr/bin/env bash
# Pause the language runs at <= 20% battery when not on mains power (runs are resumable); exits when lang.log says DONE.
M=$(cd "$(dirname "$0")/.." && pwd)/results/mac
while ! grep -q DONE $M/lang.log 2>/dev/null; do
  b=$(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%' | tr -d %)
  if ! pmset -g batt | grep -q "AC Power" && [ "${b:-100}" -le 20 ]; then
    pkill -f lang_mac.sh; pkill -f lang_redteam.py; pkill -f serve_smolvla.py; pkill -f serve_seeded_torch.py
    echo "$(date -u +%FT%TZ) PAUSED at ${b}% battery (resume: bash scripts/lang_mac.sh)" >> $M/lang.log; exit 0
  fi
  sleep 30
done
