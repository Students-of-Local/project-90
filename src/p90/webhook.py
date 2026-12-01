"""Live in-progress telemetry for Project 90 agents.

Events go to the site's agent webhook so the live board shows work before it merges.
Emitting never fails an eval or certify run: an unconfigured, misconfigured or offline
hub returns ``{"sent": False, ...}`` instead of raising (unless ``strict=True``).
"""
from __future__ import annotations

import functools
import http.client
import json
import os
import re
import socket
import stat
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from p90.catalog import SITE_URL

DEFAULT_WEBHOOK_URL = SITE_URL.rstrip("/") + "/api/webhook/agent"
DEFAULT_CONFIG_PATH = Path.home() / ".config" / "p90" / "agent-webhook.json"
USER_AGENT = "project-90-cli/1.0"
_BEARER_RE = re.compile(r"^[\x21-\x7e]+$")
GITHUB_HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")
CONTRIBUTOR_TOKEN_PREFIX = "p90c_"
DEFAULT_INVITE_DIR = DEFAULT_CONFIG_PATH.parent / "invites"

VALID_STAGES = frozenset(
    {
        "joined",
        "claimed",
        "queued",
        "grouping",
        "authoring",
        "purifying",
        "scanning",
        "dev_eval",
        "debugging",
        "heldout_eval",
        "certified",
        "pr_open",
        "reviewing",
        "merged",
        "blocked",
        "failed",
    }
)

_ALLOWED_PAYLOAD_KEYS = (
    "agent_id",
    "agent_name",
    "model",
    "student_model",
    "wave",
    "group_id",
    "skill_id",
    "stage",
    "status",
    "passed",
    "total",
    "failures",
    "fulfills_count",
    "pr_url",
    "note",
    "contributor_handle",
    "contributor_name",
)


def validate_webhook_url(url: str) -> str:
    """Return the URL if it is https://, or http:// on loopback for local tests; else raise ValueError."""
    cleaned = str(url or "").strip()
    if not cleaned:
        raise ValueError("Webhook URL must not be empty.")
    parsed = urllib.parse.urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme == "https" and host:
        return cleaned
    if scheme == "http" and host in {"127.0.0.1", "localhost", "::1"}:
        return cleaned
    raise ValueError(f"Webhook URL must use https:// (http:// only for loopback), got {cleaned!r}.")


def check_config_permissions(path: Path) -> list[str]:
    """Return errors when the config is a symlink, missing, or readable by group or others."""
    if path.is_symlink():
        return [f"Webhook config must not be a symlink: {path}"]
    if not path.exists():
        return [f"Webhook config does not exist: {path}"]
    if os.name == "posix":
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            return [f"Webhook config {path} has mode {oct(mode)}; expected 0o600."]
    return []


def _checked_bearer(value: str, source: str) -> str:
    """Return the bearer value if it is printable ASCII with no spaces; the error never echoes it."""
    if not _BEARER_RE.fullmatch(value):
        raise ValueError(f"Webhook token from {source} must be printable ASCII with no spaces or newlines.")
    return value


def resolve_config_path(config_path: Path | None = None) -> Path:
    if config_path is not None:
        return Path(config_path).expanduser()
    env_cfg = (os.environ.get("P90_WEBHOOK_CONFIG") or "").strip()
    if env_cfg:
        return Path(env_cfg).expanduser()
    return DEFAULT_CONFIG_PATH


def load_webhook_config(config_path: Path | None = None) -> dict[str, Any] | None:
    """Load url and token from P90_WEBHOOK_TOKEN/P90_WEBHOOK_URL, else a 0600 JSON file. None if unset."""
    env_tok = (os.environ.get("P90_WEBHOOK_TOKEN") or "").strip()
    if env_tok:
        env_url = (os.environ.get("P90_WEBHOOK_URL") or "").strip()
        return {
            "url": validate_webhook_url(env_url or DEFAULT_WEBHOOK_URL),
            "token": _checked_bearer(env_tok, "P90_WEBHOOK_TOKEN"),
            "handle": (os.environ.get("P90_HANDLE") or "").strip() or None,
            "display_name": None,
            "teacher_model": (os.environ.get("P90_TEACHER_MODEL") or "").strip() or None,
        }

    target = resolve_config_path(config_path)
    if not target.exists() and not target.is_symlink():
        return None
    perm_errors = check_config_permissions(target)
    if perm_errors:
        raise ValueError("; ".join(perm_errors))
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Webhook config must be a JSON object: {target}")
    token = str(data.get("token") or "").strip()
    if not token:
        raise ValueError(f"Webhook config missing non-empty 'token': {target}")
    return {
        "url": validate_webhook_url(str(data.get("url") or DEFAULT_WEBHOOK_URL)),
        "token": _checked_bearer(token, str(target)),
        "handle": data.get("handle"),
        "display_name": data.get("display_name"),
        "teacher_model": data.get("teacher_model"),
    }


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: the hub URL was validated, a redirect target was not."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


_OPENER = urllib.request.build_opener(_RefuseRedirects)


def _shutdown(sock: socket.socket) -> None:
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:  # already closed: the exchange finished in time
        pass


class _Deadline:
    """Shut the socket down once the exchange passes its total deadline.

    A per-read timeout alone lets a hub that sends one byte at a time hold a send forever.
    """

    def __init__(self, *args: Any, total: float, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._ends = time.monotonic() + total

    def connect(self) -> None:
        super().connect()
        left = self._ends - time.monotonic()
        if left <= 0:
            self.close()
            raise TimeoutError("webhook deadline passed while connecting")
        timer = threading.Timer(left, _shutdown, (self.sock,))
        timer.daemon = True
        timer.start()


class _DeadlineHTTP(_Deadline, http.client.HTTPConnection):
    pass


class _DeadlineHTTPS(_Deadline, http.client.HTTPSConnection):
    pass


class _DeadlineHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, total: float) -> None:
        super().__init__()
        self.total = total

    def http_open(self, req):  # noqa: ANN001, ANN201
        return self.do_open(functools.partial(_DeadlineHTTP, total=self.total), req)


class _DeadlineHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, total: float) -> None:
        super().__init__()
        self.total = total

    def https_open(self, req):  # noqa: ANN001, ANN201
        return self.do_open(functools.partial(_DeadlineHTTPS, total=self.total), req, context=self._context)


def _post_json(
    url: str, token: str, payload: dict[str, Any] | None, timeout: float, deadline: float | None = None,
    *, method: str = "POST",
) -> dict[str, Any]:
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        url,
        data=None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method=method,
    )
    req.add_unredirected_header("Authorization", f"Bearer {token}")
    opener = _OPENER if deadline is None else urllib.request.build_opener(
        _RefuseRedirects, _DeadlineHTTPHandler(deadline), _DeadlineHTTPSHandler(deadline),
    )
    with opener.open(req, timeout=timeout if deadline is None else min(timeout, deadline)) as resp:
        raw = resp.read().decode("utf-8", errors="replace").strip()
    if not raw:
        return {"ok": True}
    parsed = json.loads(raw)
    return parsed if isinstance(parsed, dict) else {"ok": True}


# Every way a send can fail without a bug in this module: socket and TLS errors, bad URLs,
# HTTP protocol errors (bad status line, truncated body) and malformed or deeply nested JSON.
_SEND_ERRORS = (OSError, ValueError, RecursionError, http.client.HTTPException)
# Absolute local paths (POSIX or Windows) in a note are cut to their last component.
_LOCAL_PATH_RE = re.compile(r"(?:[A-Za-z]:)?(?:[\\/][^\\/\s:'\"]+)+[\\/]([^\\/\s:'\"]+)")


def scrub_local_paths(text: str) -> str:
    """Replace absolute local paths with their final component so notes never publish them."""
    return _LOCAL_PATH_RE.sub(r"\1", text)


def _format_http_error(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        detail = ""
        try:
            parsed = json.loads(exc.read().decode("utf-8", errors="replace") or "null")
        except (OSError, ValueError, RecursionError, http.client.HTTPException):
            parsed = None
        finally:
            exc.close()
        if isinstance(parsed, dict) and parsed.get("error"):
            detail = f" ({parsed['error']})"
        return f"HTTP {exc.code} {exc.reason}{detail}"
    if isinstance(exc, urllib.error.URLError):
        return f"URL error: {exc.reason}"
    return type(exc).__name__


def sanitize_payload(payload: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """Keep only known keys, force a valid stage, and fill contributor fields from config."""
    out = {key: payload[key] for key in _ALLOWED_PAYLOAD_KEYS if payload.get(key) not in (None, "")}
    stage = str(out.get("stage") or "authoring").strip().lower()
    out["stage"] = stage if stage in VALID_STAGES else "authoring"
    if isinstance(out.get("note"), str):
        out["note"] = scrub_local_paths(out["note"])
    if "contributor_handle" not in out and cfg.get("handle"):
        out["contributor_handle"] = cfg["handle"]
    if "contributor_name" not in out and cfg.get("display_name"):
        out["contributor_name"] = cfg["display_name"]
    if "model" not in out and cfg.get("teacher_model"):
        out["model"] = cfg["teacher_model"]
    return out


def emit_webhook_event(
    payload: dict[str, Any],
    *,
    config_path: Path | None = None,
    timeout: float = 8,
    strict: bool = False,
    deadline: float | None = None,
) -> dict[str, Any]:
    """Post one telemetry event. Returns a result dict; raises only when strict=True.

    `deadline` bounds the whole send in seconds; `timeout` alone bounds each socket wait.
    """
    try:
        cfg = load_webhook_config(config_path)
    except (OSError, ValueError) as exc:
        if strict:
            raise
        return {"sent": False, "reason": "invalid_config", "error": str(exc)}
    if cfg is None:
        return {"sent": False, "reason": "unconfigured"}

    body = sanitize_payload(payload, cfg)
    try:
        res = _post_json(cfg["url"], cfg["token"], body, timeout, deadline)
    except _SEND_ERRORS as exc:
        err = _format_http_error(exc)
        if strict:
            raise RuntimeError(f"Webhook emit failed: {err}") from exc
        return {"sent": False, "reason": "request_failed", "error": err, "url": cfg["url"]}
    return {
        "sent": True,
        "ok": bool(res.get("ok", True)),
        "revision": res.get("revision"),
        "stage": body["stage"],
        "url": cfg["url"],
    }


def redact(text: str, *secret_values: str | None) -> str:
    """Replace every non-empty secret value in text with [redacted]."""
    for value in secret_values:
        if value:
            text = text.replace(value, "[redacted]")
    return text


def check_secret_path(path: Path) -> Path:
    """Return the expanded path; raise ValueError if it is a symlink or sits inside a git repository."""
    target = Path(path).expanduser()
    if target.is_symlink():
        raise ValueError(f"Refusing to write a token through a symlink: {target}")
    for ancestor in target.resolve().parents:
        if (ancestor / ".git").exists():
            raise ValueError(f"Refusing to write a token inside the git repository at {ancestor}.")
    return target


def _make_private_dirs(directory: Path) -> None:
    """Create each missing directory down to `directory` at 0700; directories that already exist keep their mode.

    `mkdir(parents=True, mode=0o700)` applies the mode only to the last directory, so walk the chain.
    """
    missing: list[Path] = []
    cur = directory
    while not cur.exists():
        missing.append(cur)
        cur = cur.parent
    for d in reversed(missing):
        try:
            d.mkdir(mode=0o700)
        except FileExistsError:
            continue
        os.chmod(d, 0o700)


def write_secret_file(path: Path, text: str) -> Path:
    """Atomically write text to a 0600 file outside any git repository; new parent dirs get 0700."""
    target = check_secret_path(path)
    _make_private_dirs(target.parent)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return target


def check_handle(handle: str) -> str:
    clean = str(handle or "").strip()
    if not GITHUB_HANDLE_RE.fullmatch(clean):
        raise ValueError(f"Invalid GitHub handle {clean!r}: use 1 to 39 letters, digits or single hyphens.")
    return clean


def send_join_heartbeat(url: str, token: str, handle: str, display_name: str | None, timeout: int = 8) -> dict[str, Any]:
    """Post a 'joined' event with a token held only in memory; never raises on a send failure."""
    cfg = {"handle": handle, "display_name": display_name or handle}
    body = sanitize_payload({"stage": "joined", "status": "working", "note": f"@{handle} joined Project 90"}, cfg)
    try:
        res = _post_json(validate_webhook_url(url), _checked_bearer(token, "the join token input"), body, timeout)
    except _SEND_ERRORS as exc:
        return {"sent": False, "error": redact(_format_http_error(exc), token)}
    return {"sent": True, "revision": res.get("revision")}


def save_contributor_config(path: Path, url: str, token: str, handle: str, display_name: str | None) -> Path:
    data = {"url": validate_webhook_url(url), "token": token, "handle": handle, "display_name": display_name or handle}
    return write_secret_file(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def admin_contributors_url(webhook_url: str) -> str:
    """Map https://host/<prefix>/api/webhook/agent to https://host/<prefix>/api/admin/contributors."""
    parsed = urllib.parse.urlsplit(validate_webhook_url(webhook_url))
    path = parsed.path.rstrip("/")
    if not path.endswith("/api/webhook/agent"):
        raise ValueError("Webhook URL must end in /api/webhook/agent to derive the admin endpoint.")
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, path[: -len("/webhook/agent")] + "/admin/contributors", "", ""))


def _owner_config(config_path: Path | None) -> dict[str, Any]:
    """Return the owner config; raise PermissionError, before any network call, when there is none."""
    cfg = load_webhook_config(config_path)
    if cfg is None:
        raise PermissionError("No owner token configured: set P90_WEBHOOK_TOKEN or write the owner config file.")
    if cfg["token"].startswith(CONTRIBUTOR_TOKEN_PREFIX):
        raise PermissionError("The configured token is a contributor token; invite and revoke need the owner token.")
    return cfg


def invite_contributor(
    handle: str, *, display_name: str | None = None, config_path: Path | None = None, token_out: Path | None = None, timeout: int = 10,
) -> dict[str, Any]:
    """Mint a contributor token with the owner token and save it to a 0600 file; the token is never returned."""
    clean = check_handle(handle)
    cfg = _owner_config(config_path)
    out_path = check_secret_path(token_out or DEFAULT_INVITE_DIR / f"{clean}.token")
    body = {"handle": clean, "display_name": (display_name or clean).strip()}
    try:
        res = _post_json(admin_contributors_url(cfg["url"]), cfg["token"], body, timeout)
    except _SEND_ERRORS as exc:
        raise RuntimeError(f"Invite failed: {redact(_format_http_error(exc), cfg['token'])}") from None
    minted = res.get("token")
    if not isinstance(minted, str) or not _BEARER_RE.fullmatch(minted):
        raise RuntimeError("Invite failed: the hub response carried no usable contributor token; nothing was saved.")
    saved = write_secret_file(out_path, minted + "\n")
    return {"handle": clean, "token_file": str(saved)}


def revoke_contributor(handle: str, *, config_path: Path | None = None, timeout: int = 10) -> dict[str, Any]:
    """Revoke a contributor token with the owner token."""
    clean = check_handle(handle)
    cfg = _owner_config(config_path)
    url = f"{admin_contributors_url(cfg['url'])}/{urllib.parse.quote(clean)}"
    try:
        res = _post_json(url, cfg["token"], None, timeout, method="DELETE")
    except _SEND_ERRORS as exc:
        raise RuntimeError(f"Revoke failed: {redact(_format_http_error(exc), cfg['token'])}") from None
    when = res.get("revoked_utc")
    # Hub fields reach the terminal and --json; never let one carry the owner token.
    return {"handle": clean, "revoked": True, "revoked_utc": None if when is None else redact(str(when), cfg["token"])}
