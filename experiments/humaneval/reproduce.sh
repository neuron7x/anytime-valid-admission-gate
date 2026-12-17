#!/bin/sh
# The whole experiment, end to end, into a fresh directory. About 50 minutes on two cores.
# Usage: reproduce.sh <out dir>      (needs: util-linux, python3 with numpy and scipy, pip install evalplus==0.3.1)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$(mkdir -p "$1" && cd "$1" && pwd)
export PYTHONPATH="$here/../.."
[ ! -e "$out/work" ] || { echo "$out/work exists; choose a fresh directory" >&2; exit 1; }
t0=$(date +%s)
stage() { printf '\n\033[1m[%4ss] %s\033[0m\n' $(( $(date +%s) - t0 )) "$*"; }
stage "1/7 inputs";             sh "$here/fetch.sh" "$out/data"
stage "2/7 suite and samples";  python3 "$here/prepare.py" "$out/data" "$out/work"
stage "3/7 ill-defined tasks";  python3 "$here/exclude.py" "$out/data" "$out/work"
stage "4/7 gate and truth";     sh "$here/run.sh" "$out/work" > "$out/gate.log" 2>&1 &
gate=$!
python3 "$here/groundtruth.py" "$out/work" 1
wait $gate; tail -3 "$out/gate.log"
stage "5/7 official evaluator"; sh "$here/official.sh" "$out/work"
stage "6/7 evidence";           python3 "$here/export.py" "$out/work" "$out/evidence"
                                python3 "$here/analyze.py" "$out/evidence" "$out/evidence/results.json"
stage "7/7 figure";             python3 "$here/figure.py" "$out/evidence/results.json" "$out/fa_rates_and_bounds.png"
python3 - "$out/evidence/results.json" "$here/evidence/results.json" <<'PY'
import json, sys
new, old = (json.load(open(p)) for p in sys.argv[1:])
keys = ("N", "A", "W", "AW")
same = {m: all(new["rows"][m][k] == old["rows"][m][k] for k in keys) for m in old["rows"]}
print("counts equal to the published run:", same)
print("canary strata differ by machine (the suite identity seeds them); the counts above depend only on the programs")
PY
stage "done: $out"
