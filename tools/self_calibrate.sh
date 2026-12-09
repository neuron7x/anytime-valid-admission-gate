#!/bin/sh
# The gate measures its own unit tests. Mutants of the statistical and identity core are the canaries,
# the unit tests of that core are the verifier, and every mutant the tests accept is a survivor to explain.
# Usage: tools/self_calibrate.sh [output-directory]      N=<canaries> to change the default of 150
set -eu
out=${1:-evidence/self}
work=$(mktemp -d)
mkdir -p "$work/core/avag" "$work/suite" "$out"
cp avag/__init__.py avag/canon.py avag/stats.py avag/mutate.py avag/ledger.py "$work/core/avag/"
cp tests/test_canon.py tests/test_stats.py tests/test_mutate.py tests/test_ledger.py "$work/suite/"
set -- --suite "$work/suite" --cmd "sh -c 'cd {sample} && python3 -m unittest discover -f -s {suite}'" \
  --timeout 60 --repeats 1
gate() { python3 -m avag --home "$work/home" "$@"; }
gate policy "$@" --generator self --basis canary --min-precision 0.5
gate check "$@" --generator self "$work/core"
gate calibrate "$@" --n "${N:-150}"
gate status "$@" --generator self
cp "$work/home/ledger.jsonl" "$out/ledger.jsonl"
python3 tools/survivors.py "$work/home" > "$out/survivors.txt"
echo "ledger and survivors written to $out; the accepted mutants themselves are in $work/home/objects"
