"""Weak verifier: the original HumanEval check(). Usage: verify.py <sample dir holding HumanEval_<n>.py>."""
import json, os, sys
d = sys.argv[1]
(f,) = os.listdir(d)
t = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests.json")))[f[:-3].replace("_", "/")]
g = {}
exec(compile(open(os.path.join(d, f)).read(), f, "exec"), g)
exec(t["test"], g)
g["check"](g[t["entry_point"]])
