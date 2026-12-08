#!/usr/bin/env bash
# When stage C of PREREG_JAXREP.md has finished, pause the JAX chain (stage D, just started, is discarded unread) and
# start PREREG_TWIN2.md; twin2_mac.sh hands the machine back to the JAX chain when it ends.
R=$(cd "$(dirname "$0")/.." && pwd); J=$R/results/mac/jaxrep/run.log
until grep -q "C exit" $J; do sleep 20; done
pkill -f battery_guard6.sh; pkill -f jaxrep_mac.sh; pkill -f lang_redteam.py; pkill -f latency_budget.py; pkill -f serve_seeded.py
sleep 8
echo "$(date -u +%FT%TZ) PAUSED by script for PREREG_TWIN2 (see scheduling note 2)" >> $J
cat >> $R/PREREG_JAXREP.md <<E

## Scheduling note 2, $(date -u "+%-d %B %Y, %H:%M UTC")

Written by \`scripts/after_c_switch.sh\` (prepared 12 November 2026, 08:53 UTC). Stage C has ended; the chain is paused
seconds into stage D (no stage-D episode finished, none read) so the Mac can run \`PREREG_TWIN2.md\`. \`twin2_mac.sh\`
restarts \`battery_guard6.sh\` when it ends, and the chain resumes at stage D. No measurement code changed.
E
cd $R && RESUME_JAXREP=1 nohup bash scripts/battery_guard8.sh > /dev/null 2>&1 &
