#!/usr/bin/env python3
"""Merge the shard results of tools/mutation.py and judge them.

Fails (exit 1) if a shard is missing, if any mutant is neither killed nor timed out and is not listed with a
disposition in evidence/mutation/accepted.json, or if a listed survivor no longer survives (the list must not rot).
Usage: tools/mutation_report.py RESULTS_DIR [--summary FILE]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPECT = {"canon": 1, "stats": 2, "ledger": 2, "mutate": 2, "gate": 8, "sandbox": 2, "cli": 4}  # shards per module
accepted_file = ROOT / "evidence" / "mutation" / "accepted.json"
accepted = json.loads(accepted_file.read_text()) if accepted_file.exists() else {}
results: dict[str, list] = {m: [] for m in EXPECT}
seen: dict[str, set] = {m: set() for m in EXPECT}
for f in sorted(Path(sys.argv[1]).rglob("*.json")):
    d = json.loads(f.read_text())
    results[d["module"]] += d["results"]
    seen[d["module"]].add(d["shard"])
bad = 0
rows = ["| module | mutants | killed | timeout | survived | score |", "| --- | --- | --- | --- | --- | --- |"]
survivors = {}
for m, k in EXPECT.items():
    if len(seen[m]) != k:
        print(f"MISSING shards of {m}: have {sorted(seen[m])}, expected {k}")
        bad += 1
    r = results[m]
    c = {v: sum(x["verdict"] == v for x in r) for v in ("killed", "timeout", "survived")}
    survivors |= {x["id"]: x for x in r if x["verdict"] == "survived"}
    rows.append(f"| {m} | {len(r)} | {c['killed']} | {c['timeout']} | {c['survived']} | "
                f"{(c['killed'] + c['timeout']) / max(len(r), 1):.1%} |")
for ident, x in survivors.items():
    note = accepted.get(ident)
    status = "accepted: " + note if note else "UNTRIAGED"
    bad += note is None
    rows.append(f"\nsurvivor `{ident}` line {x['line']}: `{x['old']}` -> `{x['new']}` ({status})")
for ident in accepted:
    if ident not in survivors and not any(ident.startswith(m + ":") and len(seen[m]) != EXPECT[m] for m in EXPECT):
        rows.append(f"\nSTALE accepted entry `{ident}`: it no longer survives; remove it")
        bad += 1
text = "\n".join(rows)
print(text)
if "--summary" in sys.argv:
    Path(sys.argv[sys.argv.index("--summary") + 1]).write_text("## Mutation testing\n\n" + text + "\n")
sys.exit(1 if bad else 0)
