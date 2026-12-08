#!/usr/bin/env bash
# Pauses the twin_mac.sh chain at <= 20% battery when unplugged; relaunches it on mains. Ends when run.log says DONE.
R=$(cd "$(dirname "$0")/.." && pwd); L=$R/results/mac/twin/run.log; mkdir -p $(dirname $L)
while ! grep -q DONE $L 2>/dev/null && ! grep -q REFUSED $L 2>/dev/null; do
  b=$(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%' | tr -d %)
  if ! pmset -g batt | grep -q "AC Power" && [ "${b:-100}" -le 20 ] && pgrep -f twin_mac.sh >/dev/null; then
    pkill -f twin_mac.sh; pkill -f twin_guard.py; pkill -f serve_seeded_torch.py
    echo "$(date -u +%FT%TZ) PAUSED at ${b}% battery" >> $L
  fi
  if pmset -g batt | grep -q "AC Power" && ! pgrep -f twin_mac.sh >/dev/null && ! grep -q DONE $L 2>/dev/null; then
    echo "$(date -u +%FT%TZ) STARTED/RESUMED on mains" >> $L
    nohup bash $R/scripts/twin_mac.sh > /dev/null 2>&1 &
    sleep 5; caffeinate -ims -w $(pgrep -f twin_mac.sh | head -1) &
  fi
  sleep 30
done
