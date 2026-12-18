#!/usr/bin/env python3
"""Exhaustive mutation testing of one module of the package, made to run on a CI runner, shard by shard.

Every site of the five operators of avag/mutate.py in the module is one mutant. The mutant is written into a private
copy of the tree and the module's tests run against it, fast tests first, stopping at the first failure. A mutant is
killed if the tests fail or time out, and survives if they pass. Survivors are either equivalent mutants or holes in
the tests; tools/mutation_report.py compares them with the triaged list in evidence/mutation/accepted.json.

Usage: tools/mutation.py MODULE [--shard I/K] [--out FILE] [--timeout SECONDS] [--limit N]
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from avag.mutate import OPS, sites  # noqa: E402

FAST = ["test_decide", "test_canon", "test_stats", "test_ledger", "test_mutate"]
SLOW = ["test_gate", "test_sandbox"]
TESTS = {  # fast tests first; -f stops at the first failure
    "canon": FAST, "stats": FAST, "ledger": FAST, "mutate": FAST,
    "gate": FAST + SLOW, "sandbox": FAST + SLOW, "cli": FAST + SLOW,
}


def mutants(module: str):
    path = ROOT / "avag" / f"{module}.py"
    data = path.read_bytes()
    for op in OPS:
        for start, end, new in sites(path.name, data, op):
            line = data.count(b"\n", 0, start) + 1
            old = data[start:end].decode()
            ident = f"{module}:{op}:{line}:{hashlib.sha256(old.encode() + b'>' + new).hexdigest()[:8]}"
            yield {"id": ident, "op": op, "line": line, "old": old, "new": new.decode(),
                   "data": data[:start] + new + data[end:]}


def run(module: str, m: dict, timeout: int, work: Path) -> str:
    tree = work / "t"
    if tree.exists():
        shutil.rmtree(tree)
    shutil.copytree(ROOT / "avag", tree / "avag", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "tests", tree / "tests", ignore=shutil.ignore_patterns("__pycache__"))
    (tree / "avag" / f"{module}.py").write_bytes(m["data"])
    for t in TESTS[module]:  # fast first; the first failing file settles the mutant
        cmd = [sys.executable, "-m", "unittest", "discover", "-f", "-s", "tests", "-p", f"{t}.py"]
        try:
            done = subprocess.run(cmd, cwd=tree, capture_output=True, timeout=timeout,
                                  env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "PYTHONDONTWRITEBYTECODE": "1",
                                       "PYTHONPATH": str(tree)})
        except subprocess.TimeoutExpired:
            return "timeout"
        if done.returncode != 0:
            return "killed"
    return "survived"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module", choices=sorted(TESTS))
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--out", default=None)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    i, k = map(int, a.shard.split("/"))
    # the unmutated tree must pass, or every "killed" is meaningless
    base = {"data": (ROOT / "avag" / f"{a.module}.py").read_bytes()}
    with tempfile.TemporaryDirectory() as tmp:
        if run(a.module, base, a.timeout * 3, Path(tmp)) != "survived":
            sys.exit("the unmutated tree does not pass its own tests; nothing measured")
        mine = [m for n, m in enumerate(mutants(a.module)) if n % k == i]
        if a.limit:
            mine = mine[:a.limit]
        out, t0 = [], time.time()
        for n, m in enumerate(mine, 1):
            verdict = run(a.module, m, a.timeout, Path(tmp))
            out.append({key: m[key] for key in ("id", "op", "line", "old", "new")} | {"verdict": verdict})
            print(f"[{n}/{len(mine)}] {verdict:8} {m['id']}  {m['old']!r} -> {m['new']!r}  ({time.time() - t0:.0f}s)", flush=True)
    summary = {v: sum(r["verdict"] == v for r in out) for v in ("killed", "timeout", "survived")}
    print(f"{a.module} shard {a.shard}: {summary}")
    if a.out:
        Path(a.out).write_text(json.dumps({"module": a.module, "shard": a.shard, "results": out}, indent=1))


main()
