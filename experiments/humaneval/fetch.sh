#!/bin/sh
# Download the experiment's five inputs and refuse any whose SHA-256 differs from the one the experiment used.
# Usage: fetch.sh <data dir>
set -eu
mkdir -p "$1" && cd "$1"
while read -r hash name url; do
  [ -f "$name" ] || curl -fsSL --retry 3 -o "$name" "$url"
  echo "$hash  $name" | sha256sum -c --quiet || { echo "checksum mismatch: $name" >&2; exit 1; }
done <<'LIST'
272720b90ac375502c8ed23cd791c2a93dfb22a911641a494da74a426c09f101 HumanEvalPlus-v0.1.10.jsonl.gz https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus.jsonl.gz
b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef HumanEval.jsonl.gz https://raw.githubusercontent.com/openai/human-eval/master/data/HumanEval.jsonl.gz
d30c99aae23e4a8ed9e7ca23c4f25735237c8de7f37a5c02272a8f45da7b68f7 chatgpt_temp_0.8.zip https://github.com/evalplus/evalplus/releases/download/v0.1.0/chatgpt_temp_0.8.zip
ceecd2550884320b7523f992004e615bb2dc00ad378aae1555e8988ad88f7a47 starcoder_temp_0.8.zip https://github.com/evalplus/evalplus/releases/download/v0.1.0/starcoder_temp_0.8.zip
04fd09656a95a6d7acf3e708c42174f4f3b96a197a47807d99fa6ac36deb3171 codegen-2b_temp_0.8.zip https://github.com/evalplus/evalplus/releases/download/v0.1.0/codegen-2b_temp_0.8.zip
LIST
echo "inputs verified in $(pwd)"
