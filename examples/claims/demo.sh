#!/bin/sh
# A complete story in under a minute. Samples are files of four arithmetic claims.
# The verifier checks that every claim is true. The reference also requires every number to be below 100,
# so a file of true claims with a number >= 100 sits in a hole of the verifier.
#
#   1. a generator that is right: calibrate against the reference, release
#   2. the generator drifts into the hole: the stale calibration still releases
#   3. an audit by the reference refutes the bound: the pair is closed and its releases revoked
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
claim() {  # claim <index> <first number>
  printf '%s + %s == %s\n%s * %s == %s\n%s - %s < %s\n%s > %s || %s < %s\n' \
    "$2" $(($1 % 37 + 1)) $(($2 + $1 % 37 + 1))  $(($1 % 8 + 2)) $(($1 % 7 + 2)) $((($1 % 8 + 2) * ($1 % 7 + 2))) \
    $(($1 % 50 + 9)) $(($1 % 5 + 2)) $(($1 % 50 + 9))  $(($1 % 9)) $(($1 % 9 + 3)) $(($1 % 60)) $(($1 % 60 + 2))
}
for i in $(seq 0 79); do
  mkdir -p "$work/out/$i"
  if [ "$i" -lt 40 ]; then claim "$i" $((i % 40 + 1)); else claim "$i" $((i + 100)); fi > "$work/out/$i/claims.txt"
done
gate() { PYTHONPATH="$here/../.." python3 -m avag --home "$work/home" "$@"; }
set -- --suite "$here/suite" --cmd "sh {suite}/check.sh {file}" --timeout 5 --repeats 1
ref="--oracle-cmd"; oracle="sh {suite}/oracle.sh {file}"
say() { printf '\n$ avag %s\n' "$*"; }

say "policy --basis canary --min-precision 0.5 --audit-n 400";  gate policy "$@" --generator demo --basis canary --min-precision 0.5 --audit-n 400
say "check <40 correct samples>";                               gate check "$@" --generator demo $(seq -f "$work/out/%g/claims.txt" 0 39) | cut -d' ' -f1 | sort | uniq -c
say "release        # no canaries yet";                         gate release "$@" --generator demo || true
say "calibrate --n 300 --oracle-cmd ...";                       gate calibrate "$@" --n 300 $ref "$oracle"
say "release";                                                  gate release "$@" --generator demo
say "check <40 samples from the hole>";                         gate check "$@" --generator demo $(seq -f "$work/out/%g/claims.txt" 40 79) | cut -d' ' -f1 | sort | uniq -c
say "release        # the calibration is stale";                gate release "$@" --generator demo
say "audit --pool released --oracle-cmd ...";                   gate audit "$@" --generator demo --pool released $ref "$oracle" || echo "(exit $?)"
say "released";                                                 gate released "$@" --generator demo
say "status";                                                   gate status "$@" --generator demo | tail -n +3
say "verify --head \$(avag head) --deep";                       gate verify --head "$(gate head)" --deep
