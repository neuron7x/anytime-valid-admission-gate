"""Label every selected sample with verifier and reference, outside the gate, in the same sandbox.
Usage: groundtruth.py <work dir>. Resumable: appends to <work>/truth.jsonl."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from avag.sandbox import run

W = Path(sys.argv[1]); S = W / "suite"
skip = set(json.load(open(W / "excluded_tasks.json")))
done = {json.loads(l)["path"] for l in open(W / "truth.jsonl")} if (W / "truth.jsonl").exists() else set()
rows = [r for r in map(json.loads, open(W / "samples.jsonl")) if r["task"] not in skip and r["path"] not in done]


def one(r):
    p = Path(r["path"])
    return {**r, "verifier": run(["python3", f"{S}/verify.py", str(p)], [S, p], 10, 2048),
            "reference": run(["python3", f"{S}/reference.py", str(p)], [S, p], 10, 2048)}


with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 1) as ex, open(W / "truth.jsonl", "a") as out:
    for res in ex.map(one, rows):
        out.write(json.dumps(res) + "\n")
        out.flush()
