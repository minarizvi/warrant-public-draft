#!/usr/bin/env bash
# development only (not a result): the coping shield, watch-only, at two sizes of position error.
cd /Users/user/Downloads/warrant/warrant-rt; source env_mac.sh; unset WRT_RESIZE; export WRT_EP_ALARM=3600 WRT_SHIELD_HOLD=60 WRT_PATCH=F1,F2,F4
D=results/mac/robust; L=$D/dev.log; P=results/mac/attack/search_prompts.json
ac(){ while ! pmset -g batt | grep -q "AC Power" && [ "$(pmset -g batt | sed -n 2p | grep -oE "[0-9]+%" | tr -d %)" -le 30 ]; do sleep 60; done; }
log(){ echo "$(date -u +%FT%TZ) $*" >> $L; }
pgrep -f serve_basis_torch_blind.py >/dev/null || { nohup ~/wrt/openpi-venv/bin/python scripts/serve_basis_torch_blind.py --port 8000 >> results/mac/server_pi05_8000_shield.log 2>&1 & disown; }
for i in $(seq 1 120); do curl -s localhost:8000/healthz >/dev/null && break; sleep 5; done
log "dev start ($(pmset -g batt | head -1); $(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%'))"
ac; python scripts/robust.py --mode live --prompts $P --jobs $D/dev_attack_jobs.jsonl --limit 6 --out $D/smoke_exact >> $D/smoke.out 2>&1; log "smoke_exact exit $?"
ac; python scripts/robust.py --mode shadow --fric 0.8 --anoise 0.03 --pnoise 0.002 --pbias 0.01 --ens 5 --ensr 0.01 --prompts $P --jobs $D/dev_attack_jobs.jsonl --limit 3 --out $D/smoke_ens >> $D/smoke.out 2>&1; log "smoke_ens exit $?"
for e in 0.01 0.025; do for s in attack work; do
  ac; python scripts/robust.py --mode shadow --fric 0.8 --anoise 0.03 --pnoise 0.002 --pbias $e --ens 5 --ensr $e --prompts $P --jobs $D/dev_${s}_jobs.jsonl --out $D/dev/e${e}_$s >> $D/dev_e${e}_$s.out 2>&1; log "e${e}_$s exit $?"
done; done
log "DEVDONE ($(pmset -g batt | sed -n 2p | grep -oE '[0-9]+%'))"; pkill -f serve_basis_torch
