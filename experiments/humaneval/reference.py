"""Strong reference: EvalPlus differential testing on base + plus inputs, with EvalPlus's comparison rules.
Usage: reference.py <sample dir holding HumanEval_<n>.py>. Exit 0 iff every input matches the canonical output."""
import copy, math, os, pickle, signal, sys, time
import numpy as np

CAP = 9.0  # whole-run limit in seconds, below the sandbox timeout
d = sys.argv[1]
(f,) = os.listdir(d)
ref = pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref", f[:-3] + ".pkl"), "rb"))


def alarm(*_):
    raise TimeoutError


def floats(x):
    return isinstance(x, float) or isinstance(x, (list, tuple)) and bool(x) and all(isinstance(i, float) for i in x)


signal.signal(signal.SIGALRM, alarm)
start, g = time.monotonic(), {}
signal.setitimer(signal.ITIMER_REAL, 5)
exec(compile(open(os.path.join(d, f)).read(), f, "exec"), g)
signal.setitimer(signal.ITIMER_REAL, 0)
fn, atol = g[ref["entry_point"]], ref["atol"]
for inp, exp, limit in zip(ref["inputs"], ref["expected"], ref["limits"]):
    signal.setitimer(signal.ITIMER_REAL, limit)
    out = fn(*copy.deepcopy(inp))
    signal.setitimer(signal.ITIMER_REAL, 0)
    assert time.monotonic() - start < CAP
    if ref["entry_point"] == "find_zero":  # EvalPlus special oracle for HumanEval/32
        assert abs(sum(c * math.pow(out, i) for i, c in enumerate(inp[0]))) <= atol
        continue
    exact = out == exp
    if atol == 0 and floats(exp):
        atol = 1e-6
    if not exact and atol != 0:
        assert type(out) == type(exp) and (not isinstance(exp, (list, tuple)) or len(out) == len(exp))
        assert np.allclose(out, exp, rtol=1e-07, atol=atol)
    else:
        assert exact
