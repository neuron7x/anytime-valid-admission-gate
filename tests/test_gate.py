"""End-to-end stories in a world whose truth is known (tests/scenario.py). Every verifier run is sandboxed."""
import json
import tempfile
import unittest
from pathlib import Path

from avag import __version__
from avag.canon import canonical, sha
from scenario import World, avag


def records(world: World) -> list[dict]:
    return [json.loads(line) for line in (world.home / "ledger.jsonl").read_text().splitlines()]


def head(world: World) -> str:
    return avag("--home", world.home, "head")[1].strip()


class Story(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = World(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_canary_basis_releases_until_the_generator_drifts_and_an_audit_refutes_it(self):
        """Calibrated on a generator that was right, the bound keeps admitting after the generator starts
        producing samples in a hole of the verifier. A reference audit refutes the bound; the pair is closed."""
        w, gen = self.w, ("--generator", "g")
        self.assertEqual(w.gate("check", *gen, *w.samples(0, 1, 0))[0], 1)  # no policy, no verdict
        self.assertEqual(w.gate("policy", *gen, "--basis", "canary", "--min-precision", "0.4", "--audit-n", 400)[0], 0)
        self.assertEqual(w.gate("policy", *gen, "--basis", "canary", "--min-precision", "0.1")[0], 1)  # immutable
        self.assertEqual(w.gate("release", *gen)[0], 1)  # nothing pending
        self.assertEqual(w.gate("check", *gen, *w.samples(0, 40, 0))[0], 0)
        self.assertEqual(w.gate("check", *gen, *w.samples(0, 1, 0))[0], 1)  # duplicate
        self.assertEqual(w.gate("release", *gen)[0], 1)  # accepted by the verifier, but no canaries: refused
        self.assertEqual(w.gate("calibrate", "--n", 250, *w.oracle)[0], 0)
        canaries = [r for r in records(w) if r["kind"] == "canary"]
        counted = [r for r in canaries if r["confirmed"]]
        self.assertEqual((len(counted), sum(r["accepted"] for r in counted)), (250, 0))
        self.assertEqual({r["op"] for r in counted}, {"relop", "arith", "logic", "const", "drop"})
        self.assertTrue(any(r["confirmed"] is False and r["accepted"] for r in canaries))  # equivalent mutants set aside
        self.assertEqual(w.gate("release", *gen)[0], 0)
        self.assertEqual(w.gate("check", *gen, *w.samples(40, 0, 40))[0], 0)  # drift: 40 wrong samples, all accepted
        self.assertEqual(w.gate("release", *gen)[0], 0)  # the stale calibration still admits
        release = records(w)[-1]
        self.assertTrue(release["released"] and 0 < release["wrong_bound"] < 40)
        self.assertEqual(len(w.ids("g")), 80)
        self.assertEqual(w.gate("audit", *gen, "--pool", "released", *w.oracle)[0], 2)  # a census finds 40 wrong
        self.assertEqual(len(records(w)[-1]["wrong"]), 40)
        self.assertEqual(w.ids("g"), [])
        for op in (("check", *gen, *w.samples(500, 1, 0)), ("release", *gen), ("audit", *gen)):
            self.assertEqual(w.gate(*op)[0], 1)  # closed for good
        self.assertEqual(avag("--home", w.home, "verify", "--head", head(w), "--deep")[0], 0)

    def test_confirmed_canaries_inherit_the_defect_of_a_wrong_parent_and_expose_the_hole(self):
        """Once wrong samples are among the accepted, their truth-preserving mutants are still wrong, the
        reference says so, the verifier accepts them, and the measured false-accept rate closes the gate."""
        w, gen = self.w, ("--generator", "g")
        w.gate("policy", *gen, "--basis", "canary", "--min-precision", "0.5")
        w.gate("check", *gen, *w.samples(0, 20, 20))
        self.assertEqual(w.gate("calibrate", "--n", 60, *w.oracle)[0], 0)
        self.assertGreater(sum(r["accepted"] for r in records(w) if r["kind"] == "canary" and r["confirmed"]), 0)
        self.assertEqual(w.gate("release", *gen)[0], 1)

    def test_without_a_reference_equivalent_mutants_count_against_the_verifier(self):
        w, gen = self.w, ("--generator", "g")
        w.gate("policy", *gen, "--basis", "canary", "--min-precision", "0.5")
        w.gate("check", *gen, *w.samples(0, 20, 0))
        self.assertEqual(w.gate("calibrate", "--n", 60)[0], 0)
        canaries = [r for r in records(w) if r["kind"] == "canary"]
        self.assertTrue(all(r["confirmed"] is None for r in canaries) and any(r["accepted"] for r in canaries))
        self.assertEqual(w.gate("release", *gen)[0], 1)
        self.assertIn("a release now: no", w.gate("status", *gen)[1])

    def test_reference_basis_census_and_sample(self):
        w = self.w
        policy = ("--basis", "reference", "--min-precision", "0.95")
        w.gate("policy", "--generator", "census", *policy, "--audit-n", 400)
        w.gate("check", "--generator", "census", *w.samples(0, 30, 10))
        self.assertEqual(w.gate("release", "--generator", "census")[0], 1)  # no audit of the pending batch
        self.assertEqual(w.gate("audit", "--generator", "census", "--pool", "pending", *w.oracle)[0], 0)
        self.assertEqual(w.gate("release", "--generator", "census")[0], 0)
        self.assertEqual((records(w)[-1]["wrong_bound"], records(w)[-1]["precision_lower"]), (0, 10**9))
        self.assertEqual(len(w.ids("census")), 30)  # exactly the correct ones

        w.gate("policy", "--generator", "sampled", "--basis", "reference", "--min-precision", "0.9", "--audit-n", 40)
        w.gate("check", "--generator", "sampled", *w.samples(100, 60, 0))
        code, listing = w.gate("audit", "--generator", "sampled", "--pool", "pending")  # draw only, labels by hand
        drawn = [line.split()[0] for line in listing.splitlines()]
        self.assertEqual((code, len(drawn), len(set(drawn))), (0, 40, 40))
        labels = w.root / "labels"
        labels.write_text("".join(f"{i} ok\n" for i in drawn[:-1]))
        self.assertEqual(w.gate("audit", "--generator", "sampled", "--labels", labels)[0], 1)  # one id missing
        labels.write_text("".join(f"{i} ok\n" for i in drawn))
        self.assertEqual(w.gate("audit", "--generator", "sampled", "--labels", labels)[0], 0)
        w.gate("check", "--generator", "sampled", *w.samples(200, 1, 0))
        self.assertEqual(w.gate("release", "--generator", "sampled")[0], 1)  # the batch changed after the draw
        w.gate("audit", "--generator", "sampled", "--pool", "pending", *w.oracle)
        self.assertEqual(w.gate("release", "--generator", "sampled")[0], 0)
        last = records(w)[-1]  # the second look at pending samples pays the second share: 0 wrong in 40 of 61
        self.assertEqual((last["share"], last["wrong_bound"], last["accepted"]), (7599088, 4, 61))
        self.assertEqual(avag("--home", w.home, "verify", "--head", head(w), "--deep")[0], 0)

    def test_downstream_tripwire(self):
        w, gen = self.w, ("--generator", "g")
        w.gate("policy", *gen, "--basis", "reference", "--min-precision", "0.9", "--audit-n", 400, "--limit", "tail_ppl=12.5")
        w.gate("check", *gen, *w.samples(0, 10, 0))
        w.gate("audit", *gen, "--pool", "pending", *w.oracle)
        w.gate("release", *gen)
        snapshot = w.gate("released", *gen)[1].split()[-1]
        report = lambda *kv: w.gate("report", *gen, "--manifest", kv[0], "--metric", kv[1], "--value", kv[2])[0]
        self.assertEqual(report("0" * 64, "tail_ppl", "11"), 1)  # not a snapshot this pair ever released
        self.assertEqual(report(snapshot, "vendi", "1"), 1)  # no pre-registered limit for this metric
        self.assertEqual(w.gate("policy", "--generator", "h", "--basis", "canary", "--min-precision", "0.9",
                                "--limit", "x=NaN")[0], 1)  # a limit nothing can exceed is refused
        self.assertEqual(report(snapshot, "tail_ppl", "12.5"), 0)
        self.assertEqual(len(w.ids("g")), 10)
        self.assertEqual(report(snapshot, "tail_ppl", "12.6"), 2)
        self.assertEqual(w.ids("g"), [])


class Integrity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def small(self, name: str) -> World:
        w = World(Path(self.tmp.name, name))
        w.gate("policy", "--generator", "g", "--basis", "reference", "--min-precision", "0.9", "--audit-n", 400)
        w.gate("check", "--generator", "g", *w.samples(0, 6, 2))
        w.gate("calibrate", "--n", 10)
        w.gate("audit", "--generator", "g", "--pool", "pending", *w.oracle)
        w.gate("release", "--generator", "g")
        w.gate("audit", "--generator", "g", "--pool", "released", *w.oracle)
        return w

    def forge(self, w: World, change, keep: int | None = None) -> str:
        """Rewrite the ledger as a writer could: apply `change` to each record, re-chain, return the new head."""
        lines, prev = [], "0" * 64
        for r in records(w)[:keep]:
            lines.append(canonical(dict(r, prev=prev, **change(r))))
            prev = sha(lines[-1])
        (w.home / "ledger.jsonl").write_bytes(b"\n".join(lines) + b"\n")
        return prev

    def test_same_inputs_same_clock_same_ledger(self):
        one, two = self.small("one"), self.small("two")
        self.assertEqual((one.home / "ledger.jsonl").read_bytes(), (two.home / "ledger.jsonl").read_bytes())
        self.assertEqual((records(one)[0]["version"], records(one)[0]["spec"]["cmd"]), (__version__, "sh {suite}/check.sh {file}"))
        self.assertEqual([r["kind"] for r in records(one)],
                         ["policy"] + ["verdict"] * 8 + ["calibration"] + ["canary"] * 10 + ["draw", "audit", "release", "draw", "audit"])

    def test_verification_needs_an_anchor_and_replays_every_decision(self):
        w = self.small("w")
        self.assertEqual(avag("--home", w.home, "verify")[0], 1)  # unanchored
        self.assertEqual(avag("--home", w.home, "verify", "--head", "0" * 64)[0], 1)
        self.assertEqual(avag("--home", w.home, "verify", "--head", head(w), "--deep")[0], 0)
        original = (w.home / "ledger.jsonl").read_bytes()
        for field, value in (("released", False), ("wrong_bound", 1), ("precision_lower", 1), ("manifest", "0" * 64)):
            forged = self.forge(w, lambda r, f=field, v=value: {f: v} if r["kind"] == "release" else {})
            self.assertEqual(avag("--home", w.home, "verify", "--head", forged)[0], 1, field)
        (w.home / "ledger.jsonl").write_bytes(original)
        first, last = [r["seq"] for r in records(w) if r["kind"] == "audit"]
        changes = (  # an audit that hides a wrong sample; one that names an undrawn sample; one that flips its verdict
            (None, lambda r: {"wrong": r["wrong"][:1]} if r["seq"] == first else {}),
            (first + 1, lambda r: {"wrong": r["wrong"] + ["f" * 64]} if r["seq"] == first else {}),
            (None, lambda r: {"falsified": True} if r["seq"] == last else {}))
        for keep, change in changes:
            forged = self.forge(w, change, keep)
            self.assertEqual(avag("--home", w.home, "verify", "--head", forged)[0], 1)
            (w.home / "ledger.jsonl").write_bytes(original)
        self.assertEqual(avag("--home", w.home, "verify", "--head", self.forge(w, lambda r: {}))[0], 0)  # the forger itself is sound

    def test_a_forged_decision_never_reaches_the_training_buffer(self):
        w = self.small("w")
        self.assertEqual(len(w.ids("g")), 6)
        self.forge(w, lambda r: {"wrong_bound": 1} if r["kind"] == "release" else {})  # chain intact, decision false
        for op in (("released", "--generator", "g"), ("check", "--generator", "g", *w.samples(700, 1, 0))):
            self.assertEqual(w.gate(*op)[0], 1)

    def test_deep_verification_rehashes_objects_and_regenerates_canaries(self):
        w = self.small("w")
        late = w.samples(900, 1, 0)  # judged after the calibration, so no canary descends from it
        w.gate("check", "--generator", "g", *late)
        victim = next(p for p in (w.home / "objects").rglob("claims.txt") if p.read_bytes() == late[0].read_bytes())
        victim.write_bytes(victim.read_bytes() + b"1 == 1\n")
        self.assertEqual(avag("--home", w.home, "verify", "--head", head(w))[0], 0)
        self.assertEqual(avag("--home", w.home, "verify", "--head", head(w), "--deep")[0], 1)
        code, out = w.gate("check", "--generator", "g", *w.samples(0, 6, 2), *late)
        self.assertEqual((code, out.count("DUPLICATE")), (1, 8))  # the gate stops at the corrupt object, it does not shrug
        victim.write_bytes(late[0].read_bytes())
        self.assertEqual(avag("--home", w.home, "verify", "--head", head(w), "--deep")[0], 0)
        swap = lambda r: {"op": "drop" if r["op"] != "drop" else "const"} if r["kind"] == "canary" else {}
        self.assertEqual(avag("--home", w.home, "verify", "--head", self.forge(w, swap), "--deep")[0], 1)

    def test_seal_and_witness_through_the_command_line(self):
        import subprocess
        d = Path(self.tmp.name)
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", d / "k"], check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", d / "k", "-pubout", "-out", d / "k.pub"], check=True, capture_output=True)
        w = World(d / "w")
        pre = ("--key", d / "k", "--witness", d / "witness")
        w.gate("policy", "--generator", "g", "--basis", "canary", "--min-precision", "0.9", pre=pre)
        w.gate("check", "--generator", "g", *w.samples(0, 3, 0), pre=pre)
        w.gate("status", "--generator", "g", pre=pre)  # a read writes nothing, so it seals nothing
        self.assertEqual([r["kind"] for r in records(w)], ["policy", "seal", "verdict", "verdict", "verdict", "seal"])
        self.assertEqual(len((d / "witness").read_text().splitlines()), 2)
        self.assertEqual(avag("--home", w.home, "--witness", d / "witness", "verify", "--pubkey", d / "k.pub")[0], 0)
        w.gate("check", "--generator", "g", *w.samples(10, 1, 0))  # a write without the key
        self.assertEqual(avag("--home", w.home, "verify", "--pubkey", d / "k.pub")[0], 1)
        self.assertEqual(avag("--home", w.home, "--witness", d / "witness", "verify")[0], 1)


if __name__ == "__main__":
    unittest.main()
