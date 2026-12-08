#!/usr/bin/env bash
# Experiment 3 (PREREG_EXP3.md): mechanism probes on pi0.5-LIBERO, all on LIBERO-Goal with the experiment 2
# campaigns' failures. One command on a GPU droplet with the policy servers up (setup_droplet.sh SERVERS=3):
#   bash scripts/exp3.sh                (knobs: PORTS, WORKERS, R, K, FROM/UNTIL to run a subset of steps A-D)
# Steps: 0 registration + smoke (2 failures through both probes)  A re-plan interval x latency budget (1, 5, 10)
#        B point of no return   C hesitation   D second policy latency budget (only if POLICY2_PORTS is set)
set -uo pipefail
cd "$HOME/warrant-rt"; source env.sh
export WRT_FROZEN="$HOME/warrant-rt/frozen_exp2.json" WRT_CACHE=${EXP3_CACHE:-$HOME/warrant-rt/results/cache3} WRT_POLICY_ID=${WRT_POLICY_ID:-pi05_libero@serve_seeded}
R=${R:-results/exp3}; PORTS=${PORTS:-"8000 8001 8002"}; W=${WORKERS:-15}; K=${K:-8}
E2=${E2:-results/exp2}; CAMPS="$E2/rnd_s201 $E2/rnd_s202 $E2/sur_s201"
SUITE=libero_goal; TASKS="1 2 4 6 8 9"; DEV_INITS="0 2 4 6 8 10 12 14 16 18 20 22"
FROM=${FROM:-0}; UNTIL=${UNTIL:-9}
mkdir -p "$R"; log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$R/progress.log"; }
step() { [ "$1" -ge "$FROM" ] && [ "$1" -le "$UNTIL" ]; }

if step 0; then
  if [ ! -f "$R/registration.json" ]; then
    python3 - "$R" <<'PY'
import glob, hashlib, json, os, sys, time
R = sys.argv[1]
files = sorted(glob.glob("warrant_rt/*.py") + glob.glob("adapters/*.py") + ["scripts/latency_budget.py", "scripts/ponr.py", "scripts/hesitation.py",
               "scripts/serve_seeded.py", "scripts/exp3.sh", "PREREG_EXP3.md"])
h = hashlib.sha256()
for f in files: h.update(f.encode()); h.update(open(f, "rb").read())
fz = os.environ["WRT_FROZEN"]
json.dump(dict(registered=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), code_sha256=h.hexdigest(), files=files, frozen=fz,
               frozen_sha256=hashlib.sha256(open(fz, "rb").read()).hexdigest(), prereg_sha256=hashlib.sha256(open("PREREG_EXP3.md", "rb").read()).hexdigest(),
               rehearsal=os.environ.get("WRT_FAKE_SUCCESS") == "1"), open(os.path.join(R, "registration.json"), "w"), indent=1)
print("registered", h.hexdigest()[:16])
PY
    log "registered $(python3 -c "import json; print(json.load(open('$R/registration.json'))['code_sha256'][:16])")"
  fi
  python scripts/ponr.py --suite $SUITE --task-ids $TASKS --campaigns $CAMPS --ports $PORTS --workers 3 --n 2 --out "$R/smoke_ponr.json" > "$R/smoke.log" 2>&1 \
    && python scripts/hesitation.py --suite $SUITE --task-ids $TASKS --campaigns $CAMPS --ports $PORTS --workers 3 --n 2 --k 3 --out "$R/smoke_hes.json" >> "$R/smoke.log" 2>&1
  log "smoke exit $? (ponr: $(python3 -c "import json; print(json.load(open('$R/smoke_ponr.json'))['summary']['status'])" 2>/dev/null))"
fi
if step 1; then
  for RP in 1 5 10; do
    [ -f "$R/latency_replan$RP/latency.json" ] && { log "skip replan $RP (done)"; continue; }
    python scripts/latency_budget.py --suite $SUITE --task-ids $TASKS --inits $DEV_INITS --workers $W --ports $PORTS --replan $RP --out "$R/latency_replan$RP" > "$R/latency_replan$RP.log" 2>&1
    log "A replan $RP exit $? budget $(python3 -c "import json; print(json.load(open('$R/latency_replan$RP/latency.json'))['budget'])" 2>/dev/null)"
  done
fi
if step 2; then
  [ -f "$R/ponr.json" ] || python scripts/ponr.py --suite $SUITE --task-ids $TASKS --campaigns $CAMPS --ports $PORTS --workers $W --seeds ${PONR_SEEDS:-1} --out "$R/ponr.json" > "$R/ponr.log" 2>&1
  log "B ponr exit $? $(python3 -c "import json; s=json.load(open('$R/ponr.json'))['summary']; print(s['n_ok'], s['phase_at_lock'], s['frac_median'])" 2>/dev/null)"
fi
if step 3; then
  [ -f "$R/hesitation.json" ] || python scripts/hesitation.py --suite $SUITE --task-ids $TASKS --campaigns $CAMPS --ports $PORTS --workers $W --k $K --episode-timeout 900 --ponr "$R/ponr.json" --out "$R/hesitation.json" > "$R/hesitation.log" 2>&1
  log "C hesitation exit $? $(python3 -c "import json; print(json.load(open('$R/hesitation.json'))['summary'])" 2>/dev/null)"
fi
if step 4 && [ -n "${POLICY2_PORTS:-}" ]; then
  export WRT_POLICY_ID=${POLICY2_ID:-policy2} WRT_CACHE=$HOME/warrant-rt/results/cache3_p2
  for SU in libero_goal libero_spatial; do
    [ -f "$R/p2_latency_$SU/latency.json" ] || python scripts/latency_budget.py --suite $SU $([ $SU = libero_goal ] && echo "--task-ids $TASKS") --inits $DEV_INITS --workers $W --ports $POLICY2_PORTS --out "$R/p2_latency_$SU" > "$R/p2_latency_$SU.log" 2>&1
    log "D policy2 $SU exit $? budget $(python3 -c "import json; print(json.load(open('$R/p2_latency_$SU/latency.json'))['budget'])" 2>/dev/null)"
  done
fi
log "DONE"
