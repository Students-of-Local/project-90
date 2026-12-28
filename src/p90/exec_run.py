"""End-to-end execution of P90 skills with structured failure respondability for CLI & agent harnesses.

Single source of truth used by `p90 run` and the `p90_run` stdio MCP tool (OMP, OpenCode, Pi,
Codex, Claude Code). Every failure mode produces a structured, actionable user response and
never writes half-baked or unverified deliverables into the output directory.
"""
from __future__ import annotations

import ipaddress
import json
import math
import os
import socket
import tempfile
import urllib.error
import urllib.parse
import zipfile
from pathlib import Path
from typing import Any

from p90.backends import LocalBackend
from p90.runner import run_trial
from p90.schema import SUPPORTED_IMAGE_SUFFIXES, load_skill, repo_root
from p90.security import scan_path

EXIT_OK = 0
EXIT_VERIFICATION_FAILED = 1
EXIT_SECURITY_BLOCKED = 2
EXIT_NEEDS_CLARIFICATION = 3
EXIT_REFUSED = 4
EXIT_BACKEND_UNAVAILABLE = 5

DEFAULT_MODEL = "LFM3-1.7B-Q4_K_M"
DEFAULT_OPENAI_URL = "http://127.0.0.1:8090"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
_MAX_MEDIA_BYTES = 25 * 1024 * 1024
_RENDERER_ARTIFACT_KEYS = frozenset(
    {"pptx_ooxml_parts", "ooxml_parts", "docx_ooxml_parts", "svg", "markdown", "gedcom", "css", "html", "edge_config"}
)


def default_base_url(backend_name: str) -> str:
    return DEFAULT_OLLAMA_URL if backend_name == "ollama" else DEFAULT_OPENAI_URL


def _is_loopback_ip(raw: str) -> bool:
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(ip.is_loopback)


def validate_base_url(base_url: str, *, loopback_only: bool = False) -> str:
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError("Backend base_url must be a non-empty http(s) URL.")
    raw = base_url.strip()
    parsed = urllib.parse.urlsplit(raw)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"Unsupported backend URL scheme {parsed.scheme!r}; expected http or https.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Backend base_url must not contain URL credentials.")
    if parsed.query or parsed.fragment:
        raise ValueError("Backend base_url must not include query parameters or fragments.")
    port = parsed.port
    host = parsed.hostname.lower()
    if loopback_only:
        allow = {h.strip().lower() for h in os.environ.get("P90_ALLOWED_BACKEND_HOSTS", "").split(",") if h.strip()}
        if host not in allow and not _is_loopback_ip(host):
            if host != "localhost":
                raise ValueError(f"Refused non-loopback backend URL host {host!r}.")
            try:
                infos = socket.getaddrinfo(host, port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
            except socket.gaierror as exc:
                raise ValueError(f"Could not resolve loopback host {host!r}: {exc}") from exc
            if not infos or not all(_is_loopback_ip(sa[0]) for *_r, sa in infos):
                raise ValueError(f"Refused non-loopback backend URL host {host!r}.")
    return raw.rstrip("/")


def _norm_str_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if isinstance(x, (str, int, float)) and str(x).strip()]
    if isinstance(val, str) and val.strip():
        return [val.strip()]
    return []


def _safe_zip_member(name: str) -> str:
    if not isinstance(name, str) or "\x00" in name or ":" in name:
        raise ValueError(f"Unsafe archive member path: {name!r}")
    norm = name.replace("\\", "/").lstrip("/")
    parts = [p for p in norm.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Unsafe archive member path: {name!r}")
    return "/".join(parts)


def _write_zip_parts(
    parts: dict[str, Any],
    out_path: Path,
    media_paths: Any = None,
    *,
    allowed_media_roots: tuple[Path, ...] = (),
    allowed_media_files: frozenset[Path] = frozenset(),
) -> None:
    if not isinstance(parts, dict):
        raise ValueError("Archive parts payload must be a JSON object.")
    if media_paths is not None and not isinstance(media_paths, dict):
        raise ValueError("Archive media_paths payload must be a JSON object.")

    # Pre-validate every archive member and media path BEFORE creating any output file.
    validated_parts: list[tuple[str, str | bytes]] = []
    for k, v in parts.items():
        if not isinstance(k, str) or not isinstance(v, (str, bytes)):
            raise ValueError(f"Archive entry {k!r} must map string path to string or bytes content.")
        validated_parts.append((_safe_zip_member(k), v))

    resolved_roots = tuple(r.resolve() for r in allowed_media_roots)
    resolved_files = frozenset(f.resolve() for f in allowed_media_files)
    validated_media: list[tuple[str, bytes]] = []
    for k, src in (media_paths or {}).items():
        if not isinstance(k, str) or not isinstance(src, str):
            raise ValueError(f"Archive media entry {k!r} must map string path to string file path.")
        member = _safe_zip_member(k)
        src_p = Path(src)
        if src_p.is_symlink():
            raise ValueError(f"Refused symlink media path: {src!r}")
        resolved = src_p.resolve()
        in_exact_allow = resolved in resolved_files
        in_root_allow = any(resolved.is_relative_to(r) for r in resolved_roots)
        if not (in_exact_allow or in_root_allow):
            raise ValueError(f"Refused media path outside allowed roots: {src!r}")
        if not resolved.is_file():
            raise ValueError(f"Missing media file: {src!r}")
        if not in_exact_allow and resolved.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
            raise ValueError(f"Refused non-image media file under output root: {src!r}")
        size_b = resolved.stat().st_size
        if size_b > _MAX_MEDIA_BYTES:
            raise ValueError(f"Media file exceeds {_MAX_MEDIA_BYTES} byte limit: {src!r}")
        validated_media.append((member, resolved.read_bytes()))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{out_path.name}.", suffix=".tmp", dir=str(out_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for member, payload in validated_parts:
                zf.writestr(member, payload)
            for member, data in validated_media:
                zf.writestr(member, data)
        os.replace(tmp_path, out_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _extract_fix_lines(runtime_log: str) -> list[str]:
    lines = [ln.strip() for ln in (runtime_log or "").splitlines() if ln.strip()]
    fixes = [ln for ln in lines if ln.upper().startswith("FIX:")]
    return fixes if fixes else lines[:8]


def _allowed_artifact_keys(spec: Any) -> frozenset[str]:
    declared = spec.manifest.get("materialized_outputs")
    if isinstance(declared, list) and all(isinstance(k, str) for k in declared):
        return frozenset(declared) & _RENDERER_ARTIFACT_KEYS
    if spec.renderer_path is not None:
        return _RENDERER_ARTIFACT_KEYS
    schema = spec.manifest.get("output_schema")
    if isinstance(schema, dict) and isinstance(schema.get("properties"), dict):
        return frozenset(schema["properties"].keys()) & _RENDERER_ARTIFACT_KEYS
    return frozenset()


def _materialize_outputs(
    parsed: dict[str, Any],
    out_dir: Path,
    *,
    allowed_keys: frozenset[str] = _RENDERER_ARTIFACT_KEYS,
    allowed_media_roots: tuple[Path, ...] = (),
    allowed_media_files: frozenset[Path] = frozenset(),
) -> list[Path]:
    written: list[Path] = []
    try:
        if "pptx_ooxml_parts" in allowed_keys and isinstance(parsed.get("pptx_ooxml_parts"), dict):
            dst = out_dir / "deck.pptx"
            _write_zip_parts(
                parsed["pptx_ooxml_parts"],
                dst,
                parsed.get("pptx_media_paths"),
                allowed_media_roots=allowed_media_roots,
                allowed_media_files=allowed_media_files,
            )
            written.append(dst)
        if "ooxml_parts" in allowed_keys and isinstance(parsed.get("ooxml_parts"), dict):
            dst = out_dir / "workbook.xlsx"
            _write_zip_parts(parsed["ooxml_parts"], dst)
            written.append(dst)
        if "docx_ooxml_parts" in allowed_keys and isinstance(parsed.get("docx_ooxml_parts"), dict):
            dst = out_dir / "document.docx"
            _write_zip_parts(parsed["docx_ooxml_parts"], dst)
            written.append(dst)
        if "svg" in allowed_keys and isinstance(parsed.get("svg"), str) and "<svg" in parsed["svg"]:
            dst = out_dir / "graphic.svg"
            dst.write_text(parsed["svg"], encoding="utf-8")
            written.append(dst)
        if "markdown" in allowed_keys and isinstance(parsed.get("markdown"), str) and parsed["markdown"].strip():
            dst = out_dir / "document.md"
            dst.write_text(parsed["markdown"], encoding="utf-8")
            written.append(dst)
        if "gedcom" in allowed_keys and isinstance(parsed.get("gedcom"), str) and parsed["gedcom"].strip():
            dst = out_dir / "lineage.ged"
            dst.write_text(parsed["gedcom"], encoding="utf-8")
            written.append(dst)
        if "css" in allowed_keys and isinstance(parsed.get("css"), str) and parsed["css"].strip():
            assets = out_dir / "assets"
            assets.mkdir(parents=True, exist_ok=True)
            css_dst = assets / "style.css"
            css_dst.write_text(parsed["css"], encoding="utf-8")
            written.append(css_dst)
        if "html" in allowed_keys and isinstance(parsed.get("html"), str) and parsed["html"].strip():
            html_name = (
                "index.html"
                if ("edge_config" in allowed_keys and isinstance(parsed.get("edge_config"), str))
                else "document.html"
            )
            dst = out_dir / html_name
            dst.write_text(parsed["html"], encoding="utf-8")
            written.append(dst)
        if "edge_config" in allowed_keys and isinstance(parsed.get("edge_config"), str) and parsed["edge_config"].strip():
            spec_obj = parsed.get("spec") if isinstance(parsed.get("spec"), dict) else {}
            edge_srv = spec_obj.get("edge_server")
            cfg_name = "nginx.conf" if edge_srv == "nginx" else "Caddyfile"
            dst = out_dir / cfg_name
            dst.write_text(parsed["edge_config"], encoding="utf-8")
            written.append(dst)
    except Exception:
        for p in reversed(written):
            p.unlink(missing_ok=True)
        raise
    return written


def execute_skill_run(
    skill_id: str,
    prompt: str,
    *,
    out_dir: Path,
    model: str = "LFM3-1.7B-Q4_K_M",
    backend_name: str = "openai",
    base_url: str | None = None,
    images: list[str] | None = None,
    grill: bool = False,
    max_attempts: int | None = None,
    temperature: float = 0.0,
    max_tokens: int = 2048,
    think: bool | None = None,
    root: Path | None = None,
    backend: Any = None,
    loopback_only: bool = False,
) -> dict[str, Any]:
    """Run one P90 skill on a user prompt and return a structured outcome dict.

    Never writes broken deliverable files on failure, and always provides clear
    `user_message` and `next_steps` so CLI users and harnesses (OMP, OpenCode, Pi)
    can respond cleanly to the user.
    """
    base = root or repo_root()
    try:
        spec = load_skill(skill_id, base)
    except (FileNotFoundError, ValueError) as exc:
        return {
            "ok": False,
            "status": "skill_not_found",
            "exit_code": EXIT_VERIFICATION_FAILED,
            "skill": skill_id,
            "model": model,
            "attempts": 0,
            "latency_ms": 0.0,
            "user_message": f"Skill '{skill_id}' could not be loaded: {exc}",
            "written_files": [],
            "next_steps": [
                "Run `p90 search \"<your task>\"` to find an installed P90 Certified skill.",
                "Verify the skill id spelling and that you are running inside the project-90 checkout.",
            ],
        }

    sec = scan_path(spec.skill_dir, strict=True)
    if not sec.passed:
        codes = sorted({f.code for f in sec.findings})
        return {
            "ok": False,
            "status": "security_blocked",
            "exit_code": EXIT_SECURITY_BLOCKED,
            "skill": skill_id,
            "model": model,
            "attempts": 0,
            "latency_ms": 0.0,
            "user_message": f"Refused to run '{skill_id}': Stage 1 security scan failed ({', '.join(codes)}).",
            "written_files": [],
            "security_findings": [f"[{f.severity} {f.code}] {f.file}: {f.message}" for f in sec.findings[:8]],
            "next_steps": [
                f"Inspect findings with `p90 scan --strict skills/{skill_id}` before executing any code.",
            ],
        }

    if max_attempts is not None:
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
            return {
                "ok": False,
                "status": "invalid_input",
                "exit_code": EXIT_VERIFICATION_FAILED,
                "skill": skill_id,
                "model": model,
                "attempts": 0,
                "latency_ms": 0.0,
                "user_message": f"Invalid --max-attempts value {max_attempts!r}: must be a positive integer.",
                "written_files": [],
                "fix_reasons": [f"FIX: --max-attempts must be >= 1 (got {max_attempts!r})."],
                "next_steps": ["Pass a positive integer for --max-attempts (for example 3)."],
            }

    # Validate attached images BEFORE invoking the griller or target backend
    resolved_user_images: list[Path] = []
    for raw_img in images or ():
        p = Path(raw_img)
        if p.is_symlink() or not p.is_file() or p.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
            return {
                "ok": False,
                "status": "invalid_input",
                "exit_code": EXIT_VERIFICATION_FAILED,
                "skill": skill_id,
                "model": model,
                "attempts": 0,
                "latency_ms": 0.0,
                "user_message": f"Invalid or unsupported image attachment: {raw_img!r} (expected existing PNG/JPG/WEBP file).",
                "written_files": [],
                "fix_reasons": [f"FIX: Image path {raw_img!r} must be an existing non-symlink PNG, JPG, or WEBP file."],
                "next_steps": ["Verify the image file path exists and has a .png, .jpg, .jpeg, or .webp extension."],
            }
        resolved_user_images.append(p.resolve())

    raw_url = default_base_url(backend_name) if base_url is None else base_url
    try:
        safe_url = validate_base_url(raw_url, loopback_only=loopback_only)
        norm_url = safe_url[:-3] if backend_name == "openai" and safe_url.endswith("/v1") else safe_url
        active_backend = backend if backend is not None else LocalBackend(backend=backend_name, base_url=norm_url)
    except ValueError as exc:
        return {
            "ok": False, "status": "invalid_input", "exit_code": EXIT_VERIFICATION_FAILED,
            "skill": skill_id, "model": model, "attempts": 0, "latency_ms": 0.0,
            "user_message": f"Invalid backend base_url for '{skill_id}': {exc}", "written_files": [],
            "fix_reasons": [f"FIX: {exc}"],
            "next_steps": ["Use a local http://127.0.0.1:<port> server URL without embedded credentials."],
        }

    def _backend_err(exc: Exception) -> dict[str, Any]:
        return {
            "ok": False,
            "status": "backend_unavailable",
            "exit_code": EXIT_BACKEND_UNAVAILABLE,
            "skill": skill_id,
            "model": model,
            "attempts": 0,
            "latency_ms": 0.0,
            "user_message": (
                f"Local <=3B model server at {safe_url} could not complete '{skill_id}': {type(exc).__name__}: {exc}"
            ),
            "written_files": [],
            "next_steps": [
                f"Check that your local server is running: `p90 check-model --backend {backend_name} --base-url {safe_url} --model {model}`.",
                "Start llama-server with a <=3B GGUF (such as LFM3-1.7B-Q4_K_M) or pass `--base-url` for your running server.",
                "If no local model server is available right now, tell the user and ask whether to retry once started or handle directly in the host harness.",
            ],
        }

    def _local_exec_err(exc: Exception) -> dict[str, Any]:
        return {
            "ok": False,
            "status": "verification_failed",
            "exit_code": EXIT_VERIFICATION_FAILED,
            "skill": skill_id,
            "model": model,
            "attempts": 0,
            "latency_ms": 0.0,
            "user_message": f"Failed to run '{skill_id}' locally: {type(exc).__name__}: {exc}",
            "written_files": [],
            "fix_reasons": [f"FIX: {type(exc).__name__}: {exc}"],
            "next_steps": ["Check the skill files and inputs, then retry."],
        }

    if grill and skill_id != "brief-clarifier-griller":
        try:
            griller = load_skill("brief-clarifier-griller", base)
        except (FileNotFoundError, ValueError) as exc:
            return {
                "ok": False,
                "status": "skill_not_found",
                "exit_code": EXIT_VERIFICATION_FAILED,
                "skill": "brief-clarifier-griller",
                "model": model,
                "attempts": 0,
                "latency_ms": 0.0,
                "user_message": f"--grill requires 'brief-clarifier-griller' to be installed: {exc}",
                "written_files": [],
                "fix_reasons": [f"FIX: brief-clarifier-griller not installed ({exc})."],
                "next_steps": [
                    f"Install `brief-clarifier-griller` or re-run `p90 run {skill_id}` without `--grill`.",
                ],
            }
        g_sec = scan_path(griller.skill_dir, strict=True)
        if not g_sec.passed:
            g_codes = sorted({f.code for f in g_sec.findings})
            return {
                "ok": False,
                "status": "security_blocked",
                "exit_code": EXIT_SECURITY_BLOCKED,
                "skill": "brief-clarifier-griller",
                "model": model,
                "attempts": 0,
                "latency_ms": 0.0,
                "user_message": f"Refused to run brief-clarifier-griller: Stage 1 security scan failed ({', '.join(g_codes)}).",
                "written_files": [],
                "security_findings": [f"[{f.severity} {f.code}] {f.file}: {f.message}" for f in g_sec.findings[:8]],
                "next_steps": ["Run `p90 scan --strict skills/brief-clarifier-griller` to inspect."],
            }
        try:
            target_label = str(spec.manifest.get("title") or skill_id).strip()
            img_note = (
                f"\nAttached visual files ({len(resolved_user_images)}): "
                + ", ".join(p.name for p in resolved_user_images)
                if resolved_user_images
                else ""
            )
            grill_prompt = f"Target deliverable: {target_label} ({skill_id}).{img_note}\nUser request: {prompt}"
            g_rec = run_trial(
                griller,
                {"id": "user-grill", "input": grill_prompt},
                active_backend,
                model=model,
                mode="distilled",
                seed=1,
                max_attempts=3,
                temperature=0.0,
                max_tokens=512,
                think=think,
                skip_grade=True,
                preserve_full_output=True,
                override_images=tuple(resolved_user_images) if resolved_user_images else None,
            )
        except (ConnectionError, TimeoutError, urllib.error.URLError) as exc:
            return _backend_err(exc)
        except RuntimeError as exc:
            if "HTTP" in str(exc) or "connect" in str(exc).lower() or "timed out" in str(exc).lower() or "backend" in str(exc).lower():
                return _backend_err(exc)
            return _local_exec_err(exc)
        except (OSError, ValueError) as exc:
            return _local_exec_err(exc)

        if not g_rec.runtime_passed:
            g_fixes = _extract_fix_lines(g_rec.runtime_log)
            return {
                "ok": False,
                "status": "verification_failed",
                "exit_code": EXIT_VERIFICATION_FAILED,
                "skill": "brief-clarifier-griller",
                "model": model,
                "attempts": g_rec.attempts,
                "latency_ms": g_rec.latency_ms,
                "user_message": "brief-clarifier-griller could not pass deterministic verification.",
                "written_files": [],
                "fix_reasons": g_fixes,
                "next_steps": [
                    "Inspect `fix_reasons` or re-run without `--grill` once all required facts are supplied.",
                ],
            }

        try:
            g_obj = json.loads((g_rec.final_output or "").strip())
        except ValueError:
            g_obj = None
        if isinstance(g_obj, dict) and g_obj.get("status") == "needs_clarification":
            questions = _norm_str_list(g_obj.get("questions"))
            missing = _norm_str_list(g_obj.get("missing_fields"))
            if not questions:
                return {
                    "ok": False,
                    "status": "verification_failed",
                    "exit_code": EXIT_VERIFICATION_FAILED,
                    "skill": "brief-clarifier-griller",
                    "model": model,
                    "attempts": g_rec.attempts,
                    "latency_ms": g_rec.latency_ms,
                    "user_message": "brief-clarifier-griller requested clarification without providing questions.",
                    "written_files": [],
                    "fix_reasons": ["FIX: needs_clarification output must include non-empty questions list."],
                    "next_steps": ["Ask the user for missing details or re-run with a more specific prompt."],
                }
            return {
                "ok": False,
                "status": "needs_clarification",
                "exit_code": EXIT_NEEDS_CLARIFICATION,
                "skill": skill_id,
                "model": model,
                "attempts": g_rec.attempts,
                "latency_ms": g_rec.latency_ms,
                "user_message": (
                    f"Need {len(questions)} concrete detail(s) before running '{skill_id}' so nothing is invented as filler."
                ),
                "written_files": [],
                "questions": questions,
                "missing_fields": missing,
                "next_steps": [
                    "Ask the user the exact questions listed in `questions`.",
                    f"Re-run `p90 run {skill_id} \"<updated prompt with user's answers>\" --out {out_dir}` once answered.",
                ],
            }

    case: dict[str, Any] = {"id": "user-run", "input": prompt}
    eff_attempts = max_attempts if max_attempts is not None else int(spec.manifest.get("max_attempts") or 3)
    try:
        rec = run_trial(
            spec,
            case,
            active_backend,
            model=model,
            mode="distilled",
            seed=1,
            max_attempts=eff_attempts,
            temperature=temperature,
            max_tokens=max_tokens,
            think=think,
            skip_grade=True,
            preserve_full_output=True,
            override_images=tuple(resolved_user_images) if resolved_user_images else None,
        )
    except (ConnectionError, TimeoutError, urllib.error.URLError) as exc:
        return _backend_err(exc)
    except RuntimeError as exc:
        if "HTTP" in str(exc) or "connect" in str(exc).lower() or "timed out" in str(exc).lower() or "backend" in str(exc).lower():
            return _backend_err(exc)
        return _local_exec_err(exc)
    except (OSError, ValueError) as exc:
        return _local_exec_err(exc)

    raw = (rec.final_output or "").strip()
    try:
        parsed = json.loads(raw)
    except ValueError:
        parsed = None

    if not rec.runtime_passed:
        fix_reasons = _extract_fix_lines(rec.runtime_log)
        out_dir.mkdir(parents=True, exist_ok=True)
        diag_path = out_dir / "failed_attempt.json"
        diag_path.write_text(
            json.dumps(
                {
                    "skill": skill_id,
                    "model": model,
                    "attempts": rec.attempts,
                    "latency_ms": rec.latency_ms,
                    "fix_reasons": fix_reasons,
                    "runtime_log": rec.runtime_log,
                    "raw_output": raw,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return {
            "ok": False,
            "status": "verification_failed",
            "exit_code": EXIT_VERIFICATION_FAILED,
            "skill": skill_id,
            "model": model,
            "attempts": rec.attempts,
            "latency_ms": rec.latency_ms,
            "user_message": (
                f"'{skill_id}' could not pass deterministic verification after {rec.attempts} attempt(s) on {model}. "
                "No broken deliverable files were written."
            ),
            "written_files": [],
            "fix_reasons": fix_reasons,
            "diagnostics_file": str(diag_path),
            "next_steps": [
                "Show the user the exact `fix_reasons` and ask for any missing or ambiguous inputs.",
                f"Try re-running with `--grill` so missing facts are collected first, or increase `--max-attempts`.",
                "If the task falls outside this skill's certified scope, report the failure honestly and escalate to the host harness model.",
            ],
        }

    if isinstance(parsed, dict) and parsed.get("status") == "needs_clarification":
        questions = _norm_str_list(parsed.get("questions"))
        missing = _norm_str_list(parsed.get("missing_fields"))
        if not questions:
            return {
                "ok": False,
                "status": "verification_failed",
                "exit_code": EXIT_VERIFICATION_FAILED,
                "skill": skill_id,
                "model": model,
                "attempts": rec.attempts,
                "latency_ms": rec.latency_ms,
                "user_message": f"'{skill_id}' requested clarification without providing questions.",
                "written_files": [],
                "fix_reasons": ["FIX: needs_clarification output must include a non-empty questions list."],
                "next_steps": ["Ask the user for missing details or re-run with a more specific prompt."],
            }
        return {
            "ok": False,
            "status": "needs_clarification",
            "exit_code": EXIT_NEEDS_CLARIFICATION,
            "skill": skill_id,
            "model": model,
            "attempts": rec.attempts,
            "latency_ms": rec.latency_ms,
            "user_message": (
                f"Need {len(questions)} concrete detail(s) before running '{skill_id}' so nothing is invented as filler."
            ),
            "written_files": [],
            "questions": questions,
            "missing_fields": missing,
            "next_steps": [
                "Ask the user the exact questions listed in `questions`.",
                f"Re-run `p90 run {skill_id} \"<updated prompt with user's answers>\" --out {out_dir}` once answered.",
            ],
        }

    if isinstance(parsed, dict) and parsed.get("status") == "refused":
        reason = str(parsed.get("reason") or parsed.get("refusal_reason") or parsed.get("message") or "Input could not be satisfied reliably.")
        return {
            "ok": False,
            "status": "refused",
            "exit_code": EXIT_REFUSED,
            "skill": skill_id,
            "model": model,
            "attempts": rec.attempts,
            "latency_ms": rec.latency_ms,
            "user_message": f"'{skill_id}' refused this request cleanly instead of guessing: {reason}",
            "written_files": [],
            "refusal_reason": reason,
            "next_steps": [
                "Report the refusal reason directly to the user.",
                "Ask the user for clearer source data, missing fields, or a supported scope before retrying.",
            ],
        }

    out_dir.mkdir(parents=True, exist_ok=True)
    materialized: list[Path] = []
    if isinstance(parsed, dict):
        try:
            materialized = _materialize_outputs(
                parsed,
                out_dir,
                allowed_keys=_allowed_artifact_keys(spec),
                allowed_media_roots=(out_dir.resolve(),),
                allowed_media_files=frozenset(resolved_user_images),
            )
        except (ValueError, TypeError, OSError) as exc:
            return {
                "ok": False,
                "status": "verification_failed",
                "exit_code": EXIT_VERIFICATION_FAILED,
                "skill": skill_id,
                "model": model,
                "attempts": rec.attempts,
                "latency_ms": rec.latency_ms,
                "user_message": (
                    f"'{skill_id}' output failed safe artifact materialization ({exc}). "
                    "No partial deliverables were left on disk."
                ),
                "written_files": [],
                "fix_reasons": [f"FIX: {exc}"],
                "next_steps": [
                    "Inspect `fix_reasons` and ensure output archive paths and media references stay within allowed bounds.",
                ],
            }
    result_path = out_dir / "result.json"
    result_path.write_text(raw + "\n", encoding="utf-8")
    written: list[Path] = [result_path, *materialized]

    return {
        "ok": True,
        "status": "ok",
        "exit_code": EXIT_OK,
        "skill": skill_id,
        "model": model,
        "attempts": rec.attempts,
        "latency_ms": rec.latency_ms,
        "user_message": (
            f"Verified '{skill_id}' in {rec.attempts} attempt(s) ({rec.latency_ms:.0f} ms) and wrote {len(written)} file(s)."
        ),
        "written_files": [str(p) for p in written],
        "next_steps": [],
    }


def format_run_outcome(outcome: dict[str, Any]) -> str:
    """Format a RunOutcome dict for human-readable terminal output."""
    status = outcome.get("status", "unknown")
    skill = outcome.get("skill", "")
    lines = [f"p90 run [{skill}] ({status}): {outcome.get('user_message', '')}"]
    for idx, q in enumerate(outcome.get("questions") or [], start=1):
        lines.append(f"  {idx}. {q}")
    for reason in outcome.get("fix_reasons") or []:
        lines.append(f"  - {reason}")
    for finding in outcome.get("security_findings") or []:
        lines.append(f"  - {finding}")
    for path in outcome.get("written_files") or []:
        lines.append(f"  -> {path}")
    if outcome.get("diagnostics_file"):
        lines.append(f"  diagnostics: {outcome['diagnostics_file']}")
    if outcome.get("next_steps"):
        lines.append("Next steps:")
        for step in outcome["next_steps"]:
            lines.append(f"  * {step}")
    return "\n".join(lines)
