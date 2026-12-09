#!/usr/bin/env bash
# Lightweight machinery checks; no simulator, GPU or policy server required.
# Install env/requirements-selftest.txt, then: PY=.venv/bin/python bash tools/selftest.sh
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
PY=${PY:-python3}
PY=$("$PY" -c 'import sys; print(sys.executable)')
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "== 1. frozen hashes and public reading copies"
"$PY" tools/verify_frozen.py
echo "== 2. compile"
"$PY" - <<'PY'
import pathlib
files = [p for d in ("warrant_rt", "adapters", "scripts", "tools") for p in pathlib.Path(d).glob("*.py")]
for p in files:
    compile(p.read_text(encoding="utf-8"), str(p), "exec")
print(f"{len(files)} files compile")
PY
echo "== 3. experiment-3 stub test"
# Isolate the historical stub's output instead of deleting a reader's results.
mkdir "$TMP/stub"
ln -s "$ROOT/scripts" "$TMP/stub/scripts"
if ! (cd "$TMP/stub"; WRT_FROZEN="$ROOT/frozen_exp2.json" "$PY" -B "$ROOT/scripts/stub_test_exp3.py") > "$TMP/stub.out" 2>&1; then
    cat "$TMP/stub.out" >&2
    exit 1
fi
cat "$TMP/stub.out"
echo "== 4. stand-in machinery smoke run"
"$PY" -B scripts/validate_standin.py "$TMP/standin.json" 1 > "$TMP/standin.out"
echo "stand-in run completed (diagnostic metrics are not acceptance thresholds)"
echo "== 5. reproduce included language counts"
"$PY" tools/reproduce_language.py
echo "selftest passed"
