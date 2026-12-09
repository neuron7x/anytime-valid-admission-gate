"""Command line. Exit codes: 0 done, 1 refused or rejected, 2 a bound was refuted and the pair is closed."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .gate import Gate, replay
from .ledger import ZERO, check_seal, check_witness, rid, seal, witness
from .sandbox import Suite


def _positive(text: str) -> int:
    if int(text) < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return int(text)


def _suite(a) -> Suite:
    return Suite(a.suite, a.cmd, a.pin, a.timeout, a.repeats, a.mem_mb)


def _oracle(a) -> Suite | None:
    return Suite(a.oracle_suite or a.suite, a.oracle_cmd, a.pin, a.timeout, a.repeats, a.mem_mb) if a.oracle_cmd else None


def verify(a, gate: Gate) -> int:
    """re-verify chain, anchors and every decision; refuses to run without an anchor"""
    if not (a.head or a.witness or a.pubkey):
        raise ValueError("unanchored verification proves nothing: give --head, --witness or --pubkey")
    recs = gate.led.records()
    head = rid(recs[-1]) if recs else ZERO
    if a.head and a.head != head:
        raise ValueError(f"head is {head}, expected {a.head}")
    if a.witness:
        check_witness(a.witness, recs)
    if a.pubkey:
        check_seal(recs, a.pubkey)
    replay(recs)
    if a.deep:
        gate.deep(recs)
    print(f"OK {len(recs)} records; head {head}")
    return 0


def head(a, gate: Gate) -> int:
    """print the head hash after checking the chain, for pinning"""
    recs = gate.led.records()
    print(rid(recs[-1]) if recs else ZERO)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="avag", description=__doc__.split("\n")[0])
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("--home", type=Path, default=Path(".avag"), help="ledger and object store (default .avag)")
    ap.add_argument("--key", type=Path, help="Ed25519 private key (PEM): seal the ledger after every write")
    ap.add_argument("--witness", type=Path, help="file outside the writer's reach: append every new head to it")
    sub = ap.add_subparsers(dest="op", required=True)

    def op(name: str, call, generator: bool = True, oracle: bool = False):
        p = sub.add_parser(name, help=getattr(Gate, name).__doc__)
        p.set_defaults(call=call, writes=name not in ("released", "status"))
        p.add_argument("--suite", required=True, type=Path, help="directory holding the verifier's files")
        p.add_argument("--cmd", required=True, help="verifier command; {suite}, {sample} (directory) and "
                                                    "{file} (the sample's only file) are substituted")
        p.add_argument("--pin", type=Path, action="append", default=[],
                       help="extra path the verifier may read; hashed into the suite identity (repeatable)")
        p.add_argument("--timeout", type=_positive, default=60, help="seconds per run (default 60)")
        p.add_argument("--repeats", type=_positive, default=2, help="runs per sample, all must agree (default 2)")
        p.add_argument("--mem-mb", type=_positive, default=4096, help="address-space limit (default 4096)")
        if generator:
            p.add_argument("--generator", required=True)
        if oracle:
            p.add_argument("--oracle-cmd", help="reference verifier command: exit 0 means the sample is correct; "
                                                "it runs in the same sandbox with the same limits")
            p.add_argument("--oracle-suite", type=Path, help="reference verifier's files (default: --suite)")
        return p

    p = op("policy", lambda a, g: g.policy(_suite(a), a.generator, a.basis, a.min_precision, a.alpha,
                                           a.audit_alpha, a.audit_n, a.limit))
    p.add_argument("--basis", required=True, choices=("canary", "reference"))
    p.add_argument("--min-precision", required=True, help="e.g. 0.99")
    p.add_argument("--alpha", default="0.05", help="error budget for the pair's whole history (default 0.05)")
    p.add_argument("--audit-alpha", default="0.01", help="budget for wrongly closing a sound pair (default 0.01)")
    p.add_argument("--audit-n", type=_positive, default=100, help="samples per audit (default 100)")
    p.add_argument("--limit", action="append", default=[], metavar="METRIC=MAX",
                   help="downstream tripwire: a report above MAX closes the pair (repeatable)")
    op("check", lambda a, g: g.check(_suite(a), a.generator, a.samples)).add_argument("samples", type=Path, nargs="+")
    op("calibrate", lambda a, g: g.calibrate(_suite(a), a.n, _oracle(a)), generator=False, oracle=True).add_argument(
        "--n", required=True, type=_positive, help="canaries to produce; with a reference, mutants it calls correct do not count")
    p = op("audit", lambda a, g: g.audit(_suite(a), a.generator, a.pool, _oracle(a), a.labels), oracle=True)
    p.add_argument("--pool", choices=("pending", "released"), default="released")
    p.add_argument("--labels", type=Path, help="file of `<id> ok|wrong` lines for the drawn ids")
    op("release", lambda a, g: g.release(_suite(a), a.generator))
    op("released", lambda a, g: g.released(_suite(a), a.generator))
    p = op("report", lambda a, g: g.report(_suite(a), a.generator, a.manifest, a.metric, a.value))
    p.add_argument("--manifest", required=True)
    p.add_argument("--metric", required=True)
    p.add_argument("--value", required=True)
    op("status", lambda a, g: g.status(_suite(a), a.generator))
    p = sub.add_parser("verify", help=verify.__doc__)
    p.set_defaults(call=verify, writes=False)
    p.add_argument("--head", help="pinned head hash")
    p.add_argument("--pubkey", type=Path, help="Ed25519 public key (PEM): the ledger must end in its seal")
    p.add_argument("--deep", action="store_true", help="also re-hash the object store and regenerate every canary")
    sub.add_parser("head", help=head.__doc__).set_defaults(call=head, writes=False)

    a = ap.parse_args(argv)
    gate = Gate(a.home)
    try:
        before = len(gate.led.records())
        try:
            return a.call(a, gate)
        finally:
            recs = gate.led.records() if a.writes else []
            if len(recs) > before:
                if a.key:
                    seal(gate.led, a.key)
                if a.witness:
                    witness(a.witness, gate.led.records())
    except (ValueError, ArithmeticError, OSError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
