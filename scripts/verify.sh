#!/usr/bin/env bash
# Runs every local check that exists. Skips a check (and says so) when its inputs or tool are missing.
# Exit code is non-zero if any executed check fails. No network, no AWS, no cluster.
set -u
cd "$(dirname "$0")/.."
status=0
run() { echo "== $*"; "$@" || status=1; }
skip() { echo "-- skipped: $*"; }

# Use the project's virtual environment so ruff, pytest and kubernetes-validate are found.
if [ -d .venv/Scripts ]; then PATH="$PWD/.venv/Scripts:$PATH"; elif [ -d .venv/bin ]; then PATH="$PWD/.venv/bin:$PATH"; fi

# Find a Python that really runs (on Windows `python3` can be the Store stub that only prints a hint).
PY=""
for cand in python3 python "py -3"; do
  if $cand -c "import sys" >/dev/null 2>&1; then PY="$cand"; break; fi
done

# Plan coverage: every PRD requirement, test, goal, risk and evidence id is cited by a task (D-043).
if [ -f scripts/check_plan_coverage.py ] && [ -f plan.md ]; then
  if [ -n "$PY" ]; then run $PY -I scripts/check_plan_coverage.py; else skip "no working python for the plan coverage check"; fi
fi

if command -v ruff >/dev/null 2>&1; then
  run ruff check --exclude docs .
  run ruff format --check --exclude docs .
else skip "ruff not installed"; fi

if ls services/*/tests/*.py >/dev/null 2>&1 || ls tools/tests/*.py >/dev/null 2>&1; then
  if command -v pytest >/dev/null 2>&1; then run pytest -q; else skip "pytest not installed"; fi
else skip "no tests yet"; fi

# JavaScript syntax inside the two pages
if ls services/board/static/*.html >/dev/null 2>&1; then
  if command -v node >/dev/null 2>&1 && [ -n "$PY" ]; then
    for f in services/board/static/*.html; do
      $PY - "$f" <<'PY' || status=1
import re, subprocess, sys, tempfile
html = open(sys.argv[1], encoding="utf-8").read()
blocks = re.findall(r"<script[^>]*>(.*?)</script>", html, re.S)
if not blocks:
    print("no script block in", sys.argv[1]); sys.exit(1)
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as t:
    t.write("\n".join(blocks))
r = subprocess.run(["node", "--check", t.name])
print("node --check", sys.argv[1], "->", "ok" if r.returncode == 0 else "FAILED")
sys.exit(r.returncode)
PY
    done
  else skip "node or python not installed"; fi
else skip "pages not written yet"; fi

if ls infra/*.tf >/dev/null 2>&1; then
  if command -v terraform >/dev/null 2>&1; then
    run terraform -chdir=infra fmt -check
    if [ -d infra/.terraform ]; then run terraform -chdir=infra validate; else skip "terraform validate needs 'terraform init' first"; fi
  else skip "terraform not installed"; fi
fi

if ls k8s/*.yaml >/dev/null 2>&1; then
  if command -v kubernetes-validate >/dev/null 2>&1; then
    run kubernetes-validate --strict -k 1.31.0 k8s/*.yaml
    if grep -rnE "YOUR_DOCKERHUB_USER|REPLACE_WITH_" k8s/ >/dev/null 2>&1; then
      echo "note: placeholders still present in k8s/ (expected until deploy time, T-041)"
    fi
  else skip "kubernetes-validate not installed"; fi
fi

if command -v git >/dev/null 2>&1 && git rev-parse --git-dir >/dev/null 2>&1; then
  run bash scripts/check_secrets.sh
fi

if [ "$status" -eq 0 ]; then echo "verify: ALL EXECUTED CHECKS PASSED"; else echo "verify: FAILURES ABOVE"; fi
exit "$status"
