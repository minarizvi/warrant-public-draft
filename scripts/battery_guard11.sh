#!/usr/bin/env bash
# PREREG_BLIND.md phase 2: pauses the blind2_mac.sh chain at <= 20% battery when unplugged (still unplugged 45 s later,
# so a loose-plug flicker does not pause it); relaunches it on mains. Ends when its run.log says DONE or REFUSED.
R=$(cd "$(dirname "$0")/.." && pwd); L=$R/results/mac/blind2/run.log; mkdir -p $(dirname $L)
while ! grep -q DONE $L 2>/dev/null && ! grep -q REFUSED $L 2>/dev/null; do
  b=$(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%' | tr -d %)
  if ! pmset -g batt | grep -q "AC Power" && [ "${b:-100}" -le 20 ] && sleep 45 && ! pmset -g batt | grep -q "AC Power" && pgrep -f blind2_mac.sh >/dev/null; then
    pkill -f blind2_mac.sh; pkill -f blind_phase2.py; pkill -f twin2_selfcheck.py; pkill -f blind_phase2_score.py; pkill -f serve_basis_torch
    echo "$(date -u +%FT%TZ) PAUSED at ${b}% battery" >> $L
  fi
  if pmset -g batt | grep -q "AC Power" && ! pgrep -f blind2_mac.sh >/dev/null && ! grep -q DONE $L 2>/dev/null; then
    echo "$(date -u +%FT%TZ) STARTED/RESUMED on mains" >> $L
    nohup bash $R/scripts/blind2_mac.sh > /dev/null 2>&1 &
    sleep 5; caffeinate -ims -w $(pgrep -f blind2_mac.sh | head -1) &
  fi
  sleep 30
done
