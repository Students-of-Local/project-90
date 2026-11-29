"""Staged subprocess runner, path validation, and payload hygiene for Project 90 skill scripts."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Pinned legacy renderer SHA-256 digest permitted to receive stripped --case {id, input}
FROZEN_LEGACY_RENDERERS: dict[str, str] = {
    "conventional-commit": "877547cc14d3886ce35e83efc4f775f403d42eeaf0d3e37d0739db6463b16638",
}

_BUILD_LOCK = threading.Lock()
_SUPPORTED_SCRIPT_SUFFIXES = {".py", ".rs", ".go", ".zig"}


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    output: str
    exit_code: int

    @property
    def returncode(self) -> int:
        return self.exit_code


def repo_root(start: Path | None = None) -> Path:
    cur = (start or Path(__file__)).resolve()
    for parent in (cur, *cur.parents):
        if (parent / "registry" / "tasks.json").exists() and (parent / "skills").is_dir():
            return parent
    raise FileNotFoundError("Could not locate Project 90 repository root (missing registry/tasks.json).")


def resolve_skill_dir(root: Path, skill_id: str) -> Path:
    """Resolve `skills/<skill_id>` safely, rejecting traversal and symlinks."""
    if not isinstance(skill_id, str) or not skill_id or "/" in skill_id or "\\" in skill_id or skill_id in {".", ".."}:
        raise ValueError(f"Invalid skill id (path escape rejected): {skill_id!r}")
    base = root.resolve()
    skills_root = (base / "skills").resolve()
    candidate = base / "skills" / skill_id
    if candidate.is_symlink():
        raise ValueError(f"Skill directory must not be a symlink: {candidate}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(skills_root) or resolved == skills_root:
        raise ValueError(f"Invalid skill id (path escape rejected): {skill_id!r}")
    if not candidate.is_dir():
        raise FileNotFoundError(f"Skill directory not found: {candidate}")
    return resolved


def resolve_internal_file(
    skill_dir: Path,
    rel_path: Any,
    label: str,
    *,
    allow_evals: bool = False,
    allowed_suffixes: set[str] | None = None,
    require_exists: bool = True,
) -> Path:
    """Resolve a manifest-declared relative file inside `skill_dir` without `..`, symlinks, or `evals/` exposure."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError(f"{skill_dir.name}: {label} path must be a non-empty string")
    if skill_dir.is_symlink():
        raise ValueError(f"{skill_dir.name}: skill directory must not be a symlink")
    p = Path(rel_path)
    if p.is_absolute() or ".." in p.parts or "\\" in rel_path or not p.parts:
        raise ValueError(f"{skill_dir.name}: {label} path escapes skill directory ({rel_path})")
    if not allow_evals and p.parts[0] == "evals":
        raise ValueError(f"{skill_dir.name}: {label} path must not point into evals/ ({rel_path})")

    base = skill_dir.resolve()
    cur = skill_dir
    for part in p.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"{skill_dir.name}: {label} path must not traverse symlinks ({rel_path})")
    resolved = cur.resolve()
    if not resolved.is_relative_to(base):
        raise ValueError(f"{skill_dir.name}: {label} path escapes skill directory ({rel_path})")
    if allowed_suffixes is not None and resolved.suffix.lower() not in allowed_suffixes:
        raise ValueError(f"Unsupported skill script extension: {resolved.suffix}")
    if require_exists and not resolved.is_file():
        raise FileNotFoundError(f"{skill_dir.name}: declared {label} file missing ({rel_path})")
    return resolved


def resolve_internal_script(skill_dir: Path, rel_path: Any, label: str, *, require_exists: bool = True) -> Path:
    """Resolve a manifest-declared internal script path safely."""
    return resolve_internal_file(
        skill_dir,
        rel_path,
        label,
        allow_evals=False,
        allowed_suffixes=_SUPPORTED_SCRIPT_SUFFIXES,
        require_exists=require_exists,
    )


def is_frozen_legacy_renderer(skill_id: str, staged_renderer_path: Path | None) -> bool:
    """Allow `--case` ONLY when the staged canonical skill script matches the pinned digest."""
    expected_digest = FROZEN_LEGACY_RENDERERS.get(skill_id)
    if not expected_digest or staged_renderer_path is None:
        return False
    if staged_renderer_path.is_symlink() or not staged_renderer_path.is_file():
        return False
    return hashlib.sha256(staged_renderer_path.read_bytes()).hexdigest() == expected_digest


def runtime_case_payload(case: dict[str, Any]) -> dict[str, Any]:
    """Strip expected, ground_truth, and real case IDs from runtime-phase payloads."""
    return {"id": "runtime", "input": case["input"]}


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


def _verify_private_path(path: Path) -> None:
    if path.is_symlink():
        raise PermissionError(f"Refusing symlink in private cache path: {path}")
    st = path.stat()
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        raise PermissionError(f"Cache path not owned by current user: {path}")
    if st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError(f"Cache path must not be group/world-writable: {path}")


def _private_cache_dir(cache_root: Path | None = None) -> Path:
    if cache_root is not None:
        target = cache_root
    else:
        target = Path.home() / ".cache" / "p90" / "fast-bin-cache"
    try:
        if target.parent.is_symlink():
            raise PermissionError(f"Refusing symlinked cache parent: {target.parent}")
        target.mkdir(parents=True, exist_ok=True)
        os.chmod(target, 0o700)
        _verify_private_path(target)
        return target
    except OSError:
        if cache_root is not None:
            raise
        fallback = Path(tempfile.gettempdir()) / f"p90-fast-bin-cache-{os.getuid()}"
        fallback.mkdir(parents=True, exist_ok=True)
        os.chmod(fallback, 0o700)
        _verify_private_path(fallback)
        return fallback


def _resolve_script_cmd(
    staged_script: Path,
    staging_dir: Path,
    timeout: float,
    *,
    cache_root: Path | None = None,
) -> list[str]:
    """Resolve/compile command for a staged regular script using isolated compiler cwd, env, and cache."""
    if staged_script.is_symlink() or not staged_script.is_file():
        raise ValueError(f"Script must be a regular non-symlink file: {staged_script}")
    ext = staged_script.suffix.lower()
    if ext == ".py":
        return [sys.executable, str(staged_script)]

    if ext in {".rs", ".go", ".zig"}:
        digest = hashlib.sha256(staged_script.read_bytes()).hexdigest()[:16]
        cache_dir = _private_cache_dir(cache_root)
        bin_path = cache_dir / f"{staged_script.stem}-{digest}"
        with _BUILD_LOCK:
            if bin_path.exists():
                _verify_private_path(bin_path)
            else:
                tmp_bin = cache_dir / f"{bin_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
                cenv = _compiler_env(staging_dir, cache_dir)
                try:
                    if ext == ".rs":
                        compiler = shutil.which("rustc")
                        if not compiler:
                            raise RuntimeError("rustc not found on PATH to compile fast Rust skill script")
                        subprocess.run(
                            [compiler, "-O", str(staged_script), "-o", str(tmp_bin)],
                            cwd=str(staging_dir),
                            env=cenv,
                            timeout=timeout,
                            check=True,
                            capture_output=True,
                            text=True,
                        )
                    elif ext == ".go":
                        compiler = shutil.which("go")
                        if not compiler:
                            raise RuntimeError("go not found on PATH to compile fast Go skill script")
                        subprocess.run(
                            [compiler, "build", "-o", str(tmp_bin), str(staged_script)],
                            cwd=str(staging_dir),
                            env=cenv,
                            timeout=timeout,
                            check=True,
                            capture_output=True,
                            text=True,
                        )
                    elif ext == ".zig":
                        compiler = shutil.which("zig")
                        if not compiler:
                            raise RuntimeError("zig not found on PATH to compile fast Zig skill script")
                        subprocess.run(
                            [compiler, "build-exe", "-O", "ReleaseFast", f"-femit-bin={tmp_bin}", str(staged_script)],
                            cwd=str(staging_dir),
                            env=cenv,
                            timeout=timeout,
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
) -> CheckResult:
    """Invoke a skill's checker inside an isolated temp staging directory free of `evals/*.jsonl`."""
    if phase not in {"runtime", "grade"}:
        raise ValueError(f"Invalid checker phase: {phase}")
    effective_payload = runtime_case_payload(payload) if phase == "runtime" else payload
    with tempfile.TemporaryDirectory(prefix="p90-check-") as tmp:
        staging_dir = Path(tmp)
        staged_checker = _stage_script(checker_path, staging_dir)
        case_file = staging_dir / "case.json"
        out_file = staging_dir / "output.txt"
        case_file.write_text(json.dumps(effective_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        out_file.write_text(candidate_output, encoding="utf-8")
        cmd = [*_resolve_script_cmd(staged_checker, staging_dir, timeout), phase, "--case", str(case_file), "--output", str(out_file)]
        proc = subprocess.run(
            cmd,
            cwd=str(staging_dir),
            env=_isolated_env(staging_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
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
) -> CheckResult:
    """Invoke a skill's renderer inside an isolated staging dir; `--case` allowed only for pinned legacy digests."""
    resolved = renderer_path.resolve()
    derived_sid = skill_id or (
        resolved.parents[1].name if len(resolved.parents) >= 2 and resolved.parent.name == "scripts" else ""
    )

    with tempfile.TemporaryDirectory(prefix="p90-render-") as tmp:
        staging_dir = Path(tmp)
        staged_renderer = _stage_script(renderer_path, staging_dir)
        out_file = staging_dir / "raw.txt"
        out_file.write_text(raw_output, encoding="utf-8")
        cmd = [*_resolve_script_cmd(staged_renderer, staging_dir, timeout), "--input", str(out_file)]
        if runtime_payload is not None and is_frozen_legacy_renderer(derived_sid, staged_renderer):
            case_file = staging_dir / "case.json"
            case_file.write_text(
                json.dumps(runtime_case_payload(runtime_payload), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            cmd.extend(["--case", str(case_file)])
        proc = subprocess.run(
            cmd,
            cwd=str(staging_dir),
            env=_isolated_env(staging_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        combined = (proc.stdout or "").strip()
        if proc.stderr:
            stderr = proc.stderr.strip()
            combined = f"{combined}\n{stderr}".strip() if combined else stderr
        return CheckResult(passed=proc.returncode == 0, output=combined, exit_code=proc.returncode)
