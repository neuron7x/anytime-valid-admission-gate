import ast
import unittest

from avag.canon import Rng
from avag.mutate import OPS, mutate, sites

SRC = b'''"""doc 1 + 2 < 3 and True"""
import os  # a - b

def f(xs, n=10):
    # comment with < and 3
    total = 0
    for x in xs:
        if x <= n and x != 3 or not xs:
            total = total + x * 2
    label = "a" + "b"
    return total if total > 0 else False
'''


def edits(name, op):
    return [(SRC[a:b].decode(), new.decode()) for a, b, new in sites(name, SRC, op)]


class Python(unittest.TestCase):
    def test_sites_are_syntax_nodes_not_text(self):  # nothing in the docstring, the comments or the string concatenation
        self.assertEqual(edits("m.py", "relop"), [("<=", "<"), ("!=", "=="), (">", ">=")])
        self.assertEqual(edits("m.py", "arith"), [("+", "-"), ("*", "/")])
        self.assertEqual(edits("m.py", "logic"), [("and", "or"), ("or", "and"), ("False", "True")])
        self.assertEqual(edits("m.py", "const"), [("10", "11"), ("0", "1"), ("3", "4"), ("2", "3"), ("0", "1")])
        self.assertEqual([old for old, _ in edits("m.py", "drop")],
                         ["total = 0", "total = total + x * 2", 'label = "a" + "b"', "return total if total > 0 else False"])

    def test_every_mutant_parses_and_differs_in_one_place(self):
        for op in OPS:
            for seed in range(20):
                out = mutate({"m.py": SRC}, op, Rng(f"{seed}"))["m.py"]
                ast.parse(out)
                self.assertNotEqual(out, SRC)
                self.assertLessEqual(abs(len(out) - len(SRC)), 40)

    def test_every_link_of_a_chained_comparison_is_a_site(self):
        self.assertEqual([(a, b) for a, b, _ in sites("m.py", b"ok = 0 <= i < n\n", "relop")], [(7, 9), (12, 13)])

    def test_multibyte_text_before_a_site(self):
        src = "s = 'żółć'; ok = 1 < 2\n".encode()
        self.assertEqual(mutate({"m.py": src}, "relop", Rng("x"))["m.py"].decode(), "s = 'żółć'; ok = 1 <= 2\n")


class Text(unittest.TestCase):
    def test_token_level_operators_for_other_files(self):
        claim = b"7 + 5 == 12\n3 > 1 || 2 -> 0\n"
        self.assertEqual({op: [(claim[a:b], new) for a, b, new in sites("c.txt", claim, op)] for op in OPS}, {
            "relop": [(b"==", b"!="), (b">", b">=")],  # the arrow is not a comparison
            "arith": [(b"+", b"-")],
            "logic": [(b"||", b"&&")],
            "const": [(b"7", b"8"), (b"5", b"6"), (b"12", b"13"), (b"3", b"4"), (b"1", b"2"), (b"2", b"3"), (b"0", b"1")],
            "drop": [(b"7 + 5 == 12\n", b""), (b"3 > 1 || 2 -> 0\n", b"")]})
        self.assertEqual(sites("blob.bin", b"\xff\xfe1 < 2", "relop"), [])  # not UTF-8: no sites
        self.assertEqual(sites("broken.py", b"def (:\n1 < 2\n", "relop"), [(9, 10, b"<=")])  # unparsable: token level

    def test_deterministic_and_none_without_sites(self):
        tree = {"a.txt": b"1 < 2\n3 < 4\n", "b.txt": b"5 < 6\n"}
        self.assertEqual(mutate(tree, "relop", Rng("s")), mutate(tree, "relop", Rng("s")))
        self.assertEqual(len({str(mutate(tree, "relop", Rng(str(i)))) for i in range(40)}), 3)  # every site is reachable
        self.assertIsNone(mutate(tree, "logic", Rng("s")))


if __name__ == "__main__":
    unittest.main()
