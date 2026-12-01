"""The one way the factory runs code a model wrote: bubblewrap, on a scratch copy, with no network.

The sandboxed process sees the host read-only, an empty home, /tmp and /run, its own process table, and one
writable directory: a fresh scratch copy of the files the step needs. It cannot reach the worktree, the
factory's git repo, the state dir, unix sockets under home, /tmp or /run, or any network, and every process it
starts dies with the call. Results come back through stdout and the exit code only.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path

from p90.factory.queue import QueueError

BWRAP = "bwrap"
LANG = "C.UTF-8"


def sandbox_env(scratch: str, home: str) -> dict[str, str]:
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": home, "TMPDIR": f"{scratch}/.tmp", "LANG": LANG}


def bwrap_argv(scratch: str, home: str) -> list[str]:
    setenv = [arg for name, value in sandbox_env(scratch, home).items() for arg in ("--setenv", name, value)]
    return [
        BWRAP, "--unshare-all", "--die-with-parent", "--new-session", "--ro-bind", "/", "/", "--tmpfs", home,
        "--tmpfs", "/tmp", "--tmpfs", "/run", "--dev", "/dev", "--proc", "/proc", "--bind", scratch, scratch,
        "--chdir", scratch, "--clearenv", *setenv,
    ]


@lru_cache(maxsize=1)
def sandbox_available() -> bool:
    """True when bubblewrap is installed and can start a sandbox on this host."""
    if not shutil.which(BWRAP):
        return False
    try:
        done = sandbox_run(["true"], {}, 30, _probe=True)
    except (OSError, subprocess.SubprocessError, QueueError):
        return False
    return done.returncode == 0


def copy_in(scratch: Path, files: Mapping[str, Path]) -> None:
    """Copy each source (a file or a folder) to `scratch/<relative path>`. Symlinks are never followed or copied."""
    for rel, source in files.items():
        target = scratch / rel
        if Path(rel).is_absolute() or ".." in Path(rel).parts or not target.resolve().is_relative_to(scratch.resolve()):
            raise ValueError(f"sandbox path must stay inside the scratch dir: {rel}")
        source = Path(source)
        if source.is_symlink() or not (source.is_file() or source.is_dir()):
            continue
        if source.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            continue
        for folder, dirs, names in os.walk(source):
            here = Path(folder)
            dirs[:] = sorted(d for d in dirs if not (here / d).is_symlink())
            dest = target / here.relative_to(source)
            dest.mkdir(parents=True, exist_ok=True)
            for name in sorted(names):
                if (here / name).is_file() and not (here / name).is_symlink():
                    shutil.copyfile(here / name, dest / name)


def started(status: bytes) -> tuple[bool, bool]:
    """Whether bubblewrap's status lines report a started child, and an exit code for it."""
    child = exited = False
    for line in status.decode("utf-8", "replace").splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        child = child or "child-pid" in record
        exited = exited or "exit-code" in record
    return child, exited


def sandbox_run(argv: Sequence[str], files: Mapping[str, Path], timeout: float, *, stdin: bytes | None = None,
                _probe: bool = False) -> subprocess.CompletedProcess:
    """Run `argv` in a fresh scratch dir holding a copy of `files` ({relative path: source}), inside bubblewrap.

    Refuses with QueueError `no sandbox` when bubblewrap is missing or fails to start: it never runs unsandboxed,
    and a host-side failure is never returned as the program's own exit code. A run past `timeout` comes back with
    exit code 124. The scratch dir is deleted before this returns.
    """
    if not _probe and not sandbox_available():
        raise QueueError("no sandbox")
    scratch = Path(os.path.realpath(tempfile.mkdtemp(prefix="p90-sandbox-")))
    status_read, status_write = os.pipe()
    try:
        copy_in(scratch, files)
        (scratch / ".tmp").mkdir(exist_ok=True)
        home = os.path.realpath(Path.home())
        command = [*bwrap_argv(str(scratch), home), "--json-status-fd", str(status_write), *argv]
        try:
            proc = subprocess.Popen(
                command, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, pass_fds=(status_write,),
                # bubblewrap's own init stays pid 1 inside and its environ is readable there: start it bare too.
                env=sandbox_env(str(scratch), home),
            )
        except OSError as exc:
            raise QueueError("no sandbox") from exc
        os.close(status_write)
        status_write = -1
        try:
            out, err = proc.communicate(stdin, timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            return subprocess.CompletedProcess(list(argv), 124, b"", b"timeout")
        os.set_blocking(status_read, False)
        chunks = []
        while True:
            try:
                chunk = os.read(status_read, 65536)
            except BlockingIOError:
                break
            if not chunk:
                break
            chunks.append(chunk)
        child, exited = started(b"".join(chunks))
        if not (child and exited):
            raise QueueError("no sandbox")
        return subprocess.CompletedProcess(list(argv), proc.returncode, out, err)
    finally:
        os.close(status_read)
        if status_write >= 0:
            os.close(status_write)
        shutil.rmtree(scratch, ignore_errors=True)
