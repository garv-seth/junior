#!/bin/bash
# Checks every change must pass. Usage: app/tools/check.sh [base-ref]   (default: main)
# 1) no protected path touched (vs base)   2) python compiles   3) JS parses   4) no secrets added
set -u
cd "$(dirname "$0")/../.."
BASE="${1:-main}"; FAIL=0
changed=$(git diff --name-only "$BASE"...HEAD 2>/dev/null; git diff --name-only; git diff --name-only --cached)
while read -r p; do
  [[ -z "$p" || "$p" == \#* ]] && continue
  if echo "$changed" | grep -q "^$p"; then echo "PROTECTED: $p was changed"; FAIL=1; fi
done < app/tools/protected-paths.txt
PY=$(ls .venv/bin/python 2>/dev/null || command -v python3)
for f in app/*.py app/features/*.py app/tools/*.py evals/*.py app/jr-*; do
  [ -f "$f" ] || continue
  [[ "$f" == *.py ]] || head -1 "$f" | grep -q python || continue
  "$PY" -m py_compile "$f" 2>/dev/null || { echo "PYTHON: $f does not compile"; FAIL=1; }
done
if command -v node >/dev/null; then
  for f in app/static/*.js; do node --check "$f" 2>/dev/null || { echo "JS: $f does not parse"; FAIL=1; }; done
fi
bash -n install.sh || { echo "SHELL: install.sh does not parse"; FAIL=1; }
if git diff "$BASE"...HEAD 2>/dev/null | grep -E '^\+' | grep -qE 'BEGIN [A-Z ]*PRIVATE KEY|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|xox[bp]-'; then
  echo "SECRET: a key or token was added"; FAIL=1; fi
[ $FAIL = 0 ] && echo "ALL CHECKS PASSED"; exit $FAIL
