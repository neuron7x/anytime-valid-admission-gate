#!/usr/bin/env python3
"""Each line below removes one safeguard from the source and names the test that must then fail.

The unit tests of the core are measured wholesale by tools/self_calibrate.sh. The safeguards of the gate,
the sandbox and the command line are few and specific, so they are listed here one by one: a safeguard
without a test that notices its removal is not a safeguard. Exit status 1 if any mutant survives.
Usage: tools/mutants.py [substring-of-file-name ...]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MUTANTS = [  # (file, original text, replacement, test that must fail)
    ("gate.py", "        replay(recs)  # this is what a training run loads", "        pass  # this is what a training run loads", "forged_decision"),
    ("gate.py", "        replay(recs)  # a decision that does not follow", "        pass  # a decision that does not follow", "forged_decision"),
    ("gate.py", "if not all(Decimal(value).is_finite() for value in parsed.values()):", "if False:", "downstream_tripwire"),
    ("gate.py", 'if kind == "canary" and r["confirmed"] is not False:', 'if kind == "canary":', "canary_basis_releases"),
    ("gate.py", "default=PPB)", "default=0)", "canary_basis_releases"),
    ("gate.py", "eps = max((eps_upper", "eps = min((eps_upper", "worst_stratum"),
    ("gate.py", '- len(s["wrong"]), 0)\n        total', ", 0)\n        total", "worst_stratum"),
    ("gate.py", 'if audit is None or audit["upto"] != s["last"]:', "if audit is None:", "reference_basis"),
    ("gate.py", 'share = spend(policy["alpha"], s["looks"])', 'share = spend(policy["alpha"], 1)', "reference_basis"),
    ("gate.py", '(hyper_upper(found, audit["size"], audit["n"], share) if share else audit["size"]) - found', "0", "reference_basis"),
    ("gate.py", 'ok = bool(pending(s)) and precision >= policy["min_precision"]', "ok = bool(pending(s))", "without_a_reference"),
    ("gate.py", "return [] if s[\"dead\"] else [i for i in s[\"accepted\"][:s[\"upto\"]] if i not in s[\"wrong\"]]",
     "return [i for i in s[\"accepted\"][:s[\"upto\"]] if i not in s[\"wrong\"]]", "downstream_tripwire"),
    ("gate.py", 'return [i for i in s["accepted"][s["upto"]:] if i not in s["wrong"]]', 'return s["accepted"][s["upto"]:]', "every_look_is_charged"),
    ("gate.py", 'if s["dead"]:\n            raise', 'if False:\n            raise', "canary_basis_releases"),
    ("gate.py", 'if s["policy"] is None:', "if False:", "canary_basis_releases"),
    ("gate.py", 'if state(self.led.records(), suite.id, gen)["policy"]:', "if False:", "canary_basis_releases"),
    ("gate.py", "if stored.name in seen:", "if False:", "canary_basis_releases"),
    ("gate.py", "if tree_hash(path) != path.name:\n            raise", "if False:\n            raise", "deep_verification"),
    ("gate.py", "if again is None or tree_id(again) != r[\"mutant\"]:", "if False:", "deep_verification"),
    ("gate.py", "if not path.name.startswith(\".\") and tree_hash(path) != path.name:", "if False:", "deep_verification"),
    ("gate.py", 'if set(given) != set(ids) or not set(given.values()) <= {"ok", "wrong"}:', "if False:", "reference_basis"),
    ("gate.py", "return hyper_rejects(wrong, draw[\"size\"], max(s[\"bound\"] - s[\"found\"], 0), draw[\"n\"], share)", "return False", "canary_basis_releases"),
    ("gate.py", "ok = all(r.get(k) == v for k, v in expect.items())", "ok = True", "replays_every_decision"),
    ("gate.py", '                    and set(r["wrong"]) <= set(drawn(recs, draw)) \\\n', "", "replays_every_decision"),
    ("gate.py", "and r[\"falsified\"] == refuted(recs, draw, len(r[\"wrong\"]))", "", "replays_every_decision"),
    ("gate.py", 'if metric not in s["policy"]["limits"] or snapshot not in s["manifests"]:', "if False:", "downstream_tripwire"),
    ("gate.py", "violated = Decimal(value) > Decimal(", "violated = Decimal(value) > 10**9 * Decimal(", "downstream_tripwire"),
    ("gate.py", "wrong = [i for i in ids if not oracle.accepts(self.objects / i)[0]]", "wrong = []", "canary_basis_releases"),
    ("gate.py", "confirmed = None if oracle is None else not oracle.accepts(stored)[0]", "confirmed = None", "canary_basis_releases"),
    ("sandbox.py", '"--net", ', "", "no_network"),
    ("sandbox.py", '"--pid", "--fork",\n            "--kill-child", ', "", "outlives"),
    ("sandbox.py", "do mount -o remount,bind,ro \"$m\" || exit 1; done", "do :; done", "read_only"),
    ("sandbox.py", 'exec unshare --user --map-user="$uid" --map-group="$gid" -- env', "exec env", "read_only"),
    ("sandbox.py", 'env={"PATH": PATH})', "env=None)", "host_is_invisible"),
    ("sandbox.py", 'cd "$root" && pivot_root . old && umount -l /old && rmdir /old && cd /tmp', "cd /tmp", "host_is_invisible"),
    ("sandbox.py", 'f"--as={mem_mb * 2**20}", ', "", "memory_and_scratch"),
    ("sandbox.py", 'size=${size}m,', "", "memory_and_scratch"),
    ("sandbox.py", "while len(codes) < self.repeats and codes == [0] * len(codes):", "while not codes:", "repeats_stop"),
    ("sandbox.py", 'if "{sample}" not in cmd and "{file}" not in cmd:', "if False:", "measured_ingredient"),
    ("sandbox.py", '"exe": sha(Path(exe).resolve().read_bytes()),', '"exe": "",', "measured_ingredient"),
    ("sandbox.py", '"timeout": timeout, "repeats": repeats, "mem_mb": mem_mb,', '"timeout": timeout, "repeats": repeats,', "measured_ingredient"),
    ("cli.py", "if not (a.head or a.witness or a.pubkey):", "if False:", "needs_an_anchor"),
    ("cli.py", "    replay(recs)\n", "", "replays_every_decision"),
    ("cli.py", "        check_seal(recs, a.pubkey)", "        pass", "seal_and_witness"),
    ("cli.py", "        check_witness(a.witness, recs)", "        pass", "seal_and_witness"),
    ("cli.py", "                if a.key:\n                    seal(gate.led, a.key)", "                pass", "seal_and_witness"),
    ("ledger.py", "ts = int(os.environ.get(\"SOURCE_DATE_EPOCH\") or time.time())", "ts = time.time_ns() // 1000", "same_inputs_same_clock"),
]


def fails(test: str, file: str = "", old: str = "", new: str = "") -> bool | None:
    """Run one test against a copy of the source with one replacement. None if the replacement is stale."""
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("avag", "tests"):
            shutil.copytree(ROOT / name, Path(tmp, name), ignore=shutil.ignore_patterns("__pycache__"))
        if file:
            target = Path(tmp, "avag", file)
            source = target.read_text()
            if source.count(old) != 1:
                return None
            target.write_text(source.replace(old, new))
        done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-k", test],
                              cwd=tmp, capture_output=True, text=True)
        if "Ran 0 tests" in done.stderr:
            raise SystemExit(f"no test matches {test!r}")
        return done.returncode != 0


def main() -> int:
    chosen = [m for m in MUTANTS if not sys.argv[1:] or any(arg in m[0] for arg in sys.argv[1:])]
    for test in sorted({m[3] for m in chosen}):  # control: a test that fails on the real source proves nothing
        if fails(test):
            raise SystemExit(f"control failed: {test!r} does not pass on the unmodified source")
    survivors = 0
    for file, old, new, test in chosen:
        outcome = fails(test, file, old, new)
        survivors += outcome is not True
        label = {True: "killed  ", False: "SURVIVED", None: "STALE   "}[outcome]
        print(f"{label}  {file}: {old[:60]!r} -> {new[:30]!r}  [{test}]", flush=True)
    print(f"{len(chosen) - survivors} of {len(chosen)} safeguard removals were noticed")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
