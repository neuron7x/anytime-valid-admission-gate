import tempfile
import unittest
from pathlib import Path

from avag.canon import Rng, canonical, read_tree, tree_hash, tree_id, write_tree


class Canonical(unittest.TestCase):
    def test_bytes_match_jcs(self):
        self.assertEqual(canonical({"b": [1, True, None], "a": "é\n\"/", "A": -0}),
                         '{"A":0,"a":"é\\n\\"/","b":[1,true,null]}'.encode())

    def test_rejects_what_python_and_jcs_serialize_differently(self):
        for bad in (1.0, {"é": 1}, {1: 2}, 2**53, "\ud800", (1, 2), {"a": 1.0}, [1.0], {"a": [{"b": 2**53}]}, [{"é": 1}]):
            with self.assertRaises((TypeError, ValueError)):
                canonical(bad)


class Trees(unittest.TestCase):
    def test_a_file_and_a_directory_holding_only_it_are_the_same_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp, "d")
            d.mkdir()
            (d / "a.py").write_bytes(b"x = 1\n")
            self.assertEqual(tree_hash(d / "a.py"), tree_hash(d))
            self.assertEqual(tree_hash(d), tree_id({"a.py": b"x = 1\n"}))
            (d / "sub").mkdir()
            (d / "sub" / "b").write_bytes(b"")
            self.assertEqual(sorted(read_tree(d)), ["a.py", "sub/b"])
            self.assertNotEqual(tree_hash(d), tree_id({"a.py": b"x = 1\n"}))
            (d / "link").symlink_to(d / "a.py")
            with self.assertRaises(ValueError):
                tree_hash(d)
            with self.assertRaises(ValueError):
                tree_hash(Path(tmp, "missing"))

    def test_write_then_read_is_the_identity(self):
        tree = {"a.py": b"x = 1\n", "deep/er/b.bin": b"\xff\x00", "deep/er/c": b""}
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(tree, Path(tmp, "out"))
            self.assertEqual(read_tree(Path(tmp, "out")), tree)

    def test_the_random_stream_is_pinned(self):  # a change here silently changes every canary and audit draw
        rng = Rng("seed")
        self.assertEqual([rng.below(1000) for _ in range(5)], [520, 987, 463, 935, 436])


if __name__ == "__main__":
    unittest.main()
