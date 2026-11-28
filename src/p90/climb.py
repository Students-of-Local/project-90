"""Closed hill-climb loop (`p90 climb`) for distilling skills, tools, and scripts to 0 dev failures.

Design invariants:
- Strictly stdlib-only (asyncio + urllib.request / http.client in worker threads).
- Sealed split guard: NEVER opens, reads, stats, or passes `evals/heldout.jsonl` (or any `*heldout*`
  path) to students, scripts, or teachers. Enforced via a dev-only split resolver, refuse-to-start
  path checks, an in-process `sys.addaudithook` on `"open"`, and a subprocess audit-hook bootstrap.
- Frozen contract: `scripts/check.py` (pinned SHA-256 verified every iteration) and `evals/**` are
  immutable during climb.
- Strict monotonic accept rule: accept a candidate edit ONLY when total dev failures strictly
  decrease AND zero previously passing `(case_id, seed)` pairs regress.
- Dev-clean is NOT certification: blind held-out certification remains `p90 eval --split heldout`
  followed by `p90 certify`.
"""
from __future__ import annotations

import asyncio
import difflib
import hashlib
import http.client
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from p90.backends import ChatResponse, strip_think_tags
from p90.runner import CheckResult, _format_case_input, _resolve_script_cmd, _strip_frontmatter, run_trial
from p90.schema import MAX_SKILL_LINES, SkillSpec, load_jsonl, repo_root

SEALED_SUBPROCESS_EXIT_CODE = 86
SEALED_SUBPROCESS_MARKER = "P90_SEALED_SPLIT_ACCESS:"


class SealedSplitAccess(PermissionError):
    """Raised whenever climb or a skill script attempts to access a sealed held-out split."""


class FrozenContractViolation(RuntimeError):
    """Raised if a frozen checker file changes SHA-256 on disk during climb."""


class TeacherNoValidEdit(RuntimeError):
    """Raised by a live teacher when it fails to produce a parseable edit (counted as rejected)."""


# ---------------------------------------------------------------------------
# Sealed split guard (dev-only resolver + in-process & subprocess audit hooks)
# ---------------------------------------------------------------------------

def get_sealed_roots(extra_roots: list[Path] | None = None) -> tuple[str, ...]:
    """Return normalized sealed-root prefixes without ever stat'ing ~/.p90-sealed."""
    roots: list[str] = []
    home = os.environ.get("HOME") or os.path.expanduser("~")
    if home:
        roots.append(os.path.normpath(os.path.join(os.path.abspath(home), ".p90-sealed")))
    env_sealed = os.environ.get("SEALED_DIR")
    if env_sealed and env_sealed.strip():
        roots.append(os.path.normpath(os.path.abspath(os.path.expanduser(env_sealed.strip()))))
    for p in extra_roots or []:
        roots.append(os.path.normpath(os.path.abspath(str(p))))
    # Deduplicate preserving order
    seen: set[str] = set()
    uniq: list[str] = []
    for r in roots:
        if r not in seen:
            seen.add(r)
            uniq.append(r)
    return tuple(uniq)


def _path_is_under(candidate: str, root: str) -> bool:
    c_norm = os.path.normpath(os.path.abspath(candidate))
    r_norm = os.path.normpath(os.path.abspath(root))
    return c_norm == r_norm or c_norm.startswith(r_norm + os.sep)


def is_heldout_path(
    path_str: str,
    protected_paths: frozenset[str] = frozenset(),
    sealed_roots: tuple[str, ...] | None = None,
) -> bool:
    """Return True if path_str points to a sealed or held-out split, ~/.p90-sealed, or 'sealed' component."""
    norm = path_str.replace("\\", "/")
    low = norm.lower()
    base = os.path.basename(low)
    if "heldout" in base or "held_out" in base or "held-out" in base:
        return True
    if base in {"sealed", ".p90-sealed"} or base.startswith(("sealed.", "sealed_", "sealed-")) or base.endswith(("_sealed", "-sealed")):
        return True
    parts = [p for p in low.split("/") if p]
    for idx, part in enumerate(parts):
        if idx > 0 and parts[idx - 1] == "evals" and ("heldout" in part or "held_out" in part or "held-out" in part or "sealed" in part):
            return True
        if part in {"heldout", "held_out", "held-out", "sealed", ".p90-sealed"}:
            return True
    roots = sealed_roots if sealed_roots is not None else get_sealed_roots()
    for root in roots:
        if _path_is_under(path_str, root):
            return True
        try:
            real_cand = os.path.realpath(path_str)
            if _path_is_under(real_cand, root):
                return True
        except OSError:
            pass
    if protected_paths:
        try:
            resolved = os.path.realpath(path_str)
            if resolved in protected_paths:
                return True
        except OSError:
            pass
    return False


def assert_no_sealed_instances(cases: list[dict[str, Any]], source: str = "dev") -> None:
    """Refuse any instance list containing split == 'sealed' or a sealed/heldout split tag."""
    for idx, case in enumerate(cases, start=1):
        split_val = str(case.get("split", "")).strip().lower()
        if split_val in {"sealed", "heldout", "held_out", "held-out"}:
            raise SealedSplitAccess(
                f"Refusing sealed/heldout instance at {source}:{idx} (id={case.get('id')!r}, split={split_val!r})"
            )


def resolve_dev_split(skill_dir: Path, split: str = "dev") -> Path:
    """Split resolver that ONLY returns evals/dev.jsonl and refuses heldout/sealed splits."""
    if split != "dev":
        raise SealedSplitAccess(f"p90 climb only permits split='dev'; refused split={split!r}")
    dev_path = (skill_dir / "evals" / "dev.jsonl").resolve()
    if is_heldout_path(str(dev_path)):
        raise SealedSplitAccess(f"Refusing to resolve heldout/sealed split path: {dev_path}")
    if not dev_path.is_file():
        raise FileNotFoundError(f"Missing dev split: {dev_path}")
    return dev_path


_AUDIT_LOCK = threading.Lock()
_AUDIT_HOOK_INSTALLED = False
_GUARD_STACK: list[SealedSplitGuard] = []


def _sealed_split_audit_hook(event: str, args: tuple[Any, ...]) -> None:
    if not _GUARD_STACK:
        return
    if event == "open":
        if not args:
            return
        path_arg = args[0]
        if not isinstance(path_arg, (str, bytes, os.PathLike)):
            return
        path_str = os.fsdecode(path_arg)
        with _AUDIT_LOCK:
            guards = list(_GUARD_STACK)
        for guard in guards:
            guard._record_open(path_str)
            if is_heldout_path(path_str, guard.protected_paths, guard.sealed_roots):
                guard._record_blocked(path_str)
                raise SealedSplitAccess(f"Sealed split access blocked by audit hook (open): {path_str}")
    elif event in {"os.listdir", "os.scandir"}:
        if not args or args[0] is None:
            return
        path_arg = args[0]
        if not isinstance(path_arg, (str, bytes, os.PathLike)):
            return
        path_str = os.fsdecode(path_arg)
        with _AUDIT_LOCK:
            guards = list(_GUARD_STACK)
        for guard in guards:
            if is_heldout_path(path_str, guard.protected_paths, guard.sealed_roots):
                guard._record_blocked(path_str)
                raise SealedSplitAccess(f"Sealed split access blocked by audit hook ({event}): {path_str}")


def _ensure_audit_hook_installed() -> None:
    global _AUDIT_HOOK_INSTALLED
    with _AUDIT_LOCK:
        if not _AUDIT_HOOK_INSTALLED:
            sys.addaudithook(_sealed_split_audit_hook)
            _AUDIT_HOOK_INSTALLED = True


class SealedSplitGuard:
    """Context manager enabling the process-wide sealed/held-out audit hook during climb."""

    def __init__(
        self,
        protected_paths: list[Path] | None = None,
        sealed_roots: list[Path] | None = None,
    ) -> None:
        resolved: set[str] = set()
        for p in protected_paths or []:
            resolved.add(os.path.normpath(os.path.abspath(str(p))))
        self.protected_paths: frozenset[str] = frozenset(resolved)
        self.sealed_roots: tuple[str, ...] = get_sealed_roots(sealed_roots)
        self.open_count: int = 0
        self.heldout_open_attempts: list[str] = []
        self._lock = threading.Lock()

    def _record_open(self, _path_str: str) -> None:
        with self._lock:
            self.open_count += 1

    def _record_blocked(self, path_str: str) -> None:
        with self._lock:
            self.heldout_open_attempts.append(path_str)

    def __enter__(self) -> SealedSplitGuard:
        _ensure_audit_hook_installed()
        with _AUDIT_LOCK:
            _GUARD_STACK.append(self)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        with _AUDIT_LOCK:
            if self in _GUARD_STACK:
                _GUARD_STACK.remove(self)


_SUBPROCESS_GUARD_BOOTSTRAP = r"""
import os, runpy, sys

_PROTECTED = set(p for p in os.environ.get("P90_SEALED_HELDOUT_PATHS", "").split(os.pathsep) if p)
_SEALED_ROOTS = [os.path.normpath(os.path.abspath(p)) for p in os.environ.get("P90_SEALED_ROOTS", "").split(os.pathsep) if p]

class _SealedAccess(PermissionError):
    pass

def _under(cand, root):
    c = os.path.normpath(os.path.abspath(cand))
    return c == root or c.startswith(root + os.sep)

def _is_heldout(path_str):
    norm = path_str.replace("\\", "/").lower()
    base = os.path.basename(norm)
    if "heldout" in base or "held_out" in base or "held-out" in base:
        return True
    if base in {"sealed", ".p90-sealed"} or base.startswith(("sealed.", "sealed_", "sealed-")) or base.endswith(("_sealed", "-sealed")):
        return True
    parts = [p for p in norm.split("/") if p]
    for i, part in enumerate(parts):
        if i > 0 and parts[i - 1] == "evals" and ("heldout" in part or "held_out" in part or "held-out" in part or "sealed" in part):
            return True
        if part in {"heldout", "held_out", "held-out", "sealed", ".p90-sealed"}:
            return True
    for root in _SEALED_ROOTS:
        if _under(path_str, root):
            return True
        try:
            if _under(os.path.realpath(path_str), root):
                return True
        except OSError:
            pass
    if _PROTECTED:
        try:
            if os.path.realpath(path_str) in _PROTECTED or os.path.normpath(os.path.abspath(path_str)) in _PROTECTED:
                return True
        except OSError:
            pass
    return False

def _hook(event, args):
    if event in ("open", "os.listdir", "os.scandir") and args and isinstance(args[0], (str, bytes, os.PathLike)):
        p = os.fsdecode(args[0])
        if _is_heldout(p):
            raise _SealedAccess(f"Sealed split access blocked in subprocess ({event}): {p}")

sys.addaudithook(_hook)
script = sys.argv[1]
sys.argv = sys.argv[1:]
try:
    runpy.run_path(script, run_name="__main__")
except _SealedAccess as exc:
    sys.stderr.write("P90_SEALED_SPLIT_ACCESS: " + str(exc) + "\n")
    sys.stderr.flush()
    sys.exit(86)
"""


def _build_guarded_cmd(script_path: Path, script_args: list[str]) -> list[str]:
    if script_path.suffix.lower() == ".py":
        return [sys.executable, "-c", _SUBPROCESS_GUARD_BOOTSTRAP, str(script_path), *script_args]
    return [*_resolve_script_cmd(script_path), *script_args]


def _guarded_subprocess_env(
    protected_paths: frozenset[str],
    sealed_roots: tuple[str, ...] | None = None,
) -> dict[str, str]:
    env = os.environ.copy()
    env["P90_SEALED_HELDOUT_PATHS"] = os.pathsep.join(sorted(protected_paths))
    roots = sealed_roots if sealed_roots is not None else get_sealed_roots()
    env["P90_SEALED_ROOTS"] = os.pathsep.join(roots)
    return env


def _run_guarded_script(
    script_path: Path,
    script_args: list[str],
    *,
    protected_paths: frozenset[str],
    sealed_roots: tuple[str, ...] | None = None,
    timeout: int = 30,
) -> CheckResult:
    cmd = _build_guarded_cmd(script_path, script_args)
    env = _guarded_subprocess_env(protected_paths, sealed_roots)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    combined = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()
    if proc.returncode == SEALED_SUBPROCESS_EXIT_CODE or SEALED_SUBPROCESS_MARKER in stderr:
        detail = stderr or combined or "subprocess attempted sealed split access"
        raise SealedSplitAccess(detail)
    if stderr:
        combined = f"{combined}\n{stderr}".strip() if combined else stderr
    return CheckResult(passed=proc.returncode == 0, output=combined, exit_code=proc.returncode)


def make_guarded_checker(protected_paths: frozenset[str], sealed_roots: tuple[str, ...] | None = None):
    def _checker(checker_path: Path, phase: str, payload: dict[str, Any], candidate_output: str, timeout: int = 30) -> CheckResult:
        if phase not in {"runtime", "grade"}:
            raise ValueError(f"Invalid checker phase: {phase}")
        with tempfile.TemporaryDirectory(prefix="p90-check-") as tmp:
            tmp_path = Path(tmp)
            case_file = tmp_path / "case.json"
            out_file = tmp_path / "output.txt"
            case_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            out_file.write_text(candidate_output, encoding="utf-8")
            return _run_guarded_script(
                checker_path,
                [phase, "--case", str(case_file), "--output", str(out_file)],
                protected_paths=protected_paths,
                sealed_roots=sealed_roots,
                timeout=timeout,
            )

    return _checker


def make_guarded_renderer(protected_paths: frozenset[str], sealed_roots: tuple[str, ...] | None = None):
    def _renderer(
        renderer_path: Path,
        raw_output: str,
        runtime_payload: dict[str, Any] | None = None,
        timeout: int = 15,
    ) -> CheckResult:
        with tempfile.TemporaryDirectory(prefix="p90-render-") as tmp:
            tmp_path = Path(tmp)
            out_file = tmp_path / "raw.txt"
            out_file.write_text(raw_output, encoding="utf-8")
            args = ["--input", str(out_file)]
            if runtime_payload is not None:
                case_file = tmp_path / "case.json"
                case_file.write_text(json.dumps(runtime_payload, ensure_ascii=False, indent=2), encoding="utf-8")
                args.extend(["--case", str(case_file)])
            return _run_guarded_script(
                renderer_path,
                args,
                protected_paths=protected_paths,
                sealed_roots=sealed_roots,
                timeout=timeout,
            )

    return _renderer


# ---------------------------------------------------------------------------
# Skill loading, content addressing, snapshotting & frozen-file enforcement
# ---------------------------------------------------------------------------

def resolve_skill_dir(skill_id_or_dir: str, root: Path | None = None) -> Path:
    """Resolve a skill directory from either an explicit path or a skill ID under skills/."""
    candidate = Path(skill_id_or_dir)
    if candidate.is_dir() and (candidate / "manifest.json").is_file():
        return candidate.resolve()
    base = root or repo_root()
    by_id = base / "skills" / skill_id_or_dir
    if by_id.is_dir() and (by_id / "manifest.json").is_file():
        return by_id.resolve()
    raise FileNotFoundError(f"Skill not found as directory or skills/<id>: {skill_id_or_dir}")


def load_skill_dir_for_climb(skill_dir: Path) -> SkillSpec:
    """Load SkillSpec from any skill directory without opening or stating heldout.jsonl."""
    manifest_path = skill_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dev_path = resolve_dev_split(skill_dir, split="dev")
    # Heldout path is stored only as an un-opened Path reference (never read/stat'd).
    heldout_ref = skill_dir / "evals" / "heldout.jsonl"
    return SkillSpec(
        skill_dir=skill_dir,
        manifest=manifest,
        skill_md_path=skill_dir / manifest.get("skill_file", "SKILL.md"),
        checker_path=skill_dir / manifest.get("checker", "scripts/check.py"),
        dev_path=dev_path,
        heldout_path=heldout_ref,
    )


def _iter_versioned_relpaths(skill_dir: Path, manifest: dict[str, Any]) -> list[str]:
    """Enumerate ONLY SKILL.md (skill_file), manifest.json, tools/**, scripts/** (never evals/)."""
    rels: set[str] = set()
    skill_file = Path(manifest.get("skill_file", "SKILL.md")).as_posix()
    for top in (skill_file, "manifest.json"):
        p = skill_dir / top
        if p.is_file():
            rels.add(top)
    for subdir_name in ("tools", "scripts"):
        subdir = skill_dir / subdir_name
        if not subdir.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(subdir):
            dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
            for fname in sorted(filenames):
                if fname.endswith(".pyc") or fname.endswith(".pyo"):
                    continue
                full = Path(dirpath) / fname
                rel = full.relative_to(skill_dir).as_posix()
                rels.add(rel)
    return sorted(rels)


def collect_skill_files(skill_dir: Path, manifest: dict[str, Any] | None = None) -> list[tuple[str, bytes]]:
    if manifest is None:
        manifest = json.loads((skill_dir / "manifest.json").read_text(encoding="utf-8"))
    out: list[tuple[str, bytes]] = []
    for rel in _iter_versioned_relpaths(skill_dir, manifest):
        out.append((rel, (skill_dir / rel).read_bytes()))
    return out


def compute_skill_sha(skill_dir: Path, manifest: dict[str, Any] | None = None) -> str:
    """Deterministic SHA-256 over sorted (relpath, bytes) of SKILL.md, manifest.json, tools/**, scripts/**."""
    h = hashlib.sha256()
    for rel, data in collect_skill_files(skill_dir, manifest):
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(str(len(data)).encode("ascii"))
        h.update(b"\x00")
        h.update(data)
        h.update(b"\x00")
    return h.hexdigest()


def snapshot_skill_version(
    skill_dir: Path,
    versions_dir: Path,
    manifest: dict[str, Any] | None = None,
) -> tuple[str, Path]:
    files = collect_skill_files(skill_dir, manifest)
    h = hashlib.sha256()
    for rel, data in files:
        h.update(rel.encode("utf-8") + b"\x00" + str(len(data)).encode("ascii") + b"\x00" + data + b"\x00")
    sha = h.hexdigest()
    dest = versions_dir / sha
    if not dest.exists():
        dest.mkdir(parents=True, exist_ok=True)
        for rel, data in files:
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return sha, dest


def sync_version_to_dir(
    version_dir: Path,
    target_dir: Path,
    manifest: dict[str, Any],
    *,
    skip_relpaths: set[str] | None = None,
) -> None:
    """Replace editable versioned files in target_dir with exact contents from version_dir."""
    skip = skip_relpaths or set()
    desired_rels = set(_iter_versioned_relpaths(version_dir, manifest))
    existing_rels = set(_iter_versioned_relpaths(target_dir, manifest))

    # Remove files in tools/ or scripts/ that no longer exist in the target version
    for stale in sorted(existing_rels - desired_rels):
        if stale in skip or stale == "manifest.json":
            continue
        p = target_dir / stale
        if p.is_file():
            p.unlink()

    for rel in sorted(desired_rels):
        if rel in skip:
            continue
        src = version_dir / rel
        dst = target_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(8 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def verify_pinned_checker(checker_path: Path, pinned_sha: str) -> None:
    if not checker_path.is_file():
        raise FrozenContractViolation(f"Frozen checker disappeared: {checker_path}")
    actual = sha256_file(checker_path)
    if actual != pinned_sha:
        raise FrozenContractViolation(
            f"Frozen checker {checker_path} was modified! expected={pinned_sha} actual={actual}"
        )


# ---------------------------------------------------------------------------
# Environment / endpoint probing & metadata caching (computed ONCE per run)
# ---------------------------------------------------------------------------

def _http_json_raw(
    url: str,
    payload: dict[str, Any] | None = None,
    *,
    timeout: float = 15.0,
) -> dict[str, Any] | list[Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}


def probe_endpoint(endpoint: str, timeout: float = 10.0) -> dict[str, Any]:
    """Query llama-server /props, /slots, and /v1/models once (best-effort)."""
    base = endpoint.rstrip("/")
    info: dict[str, Any] = {
        "slots": None,
        "ctx": None,
        "model_path": None,
        "model_alias": None,
        "build_info": None,
        "models": [],
    }
    try:
        props = _http_json_raw(f"{base}/props", timeout=timeout)
        if isinstance(props, dict):
            n_slots = props.get("total_slots") or props.get("n_slots")
            if isinstance(n_slots, int) and n_slots > 0:
                info["slots"] = n_slots
            dgs = props.get("default_generation_settings") or {}
            n_ctx = dgs.get("n_ctx") if isinstance(dgs, dict) else None
            if not isinstance(n_ctx, int):
                n_ctx = props.get("n_ctx")
            if isinstance(n_ctx, int) and n_ctx > 0:
                info["ctx"] = n_ctx
            if props.get("model_path"):
                info["model_path"] = str(props["model_path"])
            if props.get("model_alias"):
                info["model_alias"] = str(props["model_alias"])
            if props.get("build_info"):
                info["build_info"] = str(props["build_info"])
    except Exception:
        pass

    if info["slots"] is None:
        try:
            slots_data = _http_json_raw(f"{base}/slots", timeout=timeout)
            if isinstance(slots_data, list) and len(slots_data) > 0:
                info["slots"] = len(slots_data)
                if info["ctx"] is None and isinstance(slots_data[0], dict):
                    sc = slots_data[0].get("n_ctx")
                    if isinstance(sc, int) and sc > 0:
                        info["ctx"] = sc
        except Exception:
            pass

    try:
        models_resp = _http_json_raw(f"{base}/v1/models", timeout=timeout)
        if isinstance(models_resp, dict):
            data = models_resp.get("data") or []
            if isinstance(data, list):
                info["models"] = [str(m.get("id")) for m in data if isinstance(m, dict) and m.get("id")]
    except Exception:
        pass

    return info


def get_git_info(cwd: Path | None = None) -> tuple[str, bool]:
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if sha.returncode != 0:
            return "unknown", False
        dirty = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return sha.stdout.strip() or "unknown", bool(dirty.stdout.strip())
    except Exception:
        return "unknown", False


def get_hardware_info() -> str:
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
            return "; ".join(lines)
    except Exception:
        pass
    return "cpu/unknown"


_GGUF_SHA_CACHE: dict[str, str] = {}


def resolve_gguf_sha256(explicit_sha: str | None, model_path: str | None) -> str | None:
    if explicit_sha:
        return explicit_sha.strip()
    if not model_path:
        return None
    if model_path in _GGUF_SHA_CACHE:
        return _GGUF_SHA_CACHE[model_path]
    p = Path(model_path)
    if p.is_file() and not is_heldout_path(str(p)):
        digest = sha256_file(p)
        _GGUF_SHA_CACHE[model_path] = digest
        return digest
    return None


# ---------------------------------------------------------------------------
# Transport-only retrying OpenAI-compatible student client
# ---------------------------------------------------------------------------

def _is_retryable_http_error(exc: Exception) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code >= 500
    if isinstance(
        exc,
        (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            http.client.HTTPException,
            OSError,
        ),
    ):
        return True
    return False


class ClimbStudentClient:
    """OpenAI-compatible student client that retries ONLY transport errors with capped backoff."""

    def __init__(
        self,
        endpoint: str,
        *,
        timeout: float = 180.0,
        max_transport_retries: int = 5,
        retry_base_delay: float = 0.25,
        retry_max_delay: float = 8.0,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout
        self.max_transport_retries = max_transport_retries
        self.retry_base_delay = retry_base_delay
        self.retry_max_delay = retry_max_delay

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        seed: int = 1,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        think: bool | None = None,
    ) -> ChatResponse:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "seed": seed,
            "max_tokens": max_tokens,
        }
        if think is False:
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        elif think is True:
            payload["chat_template_kwargs"] = {"enable_thinking": True}

        url = f"{self.endpoint}/v1/chat/completions"
        last_exc: Exception | None = None
        for attempt in range(self.max_transport_retries + 1):
            t0 = time.perf_counter()
            try:
                raw = _http_json_raw(url, payload, timeout=self.timeout)
                wall_ms = (time.perf_counter() - t0) * 1000.0
                if not isinstance(raw, dict):
                    raise RuntimeError(f"Expected JSON object from {url}")
                choices = raw.get("choices") or []
                if not choices:
                    return ChatResponse(
                        content="",
                        thinking="",
                        tokens_out=0,
                        tokens_in=0,
                        latency_ms=round(wall_ms, 1),
                        tok_per_sec=0.0,
                    )
                msg = choices[0].get("message") or {}
                content_raw = str(msg.get("content") or "")
                reasoning = str(msg.get("reasoning_content") or msg.get("reasoning") or "")
                content, inline_thought = strip_think_tags(content_raw)
                thinking = "\n".join(x for x in (reasoning.strip(), inline_thought) if x)
                usage = raw.get("usage") or {}
                tokens_out = int(usage.get("completion_tokens") or 0)
                tokens_in = int(usage.get("prompt_tokens") or 0)
                timings = raw.get("timings") or {}
                pred_tps = timings.get("predicted_per_second") if isinstance(timings, dict) else None
                if isinstance(pred_tps, (int, float)) and pred_tps > 0:
                    tps = round(float(pred_tps), 1)
                elif wall_ms > 0 and tokens_out > 0:
                    tps = round(tokens_out / (wall_ms / 1000.0), 1)
                else:
                    tps = 0.0
                return ChatResponse(
                    content=content,
                    thinking=thinking,
                    tokens_out=tokens_out,
                    tokens_in=tokens_in,
                    latency_ms=round(wall_ms, 1),
                    tok_per_sec=tps,
                )
            except Exception as exc:
                if _is_retryable_http_error(exc) and attempt < self.max_transport_retries:
                    if isinstance(exc, urllib.error.HTTPError):
                        try:
                            exc.close()
                        except Exception:
                            pass
                    last_exc = exc
                    delay = min(self.retry_max_delay, self.retry_base_delay * (2**attempt))
                    time.sleep(delay)
                    continue
                if isinstance(exc, urllib.error.HTTPError):
                    body = ""
                    try:
                        body = exc.read().decode("utf-8", errors="replace")[:500]
                    except Exception:
                        pass
                    raise RuntimeError(f"HTTP {exc.code} from {url}: {body}") from exc
                raise
        raise RuntimeError(f"Transport retries exhausted for {url}: {last_exc}")


# ---------------------------------------------------------------------------
# Verdict rules, failure normalization & clustering
# ---------------------------------------------------------------------------

def is_explicit_abstain(output: str) -> bool:
    """Return True if output is empty or an explicit abstention (not a needs_more_data send-back)."""
    raw = output.strip()
    if not raw:
        return True
    low = raw.lower()
    if low in {"abstain", "i abstain", "cannot answer", "i cannot answer", "n/a", "none", "null"}:
        return True
    if raw.startswith("{") and raw.endswith("}"):
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                status = str(obj.get("status", "")).strip().lower()
                if status == "abstain" or obj.get("abstain") is True:
                    return True
        except json.JSONDecodeError:
            pass
    return False


_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_QUOTED_SINGLE_RE = re.compile(r"'[^'\n]{1,120}'")
_QUOTED_DOUBLE_RE = re.compile(r'"[^"\n]{1,120}"')
_BRACKET_LIST_RE = re.compile(r"\[[^\]\n]{1,160}\]")
_FILEPATH_RE = re.compile(r"\b[\w.-]+/[\w./-]+\b")
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_WHITESPACE_RE = re.compile(r"\s+")


def first_diagnostic_line(log: str) -> str:
    lines = [ln.strip() for ln in (log or "").splitlines() if ln.strip()]
    for ln in lines:
        up = ln.upper()
        if up.startswith("FIX:") or up.startswith("FAIL:"):
            return ln
    return lines[0] if lines else "FAIL: unknown error"


def normalize_fail_reason(log: str) -> str:
    """Normalize the first FIX/FAIL line by stripping case-specific values."""
    line = first_diagnostic_line(log)
    line = _ISO_DATE_RE.sub("<DATE>", line)
    line = _BRACKET_LIST_RE.sub("[<LIST>]", line)
    line = _QUOTED_SINGLE_RE.sub("'<VAL>'", line)
    line = _QUOTED_DOUBLE_RE.sub('"<VAL>"', line)
    line = _FILEPATH_RE.sub("<PATH>", line)
    line = _NUMBER_RE.sub("<NUM>", line)
    line = _WHITESPACE_RE.sub(" ", line).strip()
    return line


@dataclass(frozen=True)
class ClimbTrialResult:
    ts: str
    iter: int
    skill_sha: str
    case_id: str
    seed: int
    verdict: str          # "pass" or "fail"
    fail_reason: str
    raw_reason: str
    attempts: int
    latency_ms: float
    tokens_out: int
    tok_per_sec: float
    final_output: str
    case_input: Any


def cluster_failures(trials: list[ClimbTrialResult], max_examples_per_cluster: int = 3) -> list[dict[str, Any]]:
    """Cluster failing trials by normalized checker reason -> [{reason, count, case_ids, examples}]."""
    grouped: dict[str, list[ClimbTrialResult]] = {}
    for t in trials:
        if t.verdict == "pass":
            continue
        key = t.fail_reason or "FAIL: unknown error"
        grouped.setdefault(key, []).append(t)

    clusters: list[dict[str, Any]] = []
    for reason, items in sorted(grouped.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        case_ids = sorted({it.case_id for it in items})
        examples: list[dict[str, Any]] = []
        seen_cases: set[str] = set()
        for it in items:
            if it.case_id in seen_cases and len(examples) < max_examples_per_cluster:
                continue
            seen_cases.add(it.case_id)
            examples.append(
                {
                    "case_id": it.case_id,
                    "seed": it.seed,
                    "input": it.case_input if isinstance(it.case_input, str) else json.dumps(it.case_input, ensure_ascii=False),
                    "output": it.final_output[:1200],
                    "checker_reason": it.raw_reason or it.fail_reason,
                }
            )
            if len(examples) >= max_examples_per_cluster:
                break
        clusters.append(
            {
                "reason": reason,
                "count": len(items),
                "case_ids": case_ids,
                "examples": examples,
            }
        )
    return clusters


# ---------------------------------------------------------------------------
# Unified diff applier & edit validation
# ---------------------------------------------------------------------------

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def apply_unified_diff(original: str, diff_text: str) -> str:
    """Apply a standard unified diff to `original` using pure stdlib."""
    orig_lines = original.splitlines(keepends=True)
    had_trailing_nl = original.endswith("\n") or original == ""
    diff_lines = diff_text.splitlines(keepends=True)

    hunks: list[tuple[int, int, list[str]]] = []
    idx = 0
    while idx < len(diff_lines):
        line = diff_lines[idx]
        m = _HUNK_RE.match(line)
        if not m:
            idx += 1
            continue
        old_start = int(m.group(1))
        old_count = int(m.group(2)) if m.group(2) is not None else 1
        idx += 1
        body: list[str] = []
        while idx < len(diff_lines):
            cur = diff_lines[idx]
            if cur.startswith("@@ ") or cur.startswith("--- ") or cur.startswith("+++ ") or cur.startswith("diff --git "):
                break
            if cur.startswith("\\ No newline at end of file"):
                idx += 1
                continue
            if cur.startswith((" ", "+", "-")):
                body.append(cur)
                idx += 1
            else:
                break
        hunks.append((old_start, old_count, body))

    if not hunks:
        raise ValueError("Unified diff contains no valid @@ hunks")

    result: list[str] = []
    orig_pos = 0
    for old_start, _old_count, body in hunks:
        target_idx = max(0, old_start - 1)
        if target_idx < orig_pos or target_idx > len(orig_lines):
            raise ValueError(f"Hunk starts at line {old_start}, out of range for file with {len(orig_lines)} lines")
        result.extend(orig_lines[orig_pos:target_idx])
        orig_pos = target_idx

        for hline in body:
            tag = hline[0]
            content = hline[1:]
            if tag == " ":
                if orig_pos >= len(orig_lines) or orig_lines[orig_pos].rstrip("\r\n") != content.rstrip("\r\n"):
                    raise ValueError(f"Diff context mismatch at line {orig_pos + 1}: expected {content!r}")
                result.append(orig_lines[orig_pos])
                orig_pos += 1
            elif tag == "-":
                if orig_pos >= len(orig_lines) or orig_lines[orig_pos].rstrip("\r\n") != content.rstrip("\r\n"):
                    raise ValueError(f"Diff removal mismatch at line {orig_pos + 1}: expected {content!r}")
                orig_pos += 1
            elif tag == "+":
                if not content.endswith("\n") and had_trailing_nl:
                    content = content + "\n"
                result.append(content)

    result.extend(orig_lines[orig_pos:])
    return "".join(result)


def make_unified_diff(relpath: str, before: str, after: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=f"a/{relpath}",
            tofile=f"b/{relpath}",
        )
    )


def validate_edit_target(target_path: str, manifest: dict[str, Any]) -> tuple[bool, str, str]:
    """Validate an edit's target path against frozen-contract rules.

    Returns (allowed, normalized_relpath, rejection_reason).
    """
    raw = (target_path or "").strip().replace("\\", "/")
    while raw.startswith("./"):
        raw = raw[2:]
    if not raw or raw.startswith("/") or raw.startswith("~"):
        return False, raw, f"forbidden_path: absolute or empty path {raw!r}"
    parts = Path(raw).parts
    if any(p in {"..", ""} for p in parts):
        return False, raw, f"forbidden_path: path traversal {raw!r}"

    rel = Path(*parts).as_posix()
    checker_rel = Path(manifest.get("checker", "scripts/check.py")).as_posix()
    skill_rel = Path(manifest.get("skill_file", "SKILL.md")).as_posix()
    frozen_rels = {Path(str(p)).as_posix() for p in manifest.get("frozen_files", [])}

    if rel == checker_rel or rel == "scripts/check.py" or rel in frozen_rels:
        return False, rel, f"frozen_path: {rel} is frozen and cannot be modified"
    if parts[0] == "evals" or is_heldout_path(rel):
        return False, rel, f"frozen_path: {rel} under evals/ or sealed/heldout is frozen"
    if rel == skill_rel:
        return True, rel, ""
    if parts[0] in {"tools", "scripts"} and len(parts) >= 2:
        return True, rel, ""
    return False, rel, f"forbidden_path: edits only permitted to {skill_rel}, tools/**, or scripts/** (got {rel!r})"


def pin_frozen_files(spec: SkillSpec, staging_checker_path: Path | None = None) -> dict[Path, str]:
    """Compute SHA-256 hashes for the checker and all manifest-declared frozen files."""
    pinned: dict[Path, str] = {}
    pinned[spec.checker_path.resolve()] = sha256_file(spec.checker_path)
    if staging_checker_path is not None and staging_checker_path.is_file():
        pinned[staging_checker_path.resolve()] = sha256_file(staging_checker_path)
    for raw_p in spec.manifest.get("frozen_files", []):
        p = Path(str(raw_p))
        if not p.is_absolute():
            p = (spec.skill_dir / p).resolve()
        if not p.is_file():
            raise FrozenContractViolation(f"Declared frozen file missing: {p}")
        pinned[p] = sha256_file(p)
    return pinned


def verify_pinned_files(pinned: dict[Path, str]) -> None:
    for path, expected_sha in pinned.items():
        verify_pinned_checker(path, expected_sha)


# ---------------------------------------------------------------------------
# Pluggable Teacher Backend
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ProposedEdit:
    target_path: str
    mode: str          # "replace" or "diff"
    content: str
    rationale: str = ""


@dataclass(frozen=True)
class TeacherContext:
    iteration: int
    skill_id: str
    skill_files: dict[str, str]
    failure_clusters: list[dict[str, Any]]
    previous_history: list[dict[str, Any]]


def assert_no_heldout_in_teacher_context(ctx: TeacherContext) -> None:
    for rel in ctx.skill_files:
        if rel.startswith("evals/") or is_heldout_path(rel):
            raise SealedSplitAccess(f"Refusing to pass sealed path to teacher: {rel}")
    for cluster in ctx.failure_clusters:
        for cid in cluster.get("case_ids", []):
            if "heldout" in str(cid).lower():
                raise SealedSplitAccess(f"Refusing to pass heldout case id to teacher: {cid}")


class TeacherBackend(Protocol):
    name: str

    def propose_edit(self, ctx: TeacherContext) -> ProposedEdit | None: ...


class NoTeacher:
    """No-op teacher: runs baseline dev evaluation only."""

    name = "none"

    def propose_edit(self, ctx: TeacherContext) -> ProposedEdit | None:
        return None


class ScriptedTeacher:
    """Replays pre-recorded edits from a JSONL file (deterministic; used in tests)."""

    def __init__(self, script_path: Path) -> None:
        if is_heldout_path(str(script_path)):
            raise SealedSplitAccess(f"Refusing to load scripted teacher from heldout path: {script_path}")
        self.script_path = script_path
        self.name = f"scripted:{script_path}"
        self._edits: list[ProposedEdit | None] = []
        self._index = 0
        for lineno, line in enumerate(script_path.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            obj = json.loads(stripped)
            if obj is None or (isinstance(obj, dict) and obj.get("skip")):
                self._edits.append(None)
                continue
            if not isinstance(obj, dict):
                raise ValueError(f"{script_path}:{lineno}: expected JSON object")
            target = str(obj.get("target_path") or obj.get("path") or obj.get("file") or "")
            if "diff" in obj or "unified_diff" in obj or obj.get("mode") == "diff":
                mode = "diff"
                content = str(obj.get("diff") or obj.get("unified_diff") or obj.get("content") or "")
            else:
                mode = str(obj.get("mode") or "replace")
                content = str(obj.get("content") or "")
            self._edits.append(
                ProposedEdit(
                    target_path=target,
                    mode=mode,
                    content=content,
                    rationale=str(obj.get("rationale") or ""),
                )
            )

    def propose_edit(self, ctx: TeacherContext) -> ProposedEdit | None:
        if self._index >= len(self._edits):
            return None
        edit = self._edits[self._index]
        self._index += 1
        return edit


def _parse_openai_teacher_spec(raw: str) -> tuple[str, str | None]:
    """Parse `openai:http://HOST:PORT[:model]` into (endpoint_url, optional_model)."""
    rest = raw[len("openai:") :].strip()
    if not rest.startswith(("http://", "https://")):
        raise ValueError(f"OpenAI teacher endpoint must start with http:// or https:// (got {rest!r})")
    scheme_end = rest.index("://") + 3
    authority_and_more = rest[scheme_end:]
    # Split optional :model after host:port (when there is no path or after path)
    # Example: 127.0.0.1:8080:lfm2.5-24b -> url=http://127.0.0.1:8080, model=lfm2.5-24b
    slash_idx = authority_and_more.find("/")
    host_part = authority_and_more if slash_idx == -1 else authority_and_more[:slash_idx]
    path_part = "" if slash_idx == -1 else authority_and_more[slash_idx:]

    colon_parts = host_part.split(":")
    if len(colon_parts) >= 3:
        host = colon_parts[0]
        port = colon_parts[1]
        model = ":".join(colon_parts[2:])
        if path_part:
            model = model + path_part
        endpoint = f"{rest[:scheme_end]}{host}:{port}"
        return endpoint.rstrip("/"), model.strip() or None
    return rest.rstrip("/"), None


def _extract_json_object(text: str) -> dict[str, Any] | None:
    raw = text.strip()
    # Strip optional markdown fences
    if raw.startswith("```"):
        lines = raw.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            raw = "\n".join(lines[1:-1]).strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        obj = json.loads(raw[start : end + 1])
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def strip_leaked_think(text: str) -> tuple[str, bool]:
    """Strip closed or unclosed <think>...</think> blocks from teacher output."""
    cleaned, thought = strip_think_tags(text)
    leaked = bool(thought) or ("<think" in text.lower()) or ("</think>" in text.lower())
    low = cleaned.lower()
    if "<think" in low:
        idx = low.find("<think")
        cleaned = cleaned[:idx].strip()
        leaked = True
    if "</think>" in cleaned.lower():
        idx = cleaned.lower().rfind("</think>")
        cleaned = cleaned[idx + len("</think>") :].strip()
        leaked = True
    return cleaned, leaked


class OpenAITeacher:
    """Calls any OpenAI-compatible /v1/chat/completions endpoint to propose one skill edit."""

    def __init__(
        self,
        endpoint: str,
        model: str | None = None,
        *,
        timeout: float = 180.0,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout
        self.temperature = temperature
        self.max_tokens = max_tokens
        probed = probe_endpoint(self.endpoint, timeout=10.0)
        if not model:
            model = probed.get("model_alias") or (probed["models"][0] if probed.get("models") else "default")
        self.model = str(model)
        self.gguf_sha256: str | None = resolve_gguf_sha256(None, probed.get("model_path"))
        self.name = f"openai:{self.endpoint}:{self.model}"
        self._client = ClimbStudentClient(self.endpoint, timeout=timeout)

    def propose_edit(self, ctx: TeacherContext, *, seed_offset: int = 0, focus_hint: str = "") -> ProposedEdit | None:
        assert_no_heldout_in_teacher_context(ctx)
        extra_focus = f"\nCandidate focus: {focus_hint}" if focus_hint else ""
        system_prompt = (
            "You are a Project 90 offline skill distillation teacher improving a skill for a <=3B student model.\n"
            "Propose EXACTLY ONE edit to reduce DEV failures without regressing passing DEV cases.\n"
            "Rules:\n"
            "1. ONLY edit SKILL.md (or a script in tools/ or scripts/, NEVER scripts/check.py or evals/**).\n"
            "2. Keep SKILL.md concise (<= 120 lines, NEVER include triple-backtick code fences).\n"
            "3. Fix the root cause of the largest failure cluster with clear rules and 1-2 short examples.\n"
            "4. Output ONLY one raw JSON object: "
            '{"path": "SKILL.md", "mode": "replace"|"diff", "content": "<full file or unified diff>", "rationale": "<short why>"}.'
            + extra_focus
        )
        # Keep prompt comfortably under ~2200 tokens so prompt + max_tokens (1200) < 3500 tokens on 4096-ctx slots.
        compact_clusters: list[dict[str, Any]] = []
        for cl in ctx.failure_clusters[:5]:
            compact_clusters.append(
                {
                    "reason": str(cl["reason"])[:180],
                    "count": cl["count"],
                    "case_ids": cl["case_ids"][:4],
                    "examples": [
                        {
                            "case_id": ex["case_id"],
                            "input": str(ex["input"])[:260],
                            "output": str(ex["output"])[:220],
                            "checker_reason": str(ex["checker_reason"])[:180],
                        }
                        for ex in cl.get("examples", [])[:2]
                    ],
                }
            )
        editable_files: dict[str, str] = {}
        for k, v in ctx.skill_files.items():
            if k in {"scripts/check.py", "scripts/solve_code.py", "manifest.json"}:
                continue
            editable_files[k] = v[:4500]
        user_payload = {
            "iteration": ctx.iteration,
            "skill_id": ctx.skill_id,
            "editable_files": editable_files,
            "dev_failure_clusters": compact_clusters,
            "previous_attempts": ctx.previous_history[-3:],
        }
        try:
            resp = self._client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                ],
                seed=100 + ctx.iteration * 10 + seed_offset,
                temperature=self.temperature + (0.15 * seed_offset if seed_offset > 0 else 0.0),
                max_tokens=self.max_tokens,
                think=False,
            )
        except Exception as exc:
            raise TeacherNoValidEdit(f"teacher_request_error: {exc}") from exc

        cleaned, _leaked = strip_leaked_think(resp.content)
        if not cleaned:
            raise TeacherNoValidEdit(f"teacher_empty_output (tokens_out={resp.tokens_out})")
        obj = _extract_json_object(cleaned)
        if not obj:
            raise TeacherNoValidEdit(f"teacher_unparseable_json (tokens_out={resp.tokens_out}): {cleaned[:140]!r}")
        target = str(obj.get("path") or obj.get("target_path") or "").strip()
        mode = str(obj.get("mode") or "replace").strip().lower()
        if mode not in {"replace", "diff"}:
            mode = "replace"
        content = str(obj.get("content") or obj.get("diff") or "")
        if not target or not content:
            raise TeacherNoValidEdit(f"teacher_missing_fields (target={target!r}, has_content={bool(content)})")
        return ProposedEdit(
            target_path=target,
            mode=mode,
            content=content,
            rationale=str(obj.get("rationale") or ""),
        )

    def propose_edits(self, ctx: TeacherContext, k: int = 2) -> list[ProposedEdit | TeacherNoValidEdit]:
        """Propose up to k candidate edits concurrently for parallel candidate evaluation."""
        count = max(1, int(k))
        if count == 1:
            try:
                ed = self.propose_edit(ctx, seed_offset=0)
                return [ed] if ed is not None else []
            except TeacherNoValidEdit as exc:
                return [exc]

        hints = [
            "Focus on fixing the #1 failure cluster with sharper numbered decision rules.",
            "Focus on strict output format, edge cases, and concise worked examples without regressing passing cases.",
        ]

        def _one(idx: int) -> ProposedEdit | TeacherNoValidEdit | None:
            try:
                return self.propose_edit(ctx, seed_offset=idx, focus_hint=hints[idx % len(hints)])
            except TeacherNoValidEdit as exc:
                return exc

        out: list[ProposedEdit | TeacherNoValidEdit] = []
        with ThreadPoolExecutor(max_workers=min(count, 2)) as pool:
            for item in pool.map(_one, range(count)):
                if item is not None:
                    out.append(item)
        return out


def parse_teacher_spec(spec: str | None, *, max_tokens: int = 1200) -> TeacherBackend:
    if not spec or spec.strip().lower() == "none":
        return NoTeacher()
    s = spec.strip()
    if s.startswith("scripted:"):
        path = Path(s[len("scripted:") :].strip())
        return ScriptedTeacher(path)
    if s.startswith("openai:"):
        endpoint, model = _parse_openai_teacher_spec(s)
        return OpenAITeacher(endpoint, model, max_tokens=max_tokens)
    raise ValueError(
        f"Unsupported --teacher value {spec!r}. Expected 'none', 'scripted:<path.jsonl>', or 'openai:http://HOST:PORT[:model]'."
    )


# ---------------------------------------------------------------------------
# Code-only probe
# ---------------------------------------------------------------------------

def run_code_only_probe(
    spec: SkillSpec,
    dev_cases: list[dict[str, Any]],
    *,
    protected_paths: frozenset[str],
    sealed_roots: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    solver_rel = spec.manifest.get("solver")
    if not solver_rel:
        return {
            "applicable": False,
            "all_passed": False,
            "passed": 0,
            "failures": None,
            "total": len(dev_cases),
            "message": "code-only: not applicable",
        }
    solver_path = spec.skill_dir / str(solver_rel)
    if not solver_path.is_file():
        return {
            "applicable": False,
            "all_passed": False,
            "passed": 0,
            "failures": None,
            "total": len(dev_cases),
            "message": f"code-only: solver missing ({solver_rel})",
        }
    checker_fn = make_guarded_checker(protected_paths, sealed_roots)
    renderer_fn = make_guarded_renderer(protected_paths, sealed_roots)
    passed = 0
    for case in dev_cases:
        runtime_payload = {"id": case["id"], "input": case["input"]}
        solved = renderer_fn(solver_path, "", runtime_payload)
        if not solved.passed or not solved.output.strip():
            continue
        grade = checker_fn(spec.checker_path, "grade", case, solved.output)
        if grade.passed:
            passed += 1
    total = len(dev_cases)
    failures = total - passed
    all_passed = total > 0 and passed == total
    msg = (
        f"code-only: {passed}/{total} pass — no LLM needed — defer to shared script skill"
        if all_passed
        else f"code-only: {passed}/{total} pass ({failures} failures) — continuing with LLM climb"
    )
    return {
        "applicable": True,
        "solver": str(solver_rel),
        "all_passed": all_passed,
        "passed": passed,
        "failures": failures,
        "total": total,
        "message": msg,
    }


# ---------------------------------------------------------------------------
# Fast-loop helpers: pre-rendered dev pool, prefix warmup, fail-fast ordering
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PreRenderedItem:
    case: dict[str, Any]
    case_id: str
    formatted_input: str
    runtime_payload: dict[str, Any]


@dataclass(frozen=True)
class PreRenderedDevPool:
    """Materialized dev pool + byte-identical skill prefix built once per skill version."""

    skill_sha: str
    skill_text: str
    prefix_sha256: str
    items: tuple[PreRenderedItem, ...]


def build_prerendered_dev_pool(
    dev_cases: list[dict[str, Any]],
    *,
    skill_sha: str,
    skill_text: str,
) -> PreRenderedDevPool:
    """Materialize formatted inputs and runtime payloads once per skill version."""
    items = tuple(
        PreRenderedItem(
            case=c,
            case_id=str(c["id"]),
            formatted_input=_format_case_input(c["input"]),
            runtime_payload={"id": c["id"], "input": c["input"]},
        )
        for c in dev_cases
    )
    prefix_sha = hashlib.sha256(skill_text.encode("utf-8")).hexdigest()
    return PreRenderedDevPool(
        skill_sha=skill_sha,
        skill_text=skill_text,
        prefix_sha256=prefix_sha,
        items=items,
    )


def warmup_prefix_cache(
    client: ClimbStudentClient,
    model: str,
    skill_text: str,
    *,
    think: bool | None,
) -> tuple[bool, float]:
    """Send one lightweight request with the exact system SKILL.md prefix to populate llama-server --cache-reuse."""
    if not skill_text:
        return False, 0.0
    t0 = time.perf_counter()
    try:
        client.chat(
            model=model,
            messages=[
                {"role": "system", "content": skill_text},
                {"role": "user", "content": "OK"},
            ],
            seed=1,
            temperature=0.0,
            max_tokens=1,
            think=think,
        )
        return True, round(time.perf_counter() - t0, 3)
    except Exception:
        return False, round(time.perf_counter() - t0, 3)


def order_trials_fail_fast(
    dev_pool: PreRenderedDevPool,
    seeds: int,
    *,
    prev_failed_keys: set[tuple[str, int]] | None = None,
    prev_passed_keys: set[tuple[str, int]] | None = None,
    prev_attempts: dict[tuple[str, int], int] | None = None,
) -> list[tuple[PreRenderedItem, int]]:
    """Fail-fast trial order: prior failures first, then likely regressions (passed last iter), then the rest."""
    tier1_prior_fail: list[tuple[PreRenderedItem, int]] = []
    tier2_fragile_pass: list[tuple[PreRenderedItem, int]] = []
    tier2_other_pass: list[tuple[PreRenderedItem, int]] = []
    tier3_rest: list[tuple[PreRenderedItem, int]] = []

    failed_set = prev_failed_keys or set()
    passed_set = prev_passed_keys or set()
    att_map = prev_attempts or {}

    for seed in range(1, seeds + 1):
        for item in dev_pool.items:
            key = (item.case_id, seed)
            if key in failed_set:
                tier1_prior_fail.append((item, seed))
            elif key in passed_set:
                if att_map.get(key, 1) > 1:
                    tier2_fragile_pass.append((item, seed))
                else:
                    tier2_other_pass.append((item, seed))
            else:
                tier3_rest.append((item, seed))
    return tier1_prior_fail + tier2_fragile_pass + tier2_other_pass + tier3_rest


@dataclass
class EvalOutcome:
    trials: list[ClimbTrialResult]
    wall_s: float
    student_s: float
    checker_s: float
    warmup_ran: bool
    warmup_s: float
    prefix_sha256: str
    early_stopped: bool
    early_stop_reason: str
    trials_completed: int
    trials_skipped: int
    failures: int
    regressions: list[tuple[str, int]]


# ---------------------------------------------------------------------------
# Parallel async dev evaluation (bounded queue + semaphore = slots + fail-fast)
# ---------------------------------------------------------------------------

async def evaluate_dev_parallel(
    spec: SkillSpec,
    dev_cases: list[dict[str, Any]],
    client: ClimbStudentClient,
    *,
    model: str,
    seeds: int,
    slots: int,
    iteration: int,
    skill_sha: str,
    temperature: float,
    max_tokens: int,
    max_attempts: int,
    think: bool | None,
    protected_paths: frozenset[str],
    trials_log_path: Path,
    run_meta: dict[str, Any],
    mode: str = "distilled",
    sealed_roots: tuple[str, ...] | None = None,
    dev_pool: PreRenderedDevPool | None = None,
    ordered_pairs: list[tuple[PreRenderedItem, int]] | None = None,
    shared_sem: asyncio.Semaphore | None = None,
    early_stop: bool = False,
    baseline_failures: int | None = None,
    prev_passed_keys: set[tuple[str, int]] | None = None,
    prefix_warmup: bool = True,
    candidate_index: int = 0,
) -> EvalOutcome:
    """Run dev_cases x seeds concurrently using asyncio.Semaphore(slots), bounded Queue, prefix warmup, and fail-fast early stop."""
    if dev_pool is None:
        skill_text = (
            _strip_frontmatter(spec.skill_md_path.read_text(encoding="utf-8"))
            if mode == "distilled"
            else ""
        )
        dev_pool = build_prerendered_dev_pool(dev_cases, skill_sha=skill_sha, skill_text=skill_text)
    else:
        skill_text = dev_pool.skill_text

    pairs = (
        ordered_pairs
        if ordered_pairs is not None
        else [(item, seed) for seed in range(1, seeds + 1) for item in dev_pool.items]
    )
    total_expected = len(pairs)

    base_checker_fn = make_guarded_checker(protected_paths, sealed_roots)
    base_renderer_fn = make_guarded_renderer(protected_paths, sealed_roots)

    eff_slots = max(1, int(slots))
    sem = shared_sem if shared_sem is not None else asyncio.Semaphore(eff_slots)
    queue: asyncio.Queue[tuple[PreRenderedItem, int] | None] = asyncio.Queue(maxsize=eff_slots)
    results: list[ClimbTrialResult] = []
    state_lock = threading.Lock()
    stop_event = threading.Event()
    early_state: dict[str, Any] = {
        "stopped": False,
        "reason": "",
        "failures": 0,
        "regressions": [],
        "student_thread_s": 0.0,
        "checker_thread_s": 0.0,
    }
    passed_baseline = prev_passed_keys or set()

    t_wall_start = time.perf_counter()

    # Prefix cache warmup: one request with exact byte-identical system SKILL.md prefix before fan-out
    warmup_ran = False
    warmup_s = 0.0
    if mode == "distilled" and prefix_warmup and skill_text:
        async with sem:
            warmup_ran, warmup_s = await asyncio.to_thread(
                warmup_prefix_cache,
                client,
                model,
                skill_text,
                think=think,
            )

    def _run_one_sync(item: PreRenderedItem, seed: int) -> ClimbTrialResult | None:
        if stop_event.is_set():
            return None
        case = item.case
        local_checker_s = [0.0]

        def timed_checker(checker_path: Path, phase: str, payload: dict[str, Any], candidate_output: str, timeout: int = 30) -> CheckResult:
            t0 = time.perf_counter()
            try:
                return base_checker_fn(checker_path, phase, payload, candidate_output, timeout=timeout)
            finally:
                local_checker_s[0] += time.perf_counter() - t0

        def timed_renderer(renderer_path: Path, raw_output: str, runtime_payload: dict[str, Any] | None = None, timeout: int = 15) -> CheckResult:
            t0 = time.perf_counter()
            try:
                return base_renderer_fn(renderer_path, raw_output, runtime_payload, timeout=timeout)
            finally:
                local_checker_s[0] += time.perf_counter() - t0

        rec = run_trial(
            spec,
            case,
            client,
            model,
            mode=mode,
            seed=seed,
            temperature=temperature,
            max_tokens=max_tokens,
            max_attempts=1 if mode == "bare" else max_attempts,
            think=think,
            checker_fn=timed_checker,
            renderer_fn=timed_renderer,
            skill_text_override=skill_text if mode == "distilled" else None,
        )
        if not rec.final_output.strip():
            passed = False
            raw_reason = first_diagnostic_line(rec.grade_log or rec.runtime_log or "FAIL: empty output")
            fail_reason = normalize_fail_reason(raw_reason)
        elif is_explicit_abstain(rec.final_output):
            passed = False
            raw_reason = "FAIL: abstain output"
            fail_reason = "FAIL: abstain output"
        elif not rec.grade_passed:
            passed = False
            raw_reason = first_diagnostic_line(rec.grade_log or rec.runtime_log or "FAIL: checker rejected output")
            fail_reason = normalize_fail_reason(raw_reason)
        else:
            passed = True
            raw_reason = ""
            fail_reason = ""

        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        trial_res = ClimbTrialResult(
            ts=ts,
            iter=iteration,
            skill_sha=skill_sha,
            case_id=item.case_id,
            seed=seed,
            verdict="pass" if passed else "fail",
            fail_reason=fail_reason,
            raw_reason=raw_reason,
            attempts=rec.attempts,
            latency_ms=rec.latency_ms,
            tokens_out=rec.tokens_out,
            tok_per_sec=rec.tok_per_sec,
            final_output=rec.final_output,
            case_input=case["input"],
        )

        log_row = {
            "ts": trial_res.ts,
            "iter": trial_res.iter,
            "candidate_idx": candidate_index,
            "mode": mode,
            "skill_sha": trial_res.skill_sha,
            "case_id": trial_res.case_id,
            "seed": trial_res.seed,
            "verdict": trial_res.verdict,
            "fail_reason": trial_res.fail_reason,
            "attempts": trial_res.attempts,
            "latency_ms": trial_res.latency_ms,
            "checker_ms": round(local_checker_s[0] * 1000.0, 1),
            "tokens_out": trial_res.tokens_out,
            "tok_per_sec": trial_res.tok_per_sec,
            "git_sha": run_meta["git_sha"],
            "git_dirty": run_meta["git_dirty"],
            "model": run_meta["model"],
            "gguf_sha256": run_meta["gguf_sha256"],
            "ctx": run_meta["ctx"],
            "slots": run_meta["slots"],
            "server_np": run_meta["server_np"],
            "hardware": run_meta["hardware"],
            "think": run_meta["think"],
            "temperature": run_meta["temperature"],
            "endpoint": run_meta["endpoint"],
            "teacher_role": run_meta.get("teacher_role", "offline_editor"),
            "teacher_model": run_meta.get("teacher_model"),
            "teacher_gguf_sha256": run_meta.get("teacher_gguf_sha256"),
        }
        line = json.dumps(log_row, ensure_ascii=False) + "\n"
        key = (item.case_id, seed)
        with state_lock:
            early_state["student_thread_s"] += rec.latency_ms / 1000.0
            early_state["checker_thread_s"] += local_checker_s[0]
            if not passed:
                early_state["failures"] += 1
                if key in passed_baseline:
                    early_state["regressions"].append(key)
                    if early_stop and not stop_event.is_set():
                        early_state["stopped"] = True
                        early_state["reason"] = "regression"
                        stop_event.set()
                if early_stop and baseline_failures is not None and early_state["failures"] >= baseline_failures and not stop_event.is_set():
                    early_state["stopped"] = True
                    early_state["reason"] = "cannot_beat_baseline"
                    stop_event.set()
            with trials_log_path.open("a", encoding="utf-8") as fh:
                fh.write(line)
        return trial_res

    async def producer() -> None:
        for item, seed in pairs:
            if stop_event.is_set():
                break
            await queue.put((item, seed))
        for _ in range(eff_slots):
            await queue.put(None)

    async def worker() -> None:
        while True:
            item_pair = await queue.get()
            try:
                if item_pair is None:
                    return
                if stop_event.is_set():
                    continue
                item, seed = item_pair
                async with sem:
                    if stop_event.is_set():
                        continue
                    tr = await asyncio.to_thread(_run_one_sync, item, seed)
                if tr is not None:
                    results.append(tr)
            finally:
                queue.task_done()

    prod_task = asyncio.create_task(producer())
    workers = [asyncio.create_task(worker()) for _ in range(eff_slots)]
    all_tasks = [prod_task, *workers]
    try:
        await asyncio.gather(*all_tasks)
    except BaseException:
        for t in all_tasks:
            if not t.done():
                t.cancel()
        await asyncio.gather(*all_tasks, return_exceptions=True)
        raise

    wall_s = round(time.perf_counter() - t_wall_start, 3)
    eval_body_s = max(0.0, wall_s - warmup_s)
    stu_t = early_state["student_thread_s"]
    chk_t = early_state["checker_thread_s"]
    tot_t = stu_t + chk_t
    if tot_t > 0 and eval_body_s > 0:
        active_s = min(eval_body_s, tot_t)
        student_s = round(min(wall_s, warmup_s + active_s * (stu_t / tot_t)), 3)
        checker_s = round(min(max(0.0, wall_s - student_s), active_s * (chk_t / tot_t)), 3)
    else:
        student_s = round(min(wall_s, warmup_s), 3)
        checker_s = 0.0

    results.sort(key=lambda r: (r.seed, r.case_id))
    completed = len(results)
    skipped = max(0, total_expected - completed)
    regs = sorted(set(early_state["regressions"]))
    return EvalOutcome(
        trials=results,
        wall_s=wall_s,
        student_s=student_s,
        checker_s=checker_s,
        warmup_ran=warmup_ran,
        warmup_s=warmup_s,
        prefix_sha256=dev_pool.prefix_sha256,
        early_stopped=bool(early_state["stopped"]),
        early_stop_reason=str(early_state["reason"]),
        trials_completed=completed,
        trials_skipped=skipped,
        failures=int(early_state["failures"]),
        regressions=regs,
    )


# ---------------------------------------------------------------------------
# Main climb loop
# ---------------------------------------------------------------------------

def _normalize_think(think_opt: str) -> tuple[bool | None, str]:
    low = (think_opt or "off").strip().lower()
    if low in {"off", "false", "0", "no"}:
        return False, "off"
    if low in {"on", "true", "1", "yes"}:
        return True, "on"
    if low == "auto":
        return None, "auto"
    raise ValueError(f"Unsupported --think value: {think_opt!r}")


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _read_skill_text_files(skill_dir: Path, manifest: dict[str, Any]) -> dict[str, str]:
    files: dict[str, str] = {}
    for rel, data in collect_skill_files(skill_dir, manifest):
        if rel.startswith("evals/") or is_heldout_path(rel):
            raise SealedSplitAccess(f"Sealed path found in skill files: {rel}")
        files[rel] = data.decode("utf-8", errors="replace")
    return files


def format_summary_table(summary: dict[str, Any]) -> str:
    lines = [
        "",
        f"p90 climb summary — skill={summary['skill_id']} model={summary['model']} slots={summary['slots']} (-np={summary.get('server_np')}) stop={summary['stop_reason']}",
        f"{'ITER':>4}  {'SHA':>10}  {'FAILS':>9}  {'TASKS/MIN':>10}  {'WALL_S':>7}  {'TCHR_S':>7}  {'STU_S':>7}  {'CHK_S':>7}  {'OVH_S':>7}  {'EARLY':>5}  {'ACC':>4}",
        "-" * 99,
    ]
    for it in summary.get("iterations", []):
        fails_str = f"{it['dev_failures']}/{it['dev_trials']}"
        acc_str = "yes" if it["accepted"] else "no"
        es_str = "yes" if it.get("early_stopped") else "no"
        lines.append(
            f"{it['iter']:>4}  {it['skill_sha'][:10]:>10}  {fails_str:>9}  "
            f"{it['tasks_per_min']:>10.1f}  {it['wall_s']:>7.2f}  {it.get('teacher_s', 0.0):>7.2f}  "
            f"{it.get('student_s', 0.0):>7.2f}  {it.get('checker_s', 0.0):>7.2f}  {it.get('overhead_s', 0.0):>7.2f}  "
            f"{es_str:>5}  {acc_str:>4}"
        )
    lines.append(f"Failure curve: {summary.get('failure_curve', [])}")
    lines.append(
        f"Fast loop:     prefix_warmup={summary.get('prefix_warmup_ran_count', 0)} "
        f"early_stops={summary.get('early_stops_count', 0)} skipped_trials={summary.get('total_trials_skipped', 0)} "
        f"candidates={summary.get('candidates_per_iter', 1)}"
    )
    lines.append(f"Best version:  {summary.get('best_sha', '')[:12]} (applied={summary.get('applied', False)})")
    lines.append(f"Workdir:       {summary.get('workdir', '')}")
    return "\n".join(lines)


def _propose_candidate_edits(
    teacher_backend: TeacherBackend,
    tctx: TeacherContext,
    k: int,
) -> list[ProposedEdit | TeacherNoValidEdit | None]:
    """Request up to k candidate edits from the offline teacher."""
    if k > 1 and hasattr(teacher_backend, "propose_edits"):
        return list(teacher_backend.propose_edits(tctx, k=k))  # type: ignore[attr-defined]
    if k > 1 and isinstance(teacher_backend, ScriptedTeacher):
        out: list[ProposedEdit | TeacherNoValidEdit | None] = []
        for _ in range(k):
            ed = teacher_backend.propose_edit(tctx)
            if ed is None:
                break
            out.append(ed)
        return out
    try:
        ed = teacher_backend.propose_edit(tctx)
        return [ed]
    except TeacherNoValidEdit as exc:
        return [exc]


def run_climb(
    skill_id_or_dir: str,
    *,
    endpoint: str,
    model: str | None = None,
    slots: int | None = None,
    seeds: int = 3,
    max_iters: int = 10,
    plateau: int = 3,
    budget_minutes: float = 60.0,
    teacher: str | TeacherBackend | None = "none",
    workdir: Path | str | None = None,
    think: str = "off",
    apply: bool = False,
    code_only_probe: bool = True,
    gguf_sha256: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_attempts: int | None = None,
    teacher_max_tokens: int = 1200,
    candidates: int = 1,
    early_stop: bool = True,
    prefix_warmup: bool = True,
    timeout: float = 180.0,
    retry_base_delay: float = 0.25,
    retry_max_delay: float = 8.0,
    max_transport_retries: int = 5,
    root: Path | None = None,
    quiet: bool = False,
    guard_out: dict[str, Any] | None = None,
    sealed_roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Run the closed fast-loop dev hill-climb and return the summary dict."""
    skill_dir = resolve_skill_dir(skill_id_or_dir, root=root)
    heldout_ref = skill_dir / "evals" / "heldout.jsonl"
    eff_sealed_roots = get_sealed_roots(sealed_roots)

    # Refuse-to-start sealed-split checks BEFORE installing guard or opening anything
    if workdir is not None:
        wd = Path(workdir).resolve()
        if is_heldout_path(str(wd), sealed_roots=eff_sealed_roots):
            raise SealedSplitAccess(f"Refusing to use workdir matching heldout/sealed: {wd}")
        evals_dir = (skill_dir / "evals").resolve()
        if wd == evals_dir or evals_dir in wd.parents:
            raise SealedSplitAccess(f"Refusing to place workdir inside evals/: {wd}")
    else:
        wd = None

    if isinstance(teacher, str) and is_heldout_path(teacher, sealed_roots=eff_sealed_roots):
        raise SealedSplitAccess(f"Refusing teacher spec referencing heldout/sealed: {teacher}")

    protected_paths = frozenset({os.path.normpath(os.path.abspath(str(heldout_ref)))})
    guard = SealedSplitGuard(protected_paths=[heldout_ref], sealed_roots=sealed_roots)

    with guard:
        spec = load_skill_dir_for_climb(skill_dir)
        skill_id = str(spec.manifest.get("id") or skill_dir.name)
        dev_path = resolve_dev_split(skill_dir, split="dev")
        dev_cases = load_jsonl(dev_path)
        assert_no_sealed_instances(dev_cases, str(dev_path))
        if not dev_cases:
            raise ValueError(f"Dev split has no cases: {dev_path}")

        if wd is None:
            utc_ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            try:
                base_root = root or repo_root()
                wd = (base_root / "runs" / "climb" / skill_id / utc_ts).resolve()
            except FileNotFoundError:
                wd = (Path.cwd() / "runs" / "climb" / skill_id / utc_ts).resolve()
        wd.mkdir(parents=True, exist_ok=True)
        versions_dir = wd / "versions"
        versions_dir.mkdir(parents=True, exist_ok=True)
        staging_dir = wd / "staging"
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
        staging_dir.mkdir(parents=True, exist_ok=True)

        trials_log_path = wd / "trials.jsonl"
        diffs_log_path = wd / "diffs.jsonl"
        summary_path = wd / "summary.json"

        # Pin checker SHA-256 + all manifest-declared frozen files (immutable throughout climb)
        pinned_checker_sha = sha256_file(spec.checker_path)
        checker_rel = Path(spec.manifest.get("checker", "scripts/check.py")).as_posix()

        # Snapshot initial version and populate staging dir (never includes evals/)
        initial_sha, initial_ver_dir = snapshot_skill_version(skill_dir, versions_dir, spec.manifest)
        sync_version_to_dir(initial_ver_dir, staging_dir, spec.manifest)

        # Build staging SkillSpec (points to staging files, original dev_path, un-opened heldout_ref)
        staging_spec = SkillSpec(
            skill_dir=staging_dir,
            manifest=spec.manifest,
            skill_md_path=staging_dir / spec.manifest.get("skill_file", "SKILL.md"),
            checker_path=staging_dir / checker_rel,
            dev_path=dev_path,
            heldout_path=heldout_ref,
        )
        pinned_frozen = pin_frozen_files(spec, staging_spec.checker_path)
        verify_pinned_files(pinned_frozen)

        # Probe endpoint & collect run-level metadata ONCE
        probed = probe_endpoint(endpoint, timeout=min(10.0, timeout))
        server_np = int(probed.get("slots") or (slots if slots is not None else 1))
        eff_slots = int(slots) if slots is not None else server_np
        eff_slots = max(1, eff_slots)
        eff_candidates = max(1, int(candidates))
        # Leave slot headroom when running multiple candidates concurrently so total in-flight never exceeds -np
        slot_headroom = (2 if eff_slots >= 8 else (1 if eff_slots >= 4 else 0)) if eff_candidates > 1 else 0
        parallel_slot_budget = max(1, min(eff_slots, server_np) - slot_headroom) if eff_candidates > 1 else eff_slots

        eff_model = model or probed.get("model_alias") or (probed["models"][0] if probed.get("models") else "local-model")
        eff_gguf_sha = resolve_gguf_sha256(gguf_sha256, probed.get("model_path"))
        eff_ctx = probed.get("ctx")
        git_sha, git_dirty = get_git_info(root or skill_dir)
        hardware = get_hardware_info()

        eff_temp = float(temperature) if temperature is not None else float(spec.manifest.get("temperature", 0.1))
        eff_max_tokens = int(max_tokens) if max_tokens is not None else int(spec.manifest.get("max_tokens", 1024))
        eff_max_attempts = int(max_attempts) if max_attempts is not None else int(spec.manifest.get("max_attempts", 3))
        think_bool, think_label = _normalize_think(think)

        teacher_backend: TeacherBackend = (
            teacher
            if not isinstance(teacher, (str, type(None)))
            else parse_teacher_spec(teacher, max_tokens=teacher_max_tokens)
        )
        teacher_model = getattr(teacher_backend, "model", None) or teacher_backend.name
        teacher_gguf_sha = getattr(teacher_backend, "gguf_sha256", None)

        run_meta = {
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "model": eff_model,
            "gguf_sha256": eff_gguf_sha,
            "ctx": eff_ctx,
            "slots": eff_slots,
            "server_np": server_np,
            "hardware": hardware,
            "think": think_label,
            "temperature": eff_temp,
            "endpoint": endpoint.rstrip("/"),
            "teacher_role": "offline_editor",
            "teacher_model": teacher_model,
            "teacher_gguf_sha256": teacher_gguf_sha,
        }

        summary: dict[str, Any] = {
            "skill_id": skill_id,
            "skill_dir": str(skill_dir),
            "workdir": str(wd),
            "endpoint": endpoint.rstrip("/"),
            "model": eff_model,
            "gguf_sha256": eff_gguf_sha,
            "ctx": eff_ctx,
            "slots": eff_slots,
            "server_np": server_np,
            "parallel_slot_budget": parallel_slot_budget,
            "certify_at_np": server_np,
            "certify_at_np_note": (
                "Batched 1-slot vs multi-slot outputs are not guaranteed byte-identical; "
                f"blind held-out certification must run at this same deployed -np ({server_np}) slot config."
            ),
            "hardware": hardware,
            "think": think_label,
            "temperature": eff_temp,
            "teacher": teacher_backend.name,
            "teacher_role": "offline_editor",
            "runtime_student_only": True,
            "teacher_model": teacher_model,
            "teacher_gguf_sha256": teacher_gguf_sha,
            "fast_loop": True,
            "candidates_per_iter": eff_candidates,
            "early_stop_enabled": early_stop,
            "prefix_warmup_enabled": prefix_warmup,
            "prefix_warmup_ran_count": 0,
            "early_stops_count": 0,
            "total_trials_skipped": 0,
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "seeds": seeds,
            "dev_cases": len(dev_cases),
            "pinned_checker_sha": pinned_checker_sha,
            "pinned_frozen_count": len(pinned_frozen),
            "initial_sha": initial_sha,
            "best_sha": initial_sha,
            "applied": False,
            "stop_reason": "",
            "code_only_failures": None,
            "code_only_probe": {"applicable": False, "all_passed": False, "message": "code-only: skipped"},
            "iterations": [],
            "failure_curve": [],
        }

        # Code-first probe (before iteration 1)
        if code_only_probe:
            verify_pinned_files(pinned_frozen)
            probe_res = run_code_only_probe(
                staging_spec,
                dev_cases,
                protected_paths=protected_paths,
                sealed_roots=eff_sealed_roots,
            )
            summary["code_only_probe"] = probe_res
            summary["code_only_failures"] = probe_res.get("failures")
            if not quiet:
                print(probe_res["message"], flush=True)
            if probe_res.get("all_passed"):
                summary["stop_reason"] = "code_only_pass"
                summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                if guard_out is not None:
                    guard_out["open_count"] = guard.open_count
                    guard_out["heldout_open_attempts"] = list(guard.heldout_open_attempts)
                return summary

        client = ClimbStudentClient(
            endpoint,
            timeout=timeout,
            max_transport_retries=max_transport_retries,
            retry_base_delay=retry_base_delay,
            retry_max_delay=retry_max_delay,
        )

        t_budget_start = time.monotonic()
        budget_sec = float(budget_minutes) * 60.0
        total_expected_trials = len(dev_cases) * seeds

        def _record_iter(
            it_num: int,
            sha: str,
            outcome: EvalOutcome,
            *,
            iter_wall_s: float,
            teacher_s: float,
            accepted: bool,
            candidates_evaluated: int = 1,
        ) -> tuple[int, int]:
            dev_trials = total_expected_trials
            dev_failures = outcome.failures
            tasks_per_min = round((outcome.trials_completed / iter_wall_s) * 60.0, 2) if iter_wall_s > 0 else 0.0
            tps_vals = [t.tok_per_sec for t in outcome.trials if t.tok_per_sec > 0]
            mean_tok_s = round(statistics.mean(tps_vals), 1) if tps_vals else 0.0
            t_s = round(teacher_s, 3)
            s_s = round(min(max(0.0, iter_wall_s - t_s), outcome.student_s), 3)
            c_s = round(min(max(0.0, iter_wall_s - t_s - s_s), outcome.checker_s), 3)
            o_s = round(max(0.0, iter_wall_s - t_s - s_s - c_s), 3)
            summary["iterations"].append(
                {
                    "iter": it_num,
                    "skill_sha": sha,
                    "dev_failures": dev_failures,
                    "dev_trials": dev_trials,
                    "trials_completed": outcome.trials_completed,
                    "trials_skipped": outcome.trials_skipped,
                    "early_stopped": outcome.early_stopped,
                    "early_stop_reason": outcome.early_stop_reason,
                    "prefix_warmup_ran": outcome.warmup_ran,
                    "prefix_warmup_s": outcome.warmup_s,
                    "prefix_sha256": outcome.prefix_sha256,
                    "candidates_evaluated": candidates_evaluated,
                    "tasks_per_min": tasks_per_min,
                    "wall_s": round(iter_wall_s, 3),
                    "teacher_s": t_s,
                    "student_s": s_s,
                    "checker_s": c_s,
                    "overhead_s": o_s,
                    "mean_tok_s": mean_tok_s,
                    "accepted": accepted,
                }
            )
            summary["failure_curve"].append(dev_failures)
            return dev_failures, dev_trials

        # Baseline evaluation (iteration 0)
        verify_pinned_files(pinned_frozen)
        current_sha = initial_sha
        t_iter0 = time.perf_counter()
        init_skill_text = _strip_frontmatter(staging_spec.skill_md_path.read_text(encoding="utf-8"))
        init_pool = build_prerendered_dev_pool(dev_cases, skill_sha=current_sha, skill_text=init_skill_text)
        iter0_outcome = asyncio.run(
            evaluate_dev_parallel(
                staging_spec,
                dev_cases,
                client,
                model=eff_model,
                seeds=seeds,
                slots=eff_slots,
                iteration=0,
                skill_sha=current_sha,
                temperature=eff_temp,
                max_tokens=eff_max_tokens,
                max_attempts=eff_max_attempts,
                think=think_bool,
                protected_paths=protected_paths,
                trials_log_path=trials_log_path,
                run_meta=run_meta,
                sealed_roots=eff_sealed_roots,
                dev_pool=init_pool,
                early_stop=False,
                prefix_warmup=prefix_warmup,
            )
        )
        if iter0_outcome.warmup_ran:
            summary["prefix_warmup_ran_count"] += 1
        iter0_wall_s = time.perf_counter() - t_iter0
        current_trials = iter0_outcome.trials
        current_failures, total_trials = _record_iter(
            0, current_sha, iter0_outcome, iter_wall_s=iter0_wall_s, teacher_s=0.0, accepted=True
        )
        current_passed_keys = {(t.case_id, t.seed) for t in current_trials if t.verdict == "pass"}
        current_failed_keys = {(t.case_id, t.seed) for t in current_trials if t.verdict != "pass"}
        current_attempts = {(t.case_id, t.seed): t.attempts for t in current_trials}
        history: list[dict[str, Any]] = []

        if current_failures == 0:
            summary["stop_reason"] = "dev_clean"
        elif max_iters <= 0:
            summary["stop_reason"] = "max_iters"
        else:
            consecutive_rejections = 0
            stop_reason = "max_iters"
            skill_rel = Path(spec.manifest.get("skill_file", "SKILL.md")).as_posix()

            for it in range(1, max_iters + 1):
                if (time.monotonic() - t_budget_start) >= budget_sec:
                    stop_reason = "budget"
                    break

                t_iter_start = time.perf_counter()
                verify_pinned_files(pinned_frozen)

                clusters = cluster_failures(current_trials)
                tctx = TeacherContext(
                    iteration=it,
                    skill_id=skill_id,
                    skill_files=_read_skill_text_files(staging_dir, spec.manifest),
                    failure_clusters=clusters,
                    previous_history=list(history),
                )
                assert_no_heldout_in_teacher_context(tctx)

                t_teacher_start = time.perf_counter()
                raw_proposals = _propose_candidate_edits(teacher_backend, tctx, eff_candidates)
                teacher_s = round(time.perf_counter() - t_teacher_start, 3)

                # Handle no-teacher / exhausted ScriptedTeacher
                if not raw_proposals or all(p is None for p in raw_proposals):
                    stop_reason = "no_teacher" if teacher_backend.name == "none" else "teacher_exhausted"
                    break

                # Prepare valid candidate directories for concurrent evaluation
                prepared_candidates: list[dict[str, Any]] = []
                seen_cand_shas: set[str] = set()

                for c_idx, prop in enumerate(raw_proposals):
                    if prop is None:
                        continue
                    if isinstance(prop, TeacherNoValidEdit):
                        diff_rec = {
                            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "iter": it,
                            "candidate_idx": c_idx,
                            "parent_sha": current_sha,
                            "candidate_sha": current_sha,
                            "target_path": "",
                            "accepted": False,
                            "reason": str(prop),
                            "failures_before": current_failures,
                            "failures_after": current_failures,
                            "regressions": [],
                            "diff": "",
                            "rationale": "",
                        }
                        _append_jsonl(diffs_log_path, diff_rec)
                        history.append({k: diff_rec[k] for k in ("iter", "target_path", "accepted", "reason", "failures_before", "failures_after")})
                        continue

                    allowed, norm_rel, reject_reason = validate_edit_target(prop.target_path, spec.manifest)
                    if not allowed:
                        diff_rec = {
                            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "iter": it,
                            "candidate_idx": c_idx,
                            "parent_sha": current_sha,
                            "candidate_sha": current_sha,
                            "target_path": norm_rel,
                            "accepted": False,
                            "reason": reject_reason,
                            "failures_before": current_failures,
                            "failures_after": current_failures,
                            "regressions": [],
                            "diff": "",
                            "rationale": prop.rationale,
                        }
                        _append_jsonl(diffs_log_path, diff_rec)
                        history.append({k: diff_rec[k] for k in ("iter", "target_path", "accepted", "reason", "failures_before", "failures_after")})
                        continue

                    base_target_file = staging_dir / norm_rel
                    before_text = base_target_file.read_text(encoding="utf-8") if base_target_file.is_file() else ""
                    try:
                        after_text = apply_unified_diff(before_text, prop.content) if prop.mode == "diff" else prop.content
                    except ValueError as exc:
                        diff_rec = {
                            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "iter": it,
                            "candidate_idx": c_idx,
                            "parent_sha": current_sha,
                            "candidate_sha": current_sha,
                            "target_path": norm_rel,
                            "accepted": False,
                            "reason": f"invalid_diff: {exc}",
                            "failures_before": current_failures,
                            "failures_after": current_failures,
                            "regressions": [],
                            "diff": prop.content[:2000],
                            "rationale": prop.rationale,
                        }
                        _append_jsonl(diffs_log_path, diff_rec)
                        history.append({k: diff_rec[k] for k in ("iter", "target_path", "accepted", "reason", "failures_before", "failures_after")})
                        continue

                    if norm_rel == skill_rel and len(after_text.splitlines()) > MAX_SKILL_LINES:
                        diff_rec = {
                            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "iter": it,
                            "candidate_idx": c_idx,
                            "parent_sha": current_sha,
                            "candidate_sha": current_sha,
                            "target_path": norm_rel,
                            "accepted": False,
                            "reason": f"skill_too_long: {len(after_text.splitlines())} lines > {MAX_SKILL_LINES}",
                            "failures_before": current_failures,
                            "failures_after": current_failures,
                            "regressions": [],
                            "diff": make_unified_diff(norm_rel, before_text, after_text),
                            "rationale": prop.rationale,
                        }
                        _append_jsonl(diffs_log_path, diff_rec)
                        history.append({k: diff_rec[k] for k in ("iter", "target_path", "accepted", "reason", "failures_before", "failures_after")})
                        continue

                    cand_dir = wd / f"staging_cand_{c_idx}"
                    if cand_dir.exists():
                        shutil.rmtree(cand_dir)
                    cand_dir.mkdir(parents=True, exist_ok=True)
                    sync_version_to_dir(versions_dir / current_sha, cand_dir, spec.manifest)
                    cand_target = cand_dir / norm_rel
                    cand_target.parent.mkdir(parents=True, exist_ok=True)
                    cand_target.write_text(after_text, encoding="utf-8")

                    verify_pinned_files(pinned_frozen)
                    candidate_sha, _cand_ver_dir = snapshot_skill_version(cand_dir, versions_dir, spec.manifest)
                    if candidate_sha in seen_cand_shas:
                        continue
                    seen_cand_shas.add(candidate_sha)

                    cand_spec = SkillSpec(
                        skill_dir=cand_dir,
                        manifest=spec.manifest,
                        skill_md_path=cand_dir / skill_rel,
                        checker_path=cand_dir / checker_rel,
                        dev_path=dev_path,
                        heldout_path=heldout_ref,
                    )
                    cand_skill_text = _strip_frontmatter(cand_spec.skill_md_path.read_text(encoding="utf-8"))
                    cand_pool = build_prerendered_dev_pool(dev_cases, skill_sha=candidate_sha, skill_text=cand_skill_text)
                    ordered = order_trials_fail_fast(
                        cand_pool,
                        seeds,
                        prev_failed_keys=current_failed_keys,
                        prev_passed_keys=current_passed_keys,
                        prev_attempts=current_attempts,
                    )
                    prepared_candidates.append(
                        {
                            "idx": c_idx,
                            "spec": cand_spec,
                            "sha": candidate_sha,
                            "pool": cand_pool,
                            "ordered": ordered,
                            "target_path": norm_rel,
                            "diff": make_unified_diff(norm_rel, before_text, after_text),
                            "rationale": prop.rationale,
                        }
                    )

                if not prepared_candidates:
                    consecutive_rejections += 1
                    if consecutive_rejections >= plateau:
                        stop_reason = "plateau"
                        break
                    continue

                # Evaluate all prepared candidates concurrently sharing ONE slot-budget semaphore (never exceeds -np)
                async def _eval_all_candidates() -> list[EvalOutcome]:
                    shared_sem = asyncio.Semaphore(parallel_slot_budget)
                    per_cand_workers = max(1, parallel_slot_budget // len(prepared_candidates)) if len(prepared_candidates) > 1 else parallel_slot_budget
                    coros = [
                        evaluate_dev_parallel(
                            c["spec"],
                            dev_cases,
                            client,
                            model=eff_model,
                            seeds=seeds,
                            slots=per_cand_workers,
                            iteration=it,
                            skill_sha=c["sha"],
                            temperature=eff_temp,
                            max_tokens=eff_max_tokens,
                            max_attempts=eff_max_attempts,
                            think=think_bool,
                            protected_paths=protected_paths,
                            trials_log_path=trials_log_path,
                            run_meta=run_meta,
                            sealed_roots=eff_sealed_roots,
                            dev_pool=c["pool"],
                            ordered_pairs=c["ordered"],
                            shared_sem=shared_sem,
                            early_stop=early_stop,
                            baseline_failures=current_failures,
                            prev_passed_keys=current_passed_keys,
                            prefix_warmup=prefix_warmup,
                            candidate_index=c["idx"],
                        )
                        for c in prepared_candidates
                    ]
                    return list(await asyncio.gather(*coros))

                try:
                    outcomes = asyncio.run(_eval_all_candidates())
                except SealedSplitAccess:
                    sync_version_to_dir(versions_dir / current_sha, staging_dir, spec.manifest)
                    raise

                # Determine unique strictly-best candidate (strictly fewer failures, zero regressions; tie -> reject all)
                eligible: list[tuple[int, dict[str, Any], EvalOutcome]] = []
                for idx_pos, (c, out) in enumerate(zip(prepared_candidates, outcomes)):
                    if out.warmup_ran:
                        summary["prefix_warmup_ran_count"] += 1
                    if out.early_stopped:
                        summary["early_stops_count"] += 1
                        summary["total_trials_skipped"] += out.trials_skipped
                    cand_passed = {(t.case_id, t.seed) for t in out.trials if t.verdict == "pass"}
                    regs = sorted(set(out.regressions) | ((current_passed_keys - cand_passed) if not out.early_stopped else set()))
                    c["regressions"] = regs
                    c["cand_passed"] = cand_passed
                    if (not out.early_stopped) and (out.failures < current_failures) and (len(regs) == 0):
                        eligible.append((idx_pos, c, out))

                winner_pos: int | None = None
                tied_min: int | None = None
                if eligible:
                    min_f = min(out.failures for _, _, out in eligible)
                    top = [(pos, c, out) for pos, c, out in eligible if out.failures == min_f]
                    if len(top) == 1:
                        winner_pos = top[0][0]
                    else:
                        tied_min = min_f

                iter_wall_s = time.perf_counter() - t_iter_start

                # Log every evaluated candidate to diffs.jsonl
                for idx_pos, (c, out) in enumerate(zip(prepared_candidates, outcomes)):
                    regs = c["regressions"]
                    reg_rows = [{"case_id": cid, "seed": sd} for cid, sd in regs]
                    is_win = winner_pos is not None and idx_pos == winner_pos
                    if is_win:
                        reason = "accepted"
                    elif tied_min is not None and (not out.early_stopped) and out.failures == tied_min and not regs:
                        reason = f"tie_rejected: tied at {tied_min} failures with sibling candidate"
                    elif out.early_stopped:
                        reason = f"early_stopped:{out.early_stop_reason} (completed={out.trials_completed}, skipped={out.trials_skipped})"
                    elif regs:
                        reason = f"regression: {len(regs)} previously passing trial(s) failed"
                    elif out.failures >= current_failures:
                        reason = f"no_improvement: failures {current_failures} -> {out.failures}"
                    else:
                        reason = "outperformed_by_sibling_candidate"

                    diff_rec = {
                        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "iter": it,
                        "candidate_idx": c["idx"],
                        "parent_sha": current_sha,
                        "candidate_sha": c["sha"],
                        "target_path": c["target_path"],
                        "accepted": is_win,
                        "reason": reason,
                        "failures_before": current_failures,
                        "failures_after": out.failures,
                        "trials_completed": out.trials_completed,
                        "trials_skipped": out.trials_skipped,
                        "early_stopped": out.early_stopped,
                        "regressions": reg_rows,
                        "diff": c["diff"],
                        "rationale": c["rationale"],
                    }
                    _append_jsonl(diffs_log_path, diff_rec)
                    history.append({k: diff_rec[k] for k in ("iter", "target_path", "accepted", "reason", "failures_before", "failures_after")})

                # Record iteration summary row (winner if accepted, else lowest-failure evaluated candidate)
                if winner_pos is not None:
                    win_c = prepared_candidates[winner_pos]
                    win_out = outcomes[winner_pos]
                    # Aggregate student/checker wall share across parallel candidates
                    agg_out = EvalOutcome(
                        trials=win_out.trials,
                        wall_s=round(iter_wall_s, 3),
                        student_s=round(max(o.student_s for o in outcomes), 3),
                        checker_s=round(max(o.checker_s for o in outcomes), 3),
                        warmup_ran=any(o.warmup_ran for o in outcomes),
                        warmup_s=round(max(o.warmup_s for o in outcomes), 3),
                        prefix_sha256=win_out.prefix_sha256,
                        early_stopped=False,
                        early_stop_reason="",
                        trials_completed=sum(o.trials_completed for o in outcomes),
                        trials_skipped=sum(o.trials_skipped for o in outcomes),
                        failures=win_out.failures,
                        regressions=[],
                    )
                    _record_iter(
                        it,
                        win_c["sha"],
                        agg_out,
                        iter_wall_s=iter_wall_s,
                        teacher_s=teacher_s,
                        accepted=True,
                        candidates_evaluated=len(prepared_candidates),
                    )
                    current_sha = win_c["sha"]
                    current_trials = win_out.trials
                    current_failures = win_out.failures
                    current_passed_keys = win_c["cand_passed"]
                    current_failed_keys = {(t.case_id, t.seed) for t in current_trials if t.verdict != "pass"}
                    current_attempts = {(t.case_id, t.seed): t.attempts for t in current_trials}
                    sync_version_to_dir(versions_dir / current_sha, staging_dir, spec.manifest)
                    consecutive_rejections = 0
                    if current_failures == 0:
                        stop_reason = "dev_clean"
                        break
                else:
                    best_rej_pos = min(range(len(outcomes)), key=lambda i: outcomes[i].failures)
                    rej_c = prepared_candidates[best_rej_pos]
                    rej_out = outcomes[best_rej_pos]
                    agg_rej = EvalOutcome(
                        trials=rej_out.trials,
                        wall_s=round(iter_wall_s, 3),
                        student_s=round(max(o.student_s for o in outcomes), 3),
                        checker_s=round(max(o.checker_s for o in outcomes), 3),
                        warmup_ran=any(o.warmup_ran for o in outcomes),
                        warmup_s=round(max(o.warmup_s for o in outcomes), 3),
                        prefix_sha256=rej_out.prefix_sha256,
                        early_stopped=any(o.early_stopped for o in outcomes),
                        early_stop_reason=rej_out.early_stop_reason,
                        trials_completed=sum(o.trials_completed for o in outcomes),
                        trials_skipped=sum(o.trials_skipped for o in outcomes),
                        failures=rej_out.failures,
                        regressions=rej_c["regressions"],
                    )
                    _record_iter(
                        it,
                        rej_c["sha"],
                        agg_rej,
                        iter_wall_s=iter_wall_s,
                        teacher_s=teacher_s,
                        accepted=False,
                        candidates_evaluated=len(prepared_candidates),
                    )
                    sync_version_to_dir(versions_dir / current_sha, staging_dir, spec.manifest)
                    consecutive_rejections += 1
                    if consecutive_rejections >= plateau:
                        stop_reason = "plateau"
                        break

            summary["stop_reason"] = stop_reason

        summary["best_sha"] = current_sha

        # Apply best version back to skill_dir ONLY if --apply is set and an improvement was accepted
        if apply and current_sha != initial_sha:
            verify_pinned_files(pinned_frozen)
            sync_version_to_dir(
                versions_dir / current_sha,
                skill_dir,
                spec.manifest,
                skip_relpaths={checker_rel, "scripts/check.py", "manifest.json"},
            )
            verify_pinned_files(pinned_frozen)
            summary["applied"] = True

        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        if not quiet:
            print(format_summary_table(summary), flush=True)
            if summary["stop_reason"] == "dev_clean":
                print(f"\ndev clean: {total_trials}/{total_trials}", flush=True)
                print(
                    "Next (blind held-out certification — NOT run by climb):\n"
                    f"  PYTHONPATH=src python3 -m p90 eval {skill_id} --mode both --split heldout "
                    f"--seeds {seeds} --backend openai --base-url {endpoint.rstrip('/')} --model {eff_model} --save\n"
                    f"  PYTHONPATH=src python3 -m p90 certify {skill_id} --write-cert",
                    flush=True,
                )

        if guard_out is not None:
            guard_out["open_count"] = guard.open_count
            guard_out["heldout_open_attempts"] = list(guard.heldout_open_attempts)

    return summary


def run_bare_baseline(
    skill_id_or_dir: str,
    *,
    endpoint: str,
    model: str | None = None,
    slots: int | None = None,
    seeds: int = 3,
    workdir: Path | str,
    think: str = "off",
    gguf_sha256: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout: float = 180.0,
    root: Path | None = None,
    sealed_roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Run bare-student baseline (no skill, no FIX loop) over the public dev split x seeds."""
    skill_dir = resolve_skill_dir(skill_id_or_dir, root=root)
    heldout_ref = skill_dir / "evals" / "heldout.jsonl"
    eff_sealed_roots = get_sealed_roots(sealed_roots)
    wd = Path(workdir).resolve()
    if is_heldout_path(str(wd), sealed_roots=eff_sealed_roots):
        raise SealedSplitAccess(f"Refusing bare workdir matching heldout/sealed: {wd}")

    protected_paths = frozenset({os.path.normpath(os.path.abspath(str(heldout_ref)))})
    guard = SealedSplitGuard(protected_paths=[heldout_ref], sealed_roots=sealed_roots)
    with guard:
        spec = load_skill_dir_for_climb(skill_dir)
        dev_path = resolve_dev_split(skill_dir, split="dev")
        dev_cases = load_jsonl(dev_path)
        assert_no_sealed_instances(dev_cases, str(dev_path))
        wd.mkdir(parents=True, exist_ok=True)
        trials_path = wd / "bare_trials.jsonl"
        if trials_path.exists():
            trials_path.unlink()
        probed = probe_endpoint(endpoint, timeout=min(10.0, timeout))
        server_np = int(probed.get("slots") or (slots if slots is not None else 1))
        eff_slots = max(1, int(slots) if slots is not None else server_np)
        eff_model = model or probed.get("model_alias") or (probed["models"][0] if probed.get("models") else "local-model")
        eff_gguf_sha = resolve_gguf_sha256(gguf_sha256, probed.get("model_path"))
        eff_ctx = probed.get("ctx")
        git_sha, git_dirty = get_git_info(root or skill_dir)
        hardware = get_hardware_info()
        eff_temp = float(temperature) if temperature is not None else float(spec.manifest.get("temperature", 0.1))
        eff_max_tokens = int(max_tokens) if max_tokens is not None else int(spec.manifest.get("max_tokens", 1024))
        think_bool, think_label = _normalize_think(think)
        run_meta = {
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "model": eff_model,
            "gguf_sha256": eff_gguf_sha,
            "ctx": eff_ctx,
            "slots": eff_slots,
            "server_np": server_np,
            "hardware": hardware,
            "think": think_label,
            "temperature": eff_temp,
            "endpoint": endpoint.rstrip("/"),
            "teacher_role": "none",
            "teacher_model": None,
            "teacher_gguf_sha256": None,
        }
        client = ClimbStudentClient(endpoint, timeout=timeout)
        bare_pool = build_prerendered_dev_pool(dev_cases, skill_sha="bare", skill_text="")
        outcome = asyncio.run(
            evaluate_dev_parallel(
                spec,
                dev_cases,
                client,
                model=eff_model,
                seeds=seeds,
                slots=eff_slots,
                iteration=0,
                skill_sha="bare",
                temperature=eff_temp,
                max_tokens=eff_max_tokens,
                max_attempts=1,
                think=think_bool,
                protected_paths=protected_paths,
                trials_log_path=trials_path,
                run_meta=run_meta,
                mode="bare",
                sealed_roots=eff_sealed_roots,
                dev_pool=bare_pool,
                early_stop=False,
                prefix_warmup=False,
            )
        )
        trials = outcome.trials
        wall_s = outcome.wall_s
        dev_trials = len(trials)
        dev_failures = sum(1 for t in trials if t.verdict != "pass")
        tasks_per_min = round((dev_trials / wall_s) * 60.0, 2) if wall_s > 0 else 0.0
        tps_vals = [t.tok_per_sec for t in trials if t.tok_per_sec > 0]
        mean_tok_s = round(statistics.mean(tps_vals), 1) if tps_vals else 0.0
        out = {
            "skill_id": str(spec.manifest.get("id") or skill_dir.name),
            "mode": "bare",
            "endpoint": endpoint.rstrip("/"),
            "model": eff_model,
            "gguf_sha256": eff_gguf_sha,
            "ctx": eff_ctx,
            "slots": eff_slots,
            "server_np": server_np,
            "certify_at_np": server_np,
            "runtime_student_only": True,
            "hardware": hardware,
            "think": think_label,
            "temperature": eff_temp,
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "seeds": seeds,
            "dev_cases": len(dev_cases),
            "dev_trials": dev_trials,
            "dev_failures": dev_failures,
            "dev_passed": dev_trials - dev_failures,
            "wall_s": wall_s,
            "student_s": outcome.student_s,
            "checker_s": outcome.checker_s,
            "overhead_s": round(max(0.0, wall_s - outcome.student_s - outcome.checker_s), 3),
            "tasks_per_min": tasks_per_min,
            "mean_tok_s": mean_tok_s,
        }
        (wd / "bare_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return out
