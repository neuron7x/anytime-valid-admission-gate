"""The bounds are checked three ways: pinned values, analytic brackets, and exact probabilities.

The exact tests do not simulate. They push the whole probability distribution through time and add up
the mass of every path on which a bound is ever violated, which is the quantity the guarantee limits.
"""
import unittest
from decimal import Decimal
from math import comb

from avag.stats import BASEL, PPB, eps_upper, fp_upper, hyper_rejects, hyper_upper, spend

A = 25_000_000  # alpha = 0.025


class Pinned(unittest.TestCase):
    def test_values_agree_with_an_independent_float_implementation(self):  # numpy/scipy mirror, see docs/guarantee.md
        self.assertEqual([eps_upper(k, n, A) for k, n in [(0, 300), (0, 3000), (3, 3000), (30, 3000)]],
                         [13781220, 1386647, 4699628, 18215399])
        self.assertEqual([fp_upper(n, e, A) for n, e in [(200, 10**7), (2000, 10**6), (20000, 10**7)]], [8, 8, 250])
        self.assertEqual([hyper_upper(w, pop, n, A) for w, pop, n in [(0, 150, 50), (0, 1000, 100), (2, 1000, 100)]],
                         [8, 34, 67])

    def test_no_evidence_gives_no_bound(self):
        self.assertEqual((eps_upper(0, 0, A), eps_upper(5, 5, A), fp_upper(50, PPB, A), fp_upper(0, 5, A)), (PPB, PPB, 50, 0))

    def test_extremes(self):
        self.assertEqual(fp_upper(10, 1, A), 0)  # a rate of one in a billion allows no false accept among ten
        self.assertEqual(fp_upper(10**6, 10**6, A), 1111)  # needs exponents far beyond the default decimal range
        self.assertEqual(eps_upper(0, 10**9, A), 5)


class Brackets(unittest.TestCase):
    def test_zero_event_bound_lies_between_the_fixed_sample_bound_and_twice_its_evidence(self):
        for n in (10, 300, 3000, 30000):  # (1-p)^-n/2 <= E_n(p) <= (1-p)^-n when k = 0
            low, high = (1 - 0.025 ** (1 / n)) * PPB, (1 - 0.0125 ** (1 / n)) * PPB
            self.assertTrue(low - 1 <= eps_upper(0, n, A) <= high + 1)

    def test_monotone(self):
        self.assertTrue(eps_upper(0, 100, A) > eps_upper(0, 200, A) < eps_upper(1, 200, A) < eps_upper(2, 200, A))
        self.assertTrue(eps_upper(3, 200, A) < eps_upper(3, 200, A // 10))
        self.assertTrue(fp_upper(100, 10**7, A) <= fp_upper(200, 10**7, A) <= fp_upper(200, 2 * 10**7, A))


class Exact(unittest.TestCase):
    def test_false_accept_bound_holds_at_every_time_at_once(self):
        eps, mass, killed = 0.05, {0: 1.0}, 0.0
        for n in range(1, 301):
            step = {}
            for s, p in mass.items():
                step[s] = step.get(s, 0.0) + p * (1 - eps)
                step[s + 1] = step.get(s + 1, 0.0) + p * eps
            limit = fp_upper(n, 50_000_000, A)
            killed += sum(p for s, p in step.items() if s > limit)
            mass = {s: p for s, p in step.items() if s <= limit}
        self.assertLessEqual(killed, 0.025)
        self.assertGreater(killed, 0.0)  # the bound is not vacuous

    def test_rate_bound_holds_at_every_time_at_once(self):
        eps, mass, killed = 0.05, {0: 1.0}, 0.0
        for n in range(1, 101):
            step = {}
            for k, p in mass.items():
                step[k] = step.get(k, 0.0) + p * (1 - eps)
                step[k + 1] = step.get(k + 1, 0.0) + p * eps
            worst = -1  # largest k at which the bound falls below the true rate
            while eps_upper(worst + 1, n, A) < eps * PPB:
                worst += 1
            killed += sum(p for k, p in step.items() if k <= worst)
            mass = {k: p for k, p in step.items() if k > worst}
        self.assertLessEqual(killed, 0.025)
        self.assertGreater(killed, 0.0)

    def test_hypergeometric_bound_covers(self):
        for pop, bad, n in [(30, 6, 10), (30, 0, 10), (40, 13, 25), (25, 25, 5)]:
            miss = sum(comb(bad, w) * comb(pop - bad, n - w) for w in range(n + 1) if hyper_upper(w, pop, n, A) < bad)
            self.assertLessEqual(miss / comb(pop, n), 0.025)

    def test_hypergeometric_by_hand(self):
        # 0 wrong in 40 of 60: P = C(60-b,40)/C(60,40) is 0.0333 at b=3 and 0.0099 at b=4; first share of 0.05 is 0.0304
        self.assertEqual(hyper_upper(0, 60, 40, spend(50_000_000, 1)), 3)
        self.assertEqual([hyper_upper(w, 40, 40, A) for w in (0, 7, 40)], [0, 7, 40])  # a census is exact
        self.assertTrue(hyper_rejects(3, 60, 2, 30, 0))  # more wrong found than claimed to exist: refuted at any level
        self.assertFalse(hyper_rejects(2, 60, 2, 30, A))
        self.assertTrue(hyper_rejects(8, 100, 10, 20, A) and not hyper_rejects(3, 100, 10, 20, A))
        # 2 or more wrong in 5 of 20 when 4 are wrong: 1 - (C(16,5) + 4 C(16,4)) / C(20,5) = 3856/15504 = 0.2487
        self.assertEqual([hyper_rejects(2, 20, 4, 5, a) for a in (250_000_000, 248_000_000)], [True, False])
        self.assertFalse(hyper_rejects(1, 10, 50, 5, A))  # a claim larger than the pool is the whole pool
        self.assertEqual(hyper_upper(0, 2, 1, PPB // 2), 0)  # P = alpha exactly is not "more plausible than alpha"

    def test_budget_shares_never_exceed_the_budget(self):
        basel = 6 / Decimal("3.14159265358979323846264338327950288") ** 2
        self.assertTrue(Decimal(BASEL) / PPB < basel < Decimal(BASEL + 1) / PPB)  # the constant is 6/pi^2 rounded down
        self.assertLessEqual(sum(spend(50_000_000, i) for i in range(1, 20000)), 50_000_000)
        self.assertEqual(spend(50_000_000, 10**6), 0)  # exhausted: a share of zero confidence


if __name__ == "__main__":
    unittest.main()
