#!/usr/bin/env bash
# Phase 2, registered (PREREG.md + Amendment 1), in one command. Frozen code, frozen.json (WRT_FROZEN in env.sh),
# held-out initial states 25-49, seeds 101 and 102, every episode cached (WRT_CACHE) so nothing runs twice.
#   A. surrogate and random, seeds 101 and 102, all four at once
#   B. random_eqcost for both seeds (random with its search budget raised by the total-cost gap to surrogate);
#      its first 50 + 300 episodes are the random campaign's, read back from the cache
#   C. V3 re-ablation of 20 attributed failures with fresh seeds   D. V2 labelling packet   E. verdicts V1-V5
#   F. optional (REPLICATE=1): the same on LIBERO-Object, seed 101 (PREREG: "replication if budget remains")
# Idempotent: a finished campaign (campaign.json present) is skipped, so after a crash or a fix, rerunning this
# script only does what is missing, and the cache makes any rerun of finished episodes nearly free.
#
# Usage:  bash scripts/phase2.sh
# Knobs (env): PORTS="8000 8001 8002"  WORKERS=4 (per campaign in A; 2x in B)  MAX_ENVS=3  R=results/reg
#              CFG=scripts/registered_cfg.json  REABLATE_N=20  LABEL_N=40  REPLICATE=0  SEEDS="101 102"
#              INIT_LO=25 INIT_HI=50  EXTRA="" (extra run_campaign args, e.g. --max-steps 20 for a CPU rehearsal)
#              REABLATE_EXTRA="" (likewise for reablate.py)  REABLATE_WORKERS (default 4 x WORKERS)
set -uo pipefail
cd "$HOME/warrant-rt"
source env.sh
R=${R:-results/reg}; CFG=${CFG:-scripts/registered_cfg.json}; PORTS=${PORTS:-8000}; W=${WORKERS:-4}
ME=${MAX_ENVS:-3}; SEEDS=${SEEDS:-"101 102"}; LO=${INIT_LO:-25}; HI=${INIT_HI:-50}; EXTRA=${EXTRA:-}
export WRT_CACHE=${WRT_CACHE:-$HOME/warrant-rt/results/cache}
export WRT_POLICY_ID=${WRT_POLICY_ID:-pi05_libero@serve_seeded}
mkdir -p "$R"
if [ "${WRT_FAKE_SUCCESS:-0}" = "1" ]; then
  echo "REHEARSAL MODE (planted outcomes): results are not evidence" | tee -a "$R/progress.log"
else
  [ -n "${WRT_FROZEN:-}" ] || { echo "WRT_FROZEN not set: Amendment 1 not applied"; exit 1; }
fi
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$R/progress.log"; }

camp() {  # suite arm seed outdir workers [extra args]
  local suite=$1 arm=$2 seed=$3 out=$4 w=$5; shift 5
  if [ -f "$out/campaign.json" ]; then log "skip $out (done)"; return 0; fi
  python scripts/run_campaign.py --env libero --suite "$suite" --arm "$arm" --seed "$seed" --workers "$w" \
      --ports $PORTS --max-envs "$ME" --init-lo "$LO" --init-hi "$HI" --cfg "$CFG" --out "$out" $EXTRA "$@" \
      > "$out.log" 2>&1
  log "$out exit $?"
}

block() {  # suite prefix
  local suite=$1 P=$2
  log "start $P ($suite)"
  local NC; NC=$(python3 -c "import json; print(json.load(open('$CFG'))['n_calib'])")
  python scripts/precache_calibration.py --suite "$suite" --n "$NC" --init-lo "$LO" --init-hi "$HI" \
      --workers "${REABLATE_WORKERS:-$((4 * W))}" --ports $PORTS --max-envs "$ME" --video-dir "$R/${P}calibration_videos" \
      $(echo $EXTRA | grep -o -- "--max-steps [0-9]*") > "$R/${P}precache.log" 2>&1
  log "${P}calibration precached exit $?"
  for s in $SEEDS; do camp "$suite" surrogate "$s" "$R/${P}sur_s$s" "$W" & camp "$suite" random "$s" "$R/${P}rnd_s$s" "$W" & done
  wait
  for s in $SEEDS; do
    camp "$suite" random "$s" "$R/${P}rndeq_s$s" $((2 * W)) --eqcost "$R/${P}sur_s$s" "$R/${P}rnd_s$s" &
  done
  wait
  local SUR="" RND="" EQ="" ALL=""
  for s in $SEEDS; do SUR="$SUR $R/${P}sur_s$s"; RND="$RND $R/${P}rnd_s$s"; EQ="$EQ $R/${P}rndeq_s$s"; done
  ALL="$SUR $RND $EQ"
  if [ ! -f "$R/${P}reablate.json" ]; then
    python scripts/reablate.py --env libero --suite "$suite" --workers "${REABLATE_WORKERS:-$((4 * W))}" --ports $PORTS --max-envs "$ME" \
        --campaigns $ALL --n "${REABLATE_N:-20}" --seed-offset 50000 --out "$R/${P}reablate.json" ${REABLATE_EXTRA:-} \
        > "$R/${P}reablate.log" 2>&1
    log "${P}reablate exit $?"
  fi
  python scripts/make_label_packet.py --campaigns $ALL --n "${LABEL_N:-40}" --out "$R/${P}labels" \
      > "$R/${P}labels.log" 2>&1
  log "${P}labels exit $?"
  python scripts/verdicts.py --sur $SUR --rnd $RND --eq $EQ --reablate "$R/${P}reablate.json" \
      --out "$R/${P}verdicts.json" > "$R/${P}verdicts.log" 2>&1
  log "${P}verdicts exit $?"
}

block libero_spatial ""
if [ "${REPLICATE:-0}" = "1" ]; then
  SEEDS=${REPLICATE_SEEDS:-101} block libero_object "object_"
fi
log "DONE"
