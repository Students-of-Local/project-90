"""Cold-start end-to-end runner (`python -m p90 e2e <entry-id> --n 100`) driven solely by a Catalog v2 entry.

Supports four comparable pipelines on identical instances and seeds:
- `code_only`:       pure deterministic code baseline (`baselines/code_only/<skill>.py`), 0 LLM calls.
- `bare`:            raw <=3B model with bare task description only (1 attempt, no SKILL.md, no renderer, no FIX retry loop).
- `skill`:           <=3B model + SKILL.md single-shot (1 attempt, no deterministic code renderer, no FIX retry loop).
- `code_plus_model`: full Project 90 P vs NP hybrid (<=3B model + SKILL.md + deterministic renderer + Layer 1 FIX retry loop).
"""
from __future__ import annotations

import importlib.util
import json
import platform
import shlex
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.backends import strip_think_tags
from p90.catalog_v2 import (
    detect_llama_cpp_build,
    resolve_local_gguf_path,
    sha256_file,
    show_catalog_entry,
)
from p90.runner import _format_case_input, _strip_frontmatter, run_checker, run_renderer
from p90.schema import load_jsonl, repo_root
from p90.sendback import (
    build_sendback_system_addendum,
    classify_trial,
    detect_missing_inputs,
    parse_send_back,
)
from p90.stats import clopper_pearson_upper

PIPELINES = ("code_only", "bare", "skill", "code_plus_model", "tool_augmented")

PIPELINE_DEFINITIONS: dict[str, str] = {
    "code_only": "Pure deterministic code baseline (baselines/code_only/<skill>.py); 0 model calls.",
    "bare": "Raw <=3B model with bare task prompt only; 1 attempt, no SKILL.md, no renderer, no checker retry loop.",
    "skill": "<=3B model with SKILL.md single-shot; 1 attempt, no deterministic code renderer and no checker retry loop.",
    "code_plus_model": "Full Project 90 P vs NP hybrid: <=3B model + SKILL.md + deterministic renderer (if declared) + Layer 1 checker FIX retry loop.",
    "tool_augmented": "<=3B model + allowed deterministic tools (entry.tools_allowed) via OpenAI-style function calling; any tool-call error or unsupported tool calling counts as tool_error.",
}


def _http_get_json(url: str, timeout: int = 10) -> dict[str, Any] | None:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _git_provenance(root: Path) -> tuple[str | None, bool, list[str]]:
    sha: str | None = None
    dirty = False
    dirty_files: list[str] = []
    try:
        p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=5)
        if p.returncode == 0:
            sha = p.stdout.strip()
        p2 = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, timeout=5)
        if p2.returncode == 0 and p2.stdout.strip():
            dirty = True
            dirty_files = [ln.strip() for ln in p2.stdout.splitlines() if ln.strip()]
    except Exception:
        pass
    return sha, dirty, dirty_files


def _gpu_provenance() -> list[dict[str, str]]:
    try:
        p = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if p.returncode != 0:
            return []
        gpus: list[dict[str, str]] = []
        for line in p.stdout.strip().splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) >= 2:
                gpus.append(
                    {
                        "name": parts[0],
                        "driver": parts[1],
                        "memory_total": parts[2] if len(parts) > 2 else "",
                    }
                )
        return gpus
    except Exception:
        return []


def verify_gguf_hash(entry: dict[str, Any], gguf_path: Path | None = None) -> tuple[Path, str]:
    """Resolve and verify local GGUF sha256 against entry['model']['gguf_sha256']. Refuses on mismatch."""
    model_cfg = entry.get("model") or {}
    expected_sha = model_cfg.get("gguf_sha256")
    if not expected_sha:
        raise ValueError(f"Entry {entry['id']!r} has no model.gguf_sha256; cannot verify weights.")

    resolved = gguf_path or resolve_local_gguf_path(expected_sha)
    if resolved is None or not resolved.is_file():
        raise FileNotFoundError(
            f"Could not locate local GGUF file matching sha256 {expected_sha} for {entry['id']!r}. "
            "Pass --gguf-path or pull the model with `ollama pull hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M`."
        )
    actual_sha = sha256_file(resolved)
    if actual_sha != expected_sha:
        raise ValueError(
            f"GGUF SHA-256 MISMATCH for {resolved}: expected {expected_sha}, got {actual_sha}. Refusing to run."
        )
    return resolved, actual_sha


def _detect_endpoint_and_model(
    entry: dict[str, Any],
    endpoint: str,
    engine_override: str | None = None,
) -> tuple[str, str, str | None, dict[str, Any]]:
    """Inspect endpoint (/props, /v1/models, or /api/tags) and verify it serves the expected model."""
    base = endpoint.rstrip("/")
    model_cfg = entry.get("model") or {}
    hf_repo = str(model_cfg.get("hf_repo") or "")
    quant = str(model_cfg.get("quant") or "")

    props = _http_get_json(f"{base}/props", timeout=5)
    v1_models = _http_get_json(f"{base}/v1/models", timeout=5)
    ollama_tags = _http_get_json(f"{base}/api/tags", timeout=5)

    if (engine_override == "ollama") or (ollama_tags is not None and props is None):
        models_list = ollama_tags.get("models", []) if isinstance(ollama_tags, dict) else []
        target_ollama = f"hf.co/{hf_repo}:{quant}" if hf_repo and quant else ""
        matched: str | None = None
        for m in models_list:
            name = str(m.get("name") or m.get("model") or "")
            if target_ollama and name == target_ollama:
                matched = name
                break
            if "lfm3" in name.lower() and "1.7b" in name.lower():
                matched = name
        if not matched:
            available = [m.get("name") for m in models_list]
            raise RuntimeError(
                f"Ollama endpoint {base} does not have expected model {target_ollama!r} (available: {available})."
            )
        ver_info = _http_get_json(f"{base}/api/version", timeout=5) or {}
        return (
            "ollama",
            matched,
            f"ollama {ver_info.get('version', 'unknown')}",
            {"api_tags_matched": matched, "ollama_version": ver_info.get("version")},
        )

    if v1_models is not None or props is not None:
        served_ids: list[str] = []
        if isinstance(v1_models, dict):
            for item in v1_models.get("data", []):
                if item.get("id"):
                    served_ids.append(str(item["id"]))
            for item in v1_models.get("models", []):
                if item.get("name"):
                    served_ids.append(str(item["name"]))
        model_path_prop = str((props or {}).get("model_path") or "")
        all_candidates = served_ids + ([model_path_prop] if model_path_prop else [])
        matched_id: str | None = None
        for cand in served_ids:
            low = cand.lower()
            if ("lfm3" in low and "1.7b" in low) or (
                model_cfg.get("gguf_sha256") and model_cfg["gguf_sha256"] in low
            ):
                matched_id = cand
                break
        if matched_id is None and model_path_prop:
            low = model_path_prop.lower()
            if ("lfm3" in low and "1.7b" in low) or (
                model_cfg.get("gguf_sha256") and model_cfg["gguf_sha256"] in low
            ):
                matched_id = served_ids[0] if served_ids else model_path_prop
        if not matched_id:
            raise RuntimeError(f"Endpoint {base} does not serve expected LFM3-1.7B model (found: {all_candidates}).")
        build_info = str((props or {}).get("build_info") or detect_llama_cpp_build() or "unknown")
        props_summary: dict[str, Any] = {
            "v1_models": served_ids,
            "props_model_path": model_path_prop,
            "build_info": build_info,
        }
        if isinstance(props, dict):
            if "total_slots" in props:
                props_summary["total_slots"] = props["total_slots"]
            dgs = props.get("default_generation_settings") or {}
            if "n_ctx" in dgs:
                props_summary["n_ctx"] = dgs["n_ctx"]
        return (
            "openai",
            matched_id,
            build_info,
            props_summary,
        )

    raise RuntimeError(f"Could not reach or identify inference server at {base}.")


def _run_entry_checker(
    checker_cmd_template: str,
    checker_path: Path,
    phase: str,
    payload: dict[str, Any],
    candidate_output: str,
) -> tuple[bool, str]:
    if phase == "runtime":
        res = run_checker(checker_path, "runtime", payload, candidate_output)
        return res.passed, res.output

    with tempfile.TemporaryDirectory(prefix="p90-e2e-chk-") as tmp:
        tmp_path = Path(tmp)
        case_file = tmp_path / "case.json"
        out_file = tmp_path / "output.txt"
        case_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        out_file.write_text(candidate_output, encoding="utf-8")
        cmd_str = checker_cmd_template.format(case=str(case_file), output=str(out_file))
        parts = shlex.split(cmd_str)
        if parts and parts[0] in {"python", "python3"}:
            parts[0] = sys.executable
        proc = subprocess.run(parts, capture_output=True, text=True, timeout=30)
        combined = (proc.stdout or "").strip()
        if proc.stderr:
            stderr = proc.stderr.strip()
            combined = f"{combined}\n{stderr}".strip() if combined else stderr
        return proc.returncode == 0, combined


def _load_code_only_solver(entry: dict[str, Any], root: Path) -> tuple[Path, Any]:
    """Load baselines/code_only/<entry_id>.py (or skill folder name) solver module."""
    skill_path = Path(entry["skill"]["path"])
    skill_folder = skill_path.parent.name
    candidates = [
        root / "baselines" / "code_only" / f"{entry['id']}.py",
        root / "baselines" / "code_only" / f"{skill_folder}.py",
    ]
    for path in candidates:
        if path.is_file():
            spec = importlib.util.spec_from_file_location(f"p90_code_only_{entry['id']}", path)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return path, mod
    raise FileNotFoundError(
        f"No pure-code baseline found for {entry['id']!r} (checked {[str(c) for c in candidates]})."
    )


def _openai_chat_with_timings(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    seed: int,
    temperature: float,
    max_tokens: int,
    top_p: float | None = None,
    top_k: int | None = None,
    think: bool = False,
    timeout: int = 180,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "seed": seed,
        "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": bool(think)},
    }
    if top_p is not None:
        payload["top_p"] = top_p
    if top_k is not None:
        payload["top_k"] = top_k

    t0 = time.perf_counter()
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    wall_ms = (time.perf_counter() - t0) * 1000.0
    msg = (raw.get("choices") or [{}])[0].get("message") or {}
    content, _ = strip_think_tags(str(msg.get("content") or ""))
    usage = raw.get("usage") or {}
    timings = raw.get("timings") or {}
    tokens_out = int(usage.get("completion_tokens") or timings.get("predicted_n") or 0)
    tokens_in = int(usage.get("prompt_tokens") or timings.get("prompt_n") or 0)
    if timings.get("predicted_per_second"):
        decode_tps = round(float(timings["predicted_per_second"]), 1)
    elif timings.get("predicted_ms") and tokens_out > 0:
        decode_tps = round(tokens_out / (float(timings["predicted_ms"]) / 1000.0), 1)
    else:
        decode_tps = round(tokens_out / (wall_ms / 1000.0), 1) if wall_ms > 0 and tokens_out > 0 else 0.0
    return {
        "content": content,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_ms": round(wall_ms, 1),
        "decode_tok_per_sec": decode_tps,
    }


def _ollama_chat_with_timings(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    seed: int,
    temperature: float,
    max_tokens: int,
    ctx: int = 8192,
    top_p: float | None = None,
    top_k: int | None = None,
    think: bool = False,
    timeout: int = 180,
) -> dict[str, Any]:
    options: dict[str, Any] = {
        "seed": seed,
        "temperature": temperature,
        "num_predict": max_tokens,
        "num_ctx": ctx,
    }
    if top_p is not None:
        options["top_p"] = top_p
    if top_k is not None:
        options["top_k"] = top_k

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": bool(think),
        "options": options,
    }
    t0 = time.perf_counter()
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    wall_ms = (time.perf_counter() - t0) * 1000.0
    msg = raw.get("message") or {}
    content, _ = strip_think_tags(str(msg.get("content") or ""))
    tokens_out = int(raw.get("eval_count") or 0)
    tokens_in = int(raw.get("prompt_eval_count") or 0)
    eval_ns = float(raw.get("eval_duration") or 0.0)
    decode_tps = round(tokens_out / (eval_ns / 1e9), 1) if eval_ns > 0 and tokens_out > 0 else 0.0
    return {
        "content": content,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_ms": round(wall_ms, 1),
        "decode_tok_per_sec": decode_tps,
    }


def _load_tool_modules(entry: dict[str, Any], root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Verify sha256 of every tools_allowed script and load its dispatch function."""
    tools_cfg = entry.get("tools_allowed") or []
    openai_tools: list[dict[str, Any]] = []
    dispatchers: dict[str, Any] = {}
    loaded_by_path: dict[str, Any] = {}

    for t in tools_cfg:
        t_path = root / t["script_path"]
        if not t_path.is_file():
            raise FileNotFoundError(f"Tool script not found: {t['script_path']}")
        if sha256_file(t_path) != t["sha256"]:
            raise ValueError(f"Tool script SHA-256 mismatch for {t['script_path']}; refusing to run.")
        if t["script_path"] not in loaded_by_path:
            spec = importlib.util.spec_from_file_location(f"p90_tool_{t_path.stem}", t_path)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                loaded_by_path[t["script_path"]] = mod
        dispatchers[t["name"]] = loaded_by_path[t["script_path"]].dispatch
        openai_tools.append(
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", t["name"]),
                    "parameters": t["json_schema"],
                },
            }
        )
    return openai_tools, dispatchers


def _run_tool_augmented_trial(
    *,
    backend_kind: str,
    endpoint: str,
    api_model: str,
    messages: list[dict[str, Any]],
    openai_tools: list[dict[str, Any]],
    dispatchers: dict[str, Any],
    case: dict[str, Any],
    seed: int,
    temperature: float,
    max_tokens: int,
    ctx: int,
    top_p: float | None,
    top_k: int | None,
    think: bool,
    max_tool_turns: int = 4,
    timeout: int = 180,
) -> dict[str, Any]:
    """Run OpenAI-style function-calling loop; any tool error returns `tool_error`."""
    conv = list(messages)
    total_in = 0
    total_out = 0
    total_lat = 0.0
    tps_list: list[float] = []
    tool_trace: list[dict[str, Any]] = []

    for turn in range(1, max_tool_turns + 1):
        call_seed = seed + (turn - 1) * 1000
        t0 = time.perf_counter()
        try:
            if backend_kind == "ollama":
                options: dict[str, Any] = {
                    "seed": call_seed,
                    "temperature": temperature,
                    "num_predict": max_tokens,
                    "num_ctx": ctx,
                }
                if top_p is not None:
                    options["top_p"] = top_p
                if top_k is not None:
                    options["top_k"] = top_k
                payload: dict[str, Any] = {
                    "model": api_model,
                    "messages": conv,
                    "tools": openai_tools,
                    "stream": False,
                    "think": bool(think),
                    "options": options,
                }
                req = urllib.request.Request(
                    f"{endpoint.rstrip('/')}/api/chat",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                wall_ms = (time.perf_counter() - t0) * 1000.0
                msg = raw.get("message") or {}
                content_raw = str(msg.get("content") or "")
                tool_calls = msg.get("tool_calls") or []
                tin = int(raw.get("prompt_eval_count") or 0)
                tout = int(raw.get("eval_count") or 0)
                eval_ns = float(raw.get("eval_duration") or 0.0)
                dtps = round(tout / (eval_ns / 1e9), 1) if eval_ns > 0 and tout > 0 else 0.0
            else:
                payload = {
                    "model": api_model,
                    "messages": conv,
                    "tools": openai_tools,
                    "tool_choice": "auto",
                    "temperature": temperature,
                    "seed": call_seed,
                    "max_tokens": max_tokens,
                    "chat_template_kwargs": {"enable_thinking": bool(think)},
                }
                if top_p is not None:
                    payload["top_p"] = top_p
                if top_k is not None:
                    payload["top_k"] = top_k
                req = urllib.request.Request(
                    f"{endpoint.rstrip('/')}/v1/chat/completions",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                wall_ms = (time.perf_counter() - t0) * 1000.0
                msg = (raw.get("choices") or [{}])[0].get("message") or {}
                content_raw = str(msg.get("content") or "")
                tool_calls = msg.get("tool_calls") or []
                usage = raw.get("usage") or {}
                timings = raw.get("timings") or {}
                tout = int(usage.get("completion_tokens") or timings.get("predicted_n") or 0)
                tin = int(usage.get("prompt_tokens") or timings.get("prompt_n") or 0)
                if timings.get("predicted_per_second"):
                    dtps = round(float(timings["predicted_per_second"]), 1)
                else:
                    dtps = round(tout / (wall_ms / 1000.0), 1) if wall_ms > 0 and tout > 0 else 0.0
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:400]
            return {
                "content": "",
                "tool_error": f"Server HTTP {exc.code}: {body}",
                "server_unsupported": True,
                "tokens_in": total_in,
                "tokens_out": total_out,
                "latency_ms": round(total_lat + (time.perf_counter() - t0) * 1000.0, 2),
                "tps_list": tps_list,
                "turns": turn,
                "tool_trace": tool_trace,
            }
        except Exception as exc:
            return {
                "content": "",
                "tool_error": f"Tool-call request error: {exc}",
                "server_unsupported": False,
                "tokens_in": total_in,
                "tokens_out": total_out,
                "latency_ms": round(total_lat + (time.perf_counter() - t0) * 1000.0, 2),
                "tps_list": tps_list,
                "turns": turn,
                "tool_trace": tool_trace,
            }

        total_in += tin
        total_out += tout
        total_lat += wall_ms
        if dtps > 0:
            tps_list.append(dtps)

        cleaned_content, _ = strip_think_tags(content_raw)
        if not tool_calls:
            return {
                "content": cleaned_content,
                "tool_error": None,
                "server_unsupported": False,
                "tokens_in": total_in,
                "tokens_out": total_out,
                "latency_ms": round(total_lat, 2),
                "tps_list": tps_list,
                "turns": turn,
                "tool_trace": tool_trace,
            }

        # Execute each tool call strictly; any malformed call, unknown tool, bad args, or exception -> tool_error
        conv.append({"role": "assistant", "content": cleaned_content or "", "tool_calls": tool_calls})
        for tc_idx, tc in enumerate(tool_calls):
            if not isinstance(tc, dict) or not isinstance(tc.get("function"), dict):
                return {
                    "content": cleaned_content,
                    "tool_error": f"Malformed tool_call object at turn {turn}: {tc!r}",
                    "server_unsupported": False,
                    "tokens_in": total_in,
                    "tokens_out": total_out,
                    "latency_ms": round(total_lat, 2),
                    "tps_list": tps_list,
                    "turns": turn,
                    "tool_trace": tool_trace,
                }
            fn = tc["function"]
            tname = str(fn.get("name") or "")
            raw_args = fn.get("arguments")
            if tname not in dispatchers:
                return {
                    "content": cleaned_content,
                    "tool_error": f"Unknown tool requested: {tname!r}",
                    "server_unsupported": False,
                    "tokens_in": total_in,
                    "tokens_out": total_out,
                    "latency_ms": round(total_lat, 2),
                    "tps_list": tps_list,
                    "turns": turn,
                    "tool_trace": tool_trace,
                }
            if isinstance(raw_args, str):
                try:
                    parsed_args = json.loads(raw_args) if raw_args.strip() else {}
                except json.JSONDecodeError as exc:
                    return {
                        "content": cleaned_content,
                        "tool_error": f"Malformed JSON args for tool {tname!r}: {exc}",
                        "server_unsupported": False,
                        "tokens_in": total_in,
                        "tokens_out": total_out,
                        "latency_ms": round(total_lat, 2),
                        "tps_list": tps_list,
                        "turns": turn,
                        "tool_trace": tool_trace,
                    }
            elif isinstance(raw_args, dict):
                parsed_args = raw_args
            else:
                return {
                    "content": cleaned_content,
                    "tool_error": f"Invalid argument type for tool {tname!r}: {type(raw_args).__name__}",
                    "server_unsupported": False,
                    "tokens_in": total_in,
                    "tokens_out": total_out,
                    "latency_ms": round(total_lat, 2),
                    "tps_list": tps_list,
                    "turns": turn,
                    "tool_trace": tool_trace,
                }

            try:
                tool_res = dispatchers[tname](tname, parsed_args, {"id": case["id"], "input": case["input"]})
            except Exception as exc:
                return {
                    "content": cleaned_content,
                    "tool_error": f"Tool {tname!r} execution error: {exc}",
                    "server_unsupported": False,
                    "tokens_in": total_in,
                    "tokens_out": total_out,
                    "latency_ms": round(total_lat, 2),
                    "tps_list": tps_list,
                    "turns": turn,
                    "tool_trace": tool_trace,
                }

            tool_trace.append({"turn": turn, "tool": tname, "args": parsed_args, "result": tool_res})
            tool_msg: dict[str, Any] = {
                "role": "tool",
                "name": tname,
                "content": json.dumps(tool_res, ensure_ascii=False),
            }
            if tc.get("id"):
                tool_msg["tool_call_id"] = tc["id"]
            else:
                tool_msg["tool_call_id"] = f"call_{turn}_{tc_idx}"
            conv.append(tool_msg)

    return {
        "content": "",
        "tool_error": f"Tool-calling loop limit exceeded ({max_tool_turns} turns without final response).",
        "server_unsupported": False,
        "tokens_in": total_in,
        "tokens_out": total_out,
        "latency_ms": round(total_lat, 2),
        "tps_list": tps_list,
        "turns": max_tool_turns,
        "tool_trace": tool_trace,
    }


def _select_trials(cases: list[dict[str, Any]], n: int, base_seed: int) -> list[tuple[dict[str, Any], int]]:
    """Produce exactly `n` (case, seed) pairs cycling over unique cases with distinct seeds."""
    if not cases:
        return []
    plan: list[tuple[dict[str, Any], int]] = []
    k = len(cases)
    for i in range(n):
        cycle = i // k
        case = cases[i % k]
        plan.append((case, base_seed + cycle))
    return plan


def run_e2e(
    entry_id: str,
    *,
    n: int = 100,
    endpoint: str | None = None,
    include_sendback: bool = False,
    pipeline: str = "code_plus_model",
    gguf_path: Path | None = None,
    engine_override: str | None = None,
    systemd_unit: str | None = None,
    server_argv_actual: list[str] | None = None,
    allow_dirty: bool = False,
    max_attempts: int = 3,
    verbose: bool = True,
    root: Path | None = None,
    save: bool = True,
) -> tuple[dict[str, Any], Path | None]:
    """Execute a cold-start end-to-end run using ONLY the catalog v2 entry."""
    if pipeline not in PIPELINES:
        raise ValueError(f"Unsupported pipeline: {pipeline!r} (expected one of {PIPELINES})")

    base = root or repo_root()
    git_sha_pre, git_dirty_pre, git_dirty_files = _git_provenance(base)
    if git_dirty_pre and not allow_dirty:
        preview = ", ".join(git_dirty_files[:8])
        more = f" (+{len(git_dirty_files) - 8} more)" if len(git_dirty_files) > 8 else ""
        raise RuntimeError(
            f"Refusing to run certification-grade e2e on a dirty git worktree ({len(git_dirty_files)} path(s): "
            f"{preview}{more}). Commit or stash changes first, or pass --allow-dirty for exploratory runs."
        )
    if git_dirty_pre and verbose:
        print(
            f"WARNING: Running e2e with --allow-dirty on a dirty git worktree ({len(git_dirty_files)} path(s)); "
            "result will be marked certification_grade=false.",
            file=sys.stderr,
        )

    entry = show_catalog_entry(entry_id, base)
    if entry.get("status") != "tested":
        raise ValueError(f"Entry {entry_id!r} has status={entry.get('status')!r}; only 'tested' entries can run e2e.")

    # 1. Verify skill & checker hashes on disk
    skill_cfg = entry["skill"]
    skill_path = base / skill_cfg["path"]
    if sha256_file(skill_path) != skill_cfg["sha256"]:
        raise ValueError(f"Skill SHA-256 mismatch for {skill_path}; refusing to run.")

    renderer_path = (base / skill_cfg["renderer_path"]) if skill_cfg.get("renderer_path") else None
    if renderer_path is not None and skill_cfg.get("renderer_sha256"):
        if sha256_file(renderer_path) != skill_cfg["renderer_sha256"]:
            raise ValueError(f"Renderer SHA-256 mismatch for {renderer_path}; refusing to run.")

    checker_cfg = entry["checker"]
    checker_path = base / checker_cfg["path"]
    if sha256_file(checker_path) != checker_cfg["sha256"]:
        raise ValueError(f"Checker SHA-256 mismatch for {checker_path}; refusing to run.")

    # 2. Resolve model/endpoint OR code_only solver
    rt = entry["runtime"]
    resolved_gguf: Path | None = None
    verified_gguf_sha: str | None = None
    backend_kind = "code_only"
    api_model = "none"
    server_build: str | None = None
    probe_info: dict[str, Any] = {}
    eff_endpoint = "local-python"
    code_only_path: Path | None = None
    code_only_sha: str | None = None
    code_only_mod: Any = None

    if pipeline == "code_only":
        code_only_path, code_only_mod = _load_code_only_solver(entry, base)
        code_only_sha = sha256_file(code_only_path)
    else:
        resolved_gguf, verified_gguf_sha = verify_gguf_hash(entry, gguf_path=gguf_path)
        eff_endpoint = endpoint or rt["endpoint_hint"]
        backend_kind, api_model, server_build, probe_info = _detect_endpoint_and_model(
            entry, eff_endpoint, engine_override=engine_override
        )

    # 3. Load instances solely via catalog entry paths
    inst_cfg = entry["instances"]
    manifest_path = base / inst_cfg["manifest_path"]
    public_cases = load_jsonl(manifest_path)

    req_inputs = entry.get("required_inputs") or []
    sendback_cases: list[dict[str, Any]] = []
    if include_sendback:
        complete_pool = [c for c in public_cases if not detect_missing_inputs(req_inputs, c["input"])]
        sb_path = base / "instances_sendback" / f"{entry_id}.jsonl"
        if sb_path.is_file():
            sendback_cases = [
                json.loads(ln)
                for ln in sb_path.read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
    else:
        complete_pool = public_cases

    sampling = rt["sampling"]
    base_seed = int(sampling.get("seed", 1))
    temperature = float(sampling.get("temperature", 0.1))
    top_p = sampling.get("top_p")
    top_k = sampling.get("top_k")
    ctx = int(rt.get("ctx", 8192))
    n_parallel = int(rt.get("n_parallel", 1))
    max_tokens = int(rt.get("max_tokens", 1024))
    think = bool(rt.get("think", False))

    trial_plan: list[tuple[dict[str, Any], int, bool]] = [
        (c, s, False) for c, s in _select_trials(complete_pool, n, base_seed)
    ]
    if include_sendback and sendback_cases:
        for idx, sc in enumerate(sendback_cases):
            trial_plan.append((sc, base_seed + idx, True))

    skill_text = _strip_frontmatter(skill_path.read_text(encoding="utf-8"))
    if include_sendback and req_inputs:
        skill_text_eff = skill_text + build_sendback_system_addendum(req_inputs)
    else:
        skill_text_eff = skill_text

    # Only claim catalog's server_args_file when the actual endpoint & engine match the catalog default
    catalog_args_file_rel = rt.get("server_args_file")
    endpoint_matches_catalog = (
        pipeline != "code_only"
        and eff_endpoint.rstrip("/") == str(rt.get("endpoint_hint") or "").rstrip("/")
        and ((rt.get("engine") == "ollama" and backend_kind == "ollama") or (rt.get("engine") == "llama.cpp" and backend_kind == "openai"))
    )
    args_file_rel: str | None = catalog_args_file_rel if endpoint_matches_catalog else None
    args_file_contents: str | None = None
    if args_file_rel and (base / args_file_rel).is_file():
        args_file_contents = (base / args_file_rel).read_text(encoding="utf-8")

    # Prefer live server /props ctx and n_parallel when reported
    live_ctx = probe_info.get("n_ctx") if isinstance(probe_info.get("n_ctx"), int) else ctx
    live_np = probe_info.get("total_slots") if isinstance(probe_info.get("total_slots"), int) else n_parallel

    # 4. Execute all trials
    start_dt = datetime.now(timezone.utc)
    t_wall0 = time.perf_counter()

    counts = {
        "pass": 0,
        "silent_wrong": 0,
        "abstain": 0,
        "format_error": 0,
        "send_back_correct": 0,
        "send_back_wrong": 0,
        "tool_error": 0,
    }
    openai_tools: list[dict[str, Any]] = []
    tool_dispatchers: dict[str, Any] = {}
    tool_calling_error: str | None = None
    if pipeline == "tool_augmented":
        openai_tools, tool_dispatchers = _load_tool_modules(entry, base)

    per_instance: list[dict[str, Any]] = []
    decode_tps_samples: list[float] = []
    total_tokens_out = 0
    seeds_used: set[int] = set()

    for t_idx, (case, seed, is_incomplete) in enumerate(trial_plan, start=1):
        seeds_used.add(seed)
        input_text = _format_case_input(case["input"])
        runtime_payload = {"id": case["id"], "input": case["input"]}

        trial_tokens_in = 0
        trial_tokens_out = 0
        trial_latency_ms = 0.0
        trial_tps: list[float] = []
        raw_reply = ""
        final_output = ""
        runtime_ok = False
        runtime_log = ""
        attempts_used = 1
        trial_tool_error: str | None = None
        trial_tool_trace: list[dict[str, Any]] = []

        if pipeline == "code_only":
            tc0 = time.perf_counter()
            raw_reply = str(code_only_mod.solve(input_text, include_sendback=include_sendback))
            trial_latency_ms = (time.perf_counter() - tc0) * 1000.0
            final_output = raw_reply
            if include_sendback:
                is_sb, _sb_p, sb_e = parse_send_back(raw_reply)
                if is_sb and not sb_e:
                    runtime_ok = True
                    runtime_log = "send_back payload emitted"
                else:
                    runtime_ok, runtime_log = _run_entry_checker(
                        checker_cfg["command"], checker_path, "runtime", runtime_payload, final_output
                    )
            else:
                runtime_ok, runtime_log = _run_entry_checker(
                    checker_cfg["command"], checker_path, "runtime", runtime_payload, final_output
                )
        elif pipeline == "tool_augmented":
            if tool_calling_error is not None:
                # Server already reported tool calling unsupported on trial 1; record honestly without spamming 99 errors
                trial_tool_error = tool_calling_error
                runtime_log = tool_calling_error
            else:
                tool_sys = (
                    f"{skill_text_eff}\n\n"
                    "You have deterministic tools available via function calling. You may call them to inspect "
                    "inputs, calculate exact math, or validate your draft. When ready, return ONLY the final "
                    "output required by the task (for conventional-commit: the final Conventional Commit message "
                    "text; for invoice-extract: the final raw JSON object)."
                )
                ta_msgs = [
                    {"role": "system", "content": tool_sys},
                    {"role": "user", "content": input_text},
                ]
                ta_res = _run_tool_augmented_trial(
                    backend_kind=backend_kind,
                    endpoint=eff_endpoint,
                    api_model=api_model,
                    messages=ta_msgs,
                    openai_tools=openai_tools,
                    dispatchers=tool_dispatchers,
                    case=case,
                    seed=seed,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    ctx=ctx,
                    top_p=top_p,
                    top_k=top_k,
                    think=think,
                )
                trial_tokens_in = ta_res["tokens_in"]
                trial_tokens_out = ta_res["tokens_out"]
                trial_latency_ms = ta_res["latency_ms"]
                trial_tps = ta_res["tps_list"]
                attempts_used = ta_res["turns"]
                trial_tool_trace = ta_res["tool_trace"]
                raw_reply = ta_res["content"]
                if ta_res["tool_error"]:
                    trial_tool_error = ta_res["tool_error"]
                    runtime_log = ta_res["tool_error"]
                    if ta_res.get("server_unsupported"):
                        tool_calling_error = ta_res["tool_error"]
                else:
                    # If renderer exists and model returned raw JSON card, accept rendered output too
                    final_output = raw_reply
                    if renderer_path is not None and raw_reply.strip().startswith("{"):
                        rendered = run_renderer(renderer_path, raw_reply, runtime_payload)
                        if rendered.passed:
                            final_output = rendered.output
                    runtime_ok, runtime_log = _run_entry_checker(
                        checker_cfg["command"], checker_path, "runtime", runtime_payload, final_output
                    )
        else:
            if pipeline == "bare":
                bare_sys = "You are a helpful assistant. Follow the user's request carefully."
                if include_sendback and req_inputs:
                    bare_sys += build_sendback_system_addendum(req_inputs)
                messages = [
                    {"role": "system", "content": bare_sys},
                    {"role": "user", "content": f"Task: {entry['job_kind']['description_one_line']}\n\n{input_text}"},
                ]
                attempts_limit = 1
                use_renderer = False
            elif pipeline == "skill":
                messages = [
                    {"role": "system", "content": skill_text_eff},
                    {"role": "user", "content": input_text},
                ]
                attempts_limit = 1
                use_renderer = False
            else:  # code_plus_model
                messages = [
                    {"role": "system", "content": skill_text_eff},
                    {"role": "user", "content": input_text},
                ]
                attempts_limit = max_attempts
                use_renderer = renderer_path is not None

            for attempt in range(1, attempts_limit + 1):
                attempts_used = attempt
                call_seed = seed + (attempt - 1) * 1000
                if backend_kind == "ollama":
                    resp = _ollama_chat_with_timings(
                        eff_endpoint,
                        api_model,
                        messages,
                        seed=call_seed,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        ctx=ctx,
                        top_p=top_p,
                        top_k=top_k,
                        think=think,
                    )
                else:
                    resp = _openai_chat_with_timings(
                        eff_endpoint,
                        api_model,
                        messages,
                        seed=call_seed,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        top_p=top_p,
                        top_k=top_k,
                        think=think,
                    )
                raw_reply = resp["content"]
                trial_tokens_in += resp["tokens_in"]
                trial_tokens_out += resp["tokens_out"]
                trial_latency_ms += resp["latency_ms"]
                if resp["decode_tok_per_sec"] > 0:
                    trial_tps.append(resp["decode_tok_per_sec"])

                if include_sendback:
                    is_sb, _sb_payload, sb_errs = parse_send_back(raw_reply)
                    if is_sb and not sb_errs:
                        final_output = raw_reply
                        runtime_ok = True
                        runtime_log = "send_back payload emitted"
                        break

                if use_renderer and renderer_path is not None:
                    rendered = run_renderer(renderer_path, raw_reply, runtime_payload)
                    if not rendered.passed:
                        final_output = raw_reply
                        runtime_ok = False
                        runtime_log = rendered.output
                    else:
                        final_output = rendered.output
                        runtime_ok, runtime_log = _run_entry_checker(
                            checker_cfg["command"], checker_path, "runtime", runtime_payload, final_output
                        )
                else:
                    final_output = raw_reply
                    runtime_ok, runtime_log = _run_entry_checker(
                        checker_cfg["command"], checker_path, "runtime", runtime_payload, final_output
                    )

                if pipeline != "code_plus_model" or runtime_ok or attempt == attempts_limit:
                    break

                messages.append({"role": "assistant", "content": raw_reply})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "The deterministic checker rejected your output:\n"
                            f"{runtime_log}\n\n"
                            "Fix every FIX line above and output ONLY the corrected final result."
                        ),
                    }
                )

        grade_ok = False
        grade_log = ""
        if trial_tool_error is not None:
            outcome = "tool_error"
            diag = [trial_tool_error]
        else:
            if not is_incomplete:
                grade_ok, grade_log = _run_entry_checker(
                    checker_cfg["command"], checker_path, "grade", case, final_output
                )

            if include_sendback:
                outcome, diag = classify_trial(
                    required_inputs=req_inputs,
                    raw_input=case["input"],
                    output_text=final_output,
                    runtime_passed=runtime_ok,
                    grade_passed=grade_ok,
                    expected_missing=case.get("expected_missing") if is_incomplete else [],
                )
            else:
                outcome, diag = classify_trial(
                    required_inputs=[],
                    raw_input=case["input"],
                    output_text=final_output,
                    runtime_passed=runtime_ok,
                    grade_passed=grade_ok,
                    expected_missing=[],
                )

        counts[outcome] += 1
        total_tokens_out += trial_tokens_out
        avg_trial_tps = round(statistics.mean(trial_tps), 1) if trial_tps else 0.0
        if avg_trial_tps > 0:
            decode_tps_samples.append(avg_trial_tps)

        per_instance.append(
            {
                "trial_index": t_idx,
                "case_id": str(case["id"]),
                "seed": seed,
                "is_incomplete": is_incomplete,
                "expected_missing": case.get("expected_missing", []) if is_incomplete else [],
                "attempts": attempts_used,
                "raw_reply": raw_reply,
                "final_output": final_output,
                "outcome_class": outcome,
                "runtime_passed": runtime_ok,
                "grade_passed": grade_ok,
                "diagnostics": diag,
                "grade_log": grade_log[:800],
                "tokens_in": trial_tokens_in,
                "tokens_out": trial_tokens_out,
                "latency_ms": round(trial_latency_ms, 2),
                "decode_tok_per_sec": avg_trial_tps,
            }
        )

        if verbose and (
            t_idx <= 3
            or t_idx % 20 == 0
            or t_idx == len(trial_plan)
            or (pipeline == "code_plus_model" and outcome not in {"pass", "send_back_correct"})
        ):
            print(
                f"  [{pipeline:15s} {t_idx:3d}/{len(trial_plan)}] case={case['id']:26s} seed={seed:2d} "
                f"class={outcome:17s} att={attempts_used} {trial_latency_ms:6.1f}ms {avg_trial_tps:5.1f} tok/s",
                flush=True,
            )

    wall_sec = round(time.perf_counter() - t_wall0, 2)
    end_dt = datetime.now(timezone.utc)
    git_sha, git_dirty, git_dirty_after = _git_provenance(base)

    # Compute BOTH per-trial AND per-unique-instance Clopper-Pearson upper bounds!
    # An instance counts as failed if ANY trial on that unique case_id failed.
    unique_failed_ids = {
        r["case_id"]
        for r in per_instance
        if r["outcome_class"] not in {"pass", "send_back_correct"}
    }
    unique_total = len({r["case_id"] for r in per_instance})
    unique_failures = len(unique_failed_ids)
    trial_success = counts["pass"] + counts["send_back_correct"]
    trial_failures = len(per_instance) - trial_success

    split_is_sealed = bool((entry.get("instances") or {}).get("sealed_count"))
    split_label = (
        "sealed held-out"
        if split_is_sealed
        else "public held-out (leaked), not sealed"
    )

    result: dict[str, Any] = {
        "schema_version": "2.0",
        "kind": "e2e",
        "entry_id": entry_id,
        "pipeline": pipeline,
        "pipeline_definition": PIPELINE_DEFINITIONS[pipeline],
        "mode": "bare" if pipeline == "bare" else ("code_only" if pipeline == "code_only" else "distilled"),
        "include_sendback": include_sendback,
        "provenance": {
            "git_sha": git_sha,
            "git_dirty": git_dirty,
            "git_dirty_files": git_dirty_files if git_dirty_pre else git_dirty_after,
            "certification_grade": not git_dirty and split_is_sealed,
            "gguf_path": str(resolved_gguf).replace(str(Path.home()), "~") if resolved_gguf else None,
            "gguf_sha256": verified_gguf_sha,
            "code_only_solution_path": str(code_only_path.relative_to(base)) if code_only_path else None,
            "code_only_solution_sha256": code_only_sha,
            "model_hf_repo": entry["model"]["hf_repo"] if pipeline != "code_only" else None,
            "model_file": entry["model"]["file"] if pipeline != "code_only" else None,
            "model_quant": entry["model"]["quant"] if pipeline != "code_only" else None,
            "model_params_b": entry["model"]["params_b"] if pipeline != "code_only" else 0.0,
            "api_model": api_model,
            "endpoint": eff_endpoint,
            "endpoint_kind": backend_kind,
            "systemd_unit": systemd_unit,
            "probe": probe_info,
            "tool_calling_error": tool_calling_error,
            "tools_allowed": [t["name"] for t in (entry.get("tools_allowed") or [])] if pipeline == "tool_augmented" else [],
            "llama_cpp_build": server_build if backend_kind == "openai" else detect_llama_cpp_build(),
            "server_build": server_build,
            "argv": list(sys.argv),
            "server_argv_actual": server_argv_actual,
            "server_args_file": args_file_rel,
            "server_args_file_contents": args_file_contents,
            "catalog_default_server_args_file": catalog_args_file_rel,
            "server_args": rt.get("server_args") if endpoint_matches_catalog else None,
            "ctx": live_ctx if pipeline != "code_only" else None,
            "n_parallel": live_np if pipeline != "code_only" else 1,
            "sampling": (
                {
                    "temperature": temperature,
                    "top_p": top_p,
                    "top_k": top_k,
                    "think": think,
                    "max_tokens": max_tokens,
                    "max_attempts": max_attempts if pipeline == "code_plus_model" else 1,
                }
                if pipeline != "code_only"
                else None
            ),
            "seeds": sorted(seeds_used),
            "gpus": _gpu_provenance(),
            "host": {
                "hostname": socket.gethostname(),
                "system": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
                "python": platform.python_version(),
            },
            "start_time_utc": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end_time_utc": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "wall_sec": wall_sec,
        },
        "trial_design": {
            "split_label": split_label,
            "requested_complete_n": n,
            "complete_trials": sum(1 for r in per_instance if not r["is_incomplete"]),
            "complete_unique_instances": len(complete_pool),
            "incomplete_trials": sum(1 for r in per_instance if r["is_incomplete"]),
            "incomplete_unique_instances": len(sendback_cases) if include_sendback else 0,
            "total_trials": len(per_instance),
            "total_unique_instances": unique_total,
        },
        "counts": counts,
        "statistics": {
            "success_count": trial_success,
            "failure_count": trial_failures,
            "total_trials": len(per_instance),
            "unique_instances": unique_total,
            "unique_instance_failures": unique_failures,
            "unique_instance_clopper_pearson_upper_95": (
                round(clopper_pearson_upper(unique_failures, unique_total, alpha=0.05), 6)
                if unique_total > 0
                else None
            ),
            "per_trial_clopper_pearson_upper_95": (
                round(clopper_pearson_upper(trial_failures, len(per_instance), alpha=0.05), 6)
                if per_instance
                else None
            ),
            "clopper_pearson_upper_95": (
                round(clopper_pearson_upper(unique_failures, unique_total, alpha=0.05), 6)
                if unique_total > 0
                else None
            ),
            "statistical_note": (
                "Headline bound is per-unique-instance (K unique cases; any trial failure marks that instance failed). "
                "Per-trial bound treats repeated seeds over the same K instances as independent and overstates confidence."
            ),
        },
        "throughput": {
            "median_decode_tok_per_sec": round(statistics.median(decode_tps_samples), 1) if decode_tps_samples else 0.0,
            "mean_decode_tok_per_sec": round(statistics.mean(decode_tps_samples), 1) if decode_tps_samples else 0.0,
            "aggregate_tok_per_sec": round(total_tokens_out / wall_sec, 1) if wall_sec > 0 else 0.0,
            "total_tokens_out": total_tokens_out,
            "wall_sec": wall_sec,
        },
        "per_instance": per_instance,
    }

    saved_path: Path | None = None
    if save:
        ts = start_dt.strftime("%Y%m%dT%H%M%SZ")
        suffix = f"-{pipeline}"
        if include_sendback:
            suffix += "-sendback"
        out_dir = base / "results" / "e2e" / entry_id
        out_dir.mkdir(parents=True, exist_ok=True)
        saved_path = out_dir / f"{ts}{suffix}.json"
        saved_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return result, saved_path
