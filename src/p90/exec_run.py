"""End-to-end execution of P90 skills with structured failure respondability for CLI & agent harnesses.

Single source of truth used by `p90 run` and the `p90_run` stdio MCP tool (OMP, OpenCode, Pi,
Codex, Claude Code). Every failure mode produces a structured, actionable user response and
never writes half-baked or unverified deliverables into the output directory.
"""
from __future__ import annotations

import json
import urllib.error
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


def _safe_zip_member(name: str) -> str:
    if "\x00" in name or ":" in name:
        raise ValueError(f"Unsafe archive member path: {name!r}")
    norm = name.replace("\\", "/").lstrip("/")
    parts = [p for p in norm.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Unsafe archive member path: {name!r}")
    return "/".join(parts)


def _write_zip_parts(
    parts: dict[str, str],
    out_path: Path,
    media_paths: dict[str, str] | None = None,
    *,
    allowed_media_roots: tuple[Path, ...] = (),
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    resolved_roots = tuple(r.resolve() for r in allowed_media_roots)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for k, v in parts.items():
            zf.writestr(_safe_zip_member(str(k)), v)
        for k, src in (media_paths or {}).items():
            src_p = Path(str(src))
            if src_p.is_symlink():
                raise ValueError(f"Refused symlink media path: {src!r}")
            resolved = src_p.resolve()
            if not resolved_roots or not any(resolved.is_relative_to(r) for r in resolved_roots):
                raise ValueError(f"Refused media path outside allowed roots: {src!r}")
            zf.writestr(_safe_zip_member(str(k)), resolved.read_bytes())


def _extract_fix_lines(runtime_log: str) -> list[str]:
    lines = [ln.strip() for ln in (runtime_log or "").splitlines() if ln.strip()]
    fixes = [ln for ln in lines if ln.upper().startswith("FIX:")]
    return fixes if fixes else lines[:8]


def _materialize_outputs(
    parsed: dict[str, Any],
    out_dir: Path,
    *,
    allowed_media_roots: tuple[Path, ...] = (),
) -> list[Path]:
    written: list[Path] = []
    if isinstance(parsed.get("pptx_ooxml_parts"), dict):
        dst = out_dir / "deck.pptx"
        _write_zip_parts(
            parsed["pptx_ooxml_parts"],
            dst,
            parsed.get("pptx_media_paths"),
            allowed_media_roots=allowed_media_roots,
        )
        written.append(dst)
    if isinstance(parsed.get("ooxml_parts"), dict):
        dst = out_dir / "workbook.xlsx"
        _write_zip_parts(parsed["ooxml_parts"], dst)
        written.append(dst)
    if isinstance(parsed.get("docx_ooxml_parts"), dict):
        dst = out_dir / "document.docx"
        _write_zip_parts(parsed["docx_ooxml_parts"], dst)
        written.append(dst)
    if isinstance(parsed.get("svg"), str) and "<svg" in parsed["svg"]:
        dst = out_dir / "graphic.svg"
        dst.write_text(parsed["svg"], encoding="utf-8")
        written.append(dst)
    if isinstance(parsed.get("markdown"), str) and parsed["markdown"].strip():
        dst = out_dir / "document.md"
        dst.write_text(parsed["markdown"], encoding="utf-8")
        written.append(dst)
    if isinstance(parsed.get("gedcom"), str) and parsed["gedcom"].strip():
        dst = out_dir / "lineage.ged"
        dst.write_text(parsed["gedcom"], encoding="utf-8")
        written.append(dst)
    if isinstance(parsed.get("css"), str) and parsed["css"].strip():
        assets = out_dir / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        css_dst = assets / "style.css"
        css_dst.write_text(parsed["css"], encoding="utf-8")
        written.append(css_dst)
    if isinstance(parsed.get("html"), str) and parsed["html"].strip():
        html_name = "index.html" if isinstance(parsed.get("edge_config"), str) else "document.html"
        dst = out_dir / html_name
        dst.write_text(parsed["html"], encoding="utf-8")
        written.append(dst)
    if isinstance(parsed.get("edge_config"), str) and parsed["edge_config"].strip():
        edge_srv = (parsed.get("spec") or {}).get("edge_server")
        cfg_name = "nginx.conf" if edge_srv == "nginx" else "Caddyfile"
        dst = out_dir / cfg_name
        dst.write_text(parsed["edge_config"], encoding="utf-8")
        written.append(dst)
    if isinstance(parsed.get("stone_commands"), list) and parsed["stone_commands"]:
        dst = out_dir / "smoothstone_commands.sh"
        dst.write_text("\n".join(str(c) for c in parsed["stone_commands"]) + "\n", encoding="utf-8")
        written.append(dst)
    return written


def execute_skill_run(
    skill_id: str,
    prompt: str,
    *,
    out_dir: Path,
    model: str = "LFM3-1.7B-Q4_K_M",
    backend_name: str = "openai",
    base_url: str = "http://127.0.0.1:8090",
    images: list[str] | None = None,
    grill: bool = False,
    max_attempts: int | None = None,
    temperature: float = 0.0,
    max_tokens: int = 2048,
    think: bool | None = None,
    root: Path | None = None,
    backend: Any = None,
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

    norm_url = base_url.rstrip("/")
    if backend_name == "openai" and norm_url.endswith("/v1"):
        norm_url = norm_url[:-3]
    active_backend = backend if backend is not None else LocalBackend(backend=backend_name, base_url=norm_url)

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
                f"Local <=3B model server at {base_url} could not complete '{skill_id}': {type(exc).__name__}: {exc}"
            ),
            "written_files": [],
            "next_steps": [
                f"Check that your local server is running: `p90 check-model --backend {backend_name} --base-url {base_url} --model {model}`.",
                "Start llama-server with a <=3B GGUF (such as LFM3-1.7B-Q4_K_M) or pass `--base-url` for your running server.",
                "If no local model server is available right now, tell the user and ask whether to retry once started or handle directly in the host harness.",
            ],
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
                "next_steps": [
                    f"Install `brief-clarifier-griller` or re-run `p90 run {skill_id}` without `--grill`.",
                ],
            }
        g_sec = scan_path(griller.skill_dir, strict=True)
        if not g_sec.passed:
            return {
                "ok": False,
                "status": "security_blocked",
                "exit_code": EXIT_SECURITY_BLOCKED,
                "skill": "brief-clarifier-griller",
                "model": model,
                "attempts": 0,
                "latency_ms": 0.0,
                "user_message": "Refused to run brief-clarifier-griller: Stage 1 security scan failed.",
                "written_files": [],
                "next_steps": ["Run `p90 scan --strict skills/brief-clarifier-griller` to inspect."],
            }
        try:
            target_label = str(spec.manifest.get("title") or skill_id).strip()
            grill_prompt = f"Target deliverable: {target_label} ({skill_id}).\nUser request: {prompt}"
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
            )
        except (OSError, TimeoutError, urllib.error.URLError, RuntimeError, ValueError) as exc:
            return _backend_err(exc)

        try:
            g_obj = json.loads((g_rec.final_output or "").strip())
        except ValueError:
            g_obj = None
        if isinstance(g_obj, dict) and g_obj.get("status") == "needs_clarification":
            questions = [str(q) for q in (g_obj.get("questions") or []) if str(q).strip()]
            missing = [str(m) for m in (g_obj.get("missing_fields") or []) if str(m).strip()]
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
                "next_steps": ["Verify the image file path exists and has a .png, .jpg, .jpeg, or .webp extension."],
            }
        resolved_user_images.append(p.resolve())

    eff_attempts = max_attempts or int(spec.manifest.get("max_attempts") or 3)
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
    except (OSError, TimeoutError, urllib.error.URLError, RuntimeError, ValueError) as exc:
        return _backend_err(exc)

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
        questions = [str(q) for q in (parsed.get("questions") or []) if str(q).strip()]
        missing = [str(m) for m in (parsed.get("missing_fields") or []) if str(m).strip()]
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
    result_path = out_dir / "result.json"
    result_path.write_text(raw + "\n", encoding="utf-8")
    written: list[Path] = [result_path]
    if isinstance(parsed, dict):
        media_roots = (out_dir.resolve(), *(Path(p).resolve().parent for p in (images or ())))
        written.extend(_materialize_outputs(parsed, out_dir, allowed_media_roots=media_roots))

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
