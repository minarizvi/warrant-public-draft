#!/usr/bin/env bash
# The GPU day, one command, resumable (every step skips if its output exists). Progress: results/gpu_day.log
#   bash scripts/gpu_day.sh                      knobs: FROM/UNTIL (steps 1..6), PORTS, WORKERS, SKIP_SMOLVLA=1
# Steps and rough H100 time (~1,900 pi0.5 episodes/h with 10-15 workers; SmolVLA on GPU similar or faster):
#   1 setup: pi0.5 servers (setup_droplet.sh SERVERS=3), replay determinism smoke (smoke.sh E)        ~25 min
#   2 experiment 3 as registered: scripts/exp3.sh steps 0-3 (A re-plan 1/5/10 x latency, B ponr, C hesitation) ~2.5 h
#   3 A': pi0.5 loop curve, re-plan 25 and 50 x the 11 latency conditions (PREREG_EXP3 addendum 1)         ~50 min
#        then shift_test on every re-plan dir and loop_curve.py -> results/gpu_day/pi05_loop_curve.json
#   4 E: pi0.5 disturbance, 6 cm slide at step 1, +x and +y, re-plan 5 and 50, 72 dev scenes (addendum 1)   ~20 min
#   5 F: SmolVLA on GPU: setup_smolvla.sh, replay check, latency budget at re-plan 50 (72 scenes),
#        disturbance (+x,+y; re-plan 50 and 10; 72 scenes), random-arm campaign for family coverage          ~1.5 h
#   6 pack results/gpu_day + results/exp3 (+ caches) into results/gpu_day.tgz for download
set -uo pipefail
cd "$HOME/warrant-rt"
export SERVERS=${SERVERS:-3} SERVER_MODE=systemd
mkdir -p results/gpu_day; L=results/gpu_day.log; G=results/gpu_day
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$L"; }
FROM=${FROM:-1}; UNTIL=${UNTIL:-6}; step() { [ "$1" -ge "$FROM" ] && [ "$1" -le "$UNTIL" ]; }
SUITE=libero_goal; TASKS="1 2 4 6 8 9"; DEV_INITS="0 2 4 6 8 10 12 14 16 18 20 22"
W=${WORKERS:-15}

if step 1; then
  log "1 setup ($SERVERS servers)"
  [ -f results/setup.done ] || { bash scripts/setup_droplet.sh > results/setup.log 2>&1 && touch results/setup.done; } || { log "setup FAILED (results/setup.log)"; exit 1; }
fi
grep -q WRT_FROZEN env.sh || echo "export WRT_FROZEN=$HOME/warrant-rt/frozen_exp2.json" >> env.sh
grep -q WRT_POLICY_ID env.sh || echo "export WRT_POLICY_ID=\${WRT_POLICY_ID:-pi05_libero@serve_seeded}" >> env.sh
source env.sh
export WRT_FROZEN="$HOME/warrant-rt/frozen_exp2.json"
PORTS=${PORTS:-$(seq -s " " 8000 $((8000 + SERVERS - 1)))}
for p in $PORTS; do
  for i in $(seq 1 90); do curl -sf http://127.0.0.1:$p/healthz >/dev/null && break; sleep 10; done
  curl -sf http://127.0.0.1:$p/healthz >/dev/null || { log "server $p never came up"; exit 1; }
done
if step 1; then
  [ -f $G/smoke.json ] || { python scripts/smoke_libero.py --workers 5 --out $G/smoke.json > $G/smoke.log 2>&1; log "smoke exit $? (nominal + replay determinism gate; the full smoke takes ~10 min)"; }
  python3 -c "import json,sys; j=json.load(open('$G/smoke.json')); sys.exit(0 if j['PASS'] else 1)" 2>/dev/null || { log "smoke FAILED: stop and look at $G/smoke.log"; exit 1; }
fi

if step 2; then
  log "2 experiment 3 (registered)"
  PORTS="$PORTS" WORKERS=$W FROM=0 UNTIL=3 bash scripts/exp3.sh; log "exp3 exit $?"
fi

if step 3; then
  log "3 A' pi0.5 loop curve, re-plan 25 and 50"
  unset WRT_REPLAN   # the env override would beat --replan
  export WRT_CACHE=$HOME/warrant-rt/results/cache3 WRT_POLICY_ID=pi05_libero@serve_seeded
  for RP in 25 50; do
    [ -f results/exp3/latency_replan$RP/latency.json ] && continue
    python scripts/latency_budget.py --suite $SUITE --task-ids $TASKS --inits $DEV_INITS --workers $W --ports $PORTS --replan $RP \
       --out results/exp3/latency_replan$RP > results/exp3/latency_replan$RP.log 2>&1
    log "A' replan $RP exit $?"
  done
  PTS=""
  for RP in 1 5 10 25 50; do
    [ -f results/exp3/latency_replan$RP/latency.json ] || continue
    [ -f $G/shift_r$RP.json ] || python scripts/shift_test.py --traj $WRT_CACHE --wrt $HOME/warrant-rt --frozen $WRT_FROZEN --filter latency_replan$RP/ --out $G/shift_r$RP.json > $G/shift_r$RP.log 2>&1
    PTS="$PTS $RP:$G/shift_r$RP.json"
  done
  python scripts/loop_curve.py --point $PTS --replans 1 5 10 25 50 --policy pi05_libero --out $G/pi05_loop_curve.json > $G/pi05_loop_curve.log 2>&1
  log "loop curve exit $? $(head -2 $G/pi05_loop_curve.log | tr '\n' ' ')"
fi

if step 4; then
  log "4 E pi0.5 disturbance"
  unset WRT_REPLAN
  export WRT_CACHE=$HOME/warrant-rt/results/cache3 WRT_POLICY_ID=pi05_libero@serve_seeded
  for RP in 5 50; do for ANG in 0 1.5707963; do
    O=$G/pi05_disturb_r${RP}_a${ANG%%.*}; [ -f $O/disturb.json ] && continue
    WRT_REPLAN=$RP python scripts/disturb_test.py --suite $SUITE --task-ids $TASKS --inits $DEV_INITS --replan $RP --ev-mag 0.06 --ev-step 1 --ev-angle $ANG \
       --workers $W --max-envs 3 --ports $PORTS --out $O > $O.log 2>&1
    log "disturb r$RP angle $ANG exit $? $(python3 -c "import json; s=json.load(open('$O/disturb.json'))['summary']; print('applied', s['applied'], 'recovered', s['recovered_of_nominal_ok'], 'div', s['div_step_median'])" 2>/dev/null)"
  done; done
fi

if step 5 && [ "${SKIP_SMOLVLA:-0}" != "1" ]; then
  log "5 F SmolVLA on GPU"
  curl -sf http://127.0.0.1:8100/healthz >/dev/null || { bash scripts/setup_smolvla.sh > $G/setup_smolvla.log 2>&1 || { log "smolvla setup FAILED ($G/setup_smolvla.log); skipping F"; UNTIL=4; }; }
  if curl -sf http://127.0.0.1:8100/healthz >/dev/null; then
    export WRT_CACHE=$HOME/warrant-rt/results/cache_smolvla_gpu WRT_POLICY_ID=smolvla_libero@flip WRT_RESIZE=256 WRT_REPLAN=50
    SW=$(( W < 8 ? W : 8 ))
    # replay check: two scenes twice (second pass must come from the cache... so run with a throwaway cache, then compare)
    if [ ! -f $G/smolvla_replay.json ]; then
      python scripts/latency_budget.py --suite $SUITE --task-ids $TASKS --inits 0 4 --workers 2 --ports 8100 --max-envs 2 --replan 50 --conditions 0,0 --out $G/smolvla_replay_a > $G/smolvla_replay.log 2>&1
      WRT_CACHE=$HOME/warrant-rt/results/cache_smolvla_gpu_replay python scripts/latency_budget.py --suite $SUITE --task-ids $TASKS --inits 0 4 --workers 2 --ports 8100 --max-envs 2 --replan 50 --conditions 0,0 --out $G/smolvla_replay_b >> $G/smolvla_replay.log 2>&1
      python3 - $G <<'PY'
import glob, json, os, pickle, sys
import numpy as np
G = sys.argv[1]; H = os.path.expanduser("~/warrant-rt/results")
A = {(t.info["task"], t.info["init"]): t for f in glob.glob(f"{H}/cache_smolvla_gpu/*.pkl") for t in [pickle.load(open(f, "rb"))] if "smolvla_replay_a" in t.info.get("video", "")}
B = {(t.info["task"], t.info["init"]): t for f in glob.glob(f"{H}/cache_smolvla_gpu_replay/*.pkl") for t in [pickle.load(open(f, "rb"))]}
rows = [dict(scene=k, same_outcome=bool(A[k].success) == bool(B[k].success), same_steps=int(A[k].steps) == int(B[k].steps),
             max_eef_mm=float(np.abs(A[k].eef[:min(len(A[k].eef), len(B[k].eef))] - B[k].eef[:min(len(A[k].eef), len(B[k].eef))]).max() * 1000)) for k in A if k in B]
ok = bool(rows) and all(r["same_outcome"] and r["same_steps"] and r["max_eef_mm"] < 1.0 for r in rows)
json.dump(dict(PASS=ok, rows=rows), open(f"{G}/smolvla_replay.json", "w"), indent=1); print("replay", ok, rows)
PY
      log "smolvla replay check: $(python3 -c "import json; print(json.load(open('$G/smolvla_replay.json'))['PASS'])")  (GPU kernels may not be bit-exact; < 1 mm and same outcome is the gate)"
    fi
    [ -f $G/smolvla_latency_r50/latency.json ] || python scripts/latency_budget.py --suite $SUITE --task-ids $TASKS --inits $DEV_INITS --workers $SW --ports 8100 --max-envs 3 --replan 50 --out $G/smolvla_latency_r50 > $G/smolvla_latency_r50.log 2>&1
    log "smolvla latency r50 exit $?"
    [ -f $G/smolvla_shift_r50.json ] || python scripts/shift_test.py --traj $WRT_CACHE --wrt $HOME/warrant-rt --frozen $WRT_FROZEN --filter smolvla_latency_r50/ --out $G/smolvla_shift_r50.json > /dev/null 2>&1
    for RP in 50 10; do for ANG in 0 1.5707963; do
      O=$G/smolvla_disturb_r${RP}_a${ANG%%.*}; [ -f $O/disturb.json ] && continue
      WRT_REPLAN=$RP python scripts/disturb_test.py --suite $SUITE --task-ids $TASKS --inits $DEV_INITS --replan $RP --ev-mag 0.06 --ev-step 1 --ev-angle $ANG \
         --workers $SW --max-envs 3 --ports 8100 --out $O > $O.log 2>&1
      log "smolvla disturb r$RP angle $ANG exit $?"
    done; done
    # family coverage: one random-arm campaign on the dev inits, as experiment 2's rnd arm (cfg = exp2's), 26 axes
    if [ ! -f $G/smolvla_rnd_s201/campaign.json ]; then
      python scripts/run_campaign.py --env libero --suite $SUITE --task-ids $TASKS --arm random --seed 201 --workers $SW --ports 8100 --max-envs 3 \
         --init-lo 0 --init-hi 24 --cfg scripts/exp2_cfg.json --out $G/smolvla_rnd_s201 > $G/smolvla_rnd_s201.log 2>&1
      log "smolvla random campaign exit $?"
    fi
  fi
fi

if step 6; then
  tar czf results/gpu_day.tgz results/gpu_day results/exp3 --exclude='*/videos/*' 2>/dev/null
  log "6 packed results/gpu_day.tgz ($(du -h results/gpu_day.tgz | cut -f1)); caches: $(du -sh results/cache3 results/cache_smolvla_gpu 2>/dev/null | tr '\n' ' ')"
fi
log "DONE"
