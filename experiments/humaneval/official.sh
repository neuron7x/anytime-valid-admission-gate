#!/bin/sh
# The official EvalPlus evaluator (0.3.1) on the same selected programs, for the cross-check of the reference.
# Usage: official.sh <work dir>
set -eu
W=$(cd "$1" && pwd)
mkdir -p "$W/evalplus" && cd "$W/evalplus"
python3 - "$W" <<'PY'
import json, sys
from pathlib import Path
W = Path(sys.argv[1]); rows = [json.loads(l) for l in open(W / "samples.jsonl")]
for m in sorted({r["model"] for r in rows}):
    with open(f"{m}.jsonl", "w") as f:
        for r in rows:
            if r["model"] == m:
                f.write(json.dumps({"task_id": r["task"], "solution": next(Path(r["path"]).iterdir()).read_text()}) + "\n")
PY
for m in chatgpt_temp_0.8 starcoder_temp_0.8 codegen-2b_temp_0.8; do
  evalplus.evaluate --dataset humaneval --samples "$m.jsonl" --parallel 2 > "$m.log" 2>&1
done
