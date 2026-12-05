"""Tests cover the places where the gate can be wrong without looking wrong: the bounds, the chain, the side effects."""
import contextlib
import io
import random
import tempfile
import unittest
from pathlib import Path

import provenance_gates as pg

A = 0.05


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        rc = pg.main([str(x) for x in argv])
    return rc, out.getvalue()


class Canonical(unittest.TestCase):
    def test_bytes_match_jcs(self):
        self.assertEqual(pg.canonical({"b": [1, True, None], "a": "é\n\"/", "A": -0}),
                         '{"A":0,"a":"é\\n\\"/","b":[1,true,null]}'.encode())

    def test_rejects_what_python_and_jcs_serialize_differently(self):
        for bad in (1.0, {"é": 1}, {1: 2}, 2**53, "\ud800", (1, 2)):
            with self.assertRaises((TypeError, ValueError)):
                pg.canonical(bad)


class Bounds(unittest.TestCase):
    def test_clopper_pearson_against_exact_beta_quantiles(self):  # references computed with scipy.stats.beta
        for got, ref in [(pg.cp_upper(3, 50, A), 0.147837176364), (pg.cp_lower(40, 50, A), 0.684403938580),
                         (pg.cp_lower(1, 50, A), 0.001025339867), (pg.cp_lower(10, 50, A), 0.112721613414)]:
            self.assertAlmostEqual(got, ref, places=10)
        for n in (1, 29, 299, 2995, 29956):  # closed form at zero events
            self.assertAlmostEqual(pg.cp_upper(0, n, A), 1 - A ** (1 / n), places=12)
        self.assertEqual((pg.cp_upper(5, 5, A), pg.cp_lower(0, 5, A), pg.cp_upper(0, 0, A)), (1.0, 0.0, 1.0))

    def test_precision_bound_values(self):
        self.assertAlmostEqual(pg.precision_lower(0, 300, 200, 150, A), 1 - 5 / 150)
        self.assertAlmostEqual(pg.precision_lower(30, 300, 200, 150, A), 1 - 35 / 150)
        self.assertEqual(pg.precision_lower(0, 300, 200, 0, A), 0.0)
        self.assertEqual(pg.precision_lower(0, 0, 200, 150, A), 0.0)  # no canaries, no bound

    def test_precision_bound_coverage(self):  # the regime where an expectation-based bound under-covers
        rng, hit, trials = random.Random(1), 0, 1000
        for _ in range(trials):
            k = sum(rng.random() < 0.01 for _ in range(300))
            good = sum(rng.random() < 0.9 for _ in range(200))
            m = good + sum(rng.random() < 0.01 for _ in range(200 - good))
            hit += good / m >= pg.precision_lower(k, 300, 200, m, A)
        self.assertGreaterEqual(hit / trials, 1 - 2 * A)


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        for name in ("suite", "bad", "out"):
            (self.d / name).mkdir()
        (self.d / "suite" / "pattern").write_text("ok\n")
        for i in range(300):
            (self.d / "bad" / f"{i}").write_text(f"wrong {i}\n")
        for i in range(200):
            (self.d / "out" / f"{i}").write_text(f"{'ok' if i < 150 else 'no'} {i}\n")
        self.led = self.d / "ledger.jsonl"
        self.suite = ("--suite", self.d / "suite", "--cmd", "grep -q -f {suite}/pattern {sample}", "--repeats", 1)

    def tearDown(self):
        self.tmp.cleanup()

    def gate(self, op, *rest):
        return run("--ledger", self.led, op, *self.suite, *rest)

    def test_calibrate_check_release_audit_revoke(self):
        gen = ("--generator", "g1")
        self.assertEqual(self.gate("release", *gen, "--min-precision", 0.9)[0], 1)  # no calibration, no release
        self.assertEqual(self.gate("calibrate", self.d / "bad")[0], 0)
        self.assertEqual(self.gate("check", *gen, *sorted((self.d / "out").iterdir()))[0], 1)  # 50 rejected
        self.assertEqual(self.gate("check", *gen, self.d / "out" / "0")[0], 1)  # duplicate
        self.assertEqual(self.gate("release", *gen, "--min-precision", 0.99)[0], 1)  # bound is 0.9667
        self.assertEqual(self.gate("release", *gen, "--min-precision", 0.95)[0], 0)
        self.assertEqual(len(self.gate("released", *gen)[1].split()), 150)
        self.assertEqual(self.gate("audit", *gen, "--n", 50, "--wrong", 1)[0], 0)
        self.assertEqual(self.gate("audit", *gen, "--n", 50, "--wrong", 10)[0], 2)  # refutes the bound
        self.assertEqual(self.gate("released", *gen)[1].split(), [])  # revoked
        (self.d / "out" / "new").write_text("ok new\n")
        self.gate("check", *gen, self.d / "out" / "new")
        self.assertEqual(self.gate("release", *gen, "--min-precision", 0.5)[0], 1)  # refused until recalibration

    def test_ledger_tamper_and_truncation(self):
        self.gate("calibrate", self.d / "bad")
        self.gate("check", "--generator", "g1", self.d / "out" / "199", self.d / "out" / "0")
        rc, out = run("--ledger", self.led, "verify")
        head, raw = out.split()[-1], self.led.read_bytes()
        self.assertEqual(rc, 0)
        self.led.write_bytes(raw.replace(b'"accepted":false', b'"accepted":true'))  # edit a middle record
        self.assertEqual(run("--ledger", self.led, "verify")[0], 1)
        self.led.write_bytes(raw.replace(b'"accepted":true', b'"accepted":false'))  # edit the last record
        self.assertEqual(run("--ledger", self.led, "verify")[0], 0)  # the chain alone cannot see it
        self.assertEqual(run("--ledger", self.led, "verify", "--head", head)[0], 1)  # a pinned head can
        self.led.write_bytes(raw[:raw.rstrip(b"\n").rfind(b"\n") + 1])  # drop the last record
        self.assertEqual(run("--ledger", self.led, "verify")[0], 0)  # the chain alone cannot see truncation
        self.assertEqual(run("--ledger", self.led, "verify", "--head", head)[0], 1)  # a pinned head can
        self.led.write_bytes(raw[:-5])
        self.assertEqual(run("--ledger", self.led, "verify")[0], 1)  # partial line
        first = pg.canonical({"seq": 0, "prev": pg.ZERO, "kind": "x"})
        for second in (pg.canonical({"seq": 5, "prev": pg.sha(first), "kind": "x"}),  # chain intact, wrong position
                       b'{"kind":"x","kind":"y","prev":"%s","seq":1}' % pg.sha(first).encode()):  # two parses
            self.led.write_bytes(first + b"\n" + second + b"\n")
            self.assertEqual(run("--ledger", self.led, "verify")[0], 1)

    def test_side_effects_and_flaky_verifier(self):
        base = ("--ledger", self.led, "check", "--suite", self.d / "suite", "--generator", "g1")
        s = self.d / "out" / "0"
        self.assertEqual(run(*base, "--cmd", "sh -c 'echo x >> {sample}'", s)[0], 1)  # verifier edits the sample
        self.assertEqual(run(*base, "--cmd", "sh -c 'echo x >> {suite}/pattern; cat {sample}'", s)[0], 1)  # edits itself
        self.assertEqual(run(*base, "--cmd", "true", s)[0], 1)  # command ignores the sample
        self.assertFalse(self.led.exists())  # none of the above was recorded
        flag = self.d / "flag"
        self.assertEqual(run(*base, "--cmd", f"sh -c 'test ! -e {flag} && touch {flag} && cat {{sample}}'", s)[0], 1)
        self.assertEqual(pg.Ledger(self.led).records()[0]["exit_codes"], [0, 1])  # passes once, fails once: rejected


if __name__ == "__main__":
    unittest.main()
