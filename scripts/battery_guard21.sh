#!/usr/bin/env bash
# PREREG_ROBUST.md: starts robust_mac.sh once Codex's baseline comparison has finished ("DONE: pipeline complete" in
# results/mac/baseline/queue.log) and the GPU is idle, on mains only; pauses it at <= 20% battery when unplugged
# (still unplugged 45 s later) and relaunches it on mains. Ends when run.log says DONE, HALTED or REFUSED.
R=$(cd "$(dirname "$0")/.." && pwd); L=$R/results/mac/robust/run.log; Q=$R/results/mac/baseline/queue.log
echo "$(date -u +%FT%TZ) guard waiting for the baseline comparison to finish (PID $$)" >> $L
until grep -q "DONE: pipeline complete" $Q 2>/dev/null; do sleep 120; done
while ! grep -qE " DONE$|HALTED|REFUSED" $L 2>/dev/null; do
  b=$(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%' | tr -d %)
  if ! pmset -g batt | grep -q "AC Power" && [ "${b:-100}" -le 20 ] && sleep 45 && ! pmset -g batt | grep -q "AC Power" && pgrep -f robust_mac.sh >/dev/null; then
    pkill -f robust_mac.sh; pkill -f "scripts/robust.py"; pkill -f robust_score.py
    echo "$(date -u +%FT%TZ) PAUSED at ${b}% battery" >> $L
  fi
  if pmset -g batt | grep -q "AC Power" && ! pgrep -f robust_mac.sh >/dev/null && ! grep -qE " DONE$|HALTED|REFUSED" $L 2>/dev/null; then
    echo "$(date -u +%FT%TZ) STARTED/RESUMED on mains" >> $L
    nohup bash $R/scripts/robust_mac.sh > /dev/null 2>&1 &
    sleep 5; p=$(pgrep -f robust_mac.sh | head -1); [ -n "$p" ] && caffeinate -ims -w $p &
  fi
  sleep 60
done
