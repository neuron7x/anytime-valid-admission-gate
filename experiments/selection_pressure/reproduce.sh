#!/bin/sh
# The selection-pressure experiment from scratch into a fresh directory (about an hour on two cores).
# Usage: reproduce.sh <out dir>      (needs what experiments/humaneval/reproduce.sh needs)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$(mkdir -p "$1" && cd "$1" && pwd)
export PYTHONPATH="$here/../.."
sh "$here/../humaneval/fetch.sh" "$out/data"
python3 "$here/label.py" "$out/data" "$out/work" "$out/evidence"
python3 "$here/analyze.py" "$out/evidence" "$out/evidence/results.json"
python3 "$here/figure.py" "$out/evidence/results.json" "$out/selection_pressure.png"
python3 - "$out/evidence/results.json" "$here/evidence/results.json" <<'PY'
import json, sys
new, old = (json.load(open(p)) for p in sys.argv[1:])
print("identical to the published results:", new == old)
PY
