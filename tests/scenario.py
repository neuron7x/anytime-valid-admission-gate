"""A small world with a known truth: files of four arithmetic claims.

verifier  every line is true and there are exactly four lines
oracle    the same, and every number is below 100
hole      a file of true claims with a number >= 100 passes the verifier and is wrong
"""
import contextlib
import io
import os
from pathlib import Path

from avag.cli import main

VERIFIER = 'n=0\nwhile read -r line; do n=$((n + 1)); [ "$(( $line ))" -eq 1 ] || exit 1; done < "$1"\n[ "$n" -eq 4 ] || exit 1\n'
ORACLE = VERIFIER + 'for t in $(tr -cs "0-9" " " < "$1"); do [ "$t" -lt 100 ] || exit 1; done\n'


def avag(*argv, clock: str = "1700000000") -> tuple[int, str]:
    out = io.StringIO()
    os.environ["SOURCE_DATE_EPOCH"] = clock
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main([str(x) for x in argv])
    return code, out.getvalue()


def claim(i: int, wrong: bool = False) -> str:
    a, b, c, d = (100 + i if wrong else 1 + i % 40), 1 + i % 37, 2 + i % 8, 2 + i % 7
    return (f"{a} + {b} == {a + b}\n{c} * {d} == {c * d}\n{i % 50 + 9} - {i % 5 + 2} < {i % 50 + 9}\n"
            f"{i % 9} > {i % 9 + 3} || {i % 60} < {i % 60 + 2}\n")


class World:
    def __init__(self, root: Path):
        self.root, self.home, self.suite = root, root / "home", root / "suite"
        self.suite.mkdir(parents=True)
        (self.suite / "check.sh").write_text(VERIFIER)
        (self.suite / "oracle.sh").write_text(ORACLE)
        self.args = ("--suite", self.suite, "--cmd", "sh {suite}/check.sh {file}", "--timeout", 5, "--repeats", 1)
        self.oracle = ("--oracle-cmd", "sh {suite}/oracle.sh {file}")

    def samples(self, start: int, correct: int, wrong: int) -> list[Path]:
        paths = []
        for i in range(start, start + correct + wrong):
            path = self.root / "out" / str(i) / "claims.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(claim(i, wrong=i >= start + correct))
            paths.append(path)
        return paths

    def gate(self, op: str, *rest, pre=()) -> tuple[int, str]:
        return avag("--home", self.home, *pre, op, *self.args, *rest)

    def ids(self, generator: str) -> list[str]:
        return [line for line in self.gate("released", "--generator", generator)[1].split("\n") if line and line[0] != "#"]
