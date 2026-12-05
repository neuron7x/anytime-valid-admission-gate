"""Verifier-calibrated admission gate with a tamper-evident ledger. Standard library only.

A sample is released to the training buffer only if (1) this process ran the verifier on it and saw
exit code 0, and (2) the verifier's false-positive rate, measured on known-wrong canaries, bounds the
share of wrong samples in the released batch. Nothing the caller merely asserts can open the gate.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

ZERO = "0" * 64
PPM = 1_000_000
MAX_LINE = 65536


# ---------------------------------------------------------------- identity

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(obj) -> bytes:
    """RFC 8785 (JCS) bytes, on the subset where Python's json emits exactly JCS:
    str, bool, None, int with |int| < 2**53, list, dict with ASCII keys. Floats are rejected."""
    def check(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if not (isinstance(k, str) and k.isascii()):
                    raise TypeError(f"key must be an ASCII string: {k!r}")
                check(v)
        elif isinstance(o, list):
            for v in o:
                check(v)
        elif isinstance(o, int) and not isinstance(o, bool):
            if abs(o) >= 2**53:
                raise TypeError(f"integer outside the I-JSON range: {o}")
        elif not (o is None or isinstance(o, (str, bool))):
            raise TypeError(f"not canonicalizable: {type(o).__name__}")
    check(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def tree_hash(path: Path) -> str:
    """Content address of a file or directory: SHA-256 over the sorted (relative path, file hash) list."""
    paths = [path] if path.is_file() else sorted(path.rglob("*"))
    if path.is_symlink() or any(p.is_symlink() for p in paths):
        raise ValueError(f"symlink in {path}")
    entries = sorted([p.relative_to(path).as_posix(), sha(p.read_bytes())] for p in paths if p.is_file())
    if not entries:
        raise ValueError(f"no files at {path}")
    return sha(canonical(entries))


# ---------------------------------------------------------------- statistics

def _pmf(i: int, n: int, p: float) -> float:
    return math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                    + i * math.log(p) + (n - i) * math.log1p(-p))


def cp_upper(k: int, n: int, alpha: float) -> float:
    """One-sided Clopper-Pearson upper confidence bound on a binomial proportion: k events in n trials."""
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if math.fsum(_pmf(i, n, mid) for i in range(k + 1)) > alpha else (lo, mid)
    return hi


def cp_lower(k: int, n: int, alpha: float) -> float:
    return 1.0 - cp_upper(n - k, n, alpha)


def precision_lower(false_accepts: int, canaries: int, candidates: int, accepted: int, alpha: float) -> float:
    """Lower bound, at confidence >= 1 - 2*alpha, on the share of correct samples among the accepted.

    Step 1: verifier false-positive rate <= eps_u (Clopper-Pearson on the canaries).
    Step 2: false accepts in the batch <= f, the (1 - alpha) quantile of Binomial(candidates, eps_u).
    """
    eps_u = cp_upper(false_accepts, canaries, alpha)
    if accepted == 0 or eps_u >= 1.0:
        return 0.0
    f, cdf = 0, _pmf(0, candidates, eps_u)
    while cdf < 1 - alpha and f < candidates:
        f += 1
        cdf += _pmf(f, candidates, eps_u)
    return max(0.0, 1.0 - f / accepted)


# ---------------------------------------------------------------- ledger

class Ledger:
    """Append-only JSONL hash chain: every line carries the SHA-256 of the line before it."""

    def __init__(self, path):
        self.path = Path(path)

    def records(self) -> list[dict]:
        """Return all records after re-verifying the whole chain; raise ValueError at the first defect."""
        *lines, tail = (self.path.read_bytes() if self.path.exists() else b"").split(b"\n")
        out, prev = [], ZERO
        for i, line in enumerate(lines):
            try:
                rec = json.loads(line)
                ok = canonical(rec) == line and rec["seq"] == i and rec["prev"] == prev
            except (ValueError, TypeError, KeyError):
                ok = False
            if not ok:
                raise ValueError(f"ledger broken at line {i}")
            out.append(rec)
            prev = sha(line)
        if tail:
            raise ValueError("ledger ends in a partial line")
        return out

    def append(self, kind: str, body: dict) -> dict:
        with open(self.path, "ab+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(max(0, f.seek(0, 2) - MAX_LINE))
            *lines, tail = f.read().split(b"\n")
            if tail:
                raise ValueError("ledger ends in a partial line")
            seq, prev = (json.loads(lines[-1])["seq"] + 1, sha(lines[-1])) if lines else (0, ZERO)
            line = canonical({"seq": seq, "prev": prev, "ts": int(time.time()), "kind": kind, **body})
            if len(line) >= MAX_LINE:
                raise ValueError("record too large")
            f.write(line + b"\n")
        return json.loads(line)


# ---------------------------------------------------------------- verifier

def _suite(a) -> str:
    """Identity of a verifier: its files, its command line, its timeout and its repeat count."""
    if "{sample}" not in a.cmd:
        raise ValueError("--cmd must contain {sample}")
    return sha(canonical({"cmd": a.cmd, "files": tree_hash(a.suite), "timeout": a.timeout, "repeats": a.repeats}))


def _accepts(a, sample: Path) -> tuple[bool, list]:
    """Run the verifier here, `repeats` times. Accept only if every run exits 0 within the timeout."""
    argv = [w.replace("{suite}", str(a.suite.resolve())).replace("{sample}", str(sample.resolve()))
            for w in shlex.split(a.cmd)]
    codes = []
    for _ in range(a.repeats):
        try:
            codes.append(subprocess.run(argv, capture_output=True, timeout=a.timeout,
                                        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}).returncode)
        except subprocess.TimeoutExpired:
            codes.append(None)
    return all(c == 0 for c in codes), codes


def _split(recs: list[dict], sid: str, gen: str) -> tuple[list[str], list[dict]]:
    """One generator's history under one suite -> (released sample ids, pending verdicts).
    A successful release moves pending accepted samples out; a falsifying audit revokes them all."""
    released, pending = [], []
    for r in recs:
        if r.get("suite") != sid or r.get("generator") != gen:
            continue
        if r["kind"] == "verdict":
            pending.append(r)
        elif r["kind"] == "release" and r["released"]:
            released += [v["sample"] for v in pending if v["accepted"]]
            pending = []
        elif r["kind"] == "audit" and r["falsified"]:
            released = []
    return released, pending


# ---------------------------------------------------------------- operations

def calibrate(a, led: Ledger) -> int:
    """measure the verifier's false-positive rate on a directory of known-wrong samples"""
    sid, canary_id, canaries = _suite(a), tree_hash(a.canaries), sorted(a.canaries.iterdir())
    k = sum(_accepts(a, c)[0] for c in canaries)
    if _suite(a) != sid or tree_hash(a.canaries) != canary_id:
        raise ValueError("suite or canaries changed during the run; nothing recorded")
    led.append("calibration", {"suite": sid, "canaries": canary_id, "n": len(canaries), "false_accepts": k})
    print(f"false accepts {k}/{len(canaries)}; eps_upper {cp_upper(k, len(canaries), 0.05):.6f} at alpha 0.05")
    return 0


def check(a, led: Ledger) -> int:
    """run the verifier on candidate samples and record every verdict, accepted or not"""
    sid = _suite(a)
    seen = {r["sample"] for r in led.records() if r["kind"] == "verdict" and r["suite"] == sid}
    verdicts, clean = [], True
    for path in a.samples:
        sample = tree_hash(path)
        if sample in seen:
            print(f"DUPLICATE {sample} {path}")
            clean = False
            continue
        seen.add(sample)
        ok, codes = _accepts(a, path)
        if tree_hash(path) != sample:
            raise ValueError(f"verifier modified the sample {path}; nothing recorded")
        verdicts.append({"suite": sid, "generator": a.generator, "sample": sample, "exit_codes": codes, "accepted": ok})
        print(f"{'ACCEPT' if ok else 'REJECT'} {sample} {path}")
    if _suite(a) != sid:
        raise ValueError("suite changed during the run; nothing recorded")
    for v in verdicts:
        led.append("verdict", v)
    return 0 if clean and all(v["accepted"] for v in verdicts) else 1


def release(a, led: Ledger) -> int:
    """release the pending accepted samples if the precision bound clears --min-precision"""
    sid, recs = _suite(a), led.records()
    cal = next((r for r in reversed(recs) if r["kind"] == "calibration" and r["suite"] == sid), None)
    if cal is None:
        raise ValueError("no calibration for this suite: no evidence, no release")
    falsified = any(r["kind"] == "audit" and r["falsified"] and r["suite"] == sid
                    and r["generator"] == a.generator and r["seq"] > cal["seq"] for r in recs)
    pending = _split(recs, sid, a.generator)[1]
    n, m = len(pending), sum(v["accepted"] for v in pending)
    bound = 0 if falsified else math.floor(precision_lower(cal["false_accepts"], cal["n"], n, m, a.alpha) * PPM)
    ok = m > 0 and bound >= round(a.min_precision * PPM)
    led.append("release", {"suite": sid, "generator": a.generator, "calibration": cal["seq"], "candidates": n,
                           "accepted": m, "alpha_ppm": round(a.alpha * PPM),
                           "min_precision_ppm": round(a.min_precision * PPM), "precision_lower_ppm": bound,
                           "falsified": falsified, "released": ok})
    print(f"{'RELEASED' if ok else 'REFUSED'} {m}/{n} accepted; precision >= {bound / PPM:.6f}"
          + ("; calibration falsified by audit, recalibrate" if falsified else ""))
    return 0 if ok else 1


def released(a, led: Ledger) -> int:
    """print the sample ids the training buffer may load"""
    print("\n".join(_split(led.records(), _suite(a), a.generator)[0]))
    return 0


def audit(a, led: Ledger) -> int:
    """record an independent audit of released samples; exit 2 if it refutes the precision bound"""
    if not 0 <= a.wrong <= a.n:
        raise ValueError("need 0 <= --wrong <= --n")
    sid, recs = _suite(a), led.records()
    rel = next((r for r in reversed(recs) if r["kind"] == "release" and r["released"]
                and r["suite"] == sid and r["generator"] == a.generator), None)
    if rel is None:
        raise ValueError("nothing released for this suite and generator")
    err_l = cp_lower(a.wrong, a.n, a.alpha)
    falsified = err_l > 1 - rel["precision_lower_ppm"] / PPM
    led.append("audit", {"suite": sid, "generator": a.generator, "release": rel["seq"], "n": a.n, "wrong": a.wrong,
                         "alpha_ppm": round(a.alpha * PPM), "error_lower_ppm": math.floor(err_l * PPM),
                         "falsified": falsified})
    print(f"{'FALSIFIED' if falsified else 'CONSISTENT'} audited error >= {err_l:.6f}; "
          f"release claimed error <= {1 - rel['precision_lower_ppm'] / PPM:.6f}")
    return 2 if falsified else 0


def verify(a, led: Ledger) -> int:
    """re-verify the hash chain; with --head, also require that exact head (detects truncation)"""
    recs = led.records()
    head = sha(canonical(recs[-1])) if recs else ZERO
    if a.head and a.head != head:
        raise ValueError(f"head is {head}, expected {a.head}")
    print(f"OK {len(recs)} records; head {head}")
    return 0


# ---------------------------------------------------------------- CLI

def _positive(s: str) -> int:
    if int(s) < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return int(s)


def _prob(s: str) -> float:
    if not 0 < float(s) < 1:
        raise argparse.ArgumentTypeError("must be in (0, 1)")
    return float(s)


def _name(s: str) -> str:
    if not 0 < len(s) <= 128:
        raise argparse.ArgumentTypeError("must be 1..128 characters")
    return s


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pgate", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default="ledger.jsonl")
    sub = ap.add_subparsers(dest="op", required=True)

    def op(fn, generator=True):
        p = sub.add_parser(fn.__name__, help=fn.__doc__)
        p.set_defaults(fn=fn)
        p.add_argument("--suite", required=True, type=Path, help="directory holding the verifier's files")
        p.add_argument("--cmd", required=True, help="verifier command; {suite} and {sample} are substituted")
        p.add_argument("--timeout", type=_positive, default=60, help="seconds per run (default 60)")
        p.add_argument("--repeats", type=_positive, default=2, help="runs per sample, all must agree (default 2)")
        if generator:
            p.add_argument("--generator", required=True, type=_name)
        return p

    op(calibrate, generator=False).add_argument("canaries", type=Path, help="directory of known-wrong samples")
    op(check).add_argument("samples", type=Path, nargs="+")
    p = op(release)
    p.add_argument("--min-precision", required=True, type=_prob)
    p.add_argument("--alpha", type=_prob, default=0.05)
    op(released)
    p = op(audit)
    p.add_argument("--n", required=True, type=_positive, help="released samples audited")
    p.add_argument("--wrong", required=True, type=int, help="of those, found wrong")
    p.add_argument("--alpha", type=_prob, default=0.05)
    p = sub.add_parser("verify", help=verify.__doc__)
    p.set_defaults(fn=verify)
    p.add_argument("--head", help="pinned head hash")

    a = ap.parse_args(argv)
    try:
        return a.fn(a, Ledger(a.ledger))
    except (ValueError, OSError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
