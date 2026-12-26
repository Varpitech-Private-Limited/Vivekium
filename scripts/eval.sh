#!/usr/bin/env bash
#
# Grade-quality evaluation (docs/operations/EVALUATION.md).
#
#   ./scripts/eval.sh                 offline: dataset load, metrics self-test, gate with fakes
#   ./scripts/eval.sh --live          also a live run under a USD cap (default 10)
#   ./scripts/eval.sh --live --cap 3 --tier terra --limit 20
#
# Offline needs no key, no network and no database. Live needs the grader and
# price wiring (EVAL_LIVE_GRADER, EVAL_LIVE_PRICES, or --grader and --prices)
# and refuses with a message without it. Every argument after the ones read
# here is passed to `app.scripts.eval_live`. Every step runs; the exit code is
# non-zero when any step failed.
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}/backend"
PYTHON="${PYTHON:-python}"

LIVE=0
CAP="${EVAL_LIVE_USD_CAP:-10}"
PASS_THROUGH=()
while [ $# -gt 0 ]; do
  case "$1" in
    --live) LIVE=1 ;;
    --cap) CAP="$2"; shift ;;
    --cap=*) CAP="${1#*=}" ;;
    *) PASS_THROUGH+=("$1") ;;
  esac
  shift
done

FAILED=()
step() {
  local name="$1"; shift
  echo "== ${name}"
  if ! "$@"; then FAILED+=("${name}"); fi
}

step "dataset load and reproducibility" "${PYTHON}" -m app.evaluation.synthetic --check
step "metrics self-test" "${PYTHON}" -m pytest -q -p no:cacheprovider \
  tests/test_eval_synthetic_sets.py tests/test_eval_ordinal_metrics.py tests/test_eval_grader_gate.py
step "gate with fakes" "${PYTHON}" -m app.scripts.eval_gate --fake
if [ "${LIVE}" = 1 ]; then
  step "live run (cap USD ${CAP})" "${PYTHON}" -m app.scripts.eval_live --cap "${CAP}" ${PASS_THROUGH[@]+"${PASS_THROUGH[@]}"}
fi

if [ ${#FAILED[@]} -gt 0 ]; then
  echo "failed: ${FAILED[*]}"
  exit 1
fi
echo "all evaluation steps passed"
