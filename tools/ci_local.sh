#!/bin/sh
# Every CI job that can run on this machine, in CI's order, with a verdict table. CodeQL runs only on GitHub.
# Usage: tools/ci_local.sh [--fast]      --fast skips the safeguard harness (about 10 minutes)
set -u
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
log=$(mktemp -d); fails=0; rows=""
job() {  # job <name> <command...>
  name=$1; shift; start=$(date +%s)
  printf '\033[2m  running %-12s\033[0m\r' "$name"
  if "$@" > "$log/$name.txt" 2>&1; then mark="\033[32m✓ pass\033[0m"; else mark="\033[31m✗ FAIL\033[0m"; fails=$((fails + 1)); fi
  rows="$rows$(printf '  %-12s %b  %5ss   %s' "$name" "$mark" $(( $(date +%s) - start )) "$(tail -1 "$log/$name.txt" | cut -c1-70)")\n"
}
demo() { out=$(sh examples/claims/demo.sh 2>&1) && echo "$out" | grep -q "^FALSIFIED 40 wrong in 80 of 80 released" \
  && echo "$out" | grep "^OK [0-9]* records"; }
if command -v ruff > /dev/null; then job lint ruff check .; else rows="$rows  lint         \033[33m- skip\033[0m          pip install ruff==0.16.9\n"; fails=$((fails + 1)); fi
job test python3 -m unittest discover -s tests
[ "${1:-}" = --fast ] || job safeguards python3 tools/mutants.py
job package demo
evidence() { python3 tools/check_evidence.py && python3 -m unittest discover -s experiments/selection_pressure -p 'test_*.py'; }
job evidence evidence
printf '\n\033[1m  avag local CI\033[0m\n%b\n' "$rows"
[ $fails -eq 0 ] && printf '  \033[32mall gates green\033[0m\n' || printf '  \033[31m%s gate(s) not green\033[0m; logs in %s\n' $fails "$log"
exit $fails
