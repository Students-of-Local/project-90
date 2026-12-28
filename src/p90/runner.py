"""Bare vs. Distilled evaluation runner with strict two-layer (runtime vs. blind grade) checking."""
from __future__ import annotations

import base64
import hashlib
import json
import platform
import re
import statistics
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.backends import LocalBackend, ModelInfo
from p90.decision import (
    DECISION_MODELS, DecisionBackend, DecisionError, DecisionUnavailable, apply_decisions, build_questions, decision_fields,
    decision_record, decision_url,
)
from p90.preprocess import PreprocessResult, _MAX_CASE_IMAGES, run_case_preprocess, verify_loaded_preprocess_matches_source
from p90.schema import (
    MAX_TOASTER_PARAMS_B,
    SUPPORTED_AUDIO_SUFFIXES,
    SUPPORTED_IMAGE_SUFFIXES,
    SkillSpec,
    load_jsonl,
    load_skill,
    repo_root,
    resolve_bare_output_schema,
    resolve_eval_asset,
)
from p90.script_runner import CheckResult, Executor, run_checker, run_renderer, runtime_case_payload


@dataclass(frozen=True)
class TrialRecord:
    case_id: str
    seed: int
    mode: str
    attempts: int
    runtime_passed: bool
    grade_passed: bool
    runtime_log: str
    grade_log: str
    latency_ms: float
    tokens_out: int
    tok_per_sec: float
    final_output: str


@dataclass(frozen=True)
class HybridTrialRecord(TrialRecord):
    """A trial with a decision model: also its chosen value and confidence per field, for later analysis."""

    decisions: dict[str, dict] = field(default_factory=dict)


def _strip_frontmatter(text: str) -> str:
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                return "\n".join(lines[idx + 1 :]).lstrip()
    return text


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_json(obj: Any) -> str:
    canonical = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _resolve_git_sha_safe(base: Path) -> str | None:
    if not (base / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(base), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        sha = (proc.stdout or "").strip()
        if proc.returncode == 0 and re.fullmatch(r"[0-9a-fA-F]{40}", sha):
            return sha.lower()
    except OSError:
        pass
    return None


def _resolve_git_dirty_safe(base: Path) -> bool | None:
    if not (base / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(base), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            return bool(proc.stdout.strip())
    except OSError:
        pass
    return None


def _hash_harness_sha256() -> str:
    pkg_dir = Path(__file__).resolve().parent
    digests = {p.name: _sha256_file(p) for p in sorted(pkg_dir.glob("*.py"))}
    return _sha256_json(digests)


def _format_case_input(raw_input: Any) -> str:
    if isinstance(raw_input, str):
        return raw_input
    return json.dumps(raw_input, ensure_ascii=False, indent=2)


_IMAGE_MIMES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _detect_image_mime(raw_bytes: bytes, path: Path) -> str:
    """Derive outgoing image MIME strictly from validated PNG/JPEG/WEBP magic bytes; reject unrecognized signatures."""
    if raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw_bytes[:2] == b"\xff\xd8":
        return "image/jpeg"
    if len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        return "image/webp"
    raise RuntimeError(f"Image {path.name!r} is not a permitted PNG, JPEG, or WEBP file.")


def _build_user_message(
    spec: SkillSpec,
    case: dict[str, Any],
    prompt_text: str,
    *,
    override_images: tuple[Path, ...] | None = None,
) -> dict[str, Any]:
    """Return a plain text user message, or an OpenAI multimodal content array when case has images/audio."""
    from p90.preprocess import _assert_image_bounds, _validate_override_images

    images = case.get("images")
    audio = case.get("audio")
    if override_images is not None:
        img_paths = _validate_override_images(override_images)
    else:
        raw_imgs = images or ()
        if len(raw_imgs) > _MAX_CASE_IMAGES:
            raise RuntimeError(f"Case lists {len(raw_imgs)} images, exceeding max {_MAX_CASE_IMAGES} per case.")
        img_paths = [
            resolve_eval_asset(spec.skill_dir, rel, "images", SUPPORTED_IMAGE_SUFFIXES, require_exists=True)
            for rel in raw_imgs
        ]
    if not img_paths and not audio:
        return {"role": "user", "content": prompt_text}
    parts: list[dict[str, Any]] = [{"type": "text", "text": prompt_text}]
    for idx, path in enumerate(img_paths, 1):
        if len(img_paths) > 1:
            parts.append({"type": "text", "text": f"Frame {idx}:"})
        _assert_image_bounds(path)
        raw_bytes = path.read_bytes()
        mime = _detect_image_mime(raw_bytes, path)
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    for rel in audio or ():
        path = resolve_eval_asset(spec.skill_dir, rel, "audio", SUPPORTED_AUDIO_SUFFIXES, require_exists=True)
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        parts.append({"type": "input_audio", "input_audio": {"data": b64, "format": "wav"}})
    return {"role": "user", "content": parts}


def _fix_names(feedback: str, name: str) -> bool:
    """Whether a FIX line of the runtime checker's feedback names `name` as a whole word."""
    pattern = re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)")
    return any(pattern.search(line) for line in feedback.splitlines() if "FIX" in line)


def run_trial(
    spec: SkillSpec,
    case: dict[str, Any],
    backend: LocalBackend,
    model: str,
    *,
    mode: str,
    seed: int,
    temperature: float,
    max_tokens: int,
    max_attempts: int,
    think: bool | None,
    executor: Executor | None = None,
    decision: DecisionBackend | None = None,
    decision_min_confidence: float = 0.0,
    skip_grade: bool = False,
    preserve_full_output: bool = False,
    override_images: tuple[Path, ...] | None = None,
) -> TrialRecord:
    # Hybrid forces the decision model on any skill; a skill naming one in its manifest uses it when distilled.
    uses_decision = mode == "hybrid" or (mode == "distilled" and bool(spec.manifest.get("decision_model")))
    if uses_decision and decision is None:
        raise ValueError(f"{mode} mode on this skill needs a decision backend")
    input_text = _format_case_input(case["input"])
    reads_input = spec.runtime_reads_input
    if not isinstance(reads_input, bool):
        raise ValueError("runtime_reads_input must be a boolean")

    pre = PreprocessResult()
    has_pre = bool(spec.preprocessors)
    decision_input = input_text
    if mode in {"bare", "bare_schema"}:
        # Layer 1 payload strictly excludes 'expected', 'ground_truth', and real case IDs (plus input unless opted in)
        runtime_payload = runtime_case_payload(case, include_input=reads_input)
        messages = [
            {"role": "system", "content": "You are a helpful assistant. Follow the user's request carefully."},
            _build_user_message(spec, case, f"{spec.manifest['bare_prompt']}\n\n{input_text}", override_images=override_images),
        ]
        attempts_limit = 1
    elif mode in {"distilled", "hybrid"}:
        skill_text = _strip_frontmatter(spec.skill_md_path.read_text(encoding="utf-8"))
        if has_pre:
            # Strip id/expected/ground_truth before preprocessing so preprocessors never see blind grading fields
            pre_case: dict[str, Any] = {"input": case.get("input", "")}
            if "images" in case:
                pre_case["images"] = case["images"]
            with tempfile.TemporaryDirectory(prefix="p90-pre-") as pre_tmp:
                pre = run_case_preprocess(spec, pre_case, staging_dir=Path(pre_tmp), override_images=override_images)
                prompt_with_facts = (
                    f"{pre.prompt_block}\n\n[USER INPUT]\n{input_text}"
                    if pre.prompt_block
                    else input_text
                )
                decision_input = prompt_with_facts
                effective_images = (
                    pre.enhanced_images
                    if pre.enhanced_images
                    else (pre.staged_images if pre.staged_images else override_images)
                )
                user_msg = _build_user_message(
                    spec,
                    case,
                    prompt_with_facts,
                    override_images=effective_images,
                )
        else:
            user_msg = _build_user_message(spec, case, input_text, override_images=override_images)
        runtime_facts = pre.facts if has_pre else None
        runtime_payload = runtime_case_payload(case, include_input=reads_input, facts=runtime_facts)
        messages = [
            {"role": "system", "content": skill_text},
            user_msg,
        ]
        attempts_limit = max_attempts
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    base_messages = list(messages)
    total_latency_ms = pre.latency_ms
    total_tokens_out = 0
    tps_samples: list[float] = []
    final_output = ""
    last_runtime = CheckResult(passed=False, output="Not run", exit_code=1)
    attempts_used = 0

    canonical_sid = spec.skill_dir.name
    raw_id = str(spec.manifest.get("id") or canonical_sid)
    schema_name = "".join(ch if (ch.isalnum() or ch in "_-") else "_" for ch in raw_id) or "result"
    renderer_path = spec.renderer_path if mode in {"distilled", "hybrid"} else None
    if mode == "bare_schema":
        output_schema = resolve_bare_output_schema(spec.manifest)
        if output_schema is None:
            raise ValueError(
                f"Skill {raw_id} defines no graded bare_output_schema for bare_schema mode "
                "(skills with a renderer require explicit bare_output_schema)"
            )
    elif mode in {"distilled", "hybrid"}:
        output_schema = spec.manifest.get("output_schema")
    else:
        output_schema = None

    # The decision model answers the enum and boolean fields once per trial, before any attempt
    fields = decision_fields(output_schema) if uses_decision else {}
    active = dict(fields)  # the fields the decision still overrides; one a FIX line names goes back to the student
    answers: dict[str, Any] = {}
    if fields:
        assert decision is not None
        try:
            answers = decision.decide(decision_input, build_questions(fields, skill_text))
        except DecisionError as exc:
            if mode == "distilled" and isinstance(exc, DecisionUnavailable):
                raise  # a shipped skill's server outage is not the skill failing a case; hybrid records it
            message = f"decision backend error: {exc}"
            return HybridTrialRecord(
                case_id=str(case["id"]),
                seed=seed,
                mode=mode,
                attempts=0,
                runtime_passed=False,
                grade_passed=False,
                runtime_log=message[:1200],
                grade_log=message[:1200],
                latency_ms=round(total_latency_ms + decision.last_latency_ms, 1),
                tokens_out=0,
                tok_per_sec=0.0,
                final_output="",
            )
        total_latency_ms += decision.last_latency_ms

    for attempt in range(1, attempts_limit + 1):
        attempts_used = attempt
        resp = backend.chat(
            model=model,
            messages=messages,
            seed=seed + (attempt - 1) * 1000,
            temperature=temperature,
            max_tokens=max_tokens,
            think=think,
            response_schema=output_schema,
            schema_name=schema_name,
        )
        raw_reply = resp.content
        if active:
            raw_reply = apply_decisions(raw_reply, active, answers, min_confidence=decision_min_confidence)
        total_latency_ms += resp.latency_ms
        total_tokens_out += resp.tokens_out
        if resp.tok_per_sec > 0:
            tps_samples.append(resp.tok_per_sec)

        if renderer_path is not None:
            rendered = run_renderer(
                renderer_path,
                raw_reply,
                runtime_payload,
                skill_id=canonical_sid,
                executor=executor,
            )
            if not rendered.passed:
                final_output = raw_reply
                last_runtime = rendered
            else:
                final_output = rendered.output
                last_runtime = run_checker(
                    spec.checker_path, "runtime", runtime_payload, final_output, include_input=reads_input,
                    facts=pre.facts if (reads_input and has_pre and mode in {"distilled", "hybrid"}) else None, executor=executor,
                )
        else:
            final_output = raw_reply
            last_runtime = run_checker(
                spec.checker_path, "runtime", runtime_payload, final_output, include_input=reads_input,
                facts=pre.facts if (reads_input and has_pre and mode in {"distilled", "hybrid"}) else None, executor=executor,
            )

        if mode in {"bare", "bare_schema"} or last_runtime.passed or attempt == attempts_limit:
            break
        if active:
            active = {name: node for name, node in active.items() if not _fix_names(last_runtime.output, name)}

        # Layer 1 FIX feedback loop (purely runtime diagnostics, zero ground-truth leakage)
        messages = [
            *base_messages,
            {"role": "assistant", "content": raw_reply},
            {
                "role": "user",
                "content": (
                    "The deterministic checker rejected your output:\n"
                    f"{last_runtime.output}\n\n"
                    "Keep all valid fields, fix ONLY the rejected field(s) named in the FIX lines above, "
                    "and output ONLY the corrected final result."
                ),
            },
        ]

    if skip_grade:
        grade = CheckResult(passed=last_runtime.passed, output="SKIPPED", exit_code=0 if last_runtime.passed else 1)
    else:
        grade = run_checker(spec.checker_path, "grade", case, final_output, executor=executor)
    avg_tps = round(statistics.mean(tps_samples), 1) if tps_samples else 0.0

    common = dict(
        case_id=str(case["id"]),
        seed=seed,
        mode=mode,
        attempts=attempts_used,
        runtime_passed=last_runtime.passed,
        grade_passed=grade.passed,
        runtime_log=last_runtime.output[:1200],
        grade_log=grade.output[:1200],
        latency_ms=round(total_latency_ms, 1),
        tokens_out=total_tokens_out,
        tok_per_sec=avg_tps,
        final_output=final_output if preserve_full_output else final_output[:65536],
    )
    if uses_decision:
        return HybridTrialRecord(**common, decisions=decision_record(fields, answers))
    return TrialRecord(**common)


def evaluate_skill(
    skill_id: str,
    *,
    mode: str,
    split: str,
    seeds: int,
    model: str,
    first_seed: int = 1,
    backend_name: str = "ollama",
    base_url: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_attempts: int | None = None,
    think: bool | None = None,
    limit: int | None = None,
    workers: int = 1,
    verbose: bool = True,
    root: Path | None = None,
    executor: Executor | None = None,
    decision: DecisionBackend | None = None,
    decision_min_confidence: float = 0.0,
) -> dict[str, Any]:
    if workers < 1:
        raise ValueError("workers must be >= 1")
    if mode == "hybrid" and decision is None:
        raise ValueError("hybrid mode needs a decision backend")
    if mode == "hybrid" and split == "heldout":
        raise ValueError("hybrid mode is an experiment and never runs on the heldout split")
    if not 0.0 <= decision_min_confidence <= 1.0:
        raise ValueError("decision_min_confidence must be between 0 and 1")
    if first_seed < 1 or (split == "heldout" and first_seed != 1):
        raise ValueError("first_seed must be >= 1, and 1 on the heldout split")
    if split == "heldout" and workers > 1:
        raise ValueError("heldout certification runs must use --workers 1 (strictly sequential single-stream provenance)")
    base = (root or repo_root()).resolve()
    spec = load_skill(skill_id, base)
    decision_id = spec.manifest.get("decision_model") if mode == "distilled" else None
    if decision_id:
        if decision_id not in DECISION_MODELS:
            raise ValueError(f"Skill {skill_id} names decision_model {decision_id!r}, not in DECISION_MODELS")
        if decision is None:
            url = decision_url()
            if url is None:
                raise ValueError(f"Skill {skill_id} needs a decision server: pass one or set P90_DECISION_BASE_URL")
            decision = DecisionBackend(url)
    cases_path = spec.heldout_path if split == "heldout" else spec.dev_path
    cases = load_jsonl(cases_path)
    if limit is not None:
        cases = cases[:limit]

    backend = LocalBackend(backend=backend_name, base_url=base_url)
    info: ModelInfo = backend.inspect_model(model)
    if info.parameter_count_b is not None and info.parameter_count_b > MAX_TOASTER_PARAMS_B:
        raise ValueError(
            f"Model {model} has {info.parameter_count_b}B parameters, exceeding the Project 90 "
            f"toaster ceiling of {MAX_TOASTER_PARAMS_B}B."
        )

    eff_temp = temperature if temperature is not None else float(spec.manifest.get("temperature", 0.1))
    eff_max_tokens = max_tokens if max_tokens is not None else int(spec.manifest.get("max_tokens", 1024))
    eff_attempts = max_attempts if max_attempts is not None else int(spec.manifest.get("max_attempts", 3))
    eff_think = think if think is not None else spec.manifest.get("think", None)

    if mode == "bare_schema":
        eff_schema = resolve_bare_output_schema(spec.manifest)
        if eff_schema is None:
            raise ValueError(
                f"Skill {skill_id} defines no graded bare_output_schema for bare_schema mode "
                "(skills with a renderer require explicit bare_output_schema)"
            )
    elif mode in {"distilled", "hybrid"}:
        eff_schema = spec.manifest.get("output_schema")
    else:
        eff_schema = None

    manifest_hash = _sha256_file(spec.skill_dir / "manifest.json")
    skill_md_hash = _sha256_file(spec.skill_md_path)
    renderer_hash = _sha256_file(spec.renderer_path) if spec.renderer_path is not None else None
    builtin_preproc_hash: str | None = None
    if spec.preprocessors and mode in {"distilled", "hybrid"}:
        builtin_preproc_hash = verify_loaded_preprocess_matches_source()
    checker_hash = _sha256_file(spec.checker_path)
    split_hash = _sha256_file(cases_path)
    bundle_parts = sorted(h for h in (manifest_hash, skill_md_hash, renderer_hash, checker_hash) if h)
    bundle_hash = _sha256_json(bundle_parts)
    git_sha = _resolve_git_sha_safe(base)
    git_dirty = _resolve_git_dirty_safe(base)
    harness_hash = _hash_harness_sha256()
    from p90.catalog import skill_assets_sha256

    assets_hash = skill_assets_sha256(spec.skill_dir)
    gen_path = base / "scripts" / "eval_generators" / f"{skill_id}.py"
    gen_hash = _sha256_file(gen_path) if gen_path.is_file() else None

    trials: list[TrialRecord] = []
    t_start = time.perf_counter()

    jobs = [(seed, case) for seed in range(first_seed, first_seed + seeds) for case in cases]
    if workers == 1:
        for seed, case in jobs:
            rec = run_trial(
                spec,
                case,
                backend,
                model,
                mode=mode,
                seed=seed,
                temperature=eff_temp,
                max_tokens=eff_max_tokens,
                max_attempts=eff_attempts,
                think=eff_think,
                executor=executor,
                decision=decision,
                decision_min_confidence=decision_min_confidence,
            )
            trials.append(rec)
            if verbose:
                status = "PASS" if rec.grade_passed else "FAIL"
                print(
                    f"  [{mode:11s}] seed={seed} case={rec.case_id:24s} "
                    f"{status} (attempts={rec.attempts}, {rec.latency_ms:.0f}ms, {rec.tok_per_sec:.1f} tok/s)",
                    flush=True,
                )
                if not rec.grade_passed:
                    first_line = rec.grade_log.splitlines()[0] if rec.grade_log else "no details"
                    print(f"      -> {first_line}", flush=True)
    else:
        def _run_job(job: tuple[int, dict[str, Any]]) -> TrialRecord:
            seed, case = job
            return run_trial(
                spec,
                case,
                backend,
                model,
                mode=mode,
                seed=seed,
                temperature=eff_temp,
                max_tokens=eff_max_tokens,
                max_attempts=eff_attempts,
                think=eff_think,
                executor=executor,
                decision=decision,
                decision_min_confidence=decision_min_confidence,
            )

        with ThreadPoolExecutor(max_workers=workers) as pool:
            trials = list(pool.map(_run_job, jobs))
        if verbose:
            for rec in trials:
                status = "PASS" if rec.grade_passed else "FAIL"
                print(
                    f"  [{mode:11s}] seed={rec.seed} case={rec.case_id:24s} "
                    f"{status} (attempts={rec.attempts}, {rec.latency_ms:.0f}ms, {rec.tok_per_sec:.1f} tok/s)",
                    flush=True,
                )
                if not rec.grade_passed:
                    first_line = rec.grade_log.splitlines()[0] if rec.grade_log else "no details"
                    print(f"      -> {first_line}", flush=True)

    wall_sec = round(time.perf_counter() - t_start, 2)
    total = len(trials)
    passed = sum(1 for t in trials if t.grade_passed)
    failures = total - passed
    avg_attempts = round(statistics.mean(t.attempts for t in trials), 2) if trials else 0.0
    avg_latency_ms = round(statistics.mean(t.latency_ms for t in trials), 1) if trials else 0.0
    tps_vals = [t.tok_per_sec for t in trials if t.tok_per_sec > 0]
    median_tps = round(statistics.median(tps_vals), 1) if tps_vals else 0.0

    result: dict[str, Any] = {
        "schema_version": "1.0",
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_sha": git_sha,
        "skill_id": skill_id,
        "skill_version": spec.manifest.get("version", "0.1.0"),
        "domain": spec.manifest.get("domain", "unknown"),
        "mode": mode,
        "split": split,
        "seeds": seeds,
        "cases_count": len(cases),
        "model": asdict(info),
        **({"decision_model": {"id": decision_id, **{k: DECISION_MODELS[decision_id][k]
                                                     for k in ("parameter_count_b", "disk_size_gb")}}}
           if decision_id else {}),
        "sampling": {
            "temperature": eff_temp,
            "max_tokens": eff_max_tokens,
            "max_attempts": 1 if mode in {"bare", "bare_schema"} else eff_attempts,
            "think": eff_think,
            "reasoning_effort": "none" if (backend_name == "openai" and eff_think is False) else None,
            "structured_output": eff_schema is not None,
            "output_schema_sha256": _sha256_json(eff_schema) if eff_schema is not None else None,
            "workers": workers,
        },
        "provenance": {
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "harness_sha256": harness_hash,
            "manifest_sha256": manifest_hash,
            "skill_md_sha256": skill_md_hash,
            "renderer_sha256": renderer_hash,
            **(
                {
                    "preprocessors": list(spec.preprocessors),
                    "builtin_preprocessor_sha256": builtin_preproc_hash,
                }
                if (spec.preprocessors and mode in {"distilled", "hybrid"})
                else {}
            ),
            "checker_sha256": checker_hash,
            "split_sha256": split_hash,
            "skill_bundle_sha256": bundle_hash,
            "generator_sha256": gen_hash,
            **({"assets_sha256": assets_hash} if assets_hash is not None else {}),
        },
        "host": {
            "system": platform.system(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "summary": {
            "passed": passed,
            "total": total,
            "failures": failures,
            "pass_rate": round((passed / total) * 100.0, 2) if total else 0.0,
            "zero_failures": failures == 0 and total > 0,
            "avg_attempts": avg_attempts,
            "avg_latency_ms": avg_latency_ms,
            "median_tok_per_sec": median_tps,
            "wall_sec": wall_sec,
        },
        "trials": [asdict(t) for t in trials],
    }
    if mode == "hybrid":
        assert decision is not None
        result["decision"] = {"base_url": decision.base_url, "fields": list(decision_fields(eff_schema)),
                              "min_confidence": decision_min_confidence}
    return result


def save_result(result: dict[str, Any], root: Path | None = None) -> Path:
    base = root or repo_root()
    out_dir = base / "results" / result["skill_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{result['split']}_{result['mode']}.json"
    out_path = out_dir / filename
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path
