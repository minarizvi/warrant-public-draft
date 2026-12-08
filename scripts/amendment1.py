"""Write Amendment 1 (PREREG Phase 1, step 4) from what is on disk, before Phase 2 starts: the frozen settings and
their sha256, the code sha256, the hardware, and the development check. Appends to PREREG.md and writes
results/amendment1.json. Refuses if the frozen file or the development check is missing.

  python scripts/amendment1.py --dev results/dev/check_s1 --hardware "1x H100 80 GB, 20 vCPU, 3 policy servers"
"""
import argparse
import glob
import hashlib
import json
import os
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = ["warrant_rt/*.py", "adapters/*.py", "scripts/verdicts.py", "scripts/reablate.py", "scripts/make_label_packet.py",
        "scripts/run_campaign.py", "scripts/phase2.sh", "scripts/serve_seeded.py", "scripts/registered_cfg.json"]


def sha(paths):
    h = hashlib.sha256()
    for p in paths:
        h.update(p.encode()); h.update(open(os.path.join(HERE, p), "rb").read())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", required=True, help="development check campaign dir")
    ap.add_argument("--hardware", required=True)
    ap.add_argument("--smoke", default="results/smoke.json")
    ap.add_argument("--servers", default="results/servers.json")
    a = ap.parse_args()
    fz = os.environ.get("WRT_FROZEN")
    assert fz and os.path.exists(fz), "WRT_FROZEN not set"
    c = json.load(open(os.path.join(a.dev, "campaign.json")))
    files = sorted(set(os.path.relpath(p, HERE) for g in CODE for p in glob.glob(os.path.join(HERE, g))))
    frozen = json.load(open(fz))
    sm = json.load(open(a.smoke)) if os.path.exists(a.smoke) else {}
    sv = json.load(open(a.servers)) if os.path.exists(a.servers) else {}
    s = c["summary"]
    rec = dict(written=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), frozen_path=fz,
               frozen_sha256=hashlib.sha256(open(fz, "rb").read()).hexdigest(), code_sha256=sha(files), files=files,
               hardware=a.hardware, smoke_pass=sm.get("PASS"), servers_pass=sv.get("PASS"),
               dev=dict(dir=a.dev, cost=s.get("total_cost"), crashed=s.get("crashed"), invalid=s.get("invalid_scenes"),
                        found=s.get("failures_found"), reproducible=s.get("reproducible"), attributed=s.get("attributed"),
                        families=s.get("families"), wall_s=c["meta"].get("wall_s"), cache=c["meta"].get("cache")),
               thresholds={k: frozen["thresholds"][k] for k in ("reach", "stall_speed", "fall_speed")})
    json.dump(rec, open(os.path.join(HERE, "results/amendment1.json"), "w"), indent=1)
    d = rec["dev"]
    txt = f"""

## Amendment 1 (written {rec['written']}, before any Phase 2 episode)

- **Frozen settings:** `{os.path.basename(fz)}`, sha256 `{rec['frozen_sha256']}`. Ranges are the development
  defaults (no group failed more than 60% alone). Thresholds: reach {rec['thresholds']['reach']} m, stall_speed
  {rec['thresholds']['stall_speed']}, fall_speed {rec['thresholds']['fall_speed']} m/s.
- **Code:** sha256 `{rec['code_sha256']}` over {len(files)} files (listed in `results/amendment1.json`). No change
  after this point except logged bug fixes, with the affected runs re-run in full (R1).
- **Hardware (deviation):** {a.hardware}, instead of the registered L40S with five workers. Episodes are
  deterministic given (scenario, task, initial state, seed), so hardware and concurrency change cost, not results.
- **Phase 0 on the final code:** smoke {'PASS' if rec['smoke_pass'] else 'NOT PASSED'}; policy servers agree:
  {'PASS' if rec['servers_pass'] else 'NOT CHECKED' if rec['servers_pass'] is None else 'FAIL'}.
- **Development check (deviation: reduced size).** The two full development campaigns were stopped part-way on 2 Nov
  (they found changes 8 and 9, then the GPU session ended). In their place, one reduced surrogate campaign on
  initial states 0-24 ran the whole pipeline: {d['cost']} episodes, {d['crashed']} crashes, {d['invalid']} invalid
  scenes, {d['found']} failures found, {d['reproducible']} reproducible, {d['attributed']} attributed, families
  {d['families']}, {d['wall_s']} s.
- **Episode cache.** Phase 2 reads back any episode already run (the shared nominal calibration, and the equal-cost
  arm's first 350 episodes). Cost accounting counts every episode a campaign uses, cached or not.
"""
    open(os.path.join(HERE, "PREREG.md"), "a").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
