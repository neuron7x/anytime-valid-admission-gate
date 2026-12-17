"""Collect a finished run's evidence: truth labels, the gate's ledger, the official labels. Usage: export.py <work> <out>"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

W, E = Path(sys.argv[1]), Path(sys.argv[2])
E.mkdir(parents=True, exist_ok=True)
with gzip.GzipFile(E / "truth.jsonl.gz", "wb", mtime=0) as f:
    for line in open(W / "truth.jsonl"):
        r = json.loads(line)
        f.write((json.dumps({k: r[k] for k in ("model", "task", "sha", "verifier", "reference")}) + "\n").encode())
with gzip.GzipFile(E / "ledger.jsonl.gz", "wb", mtime=0) as f:
    f.write((W / "home" / "ledger.jsonl").read_bytes())
with gzip.GzipFile(E / "evalplus_labels.jsonl.gz", "wb", mtime=0) as f:
    for m in ("chatgpt_temp_0.8", "starcoder_temp_0.8", "codegen-2b_temp_0.8"):
        for t, es in sorted(json.load(open(W / "evalplus" / f"{m}_eval_results.json"))["eval"].items()):
            for e in es:
                f.write((json.dumps({"model": m, "task": t, "sha": hashlib.sha256(e["solution"].encode()).hexdigest(),
                                     "base": e["base_status"], "plus": e["plus_status"]}, sort_keys=True) + "\n").encode())
