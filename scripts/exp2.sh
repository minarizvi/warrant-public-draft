#!/usr/bin/env bash
# Experiment 2 (PREREG_EXP2.md), in one command: rules v1 on LIBERO-Goal's six pick-and-place tasks, held-out
# initial states 25-49. Writes the registration record (code, settings and pre-registration sha256) before the first
# episode, then: shared calibration, three campaigns at once (random 201, random 202, surrogate 201), V3
# re-ablation (adaptive), the V2 labelling packet, and the verdicts. Idempotent: finished campaigns are skipped.
#   bash scripts/exp2.sh            (knobs: PORTS, WORKERS per campaign, R, CFG, EXTRA; see phase2.sh)
set -uo pipefail
cd "$HOME/warrant-rt"
source env.sh
export WRT_FROZEN="$HOME/warrant-rt/frozen_exp2.json"            # after env.sh: v1 rules + Phase 1 ranges/thresholds
export WRT_CACHE=${EXP2_CACHE:-$HOME/warrant-rt/results/cache2}
export WRT_POLICY_ID=${WRT_POLICY_ID:-pi05_libero@serve_seeded}
R=${R:-results/exp2}; CFG=${CFG:-scripts/exp2_cfg.json}; PORTS=${PORTS:-"8000 8001 8002"}; W=${WORKERS:-5}
SUITE=libero_goal; TASKS="1 2 4 6 8 9"; LO=${INIT_LO:-25}; HI=${INIT_HI:-50}; EXTRA=${EXTRA:-}
mkdir -p "$R"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$R/progress.log"; }
if [ "${WRT_FAKE_SUCCESS:-0}" = "1" ]; then log "REHEARSAL MODE (planted outcomes): results are not evidence"; fi

if [ ! -f "$R/registration.json" ]; then
  python3 - "$R" "$CFG" <<'PY'
import glob, hashlib, json, os, sys, time
R, cfg = sys.argv[1], sys.argv[2]
files = sorted(glob.glob("warrant_rt/*.py") + glob.glob("adapters/*.py") + ["scripts/run_campaign.py", "scripts/reablate.py",
               "scripts/make_label_packet.py", "scripts/verdicts_exp2.py", "scripts/precache_calibration.py",
               "scripts/serve_seeded.py", "scripts/exp2.sh", cfg, "PREREG_EXP2.md"])
h = hashlib.sha256()
for f in files:
    h.update(f.encode()); h.update(open(f, "rb").read())
fz = os.environ["WRT_FROZEN"]
rec = dict(registered=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), code_sha256=h.hexdigest(), files=files,
           frozen=fz, frozen_sha256=hashlib.sha256(open(fz, "rb").read()).hexdigest(), cfg=json.load(open(cfg)),
           prereg_sha256=hashlib.sha256(open("PREREG_EXP2.md", "rb").read()).hexdigest(),
           rehearsal=os.environ.get("WRT_FAKE_SUCCESS") == "1")
json.dump(rec, open(os.path.join(R, "registration.json"), "w"), indent=1)
print("registered", rec["registered"], rec["code_sha256"][:16])
PY
  log "registered $(python3 -c "import json; print(json.load(open('$R/registration.json'))['code_sha256'][:16])")"
fi

camp() {  # arm seed outdir workers
  local arm=$1 seed=$2 out=$3 w=$4
  if [ -f "$out/campaign.json" ]; then log "skip $out (done)"; return 0; fi
  python scripts/run_campaign.py --env libero --suite $SUITE --task-ids $TASKS --arm "$arm" --seed "$seed" --workers "$w" \
      --ports $PORTS --max-envs 3 --init-lo "$LO" --init-hi "$HI" --cfg "$CFG" --out "$out" $EXTRA > "$out.log" 2>&1
  log "$out exit $?"
}
NC=$(python3 -c "import json; print(json.load(open('$CFG'))['n_calib'])")
python scripts/precache_calibration.py --suite $SUITE --task-ids $TASKS --n "$NC" --init-lo "$LO" --init-hi "$HI" \
    --workers $((3 * W)) --ports $PORTS --max-envs 3 --video-dir "$R/calibration_videos" \
    $(echo $EXTRA | grep -o -- "--max-steps [0-9]*") > "$R/precache.log" 2>&1
log "calibration precached exit $?"
camp random 201 "$R/rnd_s201" "$W" & camp random 202 "$R/rnd_s202" "$W" & camp surrogate 201 "$R/sur_s201" "$W" & wait
ALL="$R/rnd_s201 $R/rnd_s202 $R/sur_s201"
if [ ! -f "$R/reablate.json" ]; then
  python scripts/reablate.py --env libero --suite $SUITE --task-ids $TASKS --workers $((3 * W)) --ports $PORTS --max-envs 3 \
      --campaigns $ALL --n "${REABLATE_N:-20}" --seed-offset 50000 --out "$R/reablate.json" ${REABLATE_EXTRA:-} \
      > "$R/reablate.log" 2>&1
  log "reablate exit $?"
fi
python scripts/make_label_packet.py --campaigns $ALL --n "${LABEL_N:-40}" --out "$R/labels" > "$R/labels.log" 2>&1
log "labels exit $?"
python scripts/verdicts_exp2.py --campaigns $ALL --reablate "$R/reablate.json" --out "$R/verdicts.json" > "$R/verdicts.log" 2>&1
log "verdicts exit $? DONE"
