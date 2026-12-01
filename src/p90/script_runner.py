"""Staged subprocess execution, private cache validation, and payload hygiene for P90 scripts."""
from __future__ import annotations

import errno
import hashlib
import json
import os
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


def runtime_case_payload(case: dict[str, Any], *, include_input: bool = False) -> dict[str, Any]:
    """Strip expected, ground_truth, real IDs, and case['input'] unless opted in."""
    if not isinstance(include_input, bool):
        raise ValueError("include_input must be a boolean")
    return {"id": "runtime", "input": case["input"] if include_input else ""}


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
# of a plain subprocess: the factory passes its sandbox for model-written scripts.
Executor = Callable[[list[str], Path, float], "subprocess.CompletedProcess[str]"]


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
    executor: Executor | None = None,
) -> CheckResult:
    """Invoke a skill's checker in an isolated temp dir; compiles before writing payloads."""
    if phase not in {"runtime", "grade"}:
        raise ValueError(f"Invalid checker phase: {phase}")
    effective_payload = runtime_case_payload(payload, include_input=include_input) if phase == "runtime" else payload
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
