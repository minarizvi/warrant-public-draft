"""Check every recorded SHA-256 hash in the results against the files in this repository.

Each pre-registered test froze its pre-registration and scripts before running, and wrote the hashes to
`*sha256*.txt` files beside its results (and, for some tests, hashed its result files too). This script re-computes
every hash it can and reports, per hash file:

  ok          file present and identical to what was frozen
  appended    a pre-registration that grew after freezing (dated results added below the frozen text); its frozen
              copy in results/ is checked, and the frozen text must still be the start of the current document
  superseded  an earlier hash of a file that was re-frozen later in the same hash file (development phases re-hash
              after a dated note); only the latest entry for each file counts
  unverifiable  a pre-registration that has changed since this hash was taken and of which no copy of that version
              was kept, so the frozen text cannot be separated from what was added later (see docs/INTEGRITY.md)
  redacted    a log or data file whose only change is the redaction listed in REDACTIONS.tsv (the machine's home-folder
              path); its hash before redaction equals the frozen hash, and its current hash equals the recorded one
  edited      a declared public reading edition; current and preserved frozen-copy hashes match PUBLIC_DOC_EDITS.json,
              and the historical hash matches its frozen or recorded pre-edit version
  CHANGED     code or data present but different: edited after it was frozen. Look for a dated note explaining it
  absent      file not in this repository (videos, large rows files and trace caches live in the data archive)

Paths in a hash file are resolved relative to the repository root first, then to the hash file's own folder.

Usage:  python tools/verify_frozen.py            (from the repository root; exit code 1 if anything CHANGED)
        python tools/verify_frozen.py --verbose  (also list each file)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def entries(hash_file: str):
    with open(hash_file) as fh:
        for line in fh:
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and len(parts[0]) == 64:
                yield parts[0], parts[1].lstrip("*")


def resolve(name: str, hash_file: str):
    for base in (ROOT, os.path.dirname(hash_file)):
        p = os.path.join(base, name)
        if os.path.isfile(p):
            return p
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    hash_files = []
    for d, dirs, files in os.walk(os.path.join(ROOT, "results")):
        dirs.sort()
        hash_files += [os.path.join(d, f) for f in sorted(files) if "sha256" in f and f.endswith(".txt")]

    redactions = {}
    manifest = os.path.join(ROOT, "REDACTIONS.tsv")
    if os.path.isfile(manifest):
        with open(manifest) as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if len(parts) == 4 and len(parts[1]) == 64:
                    redactions[os.path.normpath(os.path.join(ROOT, parts[0]))] = (parts[1], parts[2])

    frozen_copies = {}
    for d, _, files in os.walk(os.path.join(ROOT, "results")):
        for f in files:
            if f.startswith("PREREG_") and f.endswith("_frozen.md"):
                frozen_copies[f.replace("_frozen.md", ".md")] = os.path.join(d, f)

    changed = 0
    edition_path = os.path.join(ROOT, "PUBLIC_DOC_EDITS.json")
    editions = {}
    if os.path.isfile(edition_path):
        with open(edition_path, encoding="utf-8") as fh:
            editions = json.load(fh)["files"]

    def registered_edition(path, copy, digest):
        edition = editions.get(os.path.relpath(path, ROOT))
        if not edition or sha256(path) != edition["current_sha256"]:
            return False
        if copy:
            if (edition.get("frozen_path") != os.path.relpath(copy, ROOT)
                    or edition.get("frozen_sha256") != sha256(copy)):
                return False
        elif edition.get("frozen_path"):
            return False
        return digest in (edition.get("frozen_sha256"), edition.get("original_sha256"),
                          edition.get("pre_prose_edit_sha256"))

    for hf in hash_files:
        rows = list(entries(hf))
        last = {name: i for i, (_, name) in enumerate(rows)}
        counts = {k: 0 for k in ("ok", "appended", "edited", "superseded", "redacted", "unverifiable", "CHANGED", "absent")}
        lines = []
        for i, (digest, name) in enumerate(rows):
            p = resolve(name, hf)
            if p is None:
                status = "absent"
            elif sha256(p) == digest:
                status = "ok"
            elif redactions.get(os.path.normpath(p)) == (digest, sha256(p)):
                status = "redacted"
            elif last[name] != i:
                status = "superseded"
            else:
                status = "CHANGED"
                if os.path.basename(name).startswith("PREREG_"):
                    status = "unverifiable"
                    copy = frozen_copies.get(os.path.basename(name))
                    if registered_edition(p, copy, digest):
                        status = "edited"
                    elif copy and sha256(copy) == digest:
                        with open(copy, encoding="utf-8") as a, open(p, encoding="utf-8") as b:
                            status = "appended" if b.read().startswith(a.read()) else "CHANGED"
            counts[status] += 1
            if args.verbose or status in ("CHANGED", "unverifiable"):
                lines.append(f"    {status:10s} {name}")
        changed += counts["CHANGED"]
        rel = os.path.relpath(hf, ROOT)
        print(rel + ": " + ", ".join(f"{v} {k}" for k, v in counts.items() if v))
        for line in lines:
            print(line)
    print(f"\n{len(hash_files)} hash files checked; {changed} file(s) changed since freezing.")
    # Reading editions are a separate check: never present them as frozen originals.
    edition_errors = 0
    for name, edition in sorted(editions.items()):
        path = os.path.join(ROOT, name)
        valid = os.path.isfile(path) and sha256(path) == edition["current_sha256"]
        if edition.get("frozen_path"):
            frozen_path = os.path.join(ROOT, edition["frozen_path"])
            valid = valid and os.path.isfile(frozen_path) and sha256(frozen_path) == edition["frozen_sha256"]
        print(f"    {'public-edition' if valid else 'CHANGED':14s} {name}")
        edition_errors += not valid
    prefix_errors = 0
    for name, copy in sorted(frozen_copies.items()):
        path = os.path.join(ROOT, name)
        if name in editions:
            valid = (os.path.normpath(os.path.join(ROOT, editions[name].get("frozen_path", ""))) == os.path.normpath(copy))
        else:
            valid = os.path.isfile(path)
            if valid:
                with open(path, "rb") as current, open(copy, "rb") as frozen:
                    valid = current.read().startswith(frozen.read())
        prefix_errors += not valid
        if not valid:
            print(f"    CHANGED        {name}: frozen prefix differs without a registered reading edition")
    print(f"{len(frozen_copies)} frozen/current pairs checked; {edition_errors + prefix_errors} reading-edition error(s).")
    changed += edition_errors + prefix_errors
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
