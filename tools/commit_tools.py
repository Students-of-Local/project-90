#!/usr/bin/env python3
"""Deterministic tool functions exposed to <=3B models in the `tool_augmented` arm for conventional-commit."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker, run_renderer  # noqa: E402

DIFF_FILE_RE = re.compile(r"^diff --git a/(.+?) b/(.+?)$", re.M)
REMOVED_DEF_RE = re.compile(r"^-\s*(?:async\s+)?def\s+([a-zA-Z][a-zA-Z0-9_]*)\s*\(", re.M)
ADDED_DEF_RE = re.compile(r"^\+\s*(?:async\s+)?def\s+([a-zA-Z][a-zA-Z0-9_]*)\s*\(", re.M)
REMOVED_FLAG_RE = re.compile(r"^-[^\n]*add_argument\(\s*[\"'](--[a-z0-9-]+)[\"']", re.M)
ADDED_FLAG_RE = re.compile(r"^\+[^\n]*add_argument\(\s*[\"'](--[a-z0-9-]+)[\"']", re.M)
BUILD_FILES = {"pyproject.toml", "package.json", "requirements.txt", "Dockerfile", "Cargo.toml", "go.mod"}


def inspect_diff(args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Deterministically inspect a git diff for file paths, path-implied type, removed APIs, and cache hints."""
    diff_text = str(args.get("diff") or context.get("input") or "")
    files = [b.strip() for _a, b in DIFF_FILE_RE.findall(diff_text)]

    path_type: str | None = None
    if files:
        if all(f.endswith(".md") or f.startswith("docs/") for f in files):
            path_type = "docs"
        elif all(
            f.startswith("tests/") or "/tests/" in f or Path(f).name.startswith("test_") or "_test." in Path(f).name
            for f in files
        ):
            path_type = "test"
        elif all(f.startswith(".github/workflows/") for f in files):
            path_type = "ci"
        elif all(Path(f).name in BUILD_FILES for f in files):
            path_type = "build"

    removed_defs = {m for m in REMOVED_DEF_RE.findall(diff_text) if not m.startswith("_")}
    added_defs = {m for m in ADDED_DEF_RE.findall(diff_text) if not m.startswith("_")}
    removed_flags = set(REMOVED_FLAG_RE.findall(diff_text))
    added_flags = set(ADDED_FLAG_RE.findall(diff_text))

    dropped_api = sorted(removed_defs - added_defs) + sorted(removed_flags - added_flags)
    has_lru_cache = bool(re.search(r"^\+.*@lru_cache", diff_text, re.M))

    return {
        "files": files,
        "path_implied_type": path_type,
        "dropped_public_api_or_flags": dropped_api,
        "breaking_required": bool(dropped_api) and path_type is None,
        "adds_lru_cache": has_lru_cache,
    }


def validate_commit_card(args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Render a 5-key commit card and validate it with the Layer 1 runtime checker (zero ground-truth access)."""
    required = ("type", "scope", "subject", "breaking", "breaking_note")
    missing = [k for k in required if k not in args]
    if missing:
        raise ValueError(f"Missing required arguments for validate_commit_card: {missing}")

    card = {k: args[k] for k in required}
    runtime_payload = {"id": context.get("id", "tool"), "input": context.get("input", "")}
    renderer_path = ROOT / "skills" / "conventional-commit" / "scripts" / "render.py"
    checker_path = ROOT / "skills" / "conventional-commit" / "scripts" / "check.py"

    rendered = run_renderer(renderer_path, json.dumps(card, ensure_ascii=False), runtime_payload)
    if not rendered.passed:
        return {"valid": False, "rendered": None, "diagnostics": rendered.output}

    chk = run_checker(checker_path, "runtime", runtime_payload, rendered.output)
    return {"valid": chk.passed, "rendered": rendered.output, "diagnostics": chk.output}


TOOLS = {
    "inspect_diff": inspect_diff,
    "validate_commit_card": validate_commit_card,
}


def dispatch(tool_name: str, args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    if tool_name not in TOOLS:
        raise KeyError(f"Unknown tool: {tool_name!r}")
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    return TOOLS[tool_name](args, context)
