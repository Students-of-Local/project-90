"""The one way the factory runs code a model wrote: a bare environment and no network."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

from p90.factory.queue import QueueError

UNSHARE = ("unshare", "--user", "--net", "--map-root-user", "--")


@lru_cache(maxsize=1)
def sandbox_available() -> bool:
    """True when this host lets an unprivileged user open a network namespace with no network."""
    if not shutil.which(UNSHARE[0]):
        return False
    try:
        done = subprocess.run([*UNSHARE, "true"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def sandbox_run(argv: Sequence[str], cwd: Path, timeout: float, *, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    """Run `argv` in `cwd` with only PATH, HOME, TMPDIR and LANG set, inside an empty network namespace.

    Refuses with QueueError `no sandbox` when the namespace cannot be made: never runs unsandboxed.
    A run past `timeout` comes back with exit code 124.
    """
    if not sandbox_available():
        raise QueueError("no sandbox")
    with tempfile.TemporaryDirectory(prefix="p90-sandbox-") as home:
        tmp = Path(home) / "tmp"
        tmp.mkdir()
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": home, "TMPDIR": str(tmp), "LANG": "C.UTF-8"}
        try:
            return subprocess.run(
                [*UNSHARE, *argv], cwd=cwd, env=env, input=stdin, capture_output=True, timeout=timeout,
                stdin=None if stdin is not None else subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(list(argv), 124, b"", b"timeout")
