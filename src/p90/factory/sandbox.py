"""The one way the factory runs code a model wrote: bubblewrap, on a scratch copy, with no network.

The sandboxed process sees the host read-only, its own process table, and a read-only scratch copy of the files
the step needs. Home, /tmp, /run, /dev/shm, the state dir and the code's own checkout are empty tmpfs mounts, and
the scratch dir's .tmp is its one place to write; each tmpfs holds at most TMPFS_BYTES. It cannot reach the
worktree, the factory's git repo, the state dir, unix sockets there, or any network, and every process it starts
dies with the call. Each process gets at most MEMORY_BYTES of address space and FILE_BYTES per file, and the run
at most SPARE_TASKS more tasks than the user already has. Results come back through stdout and the exit code only,
and a run that writes more than OUTPUT_BYTES to stdout and stderr together is killed (exit code 125). When
bubblewrap starts no child, the whole run is tried once more with a fresh task count.
"""
from __future__ import annotations

import json
import logging
import os
import selectors
import shutil
import subprocess
import tempfile
import threading
import time
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path

from p90.factory.queue import QueueError

LOG = logging.getLogger("p90.factory")
BWRAP = "bwrap"
LANG = "C.UTF-8"
TMPFS_BYTES = 64 * 2**20
FILE_BYTES = 64 * 2**20
MEMORY_BYTES = 2**30
OUTPUT_BYTES = 8 * 2**20
# The task limit counts every process and thread the user has on the host, so tasks others start between the count
# and bubblewrap's fork come out of this margin. 512 leaves room for them and still stops a fork bomb.
SPARE_TASKS = 512
TIMEOUT_CODE, OUTPUT_CODE = 124, 125


def sandbox_env(scratch: str, home: str) -> dict[str, str]:
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": home, "TMPDIR": f"{scratch}/.tmp", "LANG": LANG}


def hidden(home: str) -> list[str]:
    """Home, /tmp and /run, plus the state dir and this code's checkout wherever they live outside those."""
    from p90.factory.ledger import state_dir
    from p90.schema import repo_root

    found = [home, "/tmp", "/run"]
    try:
        extra = [state_dir(), repo_root()]
    except FileNotFoundError:  # an installed package has no checkout
        extra = [state_dir()]
    for path in (os.path.realpath(p) for p in extra):
        if not os.path.isdir(path) or any(Path(path).is_relative_to(done) for done in found):
            continue
        if any(Path(system).is_relative_to(path) for system in ("/usr", "/bin", "/lib", "/etc")):
            raise QueueError("no sandbox")  # hiding it would hide the system too
        found.append(path)
    return found


def bwrap_argv(scratch: str, home: str) -> list[str]:
    setenv = [arg for name, value in sandbox_env(scratch, home).items() for arg in ("--setenv", name, value)]
    tmpfs = [arg for path in hidden(home) for arg in ("--size", str(TMPFS_BYTES), "--tmpfs", path)]
    return [
        BWRAP, "--unshare-all", "--die-with-parent", "--new-session", "--ro-bind", "/", "/", *tmpfs,
        "--dev", "/dev", "--size", str(TMPFS_BYTES), "--tmpfs", "/dev/shm", "--remount-ro", "/dev", "--proc", "/proc",
        "--ro-bind", scratch, scratch, "--size", str(TMPFS_BYTES), "--tmpfs", f"{scratch}/.tmp",
        "--chdir", scratch, "--clearenv", *setenv,
    ]


def user_tasks() -> int:
    """Every process and thread this user has on the host, which is what RLIMIT_NPROC counts."""
    uid, count = os.getuid(), 0
    for entry in os.scandir("/proc"):
        try:
            if entry.name.isdigit() and entry.stat().st_uid == uid:
                count += len(os.listdir(f"/proc/{entry.name}/task"))
        except OSError:  # it exited
            continue
    return count


def limits() -> list[str]:
    return ["prlimit", f"--as={MEMORY_BYTES}", f"--fsize={FILE_BYTES}", f"--nproc={user_tasks() + SPARE_TASKS}", "--"]


def collect(proc: subprocess.Popen, stdin: bytes | None, timeout: float, *, max_output_bytes: int = OUTPUT_BYTES) -> tuple[bytes, bytes, int | None]:
    """Feed stdin and read stdout and stderr until both close: (out, err, None), or a code for a stopped run."""
    if stdin is not None:
        def feed() -> None:
            try:
                proc.stdin.write(stdin)
                proc.stdin.close()
            except OSError:  # it stopped reading
                pass
        threading.Thread(target=feed, daemon=True).start()
    deadline, total, got = time.monotonic() + timeout, 0, {proc.stdout: [], proc.stderr: []}
    with selectors.DefaultSelector() as selector:
        for stream in got:
            selector.register(stream, selectors.EVENT_READ)
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                return b"", b"timeout", TIMEOUT_CODE
            for key, _ in selector.select(left):
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                got[key.fileobj].append(chunk)
                total += len(chunk)
                if total > max_output_bytes:
                    return b"", b"output over the limit", OUTPUT_CODE
    try:
        proc.wait(max(deadline - time.monotonic(), 0))
    except subprocess.TimeoutExpired:
        return b"", b"timeout", TIMEOUT_CODE
    return b"".join(got[proc.stdout]), b"".join(got[proc.stderr]), None


@lru_cache(maxsize=1)
def sandbox_available() -> bool:
    """True when bubblewrap and prlimit are installed and can start a sandbox on this host."""
    if not (shutil.which(BWRAP) and shutil.which("prlimit")):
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


class NotStarted(QueueError):
    """bubblewrap never exec'd the program, so none of it ran and the run can be tried again."""

    def __init__(self, why: str):
        super().__init__("no sandbox")
        self.why = why  # a fixed phrase: no paths, output or exception text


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


def sandbox_executor(sandbox=None, *, max_output_bytes: int | None = None):
    """For `run_checker` and `run_renderer` (`executor=`): the command runs in `sandbox` (default `sandbox_run`)
    on a copy of their staging dir, with `stdin` bytes when given, and comes back as text."""
    def execute(argv: list[str], staging_dir: Path, timeout: float, stdin: bytes | None = None) -> subprocess.CompletedProcess:
        kwargs: dict = {}
        if stdin is not None:
            kwargs["stdin"] = stdin
        if max_output_bytes is not None:
            kwargs["max_output_bytes"] = max_output_bytes
        done = (sandbox or sandbox_run)(argv, {".": staging_dir}, timeout, **kwargs)
        return subprocess.CompletedProcess(argv, done.returncode, done.stdout.decode("utf-8", "replace"),
                                           done.stderr.decode("utf-8", "replace"))
    return execute


def sandbox_run(argv: Sequence[str], files: Mapping[str, Path], timeout: float, *, stdin: bytes | None = None,
                _probe: bool = False, max_output_bytes: int = OUTPUT_BYTES) -> subprocess.CompletedProcess:
    """Run `argv` in a fresh scratch dir holding a copy of `files` ({relative path: source}), inside bubblewrap.

    Refuses with QueueError `no sandbox` when bubblewrap is missing or fails to start: it never runs unsandboxed,
    and a host-side failure is never returned as the program's own exit code. When bubblewrap exits on its own without
    reporting an exit code, the whole run is tried once more: the program never ran, unless bubblewrap's own monitor
    failed after starting it (a kernel resource error), which is the one case a retry can run it twice. A run past `timeout` comes back with
    exit code 124, one past `max_output_bytes` of output with 125. The scratch dir is deleted before this returns.
    """
    if not _probe and not sandbox_available():
        raise QueueError("no sandbox")
    try:
        return _sandbox_once(argv, files, timeout, stdin, max_output_bytes=max_output_bytes)
    except NotStarted as first:
        LOG.warning("sandbox: %s; trying once more", first.why)
    return _sandbox_once(argv, files, timeout, stdin, max_output_bytes=max_output_bytes)


def _sandbox_once(argv: Sequence[str], files: Mapping[str, Path], timeout: float,
                  stdin: bytes | None, *, max_output_bytes: int = OUTPUT_BYTES) -> subprocess.CompletedProcess:
    """One sandboxed run in its own scratch dir, under a task limit counted now. NotStarted when the program never ran."""
    scratch = Path(os.path.realpath(tempfile.mkdtemp(prefix="p90-sandbox-")))
    status_read, status_write = os.pipe()
    try:
        copy_in(scratch, files)
        (scratch / ".tmp").mkdir(exist_ok=True)
        home = os.path.realpath(Path.home())
        command = [*limits(), *bwrap_argv(str(scratch), home), "--json-status-fd", str(status_write), *argv]
        try:
            proc = subprocess.Popen(
                command, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, pass_fds=(status_write,),
                # bubblewrap's own init stays pid 1 inside and its environ is readable there: start it bare too.
                env=sandbox_env(str(scratch), home),
            )
        except OSError as exc:
            raise NotStarted("bubblewrap did not start") from exc
        os.close(status_write)
        status_write = -1
        try:
            out, err, stopped = collect(proc, stdin, timeout, max_output_bytes=max_output_bytes)
        finally:
            if proc.poll() is None:
                proc.kill()  # bubblewrap's pid namespace ends with it, so nothing it started survives
            proc.wait()
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    try:
                        stream.close()
                    except OSError:
                        pass
        if stopped is not None:
            return subprocess.CompletedProcess(list(argv), stopped, out, err)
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
        if not child:
            raise NotStarted("bubblewrap started no child")
        if not exited:
            # bubblewrap reports an exit code once the program is exec'd, so its own exit without one means setup or
            # its fork for pid 1 failed, or (rarely) its monitor died after the start. Killed by a signal, it may have run.
            if proc.returncode < 0:
                raise QueueError("no sandbox")
            raise NotStarted("bubblewrap started no program")
        return subprocess.CompletedProcess(list(argv), proc.returncode, out, err)
    finally:
        os.close(status_read)
        if status_write >= 0:
            os.close(status_write)
        shutil.rmtree(scratch, ignore_errors=True)
