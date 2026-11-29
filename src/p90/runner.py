"""Bare vs. Distilled evaluation runner with strict two-layer (runtime vs. blind grade) checking."""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.backends import LocalBackend, ModelInfo
from p90.schema import MAX_TOASTER_PARAMS_B, SkillSpec, load_jsonl, load_skill, repo_root


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    output: str
    exit_code: int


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


def _resolve_script_cmd(script_path: Path) -> list[str]:
    """Resolve command to execute a skill script (.py, or compiled-on-demand audited .rs/.go/.zig)."""
    ext = script_path.suffix.lower()
    if ext == ".py":
        return [sys.executable, str(script_path)]

    if ext in {".rs", ".go", ".zig"}:
        digest = hashlib.sha256(script_path.read_bytes()).hexdigest()[:16]
        cache_dir = Path(tempfile.gettempdir()) / "p90-fast-bin-cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        bin_path = cache_dir / f"{script_path.stem}-{digest}"
        if not bin_path.is_file():
            if ext == ".rs":
                compiler = shutil.which("rustc")
                if not compiler:
                    raise RuntimeError("rustc not found on PATH to compile fast Rust skill script")
                subprocess.run([compiler, "-O", str(script_path), "-o", str(bin_path)], check=True, capture_output=True, text=True)
            elif ext == ".go":
                compiler = shutil.which("go")
                if not compiler:
                    raise RuntimeError("go not found on PATH to compile fast Go skill script")
                subprocess.run([compiler, "build", "-o", str(bin_path), str(script_path)], check=True, capture_output=True, text=True)
            elif ext == ".zig":
                compiler = shutil.which("zig")
                if not compiler:
                    raise RuntimeError("zig not found on PATH to compile fast Zig skill script")
                subprocess.run([compiler, "build-exe", "-O", "ReleaseFast", f"-femit-bin={bin_path}", str(script_path)], check=True, capture_output=True, text=True)
        return [str(bin_path)]

    raise ValueError(f"Unsupported skill script extension: {script_path.suffix}")


def run_checker(
    checker_path: Path,
    phase: str,
    payload: dict[str, Any],
    candidate_output: str,
    timeout: int = 30,
) -> CheckResult:
    """Invoke a skill's deterministic scripts/check.{py,rs,go,zig} in an isolated subprocess.

    phase='runtime': receives ONLY {id, input} (zero access to ground truth).
    phase='grade':   receives full case including hidden 'expected' ground truth.
    """
    if phase not in {"runtime", "grade"}:
        raise ValueError(f"Invalid checker phase: {phase}")
    with tempfile.TemporaryDirectory(prefix="p90-check-") as tmp:
        tmp_path = Path(tmp)
        case_file = tmp_path / "case.json"
        out_file = tmp_path / "output.txt"
        case_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        out_file.write_text(candidate_output, encoding="utf-8")
        cmd = [*_resolve_script_cmd(checker_path), phase, "--case", str(case_file), "--output", str(out_file)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        combined = (proc.stdout or "").strip()
        if proc.stderr:
            stderr = proc.stderr.strip()
            combined = f"{combined}\n{stderr}".strip() if combined else stderr
        return CheckResult(passed=proc.returncode == 0, output=combined, exit_code=proc.returncode)


def run_renderer(
    renderer_path: Path,
    raw_output: str,
    runtime_payload: dict[str, Any] | None = None,
    timeout: int = 15,
) -> CheckResult:
    """Optionally render structured <=3B student output (e.g. JSON) into the final artifact.

    If runtime_payload is passed, it contains ONLY {id, input} (zero access to ground truth).
    """
    with tempfile.TemporaryDirectory(prefix="p90-render-") as tmp:
        tmp_path = Path(tmp)
        out_file = tmp_path / "raw.txt"
        out_file.write_text(raw_output, encoding="utf-8")
        cmd = [*_resolve_script_cmd(renderer_path), "--input", str(out_file)]
        if runtime_payload is not None:
            case_file = tmp_path / "case.json"
            case_file.write_text(json.dumps(runtime_payload, ensure_ascii=False, indent=2), encoding="utf-8")
            cmd.extend(["--case", str(case_file)])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        combined = (proc.stdout or "").strip()
        if proc.stderr:
            stderr = proc.stderr.strip()
            combined = f"{combined}\n{stderr}".strip() if combined else stderr
        return CheckResult(passed=proc.returncode == 0, output=combined, exit_code=proc.returncode)


def _strip_frontmatter(text: str) -> str:
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                return "\n".join(lines[idx + 1 :]).lstrip()
    return text


def _format_case_input(raw_input: Any) -> str:
    if isinstance(raw_input, str):
        return raw_input
    return json.dumps(raw_input, ensure_ascii=False, indent=2)


def run_trial(
    spec: SkillSpec,
    case: dict[str, Any],
    backend: Any,
    model: str,
    *,
    mode: str,
    seed: int,
    temperature: float,
    max_tokens: int,
    max_attempts: int,
    think: bool | None,
    checker_fn: Callable[[Path, str, dict[str, Any], str], CheckResult] | None = None,
    renderer_fn: Callable[[Path, str, dict[str, Any] | None], CheckResult] | None = None,
    skill_text_override: str | None = None,
) -> TrialRecord:
    input_text = _format_case_input(case["input"])
    # Layer 1 payload strictly excludes 'expected'
    runtime_payload = {"id": case["id"], "input": case["input"]}
    invoke_checker = checker_fn or run_checker
    invoke_renderer = renderer_fn or run_renderer

    if mode == "bare":
        messages = [
            {"role": "system", "content": "You are a helpful assistant. Follow the user's request carefully."},
            {"role": "user", "content": f"{spec.manifest['bare_prompt']}\n\n{input_text}"},
        ]
        attempts_limit = 1
    elif mode == "distilled":
        skill_text = (
            skill_text_override
            if skill_text_override is not None
            else _strip_frontmatter(spec.skill_md_path.read_text(encoding="utf-8"))
        )
        messages = [
            {"role": "system", "content": skill_text},
            {"role": "user", "content": input_text},
        ]
        attempts_limit = max_attempts
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    total_latency_ms = 0.0
    total_tokens_out = 0
    tps_samples: list[float] = []
    final_output = ""
    last_runtime = CheckResult(passed=False, output="Not run", exit_code=1)
    attempts_used = 0

    renderer_rel = spec.manifest.get("renderer") if mode == "distilled" else None
    renderer_path = (spec.skill_dir / renderer_rel) if renderer_rel else None

    for attempt in range(1, attempts_limit + 1):
        attempts_used = attempt
        resp = backend.chat(
            model=model,
            messages=messages,
            seed=seed + (attempt - 1) * 1000,
            temperature=temperature,
            max_tokens=max_tokens,
            think=think,
        )
        raw_reply = resp.content
        total_latency_ms += resp.latency_ms
        total_tokens_out += resp.tokens_out
        if resp.tok_per_sec > 0:
            tps_samples.append(resp.tok_per_sec)

        if renderer_path is not None:
            rendered = invoke_renderer(renderer_path, raw_reply, runtime_payload)
            if not rendered.passed:
                final_output = raw_reply
                last_runtime = rendered
            else:
                final_output = rendered.output
                last_runtime = invoke_checker(spec.checker_path, "runtime", runtime_payload, final_output)
        else:
            final_output = raw_reply
            last_runtime = invoke_checker(spec.checker_path, "runtime", runtime_payload, final_output)

        if mode == "bare" or last_runtime.passed or attempt == attempts_limit:
            break

        # Layer 1 FIX feedback loop (purely runtime diagnostics, zero ground-truth leakage)
        messages.append({"role": "assistant", "content": raw_reply})
        messages.append(
            {
                "role": "user",
                "content": (
                    "The deterministic checker rejected your output:\n"
                    f"{last_runtime.output}\n\n"
                    "Fix every FIX line above and output ONLY the corrected final result."
                ),
            }
        )

    grade = invoke_checker(spec.checker_path, "grade", case, final_output)
    avg_tps = round(statistics.mean(tps_samples), 1) if tps_samples else 0.0

    return TrialRecord(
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
        final_output=final_output[:2000],
    )


def evaluate_skill(
    skill_id: str,
    *,
    mode: str,
    split: str,
    seeds: int,
    model: str,
    backend_name: str = "ollama",
    base_url: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_attempts: int | None = None,
    think: bool | None = None,
    limit: int | None = None,
    verbose: bool = True,
    root: Path | None = None,
) -> dict[str, Any]:
    base = root or repo_root()
    spec = load_skill(skill_id, base)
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

    trials: list[TrialRecord] = []
    t_start = time.perf_counter()

    for seed in range(1, seeds + 1):
        for case in cases:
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
            )
            trials.append(rec)
            if verbose:
                status = "PASS" if rec.grade_passed else "FAIL"
                print(
                    f"  [{mode:9s}] seed={seed} case={rec.case_id:24s} "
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

    return {
        "schema_version": "1.0",
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "skill_id": skill_id,
        "skill_version": spec.manifest.get("version", "0.1.0"),
        "domain": spec.manifest.get("domain", "unknown"),
        "mode": mode,
        "split": split,
        "seeds": seeds,
        "cases_count": len(cases),
        "model": asdict(info),
        "sampling": {
            "temperature": eff_temp,
            "max_tokens": eff_max_tokens,
            "max_attempts": 1 if mode == "bare" else eff_attempts,
            "think": eff_think,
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


def save_result(result: dict[str, Any], root: Path | None = None) -> Path:
    base = root or repo_root()
    out_dir = base / "results" / result["skill_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{result['split']}_{result['mode']}.json"
    out_path = out_dir / filename
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path
