#!/usr/bin/env python3
"""Readiness probe for pairing LFM3-1.7B with Liquid d1-2B Omni under the Project 90 toaster cap.

It inspects a local Liquid model directory, checks the decision server named by
P90_DECISION_BASE_URL, the Ollama student server, and the llama-server binary, then
prints the exact startup and `p90 eval --mode hybrid` commands. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.decision import (
    DECISION_MODELS,
    DECISION_URL_ENV,
    DecisionError,
    probe as probe_decision,
)  # noqa: E402

DECISION_ID = "d1-2B"
MODEL_FILES = ("d1-2B-Q4_K_M.gguf", "mmproj-d1-2B-Q8_0.gguf")
DEFAULT_MODELS_DIR = "~/models/liquid"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_LLAMA_URL = "http://127.0.0.1:8092"
DEFAULT_PORT = 8092
STUDENT_MARKER = "LFM3-1.7B"
GB = 1024**3


def inspect_models(models_dir: str | Path) -> dict[str, Any]:
    """File presence and sizes for the d1-2B weights and multimodal projector."""
    directory = Path(str(models_dir)).expanduser()
    info = DECISION_MODELS[DECISION_ID]
    files = []
    total = 0
    for name in MODEL_FILES:
        path = directory / name
        size = path.stat().st_size if path.is_file() else 0
        total += size
        files.append({"name": name, "present": path.is_file(), "bytes": size})
    return {
        "dir": str(directory),
        "files": files,
        "complete": all(item["present"] for item in files),
        "total_gb": round(total / GB, 3),
        "parameter_count_b": info["parameter_count_b"],
        "disk_size_gb": info["disk_size_gb"],
        "cap_ok": info["parameter_count_b"] <= 3.0,
    }


def _get(url: str, timeout: float) -> tuple[bool, str, dict | None]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return False, str(getattr(exc, "reason", exc)), None
    try:
        return True, "ok", json.loads(body)
    except ValueError:
        return True, "ok", None


def check_decision(base_url: str | None, timeout: float = 10.0) -> dict[str, Any]:
    """True when the decision server answers one trivial /v1/systemone question."""
    if not base_url:
        return {
            "configured": False,
            "reachable": False,
            "url": None,
            "error": f"{DECISION_URL_ENV} is unset",
        }
    try:
        probe_decision(base_url, timeout=timeout)
    except DecisionError as exc:
        return {
            "configured": True,
            "reachable": False,
            "url": base_url,
            "error": str(exc),
        }
    return {"configured": True, "reachable": True, "url": base_url, "error": None}


def check_ollama(base_url: str, timeout: float = 3.0) -> dict[str, Any]:
    """True when Ollama answers /api/tags; reports whether the LFM3-1.7B student is pulled."""
    ok, detail, body = _get(base_url.rstrip("/") + "/api/tags", timeout)
    names = []
    if isinstance(body, dict):
        names = [
            item.get("name", "")
            for item in body.get("models", [])
            if isinstance(item, dict)
        ]
    return {
        "url": base_url,
        "reachable": ok,
        "error": None if ok else detail,
        "student_present": any(
            STUDENT_MARKER.lower() in name.lower() for name in names
        ),
        "models": names,
    }


def check_llama_server(base_url: str, timeout: float = 3.0) -> dict[str, Any]:
    """True when a llama-server is answering /health."""
    ok, detail, body = _get(base_url.rstrip("/") + "/health", timeout)
    return {
        "url": base_url,
        "reachable": ok,
        "error": None if ok else detail,
        "body": body,
    }


def find_tools() -> dict[str, str | None]:
    return {
        "llama_server": shutil.which("llama-server"),
        "llama_cli": shutil.which("llama-cli"),
        "ollama": shutil.which("ollama"),
    }


def startup_commands(
    models_dir: str, port: int = DEFAULT_PORT, decision_url: str | None = None
) -> list[str]:
    """The exact shell lines that serve d1-2B Omni and point P90 at it."""
    directory = str(Path(models_dir).expanduser())
    lines = [
        f"llama-server -m {directory}/{MODEL_FILES[0]} --mmproj {directory}/{MODEL_FILES[1]} "
        f"-b 8192 -ub 8192 --cache-ram 0 --host 127.0.0.1 --port {port}",
    ]
    if decision_url:
        lines.append(f"export {DECISION_URL_ENV}={decision_url}")
    else:
        lines.append(f"export {DECISION_URL_ENV}=http://127.0.0.1:{port}")
    return lines


def eval_command(
    skill_id: str = "omni-filter-triage", split: str = "dev", seeds: int = 1
) -> str:
    return (
        "PYTHONPATH=src python3 -m p90 eval "
        f"{skill_id} --mode hybrid --split {split} --seeds {seeds} "
        f'--decision-url "${{{DECISION_URL_ENV}:-http://127.0.0.1:{DEFAULT_PORT}}}"'
    )


def build_report(
    models_dir: str,
    decision_url: str | None,
    ollama_url: str,
    llama_url: str,
    timeout: float,
    offline: bool,
) -> dict[str, Any]:
    models = inspect_models(models_dir)
    tools = find_tools()
    if offline:
        decision = {
            "configured": bool(decision_url),
            "reachable": False,
            "url": decision_url,
            "error": "skipped (--offline)",
        }
        ollama = {
            "url": ollama_url,
            "reachable": False,
            "error": "skipped (--offline)",
            "student_present": False,
            "models": [],
        }
        llama = {
            "url": llama_url,
            "reachable": False,
            "error": "skipped (--offline)",
            "body": None,
        }
    else:
        decision = check_decision(decision_url, timeout)
        ollama = check_ollama(ollama_url, timeout)
        llama = check_llama_server(llama_url, timeout)
    return {
        "decision_model": DECISION_ID,
        "models": models,
        "tools": tools,
        "decision": decision,
        "ollama": ollama,
        "llama_server": llama,
        "startup": startup_commands(models_dir, DEFAULT_PORT, decision_url),
        "eval": eval_command(),
        "cap": {
            "student_b": 1.7,
            "decision_b": models["parameter_count_b"],
            "limit_b": 3.0,
            "ok": models["cap_ok"],
        },
    }


def render_report(report: dict[str, Any]) -> str:
    models = report["models"]
    decision = report["decision"]
    ollama = report["ollama"]
    llama = report["llama_server"]
    tools = report["tools"]
    lines = [
        "Liquid d1-2B Omni readiness for LFM3-1.7B hybrid eval",
        "",
        f"models dir: {models['dir']}",
    ]
    for item in models["files"]:
        state = "present" if item["present"] else "MISSING"
        lines.append(f"  {item['name']}: {state} ({item['bytes'] / GB:.2f} GB)")
    lines.extend(
        [
            f"  parameters: {models['parameter_count_b']}B (cap 3.0B, {'ok' if models['cap_ok'] else 'FAIL'})",
            f"  quantized disk: {models['disk_size_gb']} GB decision model, {models['total_gb']} GB these files",
            "",
            f"decision server: {decision['url'] or 'unset'} -> "
            + (
                "reachable"
                if decision["reachable"]
                else f"not ready ({decision['error']})"
            ),
            f"ollama: {ollama['url']} -> "
            + (
                f"reachable, student present={ollama['student_present']}"
                if ollama["reachable"]
                else f"not ready ({ollama['error']})"
            ),
            f"llama-server: {llama['url']} -> "
            + (
                "reachable" if llama["reachable"] else f"not running ({llama['error']})"
            ),
            f"tools: llama-server={tools['llama_server'] or 'MISSING'} llama-cli={tools['llama_cli'] or 'MISSING'}",
            "",
            "Startup:",
            *[f"  {line}" for line in report["startup"]],
            "",
            "Hybrid eval:",
            f"  {report['eval']}",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-dir", default=DEFAULT_MODELS_DIR)
    parser.add_argument(
        "--decision-url", default=os.environ.get(DECISION_URL_ENV) or None
    )
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA_URL)
    parser.add_argument("--llama-url", default=DEFAULT_LLAMA_URL)
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument(
        "--offline", action="store_true", help="Skip all network checks"
    )
    parser.add_argument(
        "--require-server",
        action="store_true",
        help="Fail unless the decision server answers",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = build_report(
        args.models_dir,
        args.decision_url,
        args.ollama_url,
        args.llama_url,
        args.timeout,
        args.offline,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(render_report(report))

    if not report["models"]["complete"] or not report["models"]["cap_ok"]:
        return 1
    if args.require_server and not report["decision"]["reachable"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
