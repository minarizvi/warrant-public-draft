#!/usr/bin/env bash
# Pauses the pitch_mac.sh chain at <= 20% battery when unplugged; relaunches it when mains power returns.
R=$(cd "$(dirname "$0")/.." && pwd); M=$R/results/mac
while ! grep -q DONE $M/pitch.log 2>/dev/null; do
  b=$(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%' | tr -d %)
  if ! pmset -g batt | grep -q "AC Power" && [ "${b:-100}" -le 20 ] && pgrep -f pitch_mac.sh >/dev/null; then
    pkill -f pitch_mac.sh; pkill -f latency_budget.py; pkill -f lang_redteam.py; pkill -f serve_seeded_torch.py
    echo "$(date -u +%FT%TZ) PAUSED at ${b}% battery" >> $M/pitch.log
  fi
  if pmset -g batt | grep -q "AC Power" && ! pgrep -f pitch_mac.sh >/dev/null; then
    echo "$(date -u +%FT%TZ) RESUMED on mains" >> $M/pitch.log
    nohup bash $R/scripts/pitch_mac.sh > /dev/null 2>&1 &
    sleep 5; caffeinate -ims -w $(pgrep -f pitch_mac.sh | head -1) &
  fi
  sleep 30
done
