"""Focused regression checks for public-release tooling (standard library only)."""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / (name + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class ReleaseTests(unittest.TestCase):
    def test_stub_failure_is_fatal_and_existing_outputs_survive(self):
        with tempfile.TemporaryDirectory(prefix="warrant test ") as tmp:
            root = Path(tmp)
            (root / "tools").mkdir()
            (root / "scripts").mkdir()
            (root / "results/exp3_stub").mkdir(parents=True)
            marker = root / "results/exp3_stub/keep.txt"
            marker.write_text("existing output")
            shutil.copy(ROOT / "tools/selftest.sh", root / "tools/selftest.sh")
            wrapper = root / "python wrapper"
            wrapper.write_text('#!/usr/bin/env bash\n'
                               'if [ "$1" = "-c" ]; then printf "%s\\n" "$0"; exit 0; fi\n'
                               'case "$*" in *stub_test_exp3.py*) echo injected-failure >&2; exit 42;; esac\n'
                               'cat >/dev/null\nexit 0\n')
            wrapper.chmod(0o755)
            result = subprocess.run(["bash", str(root / "tools/selftest.sh")],
                                    env=dict(os.environ, PY=str(wrapper)), capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("injected-failure", result.stderr)
            self.assertNotIn("selftest passed", result.stdout)
            self.assertNotIn("stand-in machinery", result.stdout)
            self.assertEqual(marker.read_text(), "existing output")

    def test_language_counts_and_corrupted_score(self):
        reproduce = module("reproduce_language")
        self.assertEqual([(r["k"], r["n"]) for r in reproduce.reproduce()],
                         [(67, 72), (69, 72), (69, 72), (54, 72), (4, 72), (6, 72), (171, 180)])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            destination = root / "results/mac/lang_pi05"
            destination.mkdir(parents=True)
            shutil.copy(ROOT / "results/mac/lang_pi05/rows.jsonl", destination / "rows.jsonl")
            score = json.loads((ROOT / "results/mac/lang_pi05/score.json").read_text())
            score["success"]["L0"]["k"] = 0
            (destination / "score.json").write_text(json.dumps(score))
            with self.assertRaisesRegex(ValueError, "disagree"):
                reproduce.reproduce(root)

    def test_portable_paths_and_policy_configuration(self):
        launcher = module("run_public")
        args = argparse.Namespace(wrt_home=Path("/tmp/warrant dependencies"), python=None,
                                  environment="pi05", policy="pi05",
                                  script="scripts/serve_basis_torch_blind.py", script_args=["--port", "8000"])
        with patch.dict(os.environ, {"WRT_RESIZE": "256", "WRT_FROZEN": "/obsolete/file"}):
            command, env = launcher.prepare(args)
        self.assertEqual(command[0], str(args.wrt_home.resolve() / "openpi-venv/bin/python"))
        self.assertEqual(command[-2:], ["--dir", str(args.wrt_home.resolve() / "pi05_libero_pytorch")])
        self.assertNotIn("WRT_RESIZE", env)
        self.assertEqual(env["WRT_FROZEN"], str(ROOT / "frozen_exp2.json"))
        args.environment = "sim"
        args.policy = "smolvla"
        args.script = "scripts/try_episode.py"
        args.script_args = []
        command, env = launcher.prepare(args)
        self.assertEqual(env["WRT_RESIZE"], "256")
        self.assertNotIn("--dir", command)
        args.script = "scripts/shield4_mac.sh"
        with self.assertRaises(ValueError):
            launcher.prepare(args)

    def test_unregistered_frozen_prefix_change_fails(self):
        verifier = module("verify_frozen")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "results/example"
            directory.mkdir(parents=True)
            frozen = directory / "PREREG_EXAMPLE_frozen.md"
            frozen.write_text("Frozen prediction.\n")
            digest = hashlib.sha256(frozen.read_bytes()).hexdigest()
            (directory / "frozen_sha256.txt").write_text(digest + "  results/example/PREREG_EXAMPLE_frozen.md\n")
            current = root / "PREREG_EXAMPLE.md"
            current.write_text("Frozen prediction.\nAppended result.\n")
            with patch.object(verifier, "ROOT", str(root)), patch.object(sys, "argv", ["verify_frozen.py"]):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(verifier.main(), 0)
                current.write_text("Changed prediction.\n")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(verifier.main(), 1)

    def test_declared_edition_preserves_hash_checks(self):
        verifier = module("verify_frozen")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "results/example"
            directory.mkdir(parents=True)
            name = "PREREG_EXAMPLE.md"
            frozen = directory / "PREREG_EXAMPLE_frozen.md"
            frozen.write_text("Frozen prediction.\n")
            digest = hashlib.sha256(frozen.read_bytes()).hexdigest()
            original = "Frozen prediction.\nAppended result.\n"
            original_digest = hashlib.sha256(original.encode()).hexdigest()
            (directory / "frozen_sha256.txt").write_text(digest + "  " + name + "\n")
            (directory / "results_sha256.txt").write_text(original_digest + "  " + name + "\n")
            current = root / name
            current.write_text("Edited reading copy.\n")
            current_bytes = current.read_bytes()
            manifest = {"files": {name: {
                "current_sha256": hashlib.sha256(current_bytes).hexdigest(),
                "original_sha256": original_digest,
                "frozen_path": frozen.relative_to(root).as_posix(),
                "frozen_sha256": digest,
            }}}
            (root / "PUBLIC_DOC_EDITS.json").write_text(json.dumps(manifest))
            with patch.object(verifier, "ROOT", str(root)), patch.object(sys, "argv", ["verify_frozen.py"]):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(verifier.main(), 0)
                self.assertIn("1 edited", output.getvalue())
                current.write_text("Undeclared change.\n")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(verifier.main(), 1)
                current.write_bytes(current_bytes)
                frozen.write_text("Altered frozen prediction.\n")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(verifier.main(), 1)


if __name__ == "__main__":
    unittest.main()
