"""The decision is a pure function of the ledger, so it is tested on hand-written ledgers, without a sandbox."""
import unittest

from avag.gate import decide, pending, released, state
from avag.stats import PPB, eps_upper, fp_upper, hyper_upper, spend

ALPHA = 50_000_000


def ledger(basis: str, *groups) -> list[dict]:
    recs = [{"kind": "policy", "suite": "s", "generator": "g", "basis": basis, "alpha": ALPHA,
             "audit_alpha": 10_000_000, "audit_n": 40, "min_precision": 900_000_000, "limits": {}}]
    recs += [dict(r) for group in groups for r in group]
    return [dict(r, seq=i) for i, r in enumerate(recs)]


def verdicts(start: int, accepted: int, rejected: int = 0, gen: str = "g") -> list[dict]:
    return [{"kind": "verdict", "suite": "s", "generator": gen, "sample": f"{gen}{i}", "accepted": i < start + accepted}
            for i in range(start, start + accepted + rejected)]


def canaries(op: str, accepted: int, n: int, confirmed=None) -> list[dict]:
    return [{"kind": "canary", "suite": "s", "op": op, "accepted": i < accepted, "confirmed": confirmed} for i in range(n)]


def audit(pool: str, wrong: list[str], upto: int, size: int, n: int, falsified: bool = False) -> list[dict]:
    return [{"kind": "audit", "suite": "s", "generator": "g", "pool": pool, "wrong": wrong, "upto": upto, "size": size,
             "n": n, "falsified": falsified}]


class Canary(unittest.TestCase):
    def test_the_worst_stratum_sets_the_rate_and_known_wrong_samples_leave_the_bound(self):
        recs = ledger("canary", verdicts(0, 500, 500), canaries("arith", 0, 5000), canaries("relop", 3, 400),
                      canaries("drop", 50, 50, confirmed=False), verdicts(0, 9, gen="other"),
                      audit("pending", ["g3", "g4"], upto=1000, size=500, n=40))
        d = decide(state(recs, "s", "g"))
        eps = eps_upper(3, 400, ALPHA // 10)
        bound = fp_upper(1000, eps, ALPHA // 2) - 2
        self.assertGreater(eps, eps_upper(0, 5000, ALPHA // 10))
        self.assertEqual((d["eps_upper"], d["wrong_bound"], d["candidates"], d["accepted"]), (eps, bound, 1000, 500))
        self.assertEqual(d["canaries"], {"arith": [0, 5000], "relop": [3, 400]})  # set-aside mutants are not canaries
        self.assertEqual(d["precision_lower"], (498 - bound) * PPB // 498)
        self.assertEqual(d["released"], d["precision_lower"] >= 900_000_000)

    def test_no_canaries_no_release_and_enough_canaries_release(self):
        self.assertEqual(decide(state(ledger("canary", verdicts(0, 50)), "s", "g"))["released"], False)
        strata = [canaries(op, 0, 20000) for op in ("relop", "arith", "logic", "const", "drop")]
        d = decide(state(ledger("canary", verdicts(0, 500), *strata), "s", "g"))
        self.assertEqual((d["released"], d["wrong_bound"]), (True, fp_upper(500, eps_upper(0, 20000, ALPHA // 10), ALPHA // 2)))
        self.assertLess(d["wrong_bound"], 50)


class Reference(unittest.TestCase):
    def test_every_look_is_charged_and_found_samples_leave_the_batch(self):
        first = audit("pending", ["g1"], upto=60, size=60, n=40)
        with self.assertRaises(ValueError):
            decide(state(ledger("reference", verdicts(0, 60)), "s", "g"))  # no audit
        with self.assertRaises(ValueError):
            decide(state(ledger("reference", verdicts(0, 60), first, verdicts(60, 1)), "s", "g"))  # batch moved on
        s = state(ledger("reference", verdicts(0, 60), first), "s", "g")
        self.assertEqual((len(pending(s)), "g1" in pending(s)), (59, False))
        d = decide(s)
        self.assertEqual((d["share"], d["wrong_bound"]), (spend(ALPHA, 1), hyper_upper(1, 60, 40, spend(ALPHA, 1)) - 1))
        second = audit("pending", [], upto=62, size=60, n=40)  # 61 accepted, one known wrong, 60 left
        d = decide(state(ledger("reference", verdicts(0, 60), first, verdicts(60, 1), second), "s", "g"))
        bound = hyper_upper(0, 60, 40, spend(ALPHA, 2))
        self.assertEqual((d["share"], d["wrong_bound"], d["precision_lower"]), (spend(ALPHA, 2), bound, (60 - bound) * PPB // 60))

    def test_bounds_of_successive_releases_add_up_minus_what_audits_found(self):
        release = [{"kind": "release", "suite": "s", "generator": "g", "released": True, "accepted": 50, "wrong_bound": 4,
                    "manifest": "m"}]
        recs = ledger("reference", verdicts(0, 50), release, audit("released", ["g7"], upto=50, size=50, n=40),
                      verdicts(50, 30), audit("pending", [], upto=82, size=30, n=30))
        s = state(recs, "s", "g")
        self.assertEqual((len(released(s)), len(pending(s)), s["audits"], s["looks"]), (49, 30, 1, 1))
        self.assertEqual(decide(s)["wrong_bound"], (4 - 1) + 0)  # a census of the new batch adds nothing


class Lifecycle(unittest.TestCase):
    def test_a_refuted_or_tripped_pair_releases_nothing(self):
        release = [{"kind": "release", "suite": "s", "generator": "g", "released": True, "accepted": 5, "wrong_bound": 0,
                    "manifest": "m"}]
        base = ledger("canary", verdicts(0, 5), release)
        self.assertEqual(len(released(state(base, "s", "g"))), 5)
        refuted = ledger("canary", verdicts(0, 5), release, audit("released", ["g0"], 5, 5, 5, falsified=True))
        tripped = ledger("canary", verdicts(0, 5), release,
                         [{"kind": "report", "suite": "s", "generator": "g", "violated": True}])
        within = ledger("canary", verdicts(0, 5), release,
                        [{"kind": "report", "suite": "s", "generator": "g", "violated": False}])
        self.assertEqual([len(released(state(r, "s", "g"))) for r in (refuted, tripped, within)], [0, 0, 5])
        self.assertEqual(len(released(state(base, "s", "other"))), 0)


if __name__ == "__main__":
    unittest.main()
