"""Mandatory verifier sandbox built from Linux namespaces (util-linux only), and the measured identity of a suite.

Inside: a fresh size-capped tmpfs root; the base system, the pinned paths, the suite and the sample mounted read-only;
no network devices; private PID, IPC and UTS namespaces; an empty environment; address-space, CPU and
core limits; a second user namespace so that the read-only mounts are locked against the verifier.
There is no switch to turn it off: if the sandbox cannot be built, nothing runs.
"""
from __future__ import annotations

import os
import platform
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from .canon import canonical, sha, tree_hash

BASE = ("/usr", "/bin", "/sbin", "/lib", "/lib32", "/lib64", "/libx32", "/etc")
PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
TMPFS_MB = 64
SETUP_FAILED = 125

SCRIPT = r"""
uid=$1 gid=$2 size=$3 root=$4; shift 4
bind() {
  if [ -L "$1" ]; then mkdir -p "$root$(dirname "$1")" && cp -P "$1" "$root$1"; return
  elif [ -d "$1" ]; then mkdir -p "$root$1" && mount --rbind "$1" "$root$1"
  elif [ -e "$1" ]; then mkdir -p "$root$(dirname "$1")" && : > "$root$1" && mount --bind "$1" "$root$1"
  else return 0; fi &&
  findmnt -rn -o TARGET -R "$root$1" | while read -r m; do mount -o remount,bind,ro "$m" || exit 1; done
}
{
  mount -t tmpfs -o "size=${size}m,mode=755" tmpfs "$root" &&
  while [ "$1" != -- ]; do bind "$1" || exit 125; shift; done && shift &&
  mkdir -p "$root/proc" "$root/dev" "$root/tmp" "$root/old" &&
  for d in null zero full random urandom; do
    : > "$root/dev/$d" && mount --bind "/dev/$d" "$root/dev/$d" || exit 125
  done &&
  { mount -t proc proc "$root/proc" 2>/dev/null || true; } &&
  cd "$root" && pivot_root . old && umount -l /old && rmdir /old && cd /tmp
} || exit 125
exec unshare --user --map-user="$uid" --map-group="$gid" -- env PATH="$PATH" HOME=/tmp TMPDIR=/tmp \
  LANG=C.UTF-8 TZ=UTC PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 "$@"
"""


def run(argv: list[str], readonly: list[Path], timeout: int, mem_mb: int) -> int | None:
    """Run argv in the sandbox with `readonly` paths visible. Returns the exit code, or None on timeout."""
    root = tempfile.mkdtemp(prefix="avag-root-")  # stays empty on the host: the tmpfs root is mounted over it in a private namespace
    full = ["prlimit", f"--as={mem_mb * 2**20}", "--core=0", f"--cpu={timeout + 5}", "--",
            "unshare", "--user", "--map-root-user", "--mount", "--net", "--ipc", "--uts", "--pid", "--fork",
            "--kill-child", "--", "sh", "-c", SCRIPT, "avag-sandbox", str(os.getuid()), str(os.getgid()),
            str(TMPFS_MB), root, *BASE, *(str(p) for p in readonly), "--", *argv]
    try:
        done = subprocess.run(full, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                              env={"PATH": PATH})  # nothing of the host's environment goes in
    except subprocess.TimeoutExpired:
        return None
    finally:
        os.rmdir(root)
    if done.returncode == SETUP_FAILED:
        raise ValueError("sandbox could not be built, nothing was run: "
                         + (done.stderr.decode(errors="replace").strip() or "exit 125"))
    return done.returncode


def _cpu() -> list[str]:
    fields = {}
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        key, _, value = line.partition(":")
        fields.setdefault(key.strip(), value.strip())
    return [fields.get("model name", ""), fields.get("microcode", "")]


class Suite:
    """A verifier and everything measurable about how it runs. `id` changes when any of it changes."""

    def __init__(self, files: Path, cmd: str, pins: list[Path], timeout: int, repeats: int, mem_mb: int):
        if "{sample}" not in cmd and "{file}" not in cmd:
            raise ValueError("--cmd must contain {sample} (the sample directory) or {file} (its only file)")
        self.files, self.cmd, self.pins = files.resolve(), cmd, sorted(p.resolve() for p in pins)
        self.timeout, self.repeats, self.mem_mb = timeout, repeats, mem_mb
        exe = shutil.which(self._argv(Path("/dev/null"))[0], path=PATH)
        if exe is None:
            raise ValueError(f"verifier executable not found on {PATH}")
        uname = platform.uname()
        self.spec = {
            "cmd": cmd, "files": tree_hash(self.files),
            "pins": [[str(p), tree_hash(p)] for p in self.pins],
            "timeout": timeout, "repeats": repeats, "mem_mb": mem_mb,
            "exe": sha(Path(exe).resolve().read_bytes()),
            "sandbox": sha(canonical([SCRIPT, list(BASE), PATH, TMPFS_MB])),
            "tools": subprocess.run(["unshare", "--version"], capture_output=True, text=True).stdout.strip(),
            "platform": [uname.system, uname.release, uname.machine, *_cpu()],
        }
        self.id = sha(canonical(self.spec))

    def _argv(self, sample: Path) -> list[str]:
        files = [p for p in sample.rglob("*") if p.is_file()] if "{file}" in self.cmd and sample.is_dir() else []
        only = str(files[0]) if len(files) == 1 else "/nonexistent"  # {file} on a multi-file sample fails closed
        return [w.replace("{suite}", str(self.files)).replace("{sample}", str(sample)).replace("{file}", only)
                for w in shlex.split(self.cmd)]

    def accepts(self, sample: Path) -> tuple[bool, list]:
        """Accept only if every one of `repeats` sandboxed runs exits 0 within the timeout.
        The first run that fails settles the verdict, so the recorded codes end at it."""
        sample, codes = sample.resolve(), []
        while len(codes) < self.repeats and codes == [0] * len(codes):
            codes.append(run(self._argv(sample), [*self.pins, self.files, sample], self.timeout, self.mem_mb))
        return codes == [0] * self.repeats, codes
