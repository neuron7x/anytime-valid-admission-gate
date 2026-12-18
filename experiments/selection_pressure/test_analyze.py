"""The selection-pressure analysis computes best-of-k in closed form. These tests check it against brute-force
enumeration of every draw order, so the report's curves rest on exact counting, not on a formula taken on trust."""
import importlib.util
import itertools
import unittest
from fractions import Fraction
from math import comb
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "selection", Path(__file__).resolve().parent / "analyze.py")
selection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(selection)


def enumerate_best_of_k(a, b, c, k):
    """Exact (P(answer), P(wrong answer)) by walking every ordering of the draws."""
    items = "a" * a + "b" * b + "c" * c
    answered = wrong = total = 0
    for order in set(itertools.permutations(items)):
        total += 1
        first = next((x for x in order[:k] if x != "c"), None)
        answered += first is not None
        wrong += first == "b"
    return Fraction(answered, total), Fraction(wrong, total)


class BestOfK(unittest.TestCase):
    def test_closed_form_equals_enumeration(self):
        for a, b, c in [(1, 1, 3), (0, 2, 4), (2, 0, 3), (0, 0, 5), (1, 3, 2), (3, 1, 1)]:
            n = a + b + c
            for k in range(1, n + 1):
                answered, wrong = enumerate_best_of_k(a, b, c, k)
                self.assertEqual(answered, 1 - Fraction(comb(c, k), comb(n, k)))
                self.assertEqual(wrong, answered * (Fraction(b, a + b) if a + b else 0))  # q does not depend on k

    def test_curves_on_the_analysis_scale(self):
        a, b, c = np.array([1, 0, 3]), np.array([1, 2, 0]), np.array([30, 30, 29])
        p, q = selection.curves(a, b, c, 32)
        self.assertEqual((list(p), list(q)), ([1.0, 1.0, 1.0], [0.5, 1.0, 0.0]))  # all 32 drawn: every passing task answered
        p, _ = selection.curves(a, b, c, 1)
        self.assertEqual(list(p), [2 / 32, 2 / 32, 3 / 32])
        s = selection.summarize(a, b, c, 32)
        self.assertEqual((s["F"], s["G"], s["answered"], s["solved"]), (0.5, 0.5, 1.0, 0.5))


if __name__ == "__main__":
    unittest.main()
