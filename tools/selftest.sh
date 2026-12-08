#!/usr/bin/env bash
# Quick checks that need no simulator, GPU or policy server (about 30 s on an M-series Mac).
#   1. every recorded frozen hash still matches (tools/verify_frozen.py)
#   2. every Python file compiles
#   3. experiment-3 probe logic against planted truths (scripts/stub_test_exp3.py)
#   4. search + cause attribution on the CPU stand-in with planted mechanisms, one seed (scripts/validate_standin.py)
# Run from the repository root inside the sim environment:   source env/mac.sh && bash tools/selftest.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python}
TMP=$(mktemp -d); trap 'rm -rf "$TMP" results/exp3_stub' EXIT

echo "== 1. frozen hashes";            $PY tools/verify_frozen.py | tail -1
echo "== 2. compile";                  $PY - <<'EOF'
import pathlib
files = [p for d in ("warrant_rt", "adapters", "scripts", "tools") for p in pathlib.Path(d).glob("*.py")]
for p in files:
    compile(p.read_text(encoding="utf-8"), str(p), "exec")
print(f"{len(files)} files compile")
EOF
echo "== 3. experiment-3 stub test";   $PY -B scripts/stub_test_exp3.py > "$TMP/stub.out" && grep -E "OK" "$TMP/stub.out"
echo "== 4. stand-in validation";      $PY -B scripts/validate_standin.py "$TMP/standin.json" 1 | tail -4
echo "selftest passed"
