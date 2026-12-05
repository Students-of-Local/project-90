"""Project 90 Desk client & CLI: list, claim, lease, release, prompt, and publish open units.

Enables individual coding agents (Claude Code, Codex, Antigravity, OpenClaw), GitHub App bots,
and scheduled Gemini Tasks to discover and claim open P90 units with zero third-party packages.
Tokens are always read from environment variables (default: P90_LEASE_TOKEN) and never printed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from p90.catalog import REPO_URL, SITE_URL
from p90.schema import repo_root
from p90.webhook import redact

DEFAULT_DESK_API = SITE_URL.rstrip("/") + "/api"
DEFAULT_TOKEN_ENV = "P90_LEASE_TOKEN"
DEFAULT_ADMIN_ENV = "P90_ADMIN_TOKEN"
DEFAULT_PROMPT_URL = f"{REPO_URL}/blob/main/CONTRIBUTING.md"
SAMPLE_PATH = Path("research/frame/sample.jsonl")
TIMEOUT_S = 15.0
UNIT_ID_RE = re.compile(r"^[A-Za-z0-9._:@-]{1,64}$")
LEASE_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
ENV_VAR_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
PUBLISH_BATCH = 500


class DeskError(RuntimeError):
    """Raised when a Desk API request or input validation fails."""


def _redact_text(text: str, *secrets: str | None) -> str:
    env_secrets = (
        os.environ.get(DEFAULT_TOKEN_ENV),
        os.environ.get(DEFAULT_ADMIN_ENV),
    )
    return redact(text, *secrets, *env_secrets)


def _redact_obj(obj: Any, *secrets: str | None) -> Any:
    if isinstance(obj, str):
        return _redact_text(obj, *secrets)
    if isinstance(obj, list):
        return [_redact_obj(item, *secrets) for item in obj]
    if isinstance(obj, dict):
        return {k: _redact_obj(v, *secrets) for k, v in obj.items()}
    return obj


def _error_message(status: int, body: Any, *secrets: str | None) -> str:
    raw = body.get("error") if isinstance(body, dict) and body.get("error") else f"HTTP {status}"
    return _redact_text(str(raw), *secrets)


def _validate_api_base(api_base: str) -> str:
    url = api_base.strip().rstrip("/")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise DeskError("invalid desk API URL: expected https://... (or http://localhost)")
    if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise DeskError("plain http desk API is only allowed for localhost")
    return url


def _request_json(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = TIMEOUT_S,
    secrets: tuple[str | None, ...] = (),
) -> tuple[int, Any]:
    hdrs = {"Accept": "application/json", "User-Agent": "p90-desk-cli"}
    if headers:
        hdrs.update(headers)
    data = None
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw) if raw.strip() else {}
            return resp.status, _redact_obj(parsed, *secrets)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        exc.close()
        try:
            body = json.loads(raw) if raw.strip() else {"error": f"HTTP {exc.code}"}
        except ValueError:
            body = {"error": raw.strip()[:200] or f"HTTP {exc.code}"}
        return exc.code, _redact_obj(body, *secrets)
    except (OSError, ValueError) as exc:
        raise DeskError(f"desk request failed: {_redact_text(str(exc), *secrets)}") from None


def _sample_lookup(root: Path | None) -> dict[str, dict[str, Any]]:
    try:
        base = root or repo_root()
    except FileNotFoundError:
        return {}
    path = base / SAMPLE_PATH
    if not path.is_file():
        return {}
    out: dict[str, dict[str, Any]] = {}
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        uid = f"s{idx:04d}"
        out[uid] = {
            "id": uid,
            "task_id": str(row.get("task_id", "")),
            "group": str(row.get("group", "")),
            "soc": str(row.get("soc", "")),
            "title": str(row.get("title", "")),
            "statement": str(row.get("task", "")),
        }
    return out


def _enrich_unit(unit: dict[str, Any], sample_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out = dict(unit)
    meta = sample_map.get(str(out.get("id", "")))
    if meta:
        for key in ("title", "statement", "soc"):
            if not out.get(key) and meta.get(key):
                out[key] = meta[key]
    return out


def list_units(
    api_base: str = DEFAULT_DESK_API,
    *,
    group: str = "",
    level: str = "",
    open_only: bool = False,
    root: Path | None = None,
) -> list[dict[str, Any]]:
    base = _validate_api_base(api_base)
    params = {k: v for k, v in (("group", group), ("level", level)) if v}
    url = f"{base}/desk" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    status, body = _request_json(url)
    if status != 200 or not isinstance(body, dict) or not isinstance(body.get("units"), list):
        raise DeskError(_error_message(status, body))
    sample_map = _sample_lookup(root)
    units = [_enrich_unit(u, sample_map) for u in body["units"] if isinstance(u, dict)]
    if open_only:
        units = [u for u in units if int(u.get("holders") or 0) == 0]
    return units


def lease_unit(
    unit_id: str,
    token: str,
    *,
    api_base: str = DEFAULT_DESK_API,
    auth_type: str = "",
    root: Path | None = None,
) -> dict[str, Any]:
    if not UNIT_ID_RE.fullmatch(unit_id):
        raise DeskError("invalid unit_id: must match ^[A-Za-z0-9._:@-]{1,64}$")
    if not token or not token.strip():
        raise DeskError(f"missing lease token (set ${DEFAULT_TOKEN_ENV})")
    tok = token.strip()
    base = _validate_api_base(api_base)
    payload: dict[str, Any] = {"unit_id": unit_id, "github_token": tok}
    if auth_type:
        payload["auth_type"] = auth_type
    status, body = _request_json(f"{base}/desk/lease", method="POST", payload=payload, secrets=(tok,))
    if status not in (200, 201) or not isinstance(body, dict) or not body.get("lease_id"):
        raise DeskError(_error_message(status, body, tok))
    if isinstance(body.get("unit"), dict):
        body["unit"] = _enrich_unit(body["unit"], _sample_lookup(root))
    else:
        meta = _sample_lookup(root).get(unit_id)
        if meta:
            body["unit"] = meta
    return body


def claim_unit(
    token: str,
    *,
    api_base: str = DEFAULT_DESK_API,
    group: str = "",
    level: str = "",
    auth_type: str = "",
    root: Path | None = None,
) -> dict[str, Any]:
    if not token or not token.strip():
        raise DeskError(f"missing lease token (set ${DEFAULT_TOKEN_ENV})")
    tok = token.strip()
    base = _validate_api_base(api_base)
    payload: dict[str, Any] = {"github_token": tok}
    if group:
        payload["group"] = group
    if level:
        payload["level"] = level
    if auth_type:
        payload["auth_type"] = auth_type
    status, body = _request_json(f"{base}/desk/claim", method="POST", payload=payload, secrets=(tok,))
    if status in (200, 201) and isinstance(body, dict) and body.get("lease_id"):
        if isinstance(body.get("unit"), dict):
            body["unit"] = _enrich_unit(body["unit"], _sample_lookup(root))
        return body
    err_text = str(body.get("error", "")).lower() if isinstance(body, dict) else ""
    if status == 405 or (status == 404 and "not found" in err_text):
        # Backwards-compatible fallback when talking to an older hub without /desk/claim.
        candidates = list_units(base, group=group, level=level, open_only=True, root=root)
        for cand in candidates:
            try:
                return lease_unit(str(cand["id"]), tok, api_base=base, auth_type=auth_type, root=root)
            except DeskError as err:
                if "leased by another" in str(err).lower():
                    continue
                raise
        raise DeskError("no open units available")
    raise DeskError(_error_message(status, body, tok))


def release_lease(
    lease_id: str,
    token: str,
    *,
    api_base: str = DEFAULT_DESK_API,
    auth_type: str = "",
) -> dict[str, Any]:
    if not LEASE_ID_RE.fullmatch(lease_id):
        raise DeskError("invalid lease_id: must match ^[A-Za-z0-9-]{1,64}$")
    if not token or not token.strip():
        raise DeskError(f"missing lease token (set ${DEFAULT_TOKEN_ENV})")
    tok = token.strip()
    base = _validate_api_base(api_base)
    payload: dict[str, Any] = {"lease_id": lease_id, "github_token": tok}
    if auth_type:
        payload["auth_type"] = auth_type
    status, body = _request_json(f"{base}/desk/release", method="POST", payload=payload, secrets=(tok,))
    if status != 200 or not isinstance(body, dict):
        raise DeskError(_error_message(status, body, tok))
    return body


def _require_scaffold_root(root: Path | None = None) -> Path:
    try:
        base = root or repo_root()
    except FileNotFoundError:
        raise DeskError("not inside a Project 90 checkout; clone the repo before using --scaffold") from None
    template = base / "skills" / "_template"
    if not template.is_dir():
        raise DeskError(f"missing scaffold template directory: {template}")
    return base


def scaffold_unit(unit: dict[str, Any], root: Path | None = None) -> Path:
    base = _require_scaffold_root(root)
    uid = str(unit.get("id") or "")
    if not UNIT_ID_RE.fullmatch(uid) or uid in {".", "..", "_template"} or "/" in uid or ".." in uid:
        raise DeskError("unsafe unit id for scaffold")
    dest = base / "skills" / uid
    if not dest.exists():
        try:
            shutil.copytree(base / "skills" / "_template", dest)
        except OSError as exc:
            raise DeskError(f"failed to scaffold unit directory: {exc}") from None
    return dest


def publish_sample_units(
    admin_token: str,
    *,
    api_base: str = DEFAULT_DESK_API,
    root: Path | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    if not admin_token or not admin_token.strip():
        raise DeskError(f"missing admin token (set ${DEFAULT_ADMIN_ENV})")
    tok = admin_token.strip()
    base_url = _validate_api_base(api_base)
    try:
        base_dir = root or repo_root()
    except FileNotFoundError:
        raise DeskError("not inside a Project 90 checkout; run publish from a Project 90 clone") from None
    sample_map = _sample_lookup(base_dir)
    if not sample_map:
        raise DeskError(f"sample file not found: {base_dir / SAMPLE_PATH}")
    units = [
        {
            "id": row["id"],
            "task_id": row["task_id"],
            "group": row["group"],
            "level": "sample",
            "title": row["title"],
            "statement": row["statement"],
            "soc": row["soc"],
            "prompt_url": DEFAULT_PROMPT_URL,
        }
        for row in sample_map.values()
    ]
    if limit is not None:
        units = units[: max(0, limit)]
    total = 0
    for idx in range(0, len(units), PUBLISH_BATCH):
        chunk = units[idx : idx + PUBLISH_BATCH]
        status, body = _request_json(
            f"{base_url}/desk/units",
            method="POST",
            payload={"units": chunk},
            headers={"Authorization": f"Bearer {tok}"},
            secrets=(tok,),
        )
        if status != 200 or not isinstance(body, dict):
            raise DeskError(_error_message(status, body, tok))
        total += int(body.get("upserted") or len(chunk))
    return {"ok": True, "upserted": total}


def build_prompt(client: str = "generic", *, unit_id: str | None = None, api_base: str = DEFAULT_DESK_API) -> str:
    api = _validate_api_base(api_base)
    if client == "gemini-tasks":
        pick = (
            f'POST {api}/desk/lease with {{"unit_id": "{unit_id}", "github_token": "$P90_LEASE_TOKEN"}}'
            if unit_id
            else f'POST {api}/desk/claim with {{"github_token": "$P90_LEASE_TOKEN"}}'
        )
        return (
            "Task: Pick up one open Project 90 skill unit and submit a verified PR.\n"
            f"1. Read {api}/desk/guide (or use $P90_LEASE_TOKEN, a fine-grained GitHub PAT with zero permissions).\n"
            f"2. Claim a unit: {pick}.\n"
            f"3. Clone {REPO_URL}, build skills/<unit_id>/ from the returned task statement using evals/dev.jsonl only, "
            "and put deterministic checks in scripts/check.py with negative tests.\n"
            "4. Run every check in AGENTS.md until all pass.\n"
            "5. Open a PR to Students-of-Local/project-90 with commit trailer `Lease: <lease_id>`.\n"
            "Never put $P90_LEASE_TOKEN in commits, chats, or PRs. Held-out grading runs blind after merge."
        )
    if client == "github-bot":
        return (
            f"1. Sign a GitHub App JWT (or use a bot account fine-grained PAT with zero permissions) in $P90_LEASE_TOKEN.\n"
            f"2. Claim next open unit atomically:\n"
            f"   curl -sS -X POST {api}/desk/claim -H 'Content-Type: application/json' -d @- <<EOF\n"
            '   {"github_token": "$P90_LEASE_TOKEN", "auth_type": "github_app"}\n'
            "EOF\n"
            "   The lease is issued under <app-slug>[bot] for 48 hours and returns lease_id + unit statement.\n"
            f"3. Build the skill in {REPO_URL} on evals/dev.jsonl, pass all AGENTS.md checks, and open a PR as <app-slug>[bot] "
            "ending the commit message with `Lease: <lease_id>`."
        )
    if client == "mcp":
        cfg = {
            "mcpServers": {
                "p90": {
                    "command": "python3",
                    "args": ["-m", "p90", "mcp"],
                    "env": {"PYTHONPATH": "src", "P90_LEASE_TOKEN": "<fine-grained-zero-perm-github-token>"},
                }
            }
        }
        return json.dumps(cfg, indent=2)
    # Generic CLI/agent prompt
    cmd = f"PYTHONPATH=src python3 -m p90 desk lease {unit_id}" if unit_id else "PYTHONPATH=src python3 -m p90 desk claim --scaffold"
    return (
        f"1. Put a zero-permission fine-grained GitHub PAT (or GitHub App JWT) in $P90_LEASE_TOKEN.\n"
        f"2. Run: {cmd}\n"
        f"3. Build the skill in {REPO_URL} on evals/dev.jsonl only, pass all checks in AGENTS.md, "
        "and open a PR with `Lease: <lease_id>` in the commit trailer."
    )


def _token_from_env(env_name: str) -> str:
    if not ENV_VAR_RE.fullmatch(env_name):
        raise DeskError("invalid token environment variable name (pass the env var name, not a secret)")
    tok = (os.environ.get(env_name) or "").strip()
    if not tok:
        if env_name in {DEFAULT_TOKEN_ENV, DEFAULT_ADMIN_ENV}:
            raise DeskError(f"environment variable {env_name} is not set")
        raise DeskError("configured token environment variable is not set")
    return tok


def _cmd_desk_list(args: argparse.Namespace) -> int:
    units = list_units(args.api_base, group=args.group or "", level=args.level or "", open_only=args.open_only)
    if args.limit is not None:
        units = units[: max(0, args.limit)]
    if args.json:
        print(json.dumps({"ok": True, "units": units}, indent=2, ensure_ascii=False))
        return 0
    for u in units:
        state = "leased" if int(u.get("holders") or 0) > 0 else "open"
        title = u.get("title") or u.get("task_id") or ""
        print(f"{u['id']:8s} {state:6s} group={str(u.get('group', '')):6s} {title}")
    return 0


def _cmd_desk_claim(args: argparse.Namespace) -> int:
    scaffold_root = _require_scaffold_root() if args.scaffold else None
    res = claim_unit(
        _token_from_env(args.token_env),
        api_base=args.api_base,
        group=args.group or "",
        level=args.level or "",
        auth_type=args.auth_type or "",
    )
    if args.scaffold and isinstance(res.get("unit"), dict):
        try:
            res["scaffold_dir"] = str(scaffold_unit(res["unit"], root=scaffold_root))
        except DeskError as exc:
            raise DeskError(f"leased {res['unit_id']} (Lease: {res['lease_id']}), but scaffold failed: {exc}") from None
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    unit = res.get("unit") or {}
    print(f"Leased {res['unit_id']} as {res.get('login', 'verified')} (Lease: {res['lease_id']}, expires {res['expires_utc']})")
    if unit.get("title"):
        print(f"Occupation: {unit['title']} ({unit.get('soc', '')})")
    if unit.get("statement"):
        print(f"Task: {unit['statement']}")
    if res.get("scaffold_dir"):
        print(f"Scaffold: {res['scaffold_dir']}")
    return 0


def _cmd_desk_lease(args: argparse.Namespace) -> int:
    scaffold_root = _require_scaffold_root() if args.scaffold else None
    res = lease_unit(args.unit_id, _token_from_env(args.token_env), api_base=args.api_base, auth_type=args.auth_type or "")
    if args.scaffold and isinstance(res.get("unit"), dict):
        try:
            res["scaffold_dir"] = str(scaffold_unit(res["unit"], root=scaffold_root))
        except DeskError as exc:
            raise DeskError(f"leased {res['unit_id']} (Lease: {res['lease_id']}), but scaffold failed: {exc}") from None
    print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"Lease: {res['lease_id']} ({res['unit_id']}, expires {res['expires_utc']})")
    return 0


def _cmd_desk_release(args: argparse.Namespace) -> int:
    res = release_lease(args.lease_id, _token_from_env(args.token_env), api_base=args.api_base, auth_type=args.auth_type or "")
    print(json.dumps(res, indent=2, ensure_ascii=False) if args.json else f"Released {args.lease_id}: {res.get('released')}")
    return 0


def _cmd_desk_prompt(args: argparse.Namespace) -> int:
    print(build_prompt(args.client, unit_id=args.unit_id, api_base=args.api_base))
    return 0


def _cmd_desk_publish(args: argparse.Namespace) -> int:
    res = publish_sample_units(_token_from_env(args.admin_env), api_base=args.api_base, limit=args.limit)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def _wrap(fn):
    def runner(args: argparse.Namespace) -> int:
        extra_secrets = tuple(
            os.environ.get(name)
            for name in (getattr(args, "token_env", None), getattr(args, "admin_env", None))
            if isinstance(name, str) and name
        )
        try:
            return int(fn(args))
        except DeskError as exc:
            print(f"p90 desk: {_redact_text(str(exc), *extra_secrets)}", file=sys.stderr)
            return 1

    return runner


def register_desk(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("desk", help="List, claim, lease, release, or publish Project 90 Desk tasks")
    p.add_argument("--api-base", default=os.environ.get("P90_DESK_API") or DEFAULT_DESK_API)
    sub = p.add_subparsers(dest="desk_cmd", required=True)

    p_ls = sub.add_parser("list", help="List units on the public P90 Desk")
    p_ls.add_argument("--group", default="")
    p_ls.add_argument("--level", default="")
    p_ls.add_argument("--open-only", action="store_true")
    p_ls.add_argument("--limit", type=int, default=20)
    p_ls.add_argument("--json", action="store_true")
    p_ls.set_defaults(func=_wrap(_cmd_desk_list))

    p_cl = sub.add_parser("claim", help="Atomically claim the next open unit using $P90_LEASE_TOKEN")
    p_cl.add_argument("--group", default="")
    p_cl.add_argument("--level", default="")
    p_cl.add_argument("--token-env", default=DEFAULT_TOKEN_ENV)
    p_cl.add_argument("--auth-type", default="", choices=["", "github_app"])
    p_cl.add_argument("--scaffold", action="store_true", help="Copy skills/_template to skills/<unit_id>")
    p_cl.add_argument("--json", action="store_true")
    p_cl.set_defaults(func=_wrap(_cmd_desk_claim))

    p_le = sub.add_parser("lease", help="Lease a specific unit by id using $P90_LEASE_TOKEN")
    p_le.add_argument("unit_id")
    p_le.add_argument("--token-env", default=DEFAULT_TOKEN_ENV)
    p_le.add_argument("--auth-type", default="", choices=["", "github_app"])
    p_le.add_argument("--scaffold", action="store_true")
    p_le.add_argument("--json", action="store_true")
    p_le.set_defaults(func=_wrap(_cmd_desk_lease))

    p_re = sub.add_parser("release", help="Release an active lease early using $P90_LEASE_TOKEN")
    p_re.add_argument("lease_id")
    p_re.add_argument("--token-env", default=DEFAULT_TOKEN_ENV)
    p_re.add_argument("--auth-type", default="", choices=["", "github_app"])
    p_re.add_argument("--json", action="store_true")
    p_re.set_defaults(func=_wrap(_cmd_desk_release))

    p_pr = sub.add_parser("prompt", help="Print a pickup prompt or config for an agent, bot, MCP client, or Gemini Tasks")
    p_pr.add_argument("unit_id", nargs="?", default=None)
    p_pr.add_argument("--client", default="generic", choices=["generic", "gemini-tasks", "github-bot", "mcp"])
    p_pr.set_defaults(func=_wrap(_cmd_desk_prompt))

    p_pub = sub.add_parser("publish", help="Owner only: publish sample.jsonl tasks with statements to /desk/units")
    p_pub.add_argument("--admin-env", default=DEFAULT_ADMIN_ENV)
    p_pub.add_argument("--limit", type=int, default=None)
    p_pub.set_defaults(func=_wrap(_cmd_desk_publish))
