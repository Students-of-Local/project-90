"""Zero-dependency stdio MCP (Model Context Protocol) server for Project 90 Desk pickup & skill search.

Allows Claude Code, Codex, Antigravity, Gemini CLI, OpenClaw, and other MCP-capable agents to
search certified P90 skills and atomically claim/lease/release P90 Desk units without exposing
$P90_LEASE_TOKEN in chat context.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, TextIO

from p90.catalog import build_catalog, fetch_remote_catalog, search_catalog
from p90.desk import (
    DEFAULT_DESK_API,
    DEFAULT_TOKEN_ENV,
    ENV_VAR_RE,
    DeskError,
    claim_unit,
    lease_unit,
    list_units,
    release_lease,
)
from p90.schema import repo_root
from p90.webhook import redact

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "p90-desk", "version": "0.1.0"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "p90_desk_list",
        "description": "List open Project 90 Desk units available for agents to build.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "group": {"type": "string", "description": "Optional 2-digit SOC major group (e.g. '43')"},
                "level": {"type": "string", "description": "Optional difficulty/level filter (e.g. 'sample')"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_desk_claim",
        "description": "Atomically claim the next open P90 Desk unit using the server's $P90_LEASE_TOKEN.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "group": {"type": "string", "description": "Optional 2-digit SOC major group"},
                "level": {"type": "string", "description": "Optional level filter"},
                "auth_type": {"type": "string", "enum": ["", "github_app"], "default": ""},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_desk_lease",
        "description": "Lease a specific P90 Desk unit_id using the server's $P90_LEASE_TOKEN.",
        "inputSchema": {
            "type": "object",
            "required": ["unit_id"],
            "properties": {
                "unit_id": {"type": "string"},
                "auth_type": {"type": "string", "enum": ["", "github_app"], "default": ""},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_desk_release",
        "description": "Release an active P90 Desk lease early using the server's $P90_LEASE_TOKEN.",
        "inputSchema": {
            "type": "object",
            "required": ["lease_id"],
            "properties": {
                "lease_id": {"type": "string"},
                "auth_type": {"type": "string", "enum": ["", "github_app"], "default": ""},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_search",
        "description": "Search Project 90 canonical tasks and P90 Certified skills before building a new one.",
        "inputSchema": {
            "type": "object",
            "required": ["query"],
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 8},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "p90_run",
        "description": (
            "Run a P90 Certified skill on a real user task via the local <=3B model server and materialize "
            "verified outputs (.pptx, .svg, .html, .md, .ged, Smoothstone CAD commands). Returns structured "
            "JSON with status (ok, needs_clarification, refused, verification_failed, backend_unavailable, "
            "security_blocked), user_message, questions, fix_reasons, written_files, and next_steps so host "
            "harnesses (OMP, OpenCode, Pi, Codex) can respond cleanly to the user on any failure."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["skill", "prompt", "out_dir"],
            "properties": {
                "skill": {"type": "string", "description": "Skill id under skills/ (e.g. 'presentation-deck-studio')"},
                "prompt": {"type": "string", "description": "Natural-language task prompt with real user facts"},
                "out_dir": {"type": "string", "description": "Directory path where verified files will be written"},
                "grill": {"type": "boolean", "default": True, "description": "Check for missing facts before rendering"},
                "model": {"type": "string", "default": "LFM3-1.7B-Q4_K_M"},
                "backend": {"type": "string", "enum": ["openai", "ollama"], "default": "openai"},
                "base_url": {
                    "type": "string",
                    "description": "Local server URL (defaults to http://127.0.0.1:8090 for openai, http://127.0.0.1:11434 for ollama)",
                },
                "images": {"type": "array", "items": {"type": "string"}, "description": "Optional local image paths"},
                "max_attempts": {"type": "integer", "minimum": 1, "maximum": 8},
            },
            "additionalProperties": False,
        },
    },
]


def _tool_result(data: Any, *, is_error: bool = False, secrets: tuple[str | None, ...] = ()) -> dict[str, Any]:
    text = data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False)
    text = redact(text, *secrets, os.environ.get(DEFAULT_TOKEN_ENV))
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _missing_token_msg(token_env: str) -> str:
    if token_env == DEFAULT_TOKEN_ENV:
        return f"Missing ${DEFAULT_TOKEN_ENV} in MCP server environment."
    return "Missing configured token environment variable in MCP server environment."


def call_tool(
    name: str,
    arguments: dict[str, Any] | None,
    *,
    api_base: str = DEFAULT_DESK_API,
    token_env: str = DEFAULT_TOKEN_ENV,
) -> dict[str, Any]:
    args = arguments if isinstance(arguments, dict) else {}
    valid_env = bool(ENV_VAR_RE.fullmatch(token_env))
    active_token = (os.environ.get(token_env) or "").strip() if valid_env else ""
    active_token_or_none = active_token or None
    secrets = (active_token_or_none,)
    try:
        if name == "p90_desk_list":
            raw_limit = args.get("limit")
            limit = max(1, min(100, int(20 if raw_limit is None else raw_limit)))
            units = list_units(
                api_base,
                group=str(args.get("group") or ""),
                level=str(args.get("level") or ""),
                open_only=True,
            )[:limit]
            return _tool_result({"ok": True, "open_shown": len(units), "units": units}, secrets=secrets)
        if name == "p90_desk_claim":
            if not active_token_or_none:
                return _tool_result(_missing_token_msg(token_env), is_error=True)
            res = claim_unit(
                active_token_or_none,
                api_base=api_base,
                group=str(args.get("group") or ""),
                level=str(args.get("level") or ""),
                auth_type=str(args.get("auth_type") or ""),
            )
            return _tool_result(res, secrets=secrets)
        if name == "p90_desk_lease":
            if not active_token_or_none:
                return _tool_result(_missing_token_msg(token_env), is_error=True)
            res = lease_unit(
                str(args.get("unit_id") or ""),
                active_token_or_none,
                api_base=api_base,
                auth_type=str(args.get("auth_type") or ""),
            )
            return _tool_result(res, secrets=secrets)
        if name == "p90_desk_release":
            if not active_token_or_none:
                return _tool_result(_missing_token_msg(token_env), is_error=True)
            res = release_lease(
                str(args.get("lease_id") or ""),
                active_token_or_none,
                api_base=api_base,
                auth_type=str(args.get("auth_type") or ""),
            )
            return _tool_result(res, secrets=secrets)
        if name == "p90_search":
            query = str(args.get("query") or "").strip()
            raw_limit = args.get("limit")
            limit = max(1, min(25, int(8 if raw_limit is None else raw_limit)))
            try:
                catalog = build_catalog(repo_root())
            except FileNotFoundError:
                catalog = fetch_remote_catalog()
            hits = search_catalog(catalog, query, limit=limit)
            return _tool_result({"ok": True, "query": query, "results": hits}, secrets=secrets)
        if name == "p90_run":
            from pathlib import Path
            from p90.exec_run import DEFAULT_MODEL, default_base_url, execute_skill_run, validate_base_url

            allowed_keys = {"skill", "prompt", "out_dir", "grill", "model", "backend", "base_url", "images", "max_attempts"}
            extra_keys = set(args.keys()) - allowed_keys
            if extra_keys:
                return _tool_result(f"Unsupported p90_run argument(s): {sorted(extra_keys)}", is_error=True, secrets=secrets)
            skill_id = str(args.get("skill") or "").strip()
            prompt = str(args.get("prompt") or "")
            out_dir = str(args.get("out_dir") or "").strip()
            if not skill_id or not out_dir:
                return _tool_result("p90_run requires non-empty 'skill' and 'out_dir'.", is_error=True, secrets=secrets)
            raw_backend = str(args.get("backend") or "openai").strip().lower()
            if raw_backend not in {"openai", "ollama"}:
                return _tool_result(f"Unsupported backend: {raw_backend!r}", is_error=True, secrets=secrets)
            default_url = default_base_url(raw_backend)
            raw_base_url = args.get("base_url")
            if raw_base_url is not None and not isinstance(raw_base_url, str):
                return _tool_result("p90_run 'base_url' must be a string.", is_error=True, secrets=secrets)
            checked_url = validate_base_url(raw_base_url if raw_base_url else default_url, loopback_only=True)
            raw_images = args.get("images")
            if raw_images is not None and (not isinstance(raw_images, list) or not all(isinstance(p, str) for p in raw_images)):
                return _tool_result("p90_run 'images' must be a list of file path strings.", is_error=True, secrets=secrets)
            images = list(raw_images) if raw_images is not None else None
            raw_grill = args.get("grill", True)
            if not isinstance(raw_grill, bool):
                return _tool_result("p90_run 'grill' must be a boolean.", is_error=True, secrets=secrets)
            raw_attempts = args.get("max_attempts")
            max_attempts: int | None = None
            if raw_attempts is not None:
                if isinstance(raw_attempts, bool) or not isinstance(raw_attempts, int) or not (1 <= raw_attempts <= 8):
                    return _tool_result("p90_run 'max_attempts' must be an integer between 1 and 8.", is_error=True, secrets=secrets)
                max_attempts = raw_attempts
            outcome = execute_skill_run(
                skill_id,
                prompt,
                out_dir=Path(out_dir),
                model=str(args.get("model") or DEFAULT_MODEL),
                backend_name=raw_backend,
                base_url=checked_url,
                images=images,
                grill=raw_grill,
                max_attempts=max_attempts,
                loopback_only=True,
            )
            return _tool_result(outcome, is_error=(not outcome.get("ok")), secrets=secrets)
        return _tool_result(f"Unknown tool: {name}", is_error=True, secrets=secrets)
    except (DeskError, ValueError, TypeError, OSError, RuntimeError) as exc:
        return _tool_result(str(exc), is_error=True, secrets=secrets)


def handle_message(
    msg: dict[str, Any],
    *,
    api_base: str = DEFAULT_DESK_API,
    token_env: str = DEFAULT_TOKEN_ENV,
) -> dict[str, Any] | None:
    method = msg.get("method")
    req_id = msg.get("id")
    if method == "notifications/initialized" or (req_id is None and isinstance(method, str)):
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO},
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
        res = call_tool(str(params.get("name") or ""), params.get("arguments"), api_base=api_base, token_env=token_env)
        return {"jsonrpc": "2.0", "id": req_id, "result": res}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve_stdio(
    stdin: TextIO = sys.stdin,
    stdout: TextIO = sys.stdout,
    *,
    api_base: str = DEFAULT_DESK_API,
    token_env: str = DEFAULT_TOKEN_ENV,
) -> int:
    for line in stdin:
        text = line.strip()
        if not text:
            continue
        try:
            msg = json.loads(text)
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            if not isinstance(msg, dict):
                resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
            else:
                try:
                    resp = handle_message(msg, api_base=api_base, token_env=token_env)
                except Exception as exc:  # pragma: no cover - defensive stdio guard
                    active_tok = (os.environ.get(token_env) or "").strip() or None
                    safe_msg = redact(str(exc), active_tok, os.environ.get(DEFAULT_TOKEN_ENV))
                    resp = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": safe_msg}}
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0


def register_mcp(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("mcp", help="Run the Project 90 Desk & Search stdio MCP server")
    p.add_argument("--api-base", default=os.environ.get("P90_DESK_API") or DEFAULT_DESK_API)
    p.add_argument("--token-env", default=DEFAULT_TOKEN_ENV)
    p.set_defaults(func=lambda args: serve_stdio(api_base=args.api_base, token_env=args.token_env))
