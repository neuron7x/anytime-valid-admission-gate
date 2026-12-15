#!/bin/sh
# The gate's side of the experiment, exactly as pre-registered. Usage: run.sh <work dir>
set -u
W=$1
G="python3 -m avag --home $W/home"
S="--suite $W/suite --timeout 10 --repeats 1 --mem-mb 2048"
V="python3 {suite}/verify.py {sample}"
R="python3 {suite}/reference.py {sample}"
MODELS="chatgpt_temp_0.8 starcoder_temp_0.8 codegen-2b_temp_0.8"
mkdir -p "$W/logs"
for m in $MODELS; do
  $G policy $S --cmd "$V" --generator "$m" --basis canary --min-precision 0.90 --alpha 0.05 --audit-alpha 0.01 --audit-n 400
  python3 -c "
import json, sys
skip = set(json.load(open('$W/excluded_tasks.json')))
print('\n'.join(r['path'] for r in map(json.loads, open('$W/samples.jsonl')) if r['model'] == '$m' and r['task'] not in skip))
" | xargs $G check $S --cmd "$V" --generator "$m" > "$W/logs/check_$m.txt"
  echo "check $m done: $(cut -d' ' -f1 "$W/logs/check_$m.txt" | sort | uniq -c | tr '\n' ' ')"
done
$G calibrate $S --cmd "$V" --n 1500 --oracle-cmd "$R"
for m in $MODELS; do
  $G release $S --cmd "$V" --generator "$m"
  $G audit $S --cmd "$V" --generator "$m" --pool released --oracle-cmd "$R"; echo "audit exit $?"
  $G status $S --cmd "$V" --generator "$m"
done
$G verify --head "$($G head)" --deep
