"""Identity: canonical JSON, content addresses, and a fully specified random stream."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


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


def read_tree(path: Path) -> dict[str, bytes]:
    """A sample as {relative POSIX path: bytes}; a single file is {its name: bytes}. Symlinks are refused."""
    root, paths = (path.parent, [path]) if path.is_file() else (path, sorted(path.rglob("*")))
    if path.is_symlink() or any(p.is_symlink() for p in paths):
        raise ValueError(f"symlink in {path}")
    tree = {p.relative_to(root).as_posix(): p.read_bytes() for p in paths if p.is_file()}
    if not tree:
        raise ValueError(f"no files at {path}")
    return tree


def tree_id(tree: dict[str, bytes]) -> str:
    """Content address: SHA-256 over the sorted (relative path, file hash) list."""
    return sha(canonical(sorted([name, sha(data)] for name, data in tree.items())))


def tree_hash(path: Path) -> str:
    return tree_id(read_tree(path))


def write_tree(tree: dict[str, bytes], path: Path) -> None:
    for name, data in tree.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_bytes(data)


class Rng:
    """SHA-256 in counter mode: one seed gives one stream on every platform and Python version."""

    def __init__(self, seed: str):
        self.seed, self.i = seed.encode(), 0

    def below(self, n: int) -> int:
        self.i += 1
        return int.from_bytes(hashlib.sha256(self.seed + b"/%d" % self.i).digest(), "big") % n
