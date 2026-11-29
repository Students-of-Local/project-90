#!/usr/bin/env python3
"""Deterministic pure renderer: normalizes extracted SSH JSON fields into an OpenSSH Host stanza."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ("host", "hostname", "user", "port", "identity_file")
NULL_SENTINELS = {
    "",
    "none",
    "null",
    "n/a",
    "na",
    "nil",
    "unset",
    "omit",
    "omitted",
    "default",
    "-",
    "not set",
    "not specified",
    "none required",
    "not required",
    "no user",
    "no port",
    "no identity file",
}
PORT_NULL_SENTINELS = NULL_SENTINELS | {
    "standard",
    "standard default",
    "standard/default",
    "standard port",
    "default port",
}
HOST_TOKEN_RE = re.compile(r"^[A-Za-z0-9._*?-]+$")
USER_RE = re.compile(r"^[A-Za-z0-9._-]+$")
DNS_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
IPV4_OCTET_RE = re.compile(r"^(?:0|[1-9][0-9]{0,2})$")
HEX_GROUP_RE = re.compile(r"^[0-9a-f]{1,4}$")
PLACEHOLDER_RE = re.compile(r"(?:<[^>\s]+>|/path/to/|\bTODO\b|\bCHANGEME\b|BEGIN\s+OPENSSH)", re.I)
SSH_VALUE_FLAGS = {"-b", "-c", "-D", "-E", "-e", "-F", "-I", "-J", "-L", "-m", "-O", "-o", "-Q", "-R", "-S", "-W", "-w"}


def _collapse_ws(text: str) -> str:
    return " ".join(text.strip().split())


def _strip_wrappers(raw: Any) -> str:
    s = _collapse_ws(str(raw))
    for _ in range(4):
        prev = s
        s = s.strip()
        if len(s) >= 4 and s.startswith("**") and s.endswith("**"):
            s = s[2:-2].strip()
        if len(s) >= 4 and s.startswith("__") and s.endswith("__"):
            s = s[2:-2].strip()
        if len(s) >= 2 and ((s[0] == s[-1] and s[0] in ('"', "'", "`")) or (s[0] == "<" and s[-1] == ">")):
            s = s[1:-1].strip()
        if s == prev:
            break
    return s


def _strip_label_prefix(text: str, labels: tuple[str, ...]) -> str:
    ordered = sorted(labels, key=len, reverse=True)
    escaped = "|".join(re.escape(lbl) for lbl in ordered)
    pat = re.compile(rf"^(?:{escaped})\s*(?::|=|->|::)\s*", re.I)
    return pat.sub("", text).strip()


def _is_null(raw: Any) -> bool:
    if raw is None:
        return True
    if isinstance(raw, str):
        return _strip_wrappers(raw).lower() in NULL_SENTINELS
    return False


def _is_valid_ipv4(value: str) -> bool:
    parts = value.split(".")
    if len(parts) != 4:
        return False
    return all(IPV4_OCTET_RE.fullmatch(p) is not None and 0 <= int(p) <= 255 for p in parts)


def _is_valid_ipv6(value: str) -> bool:
    if not value or ":" not in value or any(ch.isspace() for ch in value):
        return False
    if value.count("::") > 1:
        return False
    if "::" in value:
        left_raw, right_raw = value.split("::", 1)
        if left_raw.startswith(":") or right_raw.endswith(":"):
            return False
        left = left_raw.split(":") if left_raw else []
        right = right_raw.split(":") if right_raw else []
        groups = left + right
        if not groups and value != "::":
            return False
        if groups and "." in groups[-1]:
            if not _is_valid_ipv4(groups[-1]):
                return False
            hex_groups = groups[:-1]
            return len(hex_groups) + 2 < 8 and all(HEX_GROUP_RE.fullmatch(g) is not None for g in hex_groups)
        return len(groups) < 8 and all(HEX_GROUP_RE.fullmatch(g) is not None for g in groups)

    groups = value.split(":")
    if "." in groups[-1]:
        if not _is_valid_ipv4(groups[-1]):
            return False
        hex_groups = groups[:-1]
        return len(hex_groups) == 6 and all(HEX_GROUP_RE.fullmatch(g) is not None for g in hex_groups)
    return len(groups) == 8 and all(HEX_GROUP_RE.fullmatch(g) is not None for g in groups)


def _is_valid_hostname(value: str) -> bool:
    if not value or len(value) > 253:
        return False
    if _is_valid_ipv4(value) or _is_valid_ipv6(value):
        return True
    labels = value.split(".")
    if any(not DNS_LABEL_RE.fullmatch(lbl) for lbl in labels):
        return False
    if all(lbl.isdigit() for lbl in labels):
        return False
    if len(labels) > 1 and labels[-1].isdigit():
        return False
    return True


def _parse_port(raw_port: Any, fixes: list[str]) -> int | None:
    if raw_port is None:
        return None
    if isinstance(raw_port, bool):
        fixes.append("FIX: `port` must be an integer between 1 and 65535 or `null`, not boolean.")
        return None
    if isinstance(raw_port, int):
        if 1 <= raw_port <= 65535:
            return raw_port
        fixes.append(f"FIX: `port` ({raw_port}) must be between 1 and 65535.")
        return None
    if isinstance(raw_port, float):
        if raw_port.is_integer() and 1 <= int(raw_port) <= 65535:
            return int(raw_port)
        fixes.append(f"FIX: `port` ({raw_port}) must be an integer between 1 and 65535.")
        return None
    if isinstance(raw_port, str):
        cleaned = _strip_wrappers(raw_port)
        cleaned = _strip_label_prefix(cleaned, ("boundary tcp port", "ssh port", "tcp port", "port"))
        cleaned = re.sub(r"^(?:port|-p)\s+", "", cleaned, flags=re.I).lstrip(":").strip()
        if cleaned.lower() in PORT_NULL_SENTINELS:
            return None
        if not re.fullmatch(r"[0-9]+", cleaned):
            fixes.append(f"FIX: `port` must be an integer between 1 and 65535 or `null`, got {raw_port!r}.")
            return None
        val = int(cleaned)
        if not (1 <= val <= 65535):
            fixes.append(f"FIX: `port` ({val}) must be between 1 and 65535.")
            return None
        return val
    fixes.append(f"FIX: `port` must be an integer or `null`, got {raw_port!r}.")
    return None


def _strip_trailing_sentence_dot(text: str) -> str:
    """Strip sentence-ending punctuation while keeping relative path endings like '/.' or '..'."""
    cleaned = text.rstrip(",;")
    if cleaned.endswith(".") and not cleaned.endswith(("/.", "..")):
        cleaned = cleaned[:-1].rstrip(",;")
    return cleaned


def _split_cli_tokens(raw_cmd: str) -> list[str]:
    return [dq or sq or bare for dq, sq, bare in re.findall(r'"([^"]*)"|\'([^\']*)\'|(\S+)', raw_cmd)]


def _parse_ssh_command_value(raw_cmd: str) -> tuple[str | None, str | None, int | None, str | None]:
    """Extract target, user, port, and identity file if raw_cmd is an ssh CLI string."""
    tokens = _split_cli_tokens(raw_cmd)
    if not tokens or tokens[0].lower() != "ssh":
        return None, None, None, None

    target: str | None = None
    cmd_user: str | None = None
    cmd_port: int | None = None
    cmd_id: str | None = None

    idx = 1
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "-p" and idx + 1 < len(tokens):
            if tokens[idx + 1].isdigit():
                p_num = int(tokens[idx + 1])
                if 1 <= p_num <= 65535:
                    cmd_port = p_num
            idx += 2
            continue
        if tok.startswith("-p") and len(tok) > 2 and tok[2:].isdigit():
            p_num = int(tok[2:])
            if 1 <= p_num <= 65535:
                cmd_port = p_num
            idx += 1
            continue
        if tok == "-i" and idx + 1 < len(tokens):
            cmd_id = tokens[idx + 1]
            idx += 2
            continue
        if tok.startswith("-i") and len(tok) > 2:
            cmd_id = tok[2:]
            idx += 1
            continue
        if tok == "-l" and idx + 1 < len(tokens):
            cmd_user = tokens[idx + 1]
            idx += 2
            continue
        if tok.startswith("-l") and len(tok) > 2:
            cmd_user = tok[2:]
            idx += 1
            continue
        if tok in SSH_VALUE_FLAGS and idx + 1 < len(tokens):
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        if target is None:
            target = tok
        idx += 1

    return target, cmd_user, cmd_port, cmd_id


def render_ssh_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.lstrip("\ufeff").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with keys: host, hostname, user, port, identity_file."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    missing = sorted(set(REQUIRED_KEYS) - set(data.keys()))
    extra = sorted(set(data.keys()) - set(REQUIRED_KEYS))
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra)}."]

    fixes: list[str] = []

    if _is_null(data["host"]) or not isinstance(data["host"], str):
        fixes.append("FIX: `host` must be a non-empty SSH alias string.")
        host_val = ""
    else:
        raw_host = _strip_wrappers(data["host"])
        raw_host = _strip_label_prefix(
            raw_host,
            ("target ssh alias", "target alias", "host alias", "ssh alias", "ssh host", "alias", "host"),
        ).rstrip(",;.:")
        raw_host = _strip_wrappers(raw_host)
        if raw_host.lower() in NULL_SENTINELS or PLACEHOLDER_RE.search(raw_host):
            fixes.append(f"FIX: `host` ({raw_host!r}) must be a concrete SSH alias, not empty or a placeholder.")
            host_val = ""
        else:
            tokens = [tok for tok in re.split(r"[\s,]+", raw_host) if tok]
            if len(tokens) >= 2 and tokens[0].lower() in ("host", "alias"):
                tokens = tokens[1:]
            if not tokens or any(not HOST_TOKEN_RE.fullmatch(tok) for tok in tokens):
                fixes.append(f"FIX: `host` contains invalid alias characters: {raw_host!r}.")
                host_val = ""
            else:
                host_val = " ".join(tokens)

    extracted_user: str | None = None
    extracted_port: int | None = None
    extracted_id: str | None = None

    if _is_null(data["hostname"]) or not isinstance(data["hostname"], str):
        fixes.append("FIX: `hostname` must be a non-empty DNS name, IPv4, or IPv6 address.")
        hostname_val = ""
    else:
        raw_hn = _strip_wrappers(data["hostname"])
        raw_hn = _strip_label_prefix(
            raw_hn,
            (
                "target hostname",
                "target host",
                "target dns",
                "ipv6 endpoint",
                "ipv4 address",
                "ipv6 address",
                "server address",
                "ip address",
                "host_name",
                "host name",
                "dns name",
                "hostname",
                "endpoint",
                "address",
                "server",
                "fqdn",
                "ipv4",
                "ipv6",
                "host",
                "dns",
                "ip",
            ),
        ).rstrip(",;.")
        raw_hn = _strip_wrappers(raw_hn)
        if re.match(r"^ssh\s+", raw_hn, re.I):
            cmd_target, cmd_user, cmd_port, cmd_id = _parse_ssh_command_value(raw_hn)
            if cmd_target is not None:
                raw_hn = cmd_target
            if cmd_user is not None:
                extracted_user = cmd_user
            if cmd_port is not None:
                extracted_port = cmd_port
            if cmd_id is not None:
                extracted_id = cmd_id
        if raw_hn.lower().startswith("ssh://"):
            raw_hn = raw_hn[6:].split("/", 1)[0]
        if "@" in raw_hn and raw_hn.count("@") == 1 and not any(ch.isspace() for ch in raw_hn):
            maybe_u, raw_hn = raw_hn.split("@", 1)
            if maybe_u:
                extracted_user = maybe_u
        if raw_hn.startswith("["):
            m_v6_port = re.fullmatch(r"\[([^\]]+)\]:(\d+)", raw_hn)
            m_v6_only = re.fullmatch(r"\[([^\]]+)\]", raw_hn)
            if m_v6_port:
                raw_hn = m_v6_port.group(1)
                p_num = int(m_v6_port.group(2))
                if 1 <= p_num <= 65535:
                    extracted_port = p_num
            elif m_v6_only:
                raw_hn = m_v6_only.group(1)
        elif raw_hn.count(":") == 1:
            host_part, port_part = raw_hn.split(":", 1)
            if port_part.isdigit() and 1 <= int(port_part) <= 65535:
                raw_hn = host_part
                extracted_port = int(port_part)
        hostname_val = raw_hn.rstrip(".").lower()
        if PLACEHOLDER_RE.search(hostname_val) or not _is_valid_hostname(hostname_val):
            fixes.append(f"FIX: `hostname` ({hostname_val!r}) is not a valid DNS hostname, IPv4, or IPv6 address.")

    user_val: str | None = None
    if not _is_null(data["user"]):
        if not isinstance(data["user"], str):
            fixes.append("FIX: `user` must be a string or `null`.")
        else:
            raw_user = _strip_wrappers(data["user"])
            raw_user = _strip_label_prefix(
                raw_user,
                (
                    "ssh username",
                    "ssh account",
                    "ssh user",
                    "login user",
                    "login name",
                    "account name",
                    "remote user",
                    "username",
                    "account",
                    "login",
                    "user",
                ),
            ).rstrip(",;.")
            raw_user = _strip_wrappers(raw_user).rstrip(".")
            if "@" in raw_user and raw_user.count("@") == 1 and not any(ch.isspace() for ch in raw_user):
                maybe_u, maybe_h = raw_user.split("@", 1)
                cleaned_h = maybe_h.strip("[]").split(":", 1)[0].rstrip(".").lower()
                if maybe_u and (cleaned_h == hostname_val or _is_valid_hostname(cleaned_h)):
                    raw_user = maybe_u
            if raw_user.lower() not in NULL_SENTINELS:
                if PLACEHOLDER_RE.search(raw_user) or not USER_RE.fullmatch(raw_user):
                    fixes.append(f"FIX: `user` ({raw_user!r}) contains invalid username characters.")
                else:
                    user_val = raw_user
    elif extracted_user is not None and USER_RE.fullmatch(extracted_user):
        user_val = extracted_user

    port_val = _parse_port(data["port"], fixes)
    if port_val is None and extracted_port is not None:
        port_val = extracted_port

    identity_val: str | None = None
    raw_id_src: Any = data["identity_file"]
    if _is_null(raw_id_src) and extracted_id is not None:
        raw_id_src = extracted_id
    if not _is_null(raw_id_src):
        if not isinstance(raw_id_src, str):
            fixes.append("FIX: `identity_file` must be a file path string or `null`.")
        else:
            raw_id = _strip_wrappers(raw_id_src)
            raw_id = _strip_label_prefix(
                raw_id,
                (
                    "private key path",
                    "identity_file",
                    "identity file",
                    "identityfile",
                    "ssh key path",
                    "private key",
                    "key file",
                    "key path",
                    "ssh key",
                    "identity",
                    "key",
                ),
            )
            raw_id = _strip_trailing_sentence_dot(raw_id)
            raw_id = re.sub(r"^-i(?:\s+|=)", "", raw_id).strip()
            raw_id = _strip_trailing_sentence_dot(_strip_wrappers(raw_id))
            if raw_id.lower() not in NULL_SENTINELS:
                if any(ord(ch) < 32 for ch in raw_id) or '"' in raw_id or PLACEHOLDER_RE.search(raw_id):
                    fixes.append(f"FIX: `identity_file` ({raw_id!r}) is invalid or contains placeholder/quote characters.")
                elif "/" not in raw_id:
                    fixes.append(f"FIX: `identity_file` ({raw_id!r}) must be a valid key file path.")
                else:
                    identity_val = raw_id

    if fixes:
        return None, fixes

    lines = [f"Host {host_val}", f"    HostName {hostname_val}"]
    if user_val is not None:
        lines.append(f"    User {user_val}")
    if port_val is not None:
        lines.append(f"    Port {port_val}")
    if identity_val is not None:
        formatted_id = f'"{identity_val}"' if any(ch.isspace() for ch in identity_val) else identity_val
        lines.append(f"    IdentityFile {formatted_id}")
    return "\n".join(lines), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()
    _ = args.case

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_ssh_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
