"""Run every canonical solution through verifier and reference in the sandbox; a task whose reference rejects its
own canonical answer is ill-defined and excluded. Usage: exclude.py <data dir> <work dir>"""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from avag.sandbox import run

data, W = Path(sys.argv[1]), Path(sys.argv[2])
S, C = W / "suite", W / "canonical"
tasks = {r["task_id"]: r for r in map(json.loads, gzip.open(data / "HumanEvalPlus-v0.1.10.jsonl.gz"))}


def one(t):
    n = t.replace("/", "_")
    p = C / n
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{n}.py").write_text(tasks[t]["prompt"] + tasks[t]["canonical_solution"])
    return t, run(["python3", f"{S}/verify.py", str(p)], [S, p], 10, 2048), run(["python3", f"{S}/reference.py", str(p)], [S, p], 10, 2048)


with ThreadPoolExecutor(2) as ex:
    bad = sorted(t for t, v, r in ex.map(one, tasks) if v or r)
json.dump(bad, open(W / "excluded_tasks.json", "w"))
print("excluded:", bad)
