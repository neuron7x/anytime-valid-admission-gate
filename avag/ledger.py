"""Append-only JSONL hash chain, Ed25519 seals over its head, and an external witness of its heads."""
from __future__ import annotations

import base64
import fcntl
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from .canon import canonical, sha

ZERO = "0" * 64
MAX_LINE = 65536
SEAL_DOMAIN = b"avag-seal-v1\n"


def rid(rec: dict) -> str:
    """Hash of a record's line; the head of a ledger is the rid of its last record."""
    return sha(canonical(rec))


class Ledger:
    def __init__(self, path: Path):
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
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "ab+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(max(0, f.seek(0, 2) - MAX_LINE))
            *lines, tail = f.read().split(b"\n")
            if tail:
                raise ValueError("ledger ends in a partial line")
            seq, prev = (json.loads(lines[-1])["seq"] + 1, sha(lines[-1])) if lines else (0, ZERO)
            ts = int(os.environ.get("SOURCE_DATE_EPOCH") or time.time())  # a fixed clock makes the ledger reproducible
            line = canonical({"seq": seq, "prev": prev, "ts": ts, "kind": kind, **body})
            if len(line) >= MAX_LINE:
                raise ValueError("record too large")
            f.write(line + b"\n")
        return json.loads(line)


def _openssl(*args: str, data: bytes | None = None) -> bytes:
    done = subprocess.run(["openssl", *args], input=data, capture_output=True)
    if done.returncode:
        raise ValueError(f"openssl {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def key_id(key: Path, public: bool) -> str:
    """SHA-256 of the DER-encoded public key."""
    return sha(_openssl("pkey", "-in", str(key), *(["-pubin"] if public else []), "-pubout", "-outform", "DER"))


def seal(led: Ledger, key: Path) -> dict:
    """Append an Ed25519 signature over the current head. Whoever lacks the key cannot end a chain with one."""
    with tempfile.TemporaryDirectory() as tmp:
        msg = Path(tmp, "msg")
        msg.write_bytes(SEAL_DOMAIN + rid(led.records()[-1]).encode())
        sig = _openssl("pkeyutl", "-sign", "-inkey", str(key), "-rawin", "-in", str(msg))
    return led.append("seal", {"key": key_id(key, public=False), "sig": base64.b64encode(sig).decode()})


def check_seal(recs: list[dict], pubkey: Path) -> None:
    """Require that the chain ends in a seal made by `pubkey` over everything before it."""
    last = recs[-1] if recs else {}
    if last.get("kind") != "seal" or last.get("key") != key_id(pubkey, public=True):
        raise ValueError("ledger does not end in a seal by this key")
    with tempfile.TemporaryDirectory() as tmp:
        msg, sig = Path(tmp, "msg"), Path(tmp, "sig")
        msg.write_bytes(SEAL_DOMAIN + last["prev"].encode())
        sig.write_bytes(base64.b64decode(last["sig"]))
        _openssl("pkeyutl", "-verify", "-pubin", "-inkey", str(pubkey), "-rawin", "-in", str(msg), "-sigfile", str(sig))


def witness(path: Path, recs: list[dict]) -> None:
    """Append `seq head` to a file that should live where the ledger's writer cannot rewrite it."""
    with open(path, "a") as f:
        f.write(f"{recs[-1]['seq']} {rid(recs[-1])}\n")


def check_witness(path: Path, recs: list[dict]) -> None:
    """Every witnessed head must still be in the chain, and the latest one must be its current head."""
    seen = [line.split() for line in Path(path).read_text().splitlines()]
    for seq, head in seen:
        if int(seq) >= len(recs) or rid(recs[int(seq)]) != head:
            raise ValueError(f"ledger contradicts its witness at seq {seq}")
    if not seen or int(seen[-1][0]) != len(recs) - 1:
        raise ValueError("ledger head is not the last witnessed head")
