#!/usr/bin/env bash
# The checks that need no Docker, no database and no network: run before a push.
# Works in Git Bash on Windows. It says at the end what it did NOT run.
set -uo pipefail
cd "$(dirname "$0")/.."
# The backend virtualenv when there is one (Windows or Linux layout), else python.
ROOT="$(pwd)"
if [ -x "$ROOT/backend/.venv/Scripts/python.exe" ]; then PY="$ROOT/backend/.venv/Scripts/python.exe"
elif [ -x "$ROOT/backend/.venv/bin/python" ]; then PY="$ROOT/backend/.venv/bin/python"
else PY="${PYTHON:-python}"; fi
PATH="$(dirname "$PY"):$PATH"
failed=0
step() { printf '\n== %s\n' "$1"; shift; "$@" || { echo "FAILED: $*"; failed=1; }; }

step "ruff (E9, F)" bash -c "cd backend && ruff check ."
step "mypy --strict" bash -c "cd backend && $PY -m mypy"
step "no import cycles" bash -c "cd backend && $PY scripts/check-import-cycles.py"
step "no dead code" bash -c "cd backend && $PY scripts/check-dead-code.py"
step "eslint" bash -c "cd frontend && npm run lint --silent"
step "tests that need no database" bash -c "cd backend && $PY -m pytest -q --no-header -p no:cacheprovider \
  tests/test_release_scripts.py tests/test_shard_tests.py tests/test_ci_structure.py \
  tests/test_workflow_actions_pinned.py tests/test_old_pipeline_manual_only.py \
  tests/test_foundation_terraform.py tests/test_no_meta_commentary.py tests/test_banned_words_lint.py"

cat <<'NOTE'

NOT RUN here (CI runs them): the database suite (./scripts/test.sh), the harness,
the golden journey, the frontend unit tests and build, image builds, Terraform
validate, CodeQL and Trivy.
NOTE
exit "$failed"
