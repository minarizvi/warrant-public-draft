#!/usr/bin/env bash
# Pauses the jaxrep_mac.sh chain at <= 20% battery when unplugged (still unplugged 45 s later, so a loose-plug flicker does not pause it); relaunches it on mains.
R=$(cd "$(dirname "$0")/.." && pwd); M=$R/results/mac
while ! grep -q DONE $M/jaxrep/run.log 2>/dev/null; do
  b=$(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%' | tr -d %)
  if ! pmset -g batt | grep -q "AC Power" && [ "${b:-100}" -le 20 ] && sleep 45 && ! pmset -g batt | grep -q "AC Power" && pgrep -f jaxrep_mac.sh >/dev/null; then
    pkill -f jaxrep_mac.sh; pkill -f latency_budget.py; pkill -f lang_redteam.py; pkill -f serve_seeded.py
    echo "$(date -u +%FT%TZ) PAUSED at ${b}% battery" >> $M/jaxrep/run.log
  fi
  if pmset -g batt | grep -q "AC Power" && ! pgrep -f jaxrep_mac.sh >/dev/null; then
    echo "$(date -u +%FT%TZ) RESUMED on mains" >> $M/jaxrep/run.log
    nohup bash $R/scripts/jaxrep_mac.sh > /dev/null 2>&1 &
    sleep 5; caffeinate -ims -w $(pgrep -f jaxrep_mac.sh | head -1) &
  fi
  sleep 30
done
