"""Launch an individual Python experiment or policy server with portable paths.

Historical shell chains remain frozen. This launcher does not run those chains,
bypass their hash gates, or download omitted data. Use --out runs/... for new runs.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENTS = {"sim": "sim-venv", "smolvla": "lerobot-venv", "pi05": "openpi-venv"}


def prepare(args):
    home = args.wrt_home.expanduser().resolve()
    script = (ROOT / args.script).resolve()
    if script.parent != ROOT / "scripts" or script.suffix != ".py" or not script.is_file():
        raise ValueError("Choose an existing Python script directly inside scripts/.")
    executable = args.python.expanduser().absolute() if args.python else home / ENVIRONMENTS[args.environment] / "bin/python"
    env = os.environ.copy()
    env.update(WRT_FROZEN=str(ROOT / "frozen_exp2.json"), OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    env.setdefault("MUJOCO_GL", "cgl" if sys.platform == "darwin" else "egl")
    env.setdefault("LIBERO_CONFIG_PATH", str(Path.home() / ".libero"))
    env["PYTHONPATH"] = os.pathsep.join(map(str, [ROOT, home / "openpi/packages/openpi-client/src", home / "openpi/third_party/libero"]))
    if args.policy == "smolvla":
        env.update(WRT_RESIZE="256", WRT_POLICY_ID="smolvla_libero@flip")
    else:
        env.pop("WRT_RESIZE", None)
        env["WRT_POLICY_ID"] = "pi05_libero"
    command = [str(executable), str(script)] + args.script_args
    if args.environment == "pi05" and script.name.startswith("serve_") and not any(x == "--dir" or x.startswith("--dir=") for x in args.script_args):
        command += ["--dir", str(home / "pi05_libero_pytorch")]
    return command, env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", choices=ENVIRONMENTS, default="sim")
    parser.add_argument("--policy", choices=("smolvla", "pi05"), default="smolvla")
    parser.add_argument("--wrt-home", type=Path, default=Path(os.environ.get("WRT_HOME", "~/wrt")))
    parser.add_argument("--python", type=Path, help="Override the selected environment's interpreter")
    parser.add_argument("--dry-run", action="store_true", help="Print command without starting a process")
    parser.add_argument("script", help="Repository-relative Python path, e.g. scripts/try_episode.py")
    parser.add_argument("script_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        command, env = prepare(args)
    except ValueError as error:
        parser.error(str(error))
    if args.dry_run:
        print(json.dumps(dict(command=command, cwd=str(ROOT), environment={key: env[key] for key in ("WRT_FROZEN", "WRT_POLICY_ID", "PYTHONPATH", "MUJOCO_GL")}, resize=env.get("WRT_RESIZE")), indent=2))
        return 0
    if not Path(command[0]).is_file():
        parser.error(f"Missing interpreter {command[0]}; see docs/SETUP.md or supply --python.")
    return subprocess.call(command, cwd=str(ROOT), env=env)


if __name__ == "__main__":
    sys.exit(main())
