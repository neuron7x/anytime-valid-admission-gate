"""The sandbox is attacked from inside. If it cannot be built on this machine these tests fail, they do not skip."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from avag.sandbox import Suite, run


class Attacks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        for name in ("suite", "sample"):
            (self.d / name).mkdir()
            (self.d / name / "f").write_text("data\n")
        (self.d / "host-only").write_text("secret\n")

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, script: str, timeout: int = 10, mem_mb: int = 1024):
        return run(["sh", "-c", script], [self.d / "suite", self.d / "sample"], timeout, mem_mb)

    def test_it_runs_and_sees_what_it_was_given(self):
        self.assertEqual(self.sh(f"cat {self.d}/sample/f {self.d}/suite/f >/dev/null && test \"$(pwd)\" = /tmp"), 0)

    def test_sample_suite_and_system_are_read_only(self):
        for target in (f"{self.d}/sample/f", f"{self.d}/suite/f", "/usr/x", "/etc/x"):
            self.assertNotEqual(self.sh(f"echo x >> {target}"), 0)
        self.assertNotEqual(self.sh(f"mount -o remount,bind,rw {self.d}/sample"), 0)
        self.assertNotEqual(self.sh(f"unshare -Urm sh -c 'mount -o remount,bind,rw {self.d}/sample && echo x >> {self.d}/sample/f'"), 0)
        self.assertEqual((self.d / "sample" / "f").read_text() + (self.d / "suite" / "f").read_text(), "data\ndata\n")

    def test_the_host_is_invisible(self):
        self.assertEqual(self.sh(f"test ! -e {self.d}/host-only && test ! -e /home && test ! -e /root"), 0)
        os.environ["AVAG_TEST_LEAK"] = "1"
        self.assertEqual(self.sh('test -z "$AVAG_TEST_LEAK" && test "$HOME" = /tmp'), 0)

    def test_there_is_no_network(self):
        self.assertEqual(self.sh("test \"$(tail -n +3 /proc/net/dev | cut -d: -f1 | tr -d ' ')\" = lo"), 0)

    def test_no_process_outlives_the_run(self):
        marker = f"sleep 31{os.getpid() % 1000:03d}"
        self.assertEqual(self.sh(f"{marker} & exit 0"), 0)
        time.sleep(0.3)
        self.assertEqual(subprocess.run(["pgrep", "-f", marker], capture_output=True).stdout, b"")
        start = time.time()
        self.assertIsNone(self.sh(f"{marker} & sleep 60", timeout=1))
        self.assertLess(time.time() - start, 5)
        time.sleep(0.3)
        self.assertEqual(subprocess.run(["pgrep", "-f", marker], capture_output=True).stdout, b"")

    def test_memory_and_scratch_space_are_capped(self):
        self.assertNotEqual(self.sh("python3 -c 'bytearray(2 * 2**30)'", mem_mb=512), 0)
        self.assertNotEqual(self.sh("dd if=/dev/zero of=/tmp/big bs=1M count=100 2>/dev/null"), 0)
        self.assertEqual(self.sh("dd if=/dev/zero of=/tmp/small bs=1M count=10 2>/dev/null"), 0)


class Identity(unittest.TestCase):
    def test_every_measured_ingredient_changes_the_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for name in ("suite", "pin", "sample"):
                (d / name).mkdir()
                (d / name / "f.txt").write_text("1\n")
            base = dict(files=d / "suite", cmd="grep -q 1 {file}", pins=[], timeout=5, repeats=2, mem_mb=512)
            ids = {Suite(**base).id, Suite(**{**base, "cmd": "grep -q  1 {file}"}).id, Suite(**{**base, "timeout": 6}).id,
                   Suite(**{**base, "repeats": 1}).id, Suite(**{**base, "mem_mb": 513}).id,
                   Suite(**{**base, "pins": [d / "pin"]}).id, Suite(**{**base, "cmd": "cat {file}"}).id}
            (d / "suite" / "f.txt").write_text("2\n")
            ids.add(Suite(**base).id)
            tool = d / "tool"  # an executable outside the suite: only its bytes distinguish the two identities
            for body in ("#!/bin/sh\nexit 0\n", "#!/bin/sh\nexit 1\n"):
                tool.write_text(body)
                tool.chmod(0o755)
                ids.add(Suite(**{**base, "cmd": f"{tool} {{sample}}"}).id)
            self.assertEqual(len(ids), 10)
            self.assertEqual(Suite(**base).id, Suite(**base).id)
            for bad in ("true", "no-such-binary {sample}"):
                with self.assertRaises(ValueError):
                    Suite(**{**base, "cmd": bad})

    def test_repeats_stop_at_the_first_failure_and_file_placeholder_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for name in ("suite", "one", "two"):
                (d / name).mkdir()
                (d / name / "a.txt").write_text("1\n")
            (d / "two" / "b.txt").write_text("1\n")
            suite = Suite(d / "suite", "grep -q 1 {file}", [], 5, 3, 512)
            self.assertEqual(suite.accepts(d / "one"), (True, [0, 0, 0]))
            self.assertEqual(suite.accepts(d / "two")[0], False)  # {file} is undefined for two files
            self.assertEqual(Suite(d / "suite", "grep -q 2 {file}", [], 5, 3, 512).accepts(d / "one"), (False, [1]))
            self.assertEqual(Suite(d / "suite", "grep -rq 1 {sample}", [], 5, 1, 512).accepts(d / "two"), (True, [0]))
            self.assertEqual(Suite(d / "suite", "sh -c 'sleep 5' {sample}", [], 1, 2, 512).accepts(d / "one"), (False, [None]))


if __name__ == "__main__":
    unittest.main()
