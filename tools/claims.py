#!/usr/bin/env python3
"""Every number the documentation states about this repository is recomputed here and compared.

A claim that nothing re-measures drifts into a lie the first time the code changes. Exit status 1 on any mismatch,
and on any claim pattern that no longer matches the text (a silent no-op is a lie too).
"""
import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def count_tests() -> int:
    def walk(suite):
        return sum(walk(s) if isinstance(s, unittest.TestSuite) else 1 for s in suite)
    return walk(unittest.TestLoader().discover(str(ROOT / "tests"), top_level_dir=str(ROOT / "tests")))


def count_safeguards() -> int:
    tree = ast.parse((ROOT / "tools" / "mutants.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "MUTANTS" for t in node.targets):
            return len(node.value.elts)
    raise SystemExit("MUTANTS not found in tools/mutants.py")


def code_lines(sub: str) -> int:
    return sum(len(p.read_text().splitlines()) for p in (ROOT / sub).glob("*.py"))


MEASURED = {"tests": count_tests(), "safeguards": count_safeguards()}
# (file, regex with one capture group, measured value, tolerance)
CLAIMS = [
    ("README.md", r"(\d+) tests", MEASURED["tests"], 0),
    ("README.md", r"(\d+) safeguards", MEASURED["safeguards"], 0),
    ("README.md", r"(\d+) of \d+ removals were noticed", MEASURED["safeguards"], 0),
    ("README.md", r"removals%20noticed-(\d+)%2F\d+", MEASURED["safeguards"], 0),
    ("README.md", r"removals%20noticed-\d+%2F(\d+)", MEASURED["safeguards"], 0),
    ("README.md", r"About (\d+) lines of code", code_lines("avag"), 20),
    ("README.md", r"lines of code and (\d+) of tests", code_lines("tests"), 20),
    ("Makefile", r"the (\d+) tests", MEASURED["tests"], 0),
    ("Makefile", r"each of the (\d+) safeguards", MEASURED["safeguards"], 0),
]
bad = 0
for name, pattern, want, tol in CLAIMS:
    found = [int(m) for m in re.findall(pattern, (ROOT / name).read_text())]
    if not found:
        print(f"DEAD   {name}: pattern {pattern!r} matches nothing")
        bad += 1
    for got in found:
        ok = abs(got - want) <= tol
        print(f"{'ok    ' if ok else 'LIE   '} {name}: {pattern!r} says {got}, measured {want}")
        bad += not ok
sys.exit(1 if bad else 0)
