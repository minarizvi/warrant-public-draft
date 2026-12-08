"""Frozen calibration (Amendment 1): perturbation ranges and framework thresholds fixed at the end of Phase 1.

Read from the JSON file named by the environment variable WRT_FROZEN, if set:
  {"ranges": {"param": [lo, hi], ...}, "thresholds": {"reach": 0.05, ...}}
Unset means the development defaults in the code. Every campaign records the file's path and sha256 in its meta.
"""
import hashlib
import json
import os


def path():
    return os.environ.get("WRT_FROZEN") or None


def load():
    p = path()
    return json.load(open(p)) if p else {}


def sha256():
    p = path()
    return hashlib.sha256(open(p, "rb").read()).hexdigest() if p else None
