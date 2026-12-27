"""Staged subprocess execution, private cache validation, and payload hygiene for P90 scripts."""
from __future__ import annotations

import errno
import hashlib
import json
import os
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Pinned legacy renderer SHA-256 digest permitted to receive stripped --case {id, input}
FROZEN_LEGACY_RENDERERS: dict[str, str] = {
    "conventional-commit": "877547cc14d3886ce35e83efc4f775f403d42eeaf0d3e37d0739db6463b16638",
}
# Pinned legacy checker digest whose runtime FIX lines may name input and SKILL.md vocabulary
FROZEN_LEGACY_CHECKERS: dict[str, str] = {
    "conventional-commit": "338d586fa52de9434b944592d40d6eeab8ae0ba81cc6392eaa955f66655cf0f9",
}

DEFAULT_COMPILE_TIMEOUT_S = 120.0
_BUILD_LOCK = threading.Lock()


class _CacheSecurityError(PermissionError):
    """Non-recoverable cache symlink, ownership, or permission failure."""


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    output: str
    exit_code: int
    stderr: str = ""

    @property
    def returncode(self) -> int:
        return self.exit_code


def _matches_pinned_digest(path: Path | None, expected_digest: str | None) -> bool:
    if not expected_digest or path is None or path.is_symlink() or not path.is_file():
        return False
    return hashlib.sha256(path.read_bytes()).hexdigest() == expected_digest


def is_frozen_legacy_renderer(skill_id: str, staged_renderer_path: Path | None) -> bool:
    """Allow `--case` ONLY when the staged canonical skill script matches the pinned digest."""
    return _matches_pinned_digest(staged_renderer_path, FROZEN_LEGACY_RENDERERS.get(skill_id))


def is_frozen_legacy_checker(skill_id: str, checker_path: Path | None) -> bool:
    """Return True when the canonical checker matches its pinned legacy digest."""
    return _matches_pinned_digest(checker_path, FROZEN_LEGACY_CHECKERS.get(skill_id))


def runtime_case_payload(
    case: dict[str, Any],
    *,
    include_input: bool = False,
    facts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Strip expected, ground_truth, real IDs, and case['input'] unless opted in.

    When `include_input` is True and preprocessed `facts` are provided, attach `facts`
    for evidence-grounded runtime checks (still strictly excluding expected/ground_truth).
    """
    if not isinstance(include_input, bool):
        raise ValueError("include_input must be a boolean")
    out: dict[str, Any] = {"id": "runtime", "input": case["input"] if include_input else ""}
    if include_input and facts is not None:
        out["facts"] = facts
    return out


def _isolated_env(staging_dir: Path) -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(staging_dir),
        "TMPDIR": str(staging_dir),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def _compiler_env(staging_dir: Path, compiler_cache: Path) -> dict[str, str]:
    """Minimal compiler environment stripping repo PWD/secrets while preserving toolchain roots."""
    env = _isolated_env(staging_dir)
    env["GOCACHE"] = str(compiler_cache / "go-build")
    env["ZIG_LOCAL_CACHE_DIR"] = str(compiler_cache / "zig-local")
    env["ZIG_GLOBAL_CACHE_DIR"] = str(compiler_cache / "zig-global")
    for var in ("RUSTUP_HOME", "CARGO_HOME", "RUSTUP_TOOLCHAIN", "GOPATH", "GOMODCACHE", "CC", "CXX"):
        val = os.environ.get(var)
        if val:
            env[var] = val
    if "RUSTUP_HOME" not in env and (Path.home() / ".rustup").is_dir():
        env["RUSTUP_HOME"] = str(Path.home() / ".rustup")
    if "CARGO_HOME" not in env and (Path.home() / ".cargo").is_dir():
        env["CARGO_HOME"] = str(Path.home() / ".cargo")
    return env


def _verify_private_path(path: Path, *, expect_dir: bool) -> None:
    try:
        st = path.lstat()
    except OSError as exc:
        raise _CacheSecurityError(f"Cannot inspect cache path {path}: {exc}") from exc
    if stat.S_ISLNK(st.st_mode):
        raise _CacheSecurityError(f"Refusing symlink in private cache path: {path}")
    if expect_dir and not stat.S_ISDIR(st.st_mode):
        raise _CacheSecurityError(f"Cache path is not a directory: {path}")
    if not expect_dir and not stat.S_ISREG(st.st_mode):
        raise _CacheSecurityError(f"Cached binary is not a regular file: {path}")
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        raise _CacheSecurityError(f"Cache path not owned by current user: {path}")
    if st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise _CacheSecurityError(f"Cache path must not be group/world-writable: {path}")


def _validate_or_create_private_dir(target: Path) -> Path:
    for ancestor in (target.parent, target):
        try:
            ast = ancestor.lstat()
            if stat.S_ISLNK(ast.st_mode):
                raise _CacheSecurityError(f"Refusing symlinked cache path: {ancestor}")
        except FileNotFoundError:
            pass

    try:
        target.lstat()
        exists = True
    except FileNotFoundError:
        exists = False

    if exists:
        _verify_private_path(target, expect_dir=True)
        os.chmod(target, 0o700)
        return target

    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.mkdir(target, 0o700)
    except FileExistsError:
        _verify_private_path(target, expect_dir=True)
        os.chmod(target, 0o700)
        return target
    os.chmod(target, 0o700)
    _verify_private_path(target, expect_dir=True)
    return target


def _private_cache_dir(cache_root: Path | None = None) -> Path:
    if cache_root is not None:
        return _validate_or_create_private_dir(cache_root)
    primary = Path.home() / ".cache" / "p90" / "fast-bin-cache"
    try:
        return _validate_or_create_private_dir(primary)
    except OSError as exc:
        if isinstance(exc, _CacheSecurityError) or exc.errno not in {errno.EACCES, errno.EROFS, errno.ENOENT, errno.EPERM}:
            raise
        uid = os.getuid() if hasattr(os, "getuid") else 0
        fallback = Path(tempfile.gettempdir()).resolve() / f"p90-fast-bin-cache-{uid}"
        return _validate_or_create_private_dir(fallback)


def _resolve_script_cmd(
    staged_script: Path,
    staging_dir: Path,
    compile_timeout: float = DEFAULT_COMPILE_TIMEOUT_S,
    *,
    cache_root: Path | None = None,
) -> list[str]:
    """Resolve/compile command for a staged regular script before writing live payloads."""
    if staged_script.is_symlink() or not staged_script.is_file():
        raise ValueError(f"Script must be a regular non-symlink file: {staged_script}")
    ext = staged_script.suffix.lower()
    if ext == ".py":
        return [sys.executable, str(staged_script)]

    if ext in {".rs", ".go", ".zig"}:
        digest = hashlib.sha256(staged_script.read_bytes()).hexdigest()[:16]
        with _BUILD_LOCK:
            cache_dir = _private_cache_dir(cache_root)
            bin_path = cache_dir / f"{staged_script.stem}-{digest}"
            try:
                bin_path.lstat()
                bin_exists = True
            except FileNotFoundError:
                bin_exists = False
            if bin_exists:
                _verify_private_path(bin_path, expect_dir=False)
            else:
                tmp_bin = cache_dir / f"{bin_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
                cenv = _compiler_env(staging_dir, cache_dir)
                try:
                    if ext == ".rs":
                        compiler = shutil.which("rustc")
                        if not compiler:
                            raise RuntimeError("rustc not found on PATH to compile fast Rust skill script")
                        cmd = [compiler, "-O", str(staged_script), "-o", str(tmp_bin)]
                    elif ext == ".go":
                        compiler = shutil.which("go")
                        if not compiler:
                            raise RuntimeError("go not found on PATH to compile fast Go skill script")
                        cmd = [compiler, "build", "-o", str(tmp_bin), str(staged_script)]
                    else:
                        compiler = shutil.which("zig")
                        if not compiler:
                            raise RuntimeError("zig not found on PATH to compile fast Zig skill script")
                        cmd = [compiler, "build-exe", "-O", "ReleaseFast", f"-femit-bin={tmp_bin}", str(staged_script)]
                    subprocess.run(
                        cmd,
                        cwd=str(staging_dir),
                        env=cenv,
                        timeout=compile_timeout,
                        check=True,
                        capture_output=True,
                        text=True,
                    )
                    os.chmod(tmp_bin, 0o700)
                    os.replace(tmp_bin, bin_path)
                finally:
                    if tmp_bin.exists():
                        tmp_bin.unlink(missing_ok=True)
        return [str(bin_path)]

    raise ValueError(f"Unsupported skill script extension: {staged_script.suffix}")


# Runs `cmd` (paths relative to the staging dir) on a copy of the staging dir and returns text output, in place
# of a plain subprocess: the factory passes its sandbox for model-written scripts. Called with `stdin=` bytes too.
Executor = Callable[..., "subprocess.CompletedProcess[str]"]

# Factory grading never runs a checker's own __main__. This driver, ours, reads a random nonce from stdin before it
# loads scripts/check.py as a module, then for each [phase, case, output] job calls check_grade(case, output) or
# check_runtime(case["input"], output). A job passes only when the call returns normally with an empty list; an
# exception, a non-list or a non-empty list is a failure whose FIX lines are the log. Only a last stdout line that
# starts with the nonce is the verdict, so text the checker prints is none. Known limit, as for TEST_DRIVER: code in
# the same interpreter can walk the frames or patch what the driver calls, and so learn the nonce or change its line.
CHECK_DRIVER = """import contextlib, importlib.util, inspect, io, json, os, sys
def main():
    nonce, jobs = sys.stdin.readline().strip(), json.loads(sys.stdin.read())
    # Bound before the checker loads, so rebinding these names in their modules or in builtins changes nothing here.
    dumps, write, flush, leave, kind, size, text = json.dumps, os.write, sys.__stdout__.flush, os._exit, type, len, str
    quiet, buffer, get, sig = contextlib.redirect_stdout, io.StringIO, getattr, inspect.signature
    pos_only = inspect.Parameter.POSITIONAL_ONLY
    var_kw = inspect.Parameter.VAR_KEYWORD
    spec = importlib.util.spec_from_file_location("p90_check", "scripts/check.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["p90_check"] = module
    try:
        with quiet(buffer()):
            spec.loader.exec_module(module)
        broken = None
    except BaseException:
        broken = "FIX: scripts/check.py did not load"
    verdicts = []
    for phase, case, output in jobs:
        name = "check_grade" if phase == "grade" else "check_runtime"
        if broken:
            verdicts.append([broken])
            continue
        found = None
        try:
            fn = get(module, name)
            with quiet(buffer()):
                if phase == "grade":
                    found = fn(case, output)
                elif "facts" in case:
                    params = list(sig(fn).parameters.values())
                    facts_idx = next((i for i, p in enumerate(params) if p.name == "facts"), None)
                    if facts_idx is not None and facts_idx >= 2:
                        if params[facts_idx].kind == pos_only and facts_idx == 2:
                            found = fn(case["input"], output, case["facts"])
                        elif params[facts_idx].kind != pos_only:
                            found = fn(case["input"], output, facts=case["facts"])
                        else:
                            found = fn(case["input"], output)
                    elif facts_idx is None and any(p.kind == var_kw for p in params):
                        found = fn(case["input"], output, facts=case["facts"])
                    else:
                        found = fn(case["input"], output)
                else:
                    found = fn(case["input"], output)
        except BaseException:
            verdicts.append(["FIX: " + name + " raised an exception"])
            continue
        if kind(found) is not list:
            verdicts.append(["FIX: " + name + " must return a list of FIX lines"])
            continue
        if size(found) == 0:
            verdicts.append([])
            continue
        problems = []
        for item in found[:]:
            try:
                problems.append("" + text(item))
            except BaseException:
                problems.append("FIX: " + name + " returned a problem that is not text")
        verdicts.append(problems or ["FIX: " + name + " returned problems"])
    try:
        flush()
    except BaseException:
        pass
    data = ("\\n" + nonce + " " + dumps(verdicts) + "\\n").encode()
    while data:
        data = data[write(1, data):]
    leave(0)
main()
"""


def checker_files(checker_path: Path) -> dict[str, Path]:
    """What factory grading stages, the same for the data gates and the evals: scripts/check.py, and
    scripts/render.py when the skill has one beside it."""
    files = {"scripts/check.py": checker_path}
    render = checker_path.parent / "render.py"
    if render.is_file() and not render.is_symlink():
        files["scripts/render.py"] = render
    return files


def driver_stdin(jobs: list[list[Any]]) -> tuple[str, bytes]:
    """A fresh nonce, and CHECK_DRIVER's stdin for `jobs`."""
    nonce = secrets.token_hex(16)
    return nonce, (nonce + "\n" + json.dumps(jobs, ensure_ascii=False)).encode()


def driver_verdicts(stdout: str, returncode: int, nonce: str, count: int) -> list[list[str]] | None:
    """CHECK_DRIVER's problems for each job, or None when the run did not end with its own verdict line."""
    lines = stdout.splitlines()
    if returncode != 0 or not lines or not lines[-1].startswith(nonce + " "):
        return None
    try:
        found = json.loads(lines[-1][len(nonce) + 1:])
    except ValueError:
        return None
    if not (isinstance(found, list) and len(found) == count
            and all(isinstance(p, list) and all(isinstance(s, str) for s in p) for p in found)):
        return None
    return found


def _execute(cmd: list[str], staging_dir: Path, timeout: float, executor: Executor | None) -> subprocess.CompletedProcess:
    if executor is not None:
        return executor(cmd, staging_dir, timeout)
    return subprocess.run(cmd, cwd=str(staging_dir), env=_isolated_env(staging_dir), capture_output=True, text=True,
                          timeout=timeout)


def _command(staged_script: Path, staging_dir: Path, compile_timeout: float, executor: Executor | None) -> list[str]:
    """The script's command; for an executor, python only, isolated, with its path relative to the staging dir."""
    if executor is None:
        return _resolve_script_cmd(staged_script, staging_dir, compile_timeout=compile_timeout)
    if staged_script.suffix.lower() != ".py":
        raise ValueError(f"Only python scripts run through an executor: {staged_script.name}")
    return ["python3", "-I", staged_script.relative_to(staging_dir).as_posix()]


def _arg(path: Path, staging_dir: Path, executor: Executor | None) -> str:
    return path.relative_to(staging_dir).as_posix() if executor is not None else str(path)


def _stage_script(script_path: Path, staging_dir: Path) -> Path:
    if script_path.is_symlink() or not script_path.is_file():
        raise ValueError(f"Refusing to stage non-regular or symlinked script: {script_path}")
    scripts_dir = staging_dir / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    staged = scripts_dir / script_path.name
    shutil.copyfile(script_path, staged)
    return staged


def run_checker(
    checker_path: Path,
    phase: str,
    payload: dict[str, Any],
    candidate_output: str,
    timeout: float = 30,
    *,
    compile_timeout: float = DEFAULT_COMPILE_TIMEOUT_S,
    include_input: bool = False,
    facts: dict[str, Any] | None = None,
    executor: Executor | None = None,
) -> CheckResult:
    """Invoke a skill's checker in an isolated temp dir; compiles before writing payloads."""
    if phase not in {"runtime", "grade"}:
        raise ValueError(f"Invalid checker phase: {phase}")
    effective_payload = (
        runtime_case_payload(payload, include_input=include_input, facts=facts)
        if phase == "runtime"
        else payload
    )
    if executor is not None:
        return _driver_check(checker_path, phase, effective_payload, candidate_output, timeout, executor)
    with tempfile.TemporaryDirectory(prefix="p90-check-") as tmp:
        staging_dir = Path(tmp)
        staged_checker = _stage_script(checker_path, staging_dir)
        cmd_prefix = _command(staged_checker, staging_dir, compile_timeout, executor)
        case_file = staging_dir / "case.json"
        out_file = staging_dir / "output.txt"
        case_file.write_text(json.dumps(effective_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        out_file.write_text(candidate_output, encoding="utf-8")
        cmd = [*cmd_prefix, phase, "--case", _arg(case_file, staging_dir, executor),
               "--output", _arg(out_file, staging_dir, executor)]
        proc = _execute(cmd, staging_dir, timeout, executor)
        combined = (proc.stdout or "").strip()
        if proc.stderr:
            stderr = proc.stderr.strip()
            combined = f"{combined}\n{stderr}".strip() if combined else stderr
        return CheckResult(passed=proc.returncode == 0, output=combined, exit_code=proc.returncode)


# Isolated CLI-exact batch driver for Python checkers: executes the compiled script as __main__ with fresh
# module globals, argv, and redirected stdout/stderr for each job in one isolated subprocess.
_CLI_BATCH_DRIVER = """import contextlib, io, json, os, sys, traceback
def main():
    nonce = sys.stdin.readline().strip()
    jobs = json.loads(sys.stdin.read())
    dumps, write, leave = json.dumps, os.write, os._exit
    script_path = os.path.abspath("scripts/check.py")
    scripts_dir = os.path.dirname(script_path)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    base_modules = set(sys.modules.keys())
    with open(script_path, "r", encoding="utf-8") as fh:
        source = fh.read()
    code = compile(source, script_path, "exec")
    results = []
    for phase, payload, candidate in jobs:
        with open("case.json", "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        with open("output.txt", "w", encoding="utf-8") as fh:
            fh.write(candidate)
        old_argv = sys.argv
        sys.argv = [script_path, phase, "--case", "case.json", "--output", "output.txt"]
        out_buf, err_buf = io.StringIO(), io.StringIO()
        rc = 0
        try:
            ns = {"__name__": "__main__", "__file__": script_path, "__package__": None}
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                exec(code, ns)
        except SystemExit as exc:
            if exc.code is None:
                rc = 0
            elif isinstance(exc.code, int):
                rc = exc.code
            else:
                err_buf.write(str(exc.code) + "\\n")
                rc = 1
        except BaseException:
            traceback.print_exc(file=err_buf)
            rc = 1
        finally:
            sys.argv = old_argv
            for mod_name in list(sys.modules.keys()):
                if mod_name not in base_modules:
                    mod = sys.modules.get(mod_name)
                    mfile = getattr(mod, "__file__", None) or ""
                    if mfile.startswith(scripts_dir):
                        sys.modules.pop(mod_name, None)
        combined = out_buf.getvalue().strip()
        stderr = err_buf.getvalue().strip()
        if stderr:
            combined = (combined + "\\n" + stderr).strip() if combined else stderr
        results.append([rc == 0, rc, combined])
    data = ("\\n" + nonce + " " + dumps(results, ensure_ascii=False) + "\\n").encode("utf-8")
    while data:
        data = data[write(1, data):]
    leave(0)
main()
"""


def run_checker_batch(
    checker_path: Path,
    jobs: list[tuple[Any, ...]],
    timeout: float = 60,
    *,
    compile_timeout: float = DEFAULT_COMPILE_TIMEOUT_S,
    executor: Executor | None = None,
) -> list[CheckResult]:
    """Run a batch of checker probes in one isolated Python subprocess with fail-closed per-probe fallback.

    Each job is `(phase, payload, candidate, include_input)` or `(phase, payload, candidate, include_input, facts)`.
    """
    if not jobs:
        return []
    norm_jobs: list[tuple[str, dict[str, Any], str, bool, dict[str, Any] | None]] = []
    for job in jobs:
        if len(job) == 4:
            phase, payload, candidate, include_input = job
            facts = None
        elif len(job) == 5:
            phase, payload, candidate, include_input, facts = job
        else:
            raise ValueError(f"Invalid batch job tuple length: {len(job)}")
        if phase not in {"runtime", "grade"}:
            raise ValueError(f"Invalid checker phase: {phase}")
        norm_jobs.append((phase, payload, candidate, include_input, facts))
    if executor is not None or checker_path.suffix.lower() != ".py":
        return [
            run_checker(
                checker_path, phase, payload, candidate,
                timeout=min(timeout, 30), compile_timeout=compile_timeout,
                include_input=include_input, facts=facts, executor=executor,
            )
            for phase, payload, candidate, include_input, facts in norm_jobs
        ]

    wire_jobs = [
        [
            phase,
            runtime_case_payload(payload, include_input=include_input, facts=facts) if phase == "runtime" else payload,
            candidate,
        ]
        for phase, payload, candidate, include_input, facts in norm_jobs
    ]
    nonce = secrets.token_hex(16)
    stdin_text = nonce + "\n" + json.dumps(wire_jobs, ensure_ascii=False)
    try:
        with tempfile.TemporaryDirectory(prefix="p90-check-batch-") as tmp:
            staging_dir = Path(tmp)
            for rel, source in checker_files(checker_path).items():
                staged = _stage_script(source, staging_dir)
                if staged.relative_to(staging_dir).as_posix() != rel:
                    raise ValueError(f"Unexpected staged path for {source.name}")
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _CLI_BATCH_DRIVER],
                input=stdin_text,
                cwd=str(staging_dir),
                env=_isolated_env(staging_dir),
                capture_output=True,
                text=True,
                timeout=max(timeout, 30.0),
            )
        lines = (proc.stdout or "").splitlines()
        if proc.returncode == 0 and lines and lines[-1].startswith(nonce + " "):
            parsed = json.loads(lines[-1][len(nonce) + 1:])
            if (
                isinstance(parsed, list)
                and len(parsed) == len(jobs)
                and all(
                    isinstance(row, list)
                    and len(row) == 3
                    and isinstance(row[0], bool)
                    and isinstance(row[1], int)
                    and isinstance(row[2], str)
                    for row in parsed
                )
            ):
                return [CheckResult(passed=row[0], exit_code=row[1], output=row[2]) for row in parsed]
    except (subprocess.SubprocessError, OSError, ValueError):
        pass

    return [
        run_checker(
            checker_path, phase, payload, candidate,
            timeout=min(timeout, 30), compile_timeout=compile_timeout,
            include_input=include_input, facts=facts, executor=executor,
        )
        for phase, payload, candidate, include_input, facts in norm_jobs
    ]


def _driver_check(checker_path: Path, phase: str, case: dict[str, Any], output: str, timeout: float,
                  executor: Executor) -> CheckResult:
    """The factory path: CHECK_DRIVER decides, on the same staged files the data gates use."""
    if checker_path.suffix.lower() != ".py":
        raise ValueError(f"Only python scripts run through an executor: {checker_path.name}")
    with tempfile.TemporaryDirectory(prefix="p90-check-") as tmp:
        staging_dir = Path(tmp)
        for rel, source in checker_files(checker_path).items():
            if _stage_script(source, staging_dir).relative_to(staging_dir).as_posix() != rel:
                raise ValueError(f"Unexpected staged path for {source.name}")
        nonce, stdin = driver_stdin([[phase, case, output]])
        proc = executor(["python3", "-I", "-c", CHECK_DRIVER], staging_dir, timeout, stdin=stdin)
    found = driver_verdicts(proc.stdout or "", proc.returncode, nonce, 1)
    if found is None:
        log = "\n".join(part for part in ("FIX: the checker gave no verdict", (proc.stderr or "").strip()) if part)
        return CheckResult(passed=False, output=log, exit_code=proc.returncode or 1)
    problems = found[0]
    return CheckResult(passed=not problems, output="\n".join(problems) or "PASS", exit_code=1 if problems else 0)


def run_renderer(
    renderer_path: Path,
    raw_output: str,
    runtime_payload: dict[str, Any] | None = None,
    timeout: float = 15,
    *,
    skill_id: str | None = None,
    compile_timeout: float = DEFAULT_COMPILE_TIMEOUT_S,
    executor: Executor | None = None,
) -> CheckResult:
    """Invoke a skill's renderer in an isolated staging dir; `--case` allowed only for pinned legacy digests."""
    resolved = renderer_path.resolve()
    derived_sid = skill_id if skill_id is not None else (
        resolved.parents[1].name if len(resolved.parents) >= 2 and resolved.parent.name == "scripts" else ""
    )

    with tempfile.TemporaryDirectory(prefix="p90-render-") as tmp:
        staging_dir = Path(tmp)
        staged_renderer = _stage_script(renderer_path, staging_dir)
        cmd_prefix = _command(staged_renderer, staging_dir, compile_timeout, executor)
        out_file = staging_dir / "raw.txt"
        out_file.write_text(raw_output, encoding="utf-8")
        cmd = [*cmd_prefix, "--input", _arg(out_file, staging_dir, executor)]
        if runtime_payload is not None and is_frozen_legacy_renderer(derived_sid, staged_renderer):
            case_file = staging_dir / "case.json"
            case_file.write_text(
                json.dumps(runtime_case_payload(runtime_payload, include_input=True), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            cmd.extend(["--case", _arg(case_file, staging_dir, executor)])
        proc = _execute(cmd, staging_dir, timeout, executor)
        combined = (proc.stdout or "").strip()
        if proc.stderr:
            stderr = proc.stderr.strip()
            combined = f"{combined}\n{stderr}".strip() if combined else stderr
        return CheckResult(passed=proc.returncode == 0, output=combined, exit_code=proc.returncode)


_MAX_PREPROCESSOR_STDOUT_BYTES = 131_072
_MAX_PREPROCESSOR_STDERR_BYTES = 65_536

# Immutable-audit-hook + bounded-stream driver for custom scripts/preprocess.py:
# blocks network, process spawning, dynamic libraries, filesystem writes, reads outside
# staging_dir + Python's isolated sys.path library dirs, and runaway stdout/stderr streams.
# Captures all C-level primitives as closure locals before user code runs so monkey-patching
# os / os.path / posixpath / builtins cannot subvert confinement or stream caps.
_PREPROCESS_CONFINED_DRIVER = """import os, runpy, sys
def _run():
    _fd_counts = {1: 0, 2: 0}
    _fd_limits = {1: 131072, 2: 65536}
    _orig_write = os.write
    _orig_writev = getattr(os, "writev", None)
    _os_exit = os._exit
    _fspath = os.fspath
    _fsdecode = os.fsdecode
    _getcwd = os.getcwd
    _lstat = os.lstat
    _readlink = os.readlink
    _sep = os.sep
    _isinstance = isinstance
    _int = int
    _str = str
    _bytes = bytes
    _bytearray = bytearray
    _len = len
    _memoryview = memoryview
    _PermissionError = PermissionError
    _OSError = OSError
    _TypeError = TypeError
    _ValueError = ValueError
    def _bounded_fd_write(fd, data):
        if fd in _fd_limits:
            n = _memoryview(data).nbytes if not _isinstance(data, (_bytes, _bytearray)) else _len(data)
            _fd_counts[fd] += n
            if _fd_counts[fd] > _fd_limits[fd]:
                _os_exit(125)
        return _orig_write(fd, data)
    if _orig_writev is not None:
        def _bounded_fd_writev(fd, buffers):
            if fd in _fd_limits:
                total = 0
                for b in buffers:
                    total += _memoryview(b).nbytes if not _isinstance(b, (_bytes, _bytearray)) else _len(b)
                _fd_counts[fd] += total
                if _fd_counts[fd] > _fd_limits[fd]:
                    _os_exit(125)
            return _orig_writev(fd, buffers)
        os.writev = _bounded_fd_writev
    os.write = _bounded_fd_write
    def _blocked_fd_op(*_a, **_kw):
        raise _PermissionError("preprocessor sandbox blocked fd duplication")
    for _fn_name in ("dup", "dup2", "fdopen"):
        if hasattr(os, _fn_name):
            setattr(os, _fn_name, _blocked_fd_op)
    def _make_bounded_buffer(inner_buf, fd):
        raw_write = inner_buf.write
        raw_flush = inner_buf.flush
        class _BoundedBuffer:
            __slots__ = ()
            def write(self, b):
                n = _memoryview(b).nbytes if not _isinstance(b, (_bytes, _bytearray)) else _len(b)
                _fd_counts[fd] += n
                if _fd_counts[fd] > _fd_limits[fd]:
                    _os_exit(125)
                return raw_write(b)
            def writelines(self, lines):
                for ln in lines:
                    self.write(ln)
            def flush(self):
                return raw_flush()
            def isatty(self):
                return False
        return _BoundedBuffer()
    def _make_bounded_stream(inner, fd):
        raw_write = inner.write
        raw_flush = inner.flush
        enc = getattr(inner, "encoding", "utf-8")
        buf = _make_bounded_buffer(inner.buffer, fd) if hasattr(inner, "buffer") else None
        class _BoundedStream:
            __slots__ = ()
            encoding = enc
            buffer = buf
            def write(self, s):
                n = _len(s) if _isinstance(s, _bytes) else _len(_str(s).encode("utf-8"))
                _fd_counts[fd] += n
                if _fd_counts[fd] > _fd_limits[fd]:
                    _os_exit(125)
                return raw_write(s)
            def writelines(self, lines):
                for ln in lines:
                    self.write(ln)
            def flush(self):
                return raw_flush()
            def isatty(self):
                return False
        return _BoundedStream()
    def _safe_realpath(p):
        try:
            raw = _fsdecode(_fspath(p))
        except (_TypeError, _ValueError, _OSError):
            return ""
        if not raw:
            return ""
        cur = "" if raw.startswith(_sep) else _getcwd()
        parts = [seg for seg in raw.split(_sep) if seg and seg != "."]
        seen = 0
        idx = 0
        while idx < _len(parts):
            seg = parts[idx]
            idx += 1
            if seg == "..":
                if cur and cur != _sep:
                    cut = cur.rfind(_sep)
                    cur = cur[:cut] if cut > 0 else _sep
                continue
            nxt = (_sep + seg) if (not cur or cur == _sep) else (cur + _sep + seg)
            try:
                st = _lstat(nxt)
            except _OSError:
                cur = nxt
                continue
            if (st.st_mode & 0o170000) == 0o120000:
                seen += 1
                if seen > 40:
                    return ""
                try:
                    target = _fsdecode(_readlink(nxt))
                except _OSError:
                    return ""
                t_parts = [s for s in target.split(_sep) if s and s != "."]
                if target.startswith(_sep):
                    cur = ""
                parts = t_parts + parts[idx:]
                idx = 0
                continue
            cur = nxt
        return cur or _sep
    script_rel = sys.argv[1]
    case_arg = sys.argv[2]
    staging = _safe_realpath(".")
    ro_roots = tuple(
        _safe_realpath(p)
        for p in {staging, *sys.path}
        if p and os.path.exists(p)
    )
    script_abs = _safe_realpath(script_rel)
    def _in_roots(p):
        rp = _safe_realpath(p)
        if not rp:
            return False
        for r in ro_roots:
            if rp == r or rp.startswith(r + _sep):
                return True
        return False
    write_flags = getattr(os, "O_WRONLY", 1) | getattr(os, "O_RDWR", 2) | getattr(os, "O_CREAT", 64) | getattr(os, "O_TRUNC", 512) | getattr(os, "O_APPEND", 1024)
    blocked_prefixes = ("socket.", "subprocess.", "ctypes.", "webbrowser.", "ftplib.", "http.client.", "urllib.", "smtplib.", "poplib.", "imaplib.", "nntplib.", "telnetlib.")
    blocked_events = frozenset({
        "os.system", "os.posix_spawn", "os.exec", "os.fork", "os.forkpty", "os.spawn",
        "os.remove", "os.unlink", "os.rmdir", "os.mkdir", "os.rename", "os.replace",
        "os.chmod", "os.chown", "os.symlink", "os.link", "os.truncate", "os.utime",
        "shutil.copyfile", "shutil.copymode", "shutil.copystat", "shutil.rmtree", "shutil.move",
        "dlopen",
    })
    def _hook(event, args):
        if event in blocked_events or any(event.startswith(p) for p in blocked_prefixes):
            raise _PermissionError(f"preprocessor sandbox blocked {event}")
        if event == "open":
            path, mode, flags = args
            if _isinstance(path, _int):
                raise _PermissionError("preprocessor sandbox blocked fd open")
            if _isinstance(mode, _str) and any(ch in mode for ch in ("w", "a", "x", "+")):
                raise _PermissionError("preprocessor sandbox blocked write open")
            if _isinstance(flags, _int) and (flags & write_flags):
                raise _PermissionError("preprocessor sandbox blocked write flags")
            if not _in_roots(path):
                raise _PermissionError(f"preprocessor sandbox blocked read outside staging: {path}")
        elif event in ("os.listdir", "os.scandir", "os.chdir", "glob.glob"):
            target = args[0] if args else "."
            if target is not None and not _in_roots(target):
                raise _PermissionError(f"preprocessor sandbox blocked {event} outside staging")
    sys.stdout = sys.__stdout__ = _make_bounded_stream(sys.stdout, 1)
    sys.stderr = sys.__stderr__ = _make_bounded_stream(sys.stderr, 2)
    sys.argv = [script_abs, "--case", case_arg]
    sys.addaudithook(_hook)
    runpy.run_path(script_abs, run_name="__main__")
_run()
"""


def run_preprocessor(
    preprocessor_path: Path,
    case_payload: dict[str, Any],
    timeout: float = 15,
    *,
    compile_timeout: float = DEFAULT_COMPILE_TIMEOUT_S,
    executor: Executor | None = None,
) -> CheckResult:
    """Invoke a skill's pure-Python preprocessor inside bubblewrap (or an explicit executor).

    Fails closed when no explicit `executor` is provided and bubblewrap (`bwrap` + `prlimit`)
    is unavailable. Also enforces an immutable `sys.addaudithook` + bounded-stream driver
    inside `python3 -I`. Receives ONLY stripped runtime input and built-in facts.
    """
    if preprocessor_path.suffix.lower() != ".py":
        raise ValueError(f"Custom preprocessor must be a .py script: {preprocessor_path.name}")
    safe_payload = runtime_case_payload(
        case_payload,
        include_input=True,
        facts=case_payload.get("facts") if isinstance(case_payload.get("facts"), dict) else None,
    )
    eff_executor = executor
    if eff_executor is None:
        from p90.factory.sandbox import sandbox_available, sandbox_executor

        if not sandbox_available():
            raise RuntimeError(
                "Custom scripts/preprocess.py requires bubblewrap (`bwrap` + `prlimit`) or an explicit sandbox executor."
            )
        eff_executor = sandbox_executor(
            max_output_bytes=_MAX_PREPROCESSOR_STDOUT_BYTES + _MAX_PREPROCESSOR_STDERR_BYTES
        )

    with tempfile.TemporaryDirectory(prefix="p90-preproc-") as tmp:
        staging_dir = Path(tmp)
        staged = _stage_script(preprocessor_path, staging_dir)
        case_file = staging_dir / "case.json"
        case_file.write_text(json.dumps(safe_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        cmd = [
            "python3",
            "-I",
            "-c",
            _PREPROCESS_CONFINED_DRIVER,
            staged.relative_to(staging_dir).as_posix(),
            _arg(case_file, staging_dir, eff_executor),
        ]
        proc = _execute(cmd, staging_dir, timeout, eff_executor)
        raw_stdout = proc.stdout or ""
        raw_stderr = proc.stderr or ""
        if len(raw_stdout.encode("utf-8")) > _MAX_PREPROCESSOR_STDOUT_BYTES:
            return CheckResult(passed=False, output="", exit_code=125, stderr="preprocessor stdout exceeded byte limit")
        if len(raw_stderr.encode("utf-8")) > _MAX_PREPROCESSOR_STDERR_BYTES:
            return CheckResult(passed=False, output="", exit_code=125, stderr="preprocessor stderr exceeded byte limit")
        return CheckResult(
            passed=proc.returncode == 0,
            output=raw_stdout,
            exit_code=proc.returncode,
            stderr=raw_stderr.strip(),
        )
