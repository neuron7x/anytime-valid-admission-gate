import multiprocessing
import subprocess
import tempfile
import unittest
from pathlib import Path

from avag.canon import canonical, sha
from avag.ledger import MAX_LINE, ZERO, Ledger, check_seal, check_witness, key_id, rid, seal, witness


def _writer(path):
    for i in range(40):
        Ledger(path).append("x", {"i": i})


class Chain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.led = Ledger(Path(self.tmp.name, "ledger.jsonl"))
        for i in range(4):
            self.led.append("x", {"i": i})
        self.raw = self.led.path.read_bytes()

    def tearDown(self):
        self.tmp.cleanup()

    def broken(self, raw: bytes) -> bool:
        self.led.path.write_bytes(raw)
        try:
            self.led.records()
        except ValueError:
            return True
        return False

    def test_edits_are_caught_except_in_the_last_record(self):
        self.assertFalse(self.broken(self.raw))
        self.assertEqual(self.led.records()[0]["prev"], "0" * 64)
        self.assertTrue(self.broken(self.raw.replace(b'"i":1', b'"i":7')))
        self.assertFalse(self.broken(self.raw.replace(b'"i":3', b'"i":7')))  # only a pinned head sees this
        self.assertNotEqual(rid(self.led.records()[-1]), sha(self.raw.rstrip(b"\n").split(b"\n")[-1]))

    def test_partial_line_wrong_position_and_ambiguous_json(self):
        self.assertTrue(self.broken(self.raw[:-5]))
        first = canonical({"seq": 0, "prev": ZERO, "kind": "x"})
        self.assertTrue(self.broken(first + b"\n" + canonical({"seq": 5, "prev": sha(first), "kind": "x"}) + b"\n"))
        self.assertTrue(self.broken(first + b'\n{"kind":"x","kind":"y","prev":"%s","seq":1}\n' % sha(first).encode()))
        self.assertTrue(self.broken(first + b'\n{"kind":"x", "prev":"%s","seq":1}\n' % sha(first).encode()))
        self.assertTrue(self.broken(first + b"\nnot json\n"))
        self.assertTrue(self.broken(first + b"\n[]\n"))

    def test_append_refuses_a_damaged_tail_and_oversized_records(self):
        self.led.path.write_bytes(self.raw[:-5])
        with self.assertRaises(ValueError):
            self.led.append("x", {})
        self.led.path.write_bytes(self.raw)
        with self.assertRaises(ValueError):
            self.led.append("x", {"blob": "a" * 70000})
        self.assertEqual(self.led.append("x", {})["seq"], 4)
        base = len(canonical(dict(self.led.records()[-1], seq=5, prev="0" * 64, blob="")))
        with self.assertRaises(ValueError):
            self.led.append("x", {"blob": "a" * (MAX_LINE - base)})  # exactly MAX_LINE bytes would blind the next append
        self.led.append("x", {"blob": "a" * (MAX_LINE - base - 1)})
        self.assertEqual(self.led.append("x", {})["seq"], 6)

    def test_parallel_writers_keep_one_chain_and_missing_directories_are_made(self):
        led = Ledger(Path(self.tmp.name, "new", "dir", "ledger.jsonl"))
        workers = [multiprocessing.Process(target=_writer, args=(led.path,)) for _ in range(6)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        self.assertEqual(len(led.records()), 240)


class Anchors(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.led, self.key, self.pub, self.other, self.wit = Ledger(d / "l"), d / "k", d / "k.pub", d / "o.pub", d / "w"
        for key, pub in ((self.key, self.pub), (d / "o", self.other)):
            subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", key], check=True, capture_output=True)
            subprocess.run(["openssl", "pkey", "-in", key, "-pubout", "-out", pub], check=True, capture_output=True)

    def tearDown(self):
        self.tmp.cleanup()

    def fails(self, call, *args) -> bool:
        try:
            call(*args)
        except ValueError:
            return True
        return False

    def test_seal_binds_the_whole_chain_to_a_key(self):
        self.led.append("x", {"i": 0})
        self.assertRegex(seal(self.led, self.key)["key"], "^[0-9a-f]{64}$")
        self.assertEqual(self.led.records()[-1]["key"], key_id(self.pub, public=True))
        self.assertFalse(self.fails(check_seal, self.led.records(), self.pub))
        self.assertTrue(self.fails(check_seal, self.led.records(), self.other))
        self.led.append("x", {"i": 1})
        self.assertTrue(self.fails(check_seal, self.led.records(), self.pub))  # unsealed tail
        seal(self.led, self.key)
        self.assertFalse(self.fails(check_seal, self.led.records(), self.pub))
        recs = self.led.records()
        forged = [dict(recs[0], i=9)]  # rewrite history, re-chain it, reuse the old seals
        for r in recs[1:]:
            forged.append(dict(r, prev=rid(forged[-1])))
        self.assertTrue(self.fails(check_seal, forged, self.pub))

    def test_witness_sees_rollback_which_a_seal_cannot(self):
        raws = []
        for i in range(3):
            self.led.append("x", {"i": i})
            seal(self.led, self.key)
            witness(self.wit, self.led.records())
            raws.append(self.led.path.read_bytes())
        self.assertFalse(self.fails(check_witness, self.wit, self.led.records()))
        self.led.path.write_bytes(raws[1])  # roll back to an earlier, validly sealed state
        self.assertFalse(self.fails(check_seal, self.led.records(), self.pub))
        self.assertTrue(self.fails(check_witness, self.wit, self.led.records()))
        self.led.path.write_bytes(raws[2].rstrip(b"\n").rsplit(b"\n", 1)[0] + b"\n")  # exactly one record short
        self.assertTrue(self.fails(check_witness, self.wit, self.led.records()))
        self.led.path.write_bytes(raws[2])
        self.led.append("x", {"i": 3})  # extended without telling the witness
        self.assertTrue(self.fails(check_witness, self.wit, self.led.records()))
        other = Ledger(Path(self.tmp.name, "other"))  # another history of the same length, also validly sealed
        for i in range(3):
            other.append("x", {"i": i + 10})
            seal(other, self.key)
        self.assertFalse(self.fails(check_seal, other.records(), self.pub))
        self.assertTrue(self.fails(check_witness, self.wit, other.records()))


if __name__ == "__main__":
    unittest.main()
