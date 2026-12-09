#!/usr/bin/env python3
"""List every canary the verifier accepted in a gate directory, as the lines it changed in its parent.

An accepted canary is either an equivalent mutant or a hole in the verifier. Telling which is the work.
Usage: tools/survivors.py <gate-home>
"""
import difflib
import json
import sys
from pathlib import Path

home = Path(sys.argv[1])
for line in (home / "ledger.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r["kind"] == "canary" and r["accepted"] and r["confirmed"] is not False:
        parent, mutant = home / "objects" / r["parent"], home / "objects" / r["mutant"]
        for path in sorted(p for p in mutant.rglob("*") if p.is_file()):
            old = (parent / path.relative_to(mutant)).read_text(errors="replace").splitlines()
            new = path.read_text(errors="replace").splitlines()
            for change in difflib.unified_diff(old, new, lineterm="", n=0):
                if change[:1] in "+-" and change[:3] not in ("+++", "---"):
                    print(f"seq {r['seq']:>4} {r['op']:<5} {path.relative_to(mutant)}: {change[0]} {change[1:].strip()}")
