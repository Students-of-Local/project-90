#!/usr/bin/env python3
"""Deterministic renderer for the 12-standard web/packaging/observability/financial/healthcare/IDNA suite.

Accepts verbatim plain-text envelope:
    TASK: <task_id>
    BEGIN_DOC
    <raw artifact lines>
    END_DOC
and outputs one canonical compact JSON object per official standard rules.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TASKS = (
    "std-robots-txt-rfc9309-eval",
    "std-security-txt-rfc9116-lint",
    "std-sip-uri-rfc3261-parse",
    "std-purl-package-url-parse",
    "std-pep440-version-sort",
    "std-prometheus-openmetrics-lint",
    "std-sedol-check-digit",
    "std-sscc18-gs1-check-digit",
    "std-snomed-ct-verhoeff-check",
    "std-sepa-creditor-id-check",
    "std-sam-uei-duns-cage-parse",
    "std-punycode-rfc3492-codec",
)
TASK_SET = set(TASKS)

_B64_STD = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_RFC3339_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})[Tt](\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,9}))?([Zz]|[+-]\d{2}:\d{2})$",
    re.ASCII,
)
_HOST_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_PATH_CHAR = r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:@/]|%[0-9A-Fa-f]{2})"
_QF_CHAR = r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:@/?]|%[0-9A-Fa-f]{2})"
_HTTPS_URI_RE = re.compile(
    r"(?i)^https://"
    + rf"(?P<host>{_HOST_LABEL}(?:\.{_HOST_LABEL})+|localhost)"
    + r"(?::(?P<port>\d{1,5}))?"
    + rf"(?:/{_PATH_CHAR}*)?"
    + rf"(?:\?{_QF_CHAR}*)?"
    + rf"(?:#{_QF_CHAR}*)?$"
)
_MAILTO_RE = re.compile(r"(?i)^mailto:[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
_TEL_RE = re.compile(r"(?i)^tel:\+?[0-9][0-9\-.()]*$")
_ENC_ALT_RE = re.compile(r"(?i)^(?:openpgp4fpr:[0-9a-f]{40}|dns:[A-Za-z0-9._-]+)$")
_METRIC_NAME_RE = re.compile(r"^[a-zA-Z_:][a-zA-Z0-9_:]*$")
_LABEL_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_PEP440_RE = re.compile(
    r"(?i)^v?(?:(\d+)!)?(\d+(?:\.\d+)*)"
    r"(?:[-_.]?(a|alpha|b|beta|c|rc|pre|preview)[-_.]?(\d*))?"
    r"(?:(?:-(\d+))|(?:[-_.]?(post|rev|r)[-_.]?(\d*)))?"
    r"(?:[-_.]?(dev)[-_.]?(\d*))?"
    r"(?:\+([a-z0-9]+(?:[-_.][a-z0-9]+)*))?$",
    re.ASCII,
)
_PURL_TYPE_RE = re.compile(r"^[a-z][a-z0-9.+-]*$", re.ASCII)
_PURL_QUAL_KEY_RE = re.compile(r"^[a-z_][a-z0-9._-]*$", re.ASCII)
_SEDOL_RE = re.compile(r"^[0-9BCDFGHJKLMNPQRSTVWXYZ]{6}[0-9]$", re.ASCII)
_SCTID_RE = re.compile(r"^[1-9]\d{5,17}$", re.ASCII)
_SEPA_RE = re.compile(r"^([A-Z]{2})(\d{2})([A-Z0-9]{3})([A-Za-z0-9+\-?:().,'/]{1,28})$", re.ASCII)
_SEPA_COUNTRIES = frozenset("AD AT BE BG CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LI LT LU LV MC MT NL NO PL PT RO SE SI SK SM VA".split())
_UNRESERVED_HEX = {f"{ord(c):02X}": c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"}
_UEI_RE = re.compile(r"^[1-9A-HJ-NP-Z][0-9A-HJ-NP-Z]{11}$", re.ASCII)
_CAGE_RE = re.compile(r"^[0-9A-HJ-NP-Z]{5}$", re.ASCII)

_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)
_VERHOEFF_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)


class EnvelopeError(ValueError):
    """Input envelope error carrying a static FIX diagnostic."""


def _b64_std(data: bytes) -> str:
    out: list[str] = []
    for i in range(0, len(data), 3):
        chunk = data[i : i + 3]
        n = (chunk[0] << 16) | ((chunk[1] if len(chunk) > 1 else 0) << 8) | (chunk[2] if len(chunk) > 2 else 0)
        out.append(_B64_STD[(n >> 18) & 63])
        out.append(_B64_STD[(n >> 12) & 63])
        out.append(_B64_STD[(n >> 6) & 63] if len(chunk) > 1 else "=")
        out.append(_B64_STD[n & 63] if len(chunk) > 2 else "=")
    return "".join(out)


def _pct_decode(raw: str) -> str | None:
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "%":
            if i + 2 >= n or not re.fullmatch(r"[0-9A-Fa-f]{2}", raw[i + 1 : i + 3]):
                return None
            out.append(int(raw[i + 1 : i + 3], 16))
            i += 3
        else:
            out.extend(ch.encode("utf-8"))
            i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _pct_encode(raw: str, safe: str) -> str:
    parts: list[str] = []
    for b in raw.encode("utf-8"):
        if b < 128 and bytes([b]).decode("ascii") in safe:
            parts.append(bytes([b]).decode("ascii"))
        else:
            parts.append(f"%{b:02X}")
    return "".join(parts)


def _valid_https_uri(val: str) -> bool:
    if not val or any(ch.isspace() for ch in val):
        return False
    m = _HTTPS_URI_RE.fullmatch(val)
    if not m or len(m.group("host")) > 253:
        return False
    port = m.group("port")
    if port is not None:
        if (len(port) > 1 and port.startswith("0")) or not (1 <= int(port) <= 65535):
            return False
    return True


def _parse_rfc3339(raw: str) -> tuple[datetime.datetime, int] | None:
    m = _RFC3339_RE.fullmatch(raw.strip())
    if not m:
        return None
    y, mo, d, hh, mm, ss = (int(m.group(i)) for i in range(1, 7))
    frac = m.group(7)
    ns = int(frac.ljust(9, "0")) if frac else 0
    tz_s = m.group(8)
    if tz_s in ("Z", "z"):
        tz = datetime.timezone.utc
    else:
        sign = 1 if tz_s[0] == "+" else -1
        tzh, tzm = int(tz_s[1:3]), int(tz_s[4:6])
        if tzh > 23 or tzm > 59:
            return None
        tz = datetime.timezone(datetime.timedelta(hours=sign * tzh, minutes=sign * tzm))
    try:
        utc_dt = datetime.datetime(y, mo, d, hh, mm, ss, tzinfo=tz).astimezone(datetime.timezone.utc)
        return (utc_dt, ns)
    except (ValueError, OverflowError):
        return None


def _parse_envelope(raw: str) -> tuple[str, str]:
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    task_id = None
    begin_idx = None
    end_idx = None
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if task_id is None and s.startswith("TASK:"):
            task_id = s.split(":", 1)[1].strip()
        elif s == "BEGIN_DOC" and begin_idx is None:
            begin_idx = idx
        elif s == "END_DOC" and begin_idx is not None:
            end_idx = idx
            break
    if begin_idx is None or end_idx is None:
        raise EnvelopeError(
            "FIX: line 1 must be TASK: <exact-task-id>, line 2 BEGIN_DOC, verbatim raw lines, final line END_DOC."
        )
    if not task_id or task_id not in TASK_SET:
        raise EnvelopeError("FIX: unknown TASK id; copy one exact id from: " + ", ".join(TASKS))
    return task_id, "\n".join(lines[begin_idx + 1 : end_idx])


# --- 1. RFC 9309 robots.txt evaluator ---
def _robots_norm(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "%" and i + 2 < n and re.fullmatch(r"[0-9A-Fa-f]{2}", text[i + 1 : i + 3], re.ASCII):
            hx = text[i + 1 : i + 3].upper()
            out.append(_UNRESERVED_HEX[hx] if hx in _UNRESERVED_HEX else "%" + hx)
            i += 3
        elif ord(ch) > 127:
            for b in ch.encode("utf-8"):
                out.append(f"%{b:02X}")
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _robots_pattern_matches(pattern: str, path: str) -> bool:
    norm_pat = _robots_norm(pattern)
    norm_path = _robots_norm(path)
    anchored = norm_pat.endswith("$")
    core = re.sub(r"\*+", "*", norm_pat[:-1] if anchored else norm_pat)
    segs = core.split("*")
    if len(segs) == 1:
        return norm_path == segs[0] if anchored else norm_path.startswith(segs[0])
    if not norm_path.startswith(segs[0]):
        return False
    pos = len(segs[0])
    for seg in segs[1:-1]:
        if not seg:
            continue
        idx = norm_path.find(seg, pos)
        if idx == -1:
            return False
        pos = idx + len(seg)
    last = segs[-1]
    if anchored:
        return len(norm_path) - pos >= len(last) and norm_path.endswith(last)
    return True if not last else (norm_path.find(last, pos) != -1)


def _render_robots(doc: str) -> dict[str, Any]:
    lines = doc.split("\n")
    if not lines or lines[0].strip() != "ROBOTS_EVAL":
        return {
            "task_id": "std-robots-txt-rfc9309-eval",
            "status": "needs_more_data",
            "agent": None,
            "matched_group": None,
            "evaluations": [],
            "errors": ["MISSING_ROBOTS_HEADER"],
        }
    agent = None
    paths: list[str] = []
    robots_lines: list[str] = []
    in_robots = False
    errors: list[str] = []
    for ln in lines[1:]:
        s = ln.strip()
        if not in_robots:
            if not s:
                continue
            if s == "# ROBOTS":
                in_robots = True
                continue
            if s.startswith("AGENT:"):
                if agent is not None:
                    errors.append("DUPLICATE_AGENT")
                agent = s[6:].strip()
            elif s.startswith("PATH:"):
                paths.append(s[5:].strip())
            else:
                errors.append("UNKNOWN_DIRECTIVE")
        else:
            robots_lines.append(ln)

    if not agent or not paths or not any(rl.split("#", 1)[0].strip() for rl in robots_lines):
        return {
            "task_id": "std-robots-txt-rfc9309-eval",
            "status": "needs_more_data",
            "agent": agent,
            "matched_group": None,
            "evaluations": [],
            "errors": ["MISSING_ROBOTS_INPUT"],
        }

    groups: list[tuple[list[str], list[tuple[str, str]]]] = []
    cur_agents: list[str] = []
    cur_rules: list[tuple[str, str]] = []
    seen_rule = False
    for raw_ln in robots_lines:
        clean = raw_ln.split("#", 1)[0].strip()
        if not clean:
            continue
        if ":" not in clean:
            errors.append("MALFORMED_ROBOTS_LINE")
            continue
        k, v = clean.split(":", 1)
        kl, val = k.strip().lower(), v.strip()
        if kl == "user-agent":
            if seen_rule and cur_agents:
                groups.append((cur_agents, cur_rules))
                cur_agents = []
                cur_rules = []
                seen_rule = False
            if not val:
                errors.append("EMPTY_USER_AGENT")
            else:
                cur_agents.append(val.lower())
        elif kl in ("allow", "disallow"):
            if not cur_agents:
                errors.append("RULE_BEFORE_USER_AGENT")
                continue
            seen_rule = True
            cur_rules.append((kl, val))
        elif kl in ("sitemap", "crawl-delay"):
            continue
        else:
            continue
    if cur_agents:
        groups.append((cur_agents, cur_rules))

    agent_l = agent.lower()
    specific_rules: list[tuple[str, str]] = []
    wildcard_rules: list[tuple[str, str]] = []
    has_specific = False
    has_wildcard = False
    for ags, rls in groups:
        if agent_l in ags:
            has_specific = True
            specific_rules.extend(rls)
        if "*" in ags:
            has_wildcard = True
            wildcard_rules.extend(rls)

    if has_specific:
        active_rules = specific_rules
        matched_group = agent_l
    elif has_wildcard:
        active_rules = wildcard_rules
        matched_group = "*"
    else:
        active_rules = []
        matched_group = None

    path_results: list[dict[str, Any]] = []
    for p in paths:
        if not p.startswith("/"):
            errors.append("INVALID_TEST_PATH")
            path_results.append({"path": p, "allowed": False, "matched_rule": None, "error": "INVALID_TEST_PATH"})
            continue
        best_len = -1
        best_kind = "allow"
        best_rule = None
        for kind, pat in active_rules:
            if not pat:
                continue
            if _robots_pattern_matches(pat, p):
                plen = len(_robots_norm(pat))
                if plen > best_len or (plen == best_len and kind == "allow" and best_kind == "disallow"):
                    best_len = plen
                    best_kind = kind
                    best_rule = f"{kind.capitalize()}: {pat}"
        path_results.append(
            {
                "path": p,
                "allowed": best_kind == "allow",
                "matched_rule": best_rule,
                "error": None,
            }
        )

    errs = sorted(set(errors))
    return {
        "task_id": "std-robots-txt-rfc9309-eval",
        "status": "invalid" if errs else "valid",
        "agent": agent,
        # Even an empty group can be selected. No group is applied without a valid path.
        "matched_group": matched_group if any(e["error"] is None for e in path_results) else None,
        "evaluations": path_results,
        "errors": errs,
    }


# --- 2. RFC 9116 security.txt validator ---
def _render_security_txt(doc: str) -> dict[str, Any]:
    lines = doc.split("\n")
    if not lines or not lines[0].strip().startswith("SECURITY_TXT_AS_OF:"):
        return {
            "task_id": "std-security-txt-rfc9116-lint",
            "status": "needs_more_data",
            "pgp_signed": False,
            "contacts": [],
            "expires": None,
            "expires_valid": False,
            "fields": {},
            "errors": ["MISSING_AS_OF_HEADER"],
        }
    as_of_s = lines[0].strip().split(":", 1)[1].strip()
    as_of_dt = _parse_rfc3339(as_of_s)
    body_lines = lines[1:]
    if not any(ln.strip() for ln in body_lines):
        return {
            "task_id": "std-security-txt-rfc9116-lint",
            "status": "needs_more_data",
            "pgp_signed": False,
            "contacts": [],
            "expires": None,
            "expires_valid": False,
            "fields": {},
            "errors": ["EMPTY_SECURITY_TXT"],
        }

    errors: list[str] = []
    if as_of_dt is None:
        errors.append("INVALID_AS_OF_TIMESTAMP")

    pgp_signed = False
    first_nonempty = next((i for i, l in enumerate(body_lines) if l.strip()), 0)
    if body_lines[first_nonempty].strip() == "-----BEGIN PGP SIGNED MESSAGE-----":
        pgp_signed = True
        sig_start = None
        sig_end = None
        idx = first_nonempty + 1
        while idx < len(body_lines) and body_lines[idx].strip() != "":
            idx += 1
        msg_start = idx + 1
        for j in range(msg_start, len(body_lines)):
            if body_lines[j].strip() == "-----BEGIN PGP SIGNATURE-----" and sig_start is None:
                sig_start = j
            elif body_lines[j].strip() == "-----END PGP SIGNATURE-----" and sig_start is not None:
                sig_end = j
                break
        if sig_start is None or sig_end is None or any(ln.strip() for ln in body_lines[sig_end + 1 :]):
            errors.append("MALFORMED_PGP_WRAPPER")
            parse_lines = []
        else:
            parse_lines = [ln[2:] if ln.startswith("- ") else ln for ln in body_lines[msg_start:sig_start]]
    else:
        parse_lines = body_lines

    allowed_fields = {
        "Contact",
        "Expires",
        "Encryption",
        "Acknowledgments",
        "Preferred-Languages",
        "Canonical",
        "Policy",
        "Hiring",
        "CSAF",
    }
    fields: dict[str, list[str]] = {}
    for ln in parse_lines:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        if ":" not in s:
            errors.append("MALFORMED_FIELD_LINE")
            continue
        k, v = s.split(":", 1)
        key, val = k.strip(), v.strip()
        if key not in allowed_fields:
            errors.append(f"UNKNOWN_FIELD:{key}")
            continue
        if not val:
            errors.append(f"EMPTY_FIELD_VALUE:{key}")
            continue
        fields.setdefault(key, []).append(val)

    contacts = fields.get("Contact", [])
    if not contacts:
        errors.append("MISSING_CONTACT")
    for c in contacts:
        if not (_valid_https_uri(c) or _MAILTO_RE.fullmatch(c) or _TEL_RE.fullmatch(c)):
            errors.append("INVALID_CONTACT_URI")

    expires_list = fields.get("Expires", [])
    expires_val = expires_list[0] if expires_list else None
    expires_valid = False
    if not expires_list:
        errors.append("MISSING_EXPIRES")
    else:
        if len(expires_list) > 1:
            errors.append("DUPLICATE_EXPIRES")
        exp_dt = _parse_rfc3339(expires_list[0])
        if exp_dt is None:
            errors.append("INVALID_EXPIRES_TIMESTAMP")
        elif as_of_dt is not None:
            if exp_dt <= as_of_dt:
                errors.append("EXPIRED_SECURITY_TXT")
            else:
                expires_valid = True

    if len(fields.get("Preferred-Languages", [])) > 1:
        errors.append("DUPLICATE_PREFERRED_LANGUAGES")
    for uri_field in ("Canonical", "Policy", "Acknowledgments", "Hiring", "CSAF"):
        for u in fields.get(uri_field, []):
            if not _valid_https_uri(u):
                errors.append(f"INVALID_HTTPS_URI:{uri_field}")
    for enc in fields.get("Encryption", []):
        if not (_valid_https_uri(enc) or _ENC_ALT_RE.fullmatch(enc)):
            errors.append("INVALID_ENCRYPTION_URI")

    errs = sorted(set(errors))
    return {
        "task_id": "std-security-txt-rfc9116-lint",
        "status": "invalid" if errs else "valid",
        "pgp_signed": pgp_signed,
        "contacts": contacts,
        "expires": expires_val,
        "expires_valid": expires_valid,
        "fields": {k: fields[k] for k in sorted(fields)},
        "errors": errs,
    }


# --- 3. RFC 3261 SIP / SIPS URI parser ---
def _valid_ipv6_inner(addr: str) -> bool:
    if not addr or ":::" in addr or addr.count("::") > 1:
        return False
    has_dc = "::" in addr
    if has_dc:
        ls, rs = addr.split("::", 1)
        lp = ls.split(":") if ls else []
        rp = rs.split(":") if rs else []
    else:
        lp, rp = addr.split(":"), []

    def _cnt(parts: list[str], allow_v4: bool) -> int | None:
        c = 0
        for idx, tok in enumerate(parts):
            if allow_v4 and idx == len(parts) - 1 and "." in tok:
                ps = tok.split(".")
                if len(ps) != 4 or not all(re.fullmatch(r"0|[1-9]\d*", p, re.ASCII) and int(p) <= 255 for p in ps):
                    return None
                c += 2
            else:
                if not re.fullmatch(r"[0-9A-Fa-f]{1,4}", tok, re.ASCII):
                    return None
                c += 1
        return c

    lc = _cnt(lp, not has_dc)
    rc = _cnt(rp, has_dc)
    if lc is None or rc is None:
        return False
    return (lc + rc < 8) if has_dc else (lc == 8)


def _valid_sip_host(host: str) -> bool:
    if not host or len(host) > 253:
        return False
    if host.startswith("[") and host.endswith("]"):
        return _valid_ipv6_inner(host[1:-1])
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host, re.ASCII):
        parts = host.split(".")
        return all((len(p) == 1 or not p.startswith("0")) and 0 <= int(p) <= 255 for p in parts)
    return bool(re.fullmatch(rf"(?i)(?:{_HOST_LABEL}(?:\.{_HOST_LABEL})+|localhost)", host, re.ASCII))


def _parse_single_sip(raw: str) -> dict[str, Any]:
    s = raw.strip()
    m_sc = re.match(r"(?i)^(sips?):(.*)$", s)
    if not m_sc:
        return {"raw": raw, "valid": False, "error": "INVALID_SIP_SCHEME"}
    scheme = m_sc.group(1).lower()
    rest = m_sc.group(2)
    if not rest or rest.startswith("//") or any(ch.isspace() for ch in rest):
        return {"raw": raw, "valid": False, "error": "INVALID_SIP_SYNTAX"}

    headers: dict[str, str] = {}
    if "?" in rest:
        rest, raw_hdrs = rest.split("?", 1)
        if not raw_hdrs:
            return {"raw": raw, "valid": False, "error": "INVALID_SIP_HEADER"}
        for pair in raw_hdrs.split("&"):
            if "=" not in pair:
                return {"raw": raw, "valid": False, "error": "INVALID_SIP_HEADER"}
            hk, hv = pair.split("=", 1)
            dhk = _pct_decode(hk)
            dhv = _pct_decode(hv)
            if not dhk or dhv is None:
                return {"raw": raw, "valid": False, "error": "INVALID_SIP_HEADER"}
            headers[dhk.lower()] = dhv

    user = None
    has_password = False
    if "@" in rest:
        userinfo, rest = rest.split("@", 1)
        if "@" in rest or not userinfo:
            return {"raw": raw, "valid": False, "error": "INVALID_SIP_USERINFO"}
        if ":" in userinfo:
            u_raw, p_raw = userinfo.split(":", 1)
            if not u_raw or _pct_decode(p_raw) is None:
                return {"raw": raw, "valid": False, "error": "INVALID_SIP_USERINFO"}
            has_password = True
        else:
            u_raw = userinfo
        du = _pct_decode(u_raw)
        if not du:
            return {"raw": raw, "valid": False, "error": "INVALID_SIP_USERINFO"}
        user = du

    params: dict[str, str | bool] = {}
    if ";" in rest:
        hostport, raw_params = rest.split(";", 1)
        for seg in raw_params.split(";"):
            if not seg:
                return {"raw": raw, "valid": False, "error": "INVALID_SIP_PARAM"}
            if "=" in seg:
                pk, pv = seg.split("=", 1)
                pkl = pk.lower()
                dpv = _pct_decode(pv)
                if not re.fullmatch(r"[a-z0-9\-_.!~*'()+]+", pkl, re.ASCII) or dpv is None or dpv == "" or pkl in params:
                    return {"raw": raw, "valid": False, "error": "INVALID_SIP_PARAM"}
                if pkl == "transport" and dpv.lower() not in ("udp", "tcp", "tls", "sctp"):
                    return {"raw": raw, "valid": False, "error": "INVALID_SIP_TRANSPORT"}
                if pkl == "ttl":
                    if not re.fullmatch(r"\d{1,3}", dpv, re.ASCII) or not (0 <= int(dpv) <= 255):
                        return {"raw": raw, "valid": False, "error": "INVALID_SIP_TTL"}
                params[pkl] = dpv.lower() if pkl == "transport" else dpv
            else:
                pkl = seg.lower()
                if not re.fullmatch(r"[a-z0-9\-_.!~*'()+]+", pkl, re.ASCII) or pkl in params:
                    return {"raw": raw, "valid": False, "error": "INVALID_SIP_PARAM"}
                params[pkl] = True
    else:
        hostport = rest

    port = None
    if hostport.startswith("["):
        end_b = hostport.find("]")
        if end_b == -1:
            return {"raw": raw, "valid": False, "error": "INVALID_SIP_HOST"}
        host = hostport[: end_b + 1].lower()
        rem = hostport[end_b + 1 :]
        if rem:
            if not rem.startswith(":"):
                return {"raw": raw, "valid": False, "error": "INVALID_SIP_PORT"}
            p_s = rem[1:]
            if not re.fullmatch(r"\d{1,5}", p_s, re.ASCII) or (len(p_s) > 1 and p_s.startswith("0")) or not (1 <= int(p_s) <= 65535):
                return {"raw": raw, "valid": False, "error": "INVALID_SIP_PORT"}
            port = int(p_s)
    elif ":" in hostport:
        host_raw, p_s = hostport.rsplit(":", 1)
        host = host_raw.lower()
        if not re.fullmatch(r"\d{1,5}", p_s, re.ASCII) or (len(p_s) > 1 and p_s.startswith("0")) or not (1 <= int(p_s) <= 65535):
            return {"raw": raw, "valid": False, "error": "INVALID_SIP_PORT"}
        port = int(p_s)
    else:
        host = hostport.lower()

    if not _valid_sip_host(host):
        return {"raw": raw, "valid": False, "error": "INVALID_SIP_HOST"}

    return {
        "raw": raw,
        "valid": True,
        "scheme": scheme,
        "secure": scheme == "sips",
        "user": user,
        "has_password": has_password,
        "host": host,
        "port": port,
        "params": {k: params[k] for k in sorted(params)},
        "headers": {k: headers[k] for k in sorted(headers)},
        "error": None,
    }


def _render_sip(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SIP_URIS":
        return {
            "task_id": "std-sip-uri-rfc3261-parse",
            "status": "needs_more_data",
            "records": [],
            "errors": ["NO_SIP_URIS"],
        }
    records = [_parse_single_sip(ln) for ln in lines[1:]]
    errs = sorted({r["error"] for r in records if r["error"]})
    return {
        "task_id": "std-sip-uri-rfc3261-parse",
        "status": "invalid" if errs else "valid",
        "records": records,
        "errors": errs,
    }


# --- 4. Package URL (PURL) canonical parser ---
def _parse_single_purl(raw: str) -> dict[str, Any]:
    s = raw.strip()
    if not s.lower().startswith("pkg:"):
        return {"raw": raw, "valid": False, "canonical": None, "error": "MISSING_PKG_SCHEME"}
    rest = s[4:].lstrip("/")
    subpath = None
    if "#" in rest:
        rest, raw_sub = rest.split("#", 1)
        if "#" in raw_sub:
            return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_SUBPATH"}
        segs = [seg for seg in raw_sub.strip("/").split("/") if seg != ""]
        dec_segs: list[str] = []
        for seg in segs:
            d = _pct_decode(seg)
            if d is None or d in (".", ".."):
                return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_SUBPATH"}
            dec_segs.append(d)
        subpath = "/".join(dec_segs) if dec_segs else None

    qualifiers: dict[str, str] = {}
    if "?" in rest:
        rest, raw_q = rest.split("?", 1)
        for pair in raw_q.split("&"):
            if not pair:
                continue
            if "=" not in pair:
                return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_QUALIFIER"}
            k, v = pair.split("=", 1)
            kl = k.lower()
            if not _PURL_QUAL_KEY_RE.fullmatch(kl) or kl in qualifiers:
                return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_QUALIFIER"}
            dv = _pct_decode(v)
            if dv is None:
                return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_PERCENT_ENCODING"}
            if dv != "":
                qualifiers[kl] = dv

    if "/" not in rest:
        return {"raw": raw, "valid": False, "canonical": None, "error": "MISSING_PURL_NAME"}
    raw_type, after_type = rest.split("/", 1)
    ptype = raw_type.lower()
    if not _PURL_TYPE_RE.fullmatch(ptype):
        return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_PURL_TYPE"}

    version = None
    last_slash = after_type.rfind("/")
    tail = after_type[last_slash + 1 :] if last_slash != -1 else after_type
    if "@" in tail:
        name_part, raw_ver = tail.rsplit("@", 1)
        after_type = (after_type[: last_slash + 1] + name_part) if last_slash != -1 else name_part
        dv = _pct_decode(raw_ver)
        if dv is None or not dv:
            return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_PURL_VERSION"}
        version = dv

    path_segs = [seg for seg in after_type.strip("/").split("/") if seg != ""]
    if not path_segs:
        return {"raw": raw, "valid": False, "canonical": None, "error": "MISSING_PURL_NAME"}
    dec_path: list[str] = []
    for seg in path_segs:
        ds = _pct_decode(seg)
        if ds is None:
            return {"raw": raw, "valid": False, "canonical": None, "error": "INVALID_PERCENT_ENCODING"}
        dec_path.append(ds)

    name = dec_path[-1]
    namespace = "/".join(dec_path[:-1]) if len(dec_path) > 1 else None

    if ptype == "pypi":
        name = re.sub(r"[-_.]+", "-", name.lower())
        if namespace is not None:
            namespace = namespace.lower()
    elif ptype == "npm":
        name = name.lower()
        if namespace is not None:
            namespace = namespace.lower()
    elif ptype == "maven":
        if not namespace:
            return {"raw": raw, "valid": False, "canonical": None, "error": "MISSING_MAVEN_NAMESPACE"}
    elif ptype in ("github", "bitbucket"):
        name = name.lower()
        if namespace is not None:
            namespace = namespace.lower()

    safe_seg = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
    canon = f"pkg:{ptype}/"
    if namespace:
        enc_ns = "/".join(_pct_encode(seg, safe_seg) for seg in namespace.split("/"))
        canon += enc_ns + "/"
    canon += _pct_encode(name, safe_seg)
    if version is not None:
        canon += "@" + _pct_encode(version, safe_seg + "+:")
    if qualifiers:
        q_str = "&".join(f"{k}={_pct_encode(qualifiers[k], safe_seg + ':/')}" for k in sorted(qualifiers))
        canon += "?" + q_str
    if subpath:
        canon += "#" + "/".join(_pct_encode(seg, safe_seg) for seg in subpath.split("/"))

    return {
        "raw": raw,
        "valid": True,
        "type": ptype,
        "namespace": namespace,
        "name": name,
        "version": version,
        "qualifiers": {k: qualifiers[k] for k in sorted(qualifiers)},
        "subpath": subpath,
        "canonical": canon,
        "error": None,
    }


def _render_purl(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "PURL_LIST":
        return {
            "task_id": "std-purl-package-url-parse",
            "status": "needs_more_data",
            "records": [],
            "errors": ["NO_PURL_RECORDS"],
        }
    records = [_parse_single_purl(ln) for ln in lines[1:]]
    errs = sorted({r["error"] for r in records if r["error"]})
    return {
        "task_id": "std-purl-package-url-parse",
        "status": "invalid" if errs else "valid",
        "records": records,
        "errors": errs,
    }


# --- 5. Python PEP 440 version parser, sorter & specifier evaluator ---
def _parse_pep440(raw: str) -> dict[str, Any] | None:
    m = _PEP440_RE.fullmatch(raw.strip())
    if not m:
        return None
    epoch = int(m.group(1)) if m.group(1) is not None else 0
    release = tuple(int(x) for x in m.group(2).split("."))
    pre_lbl, pre_num = m.group(3), m.group(4)
    pre: tuple[str, int] | None = None
    if pre_lbl is not None:
        pl = pre_lbl.lower()
        pre_norm = "a" if pl in ("a", "alpha") else ("b" if pl in ("b", "beta") else "rc")
        pre = (pre_norm, int(pre_num) if pre_num else 0)
    post: int | None = None
    if m.group(5) is not None:
        post = int(m.group(5))
    elif m.group(6) is not None:
        post = int(m.group(7)) if m.group(7) else 0
    dev: int | None = None
    if m.group(8) is not None:
        dev = int(m.group(9)) if m.group(9) else 0
    local_raw = m.group(10)
    local: tuple[int | str, ...] | None = None
    local_str = None
    if local_raw is not None:
        segs = re.split(r"[-_.]", local_raw.lower())
        local = tuple(int(s) if s.isdigit() else s for s in segs)
        local_str = ".".join(str(s) for s in local)

    canon = (f"{epoch}!" if epoch else "") + ".".join(str(x) for x in release)
    if pre is not None:
        canon += f"{pre[0]}{pre[1]}"
    if post is not None:
        canon += f".post{post}"
    if dev is not None:
        canon += f".dev{dev}"
    if local_str is not None:
        canon += f"+{local_str}"

    # Canonical PEP 440 sort key matching packaging.version.Version
    rel_trim = list(release)
    while len(rel_trim) > 1 and rel_trim[-1] == 0:
        rel_trim.pop()
    rel_key = tuple(rel_trim)

    if pre is None and post is None and dev is not None:
        pre_key = (-2, "", 0)
    elif pre is None:
        pre_key = (0, "", 0)
    else:
        pre_key = (-1, pre[0], pre[1])
    post_key = (-1, 0) if post is None else (1, post)
    dev_key = (1, 0) if dev is None else (-1, dev)
    if local is None:
        loc_key: tuple[Any, ...] = (-1,)
    else:
        loc_key = (1,) + tuple((1, seg, "") if isinstance(seg, int) else (0, 0, seg) for seg in local)

    return {
        "raw": raw.strip(),
        "canonical": canon,
        "epoch": epoch,
        "release": release,
        "pre": pre,
        "post": post,
        "dev": dev,
        "local": local_str,
        "key": (epoch, rel_key, pre_key, post_key, dev_key, loc_key),
    }


def _pep440_matches_spec(ver: dict[str, Any], spec_expr: str) -> tuple[bool, str | None]:
    clauses = [c.strip() for c in spec_expr.split(",") if c.strip()]
    if not clauses:
        return False, "INVALID_SPECIFIER"
    for cl in clauses:
        op = None
        rhs = ""
        for cand in ("===", "~=", "==", "!=", ">=", "<=", ">", "<"):
            if cl.startswith(cand):
                op = cand
                rhs = cl[len(cand) :].strip()
                break
        if op is None or not rhs:
            return False, "INVALID_SPECIFIER"
        if op == "~=":
            target = _parse_pep440(rhs)
            if target is None or len(target["release"]) < 2 or target["local"] is not None:
                return False, "INVALID_SPECIFIER"
            if ver["key"][:5] < target["key"][:5]:
                return False, None
            prefix = target["release"][:-1]
            v_rel = ver["release"] + (0,) * max(0, len(prefix) - len(ver["release"]))
            if ver["epoch"] != target["epoch"] or v_rel[: len(prefix)] != prefix:
                return False, None
        elif op in ("==", "!=") and rhs.endswith(".*"):
            base_s = rhs[:-2]
            target = _parse_pep440(base_s)
            if target is None or target["pre"] is not None or target["post"] is not None or target["dev"] is not None or target["local"] is not None:
                return False, "INVALID_SPECIFIER"
            prefix = target["release"]
            v_rel = ver["release"] + (0,) * max(0, len(prefix) - len(ver["release"]))
            eq = ver["epoch"] == target["epoch"] and v_rel[: len(prefix)] == prefix
            if (op == "==" and not eq) or (op == "!=" and eq):
                return False, None
        elif op == "===":
            if ver["canonical"] != rhs:
                return False, None
        else:
            target = _parse_pep440(rhs)
            if target is None:
                return False, "INVALID_SPECIFIER"
            if op in (">", ">=", "<", "<=") and target["local"] is not None:
                return False, "INVALID_SPECIFIER"
            v_pub, t_pub = ver["key"][:5], target["key"][:5]
            if op == "==":
                eq = (ver["key"] == target["key"]) if target["local"] is not None else (v_pub == t_pub)
                if not eq:
                    return False, None
            elif op == "!=":
                eq = (ver["key"] == target["key"]) if target["local"] is not None else (v_pub == t_pub)
                if eq:
                    return False, None
            elif op == ">=":
                if v_pub < t_pub:
                    return False, None
            elif op == "<=":
                if v_pub > t_pub:
                    return False, None
            elif op == ">":
                if v_pub <= t_pub:
                    return False, None
                if (
                    target["post"] is None
                    and ver["post"] is not None
                    and ver["epoch"] == target["epoch"]
                    and ver["key"][1] == target["key"][1]
                    and ver["pre"] == target["pre"]
                    and ver["dev"] == target["dev"]
                ):
                    return False, None
            elif op == "<":
                if v_pub >= t_pub:
                    return False, None
                if (
                    target["pre"] is None
                    and target["dev"] is None
                    and target["post"] is None
                    and (ver["pre"] is not None or ver["dev"] is not None)
                    and ver["epoch"] == target["epoch"]
                    and ver["key"][1] == target["key"][1]
                ):
                    return False, None
                if (
                    target["pre"] is not None
                    and target["dev"] is None
                    and ver["dev"] is not None
                    and ver["epoch"] == target["epoch"]
                    and ver["key"][1] == target["key"][1]
                    and ver["pre"] == target["pre"]
                ):
                    return False, None
    return True, None


def _render_pep440(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "PEP440_AUDIT":
        return {
            "task_id": "std-pep440-version-sort",
            "status": "needs_more_data",
            "spec": None,
            "sorted_versions": [],
            "matched_versions": [],
            "invalid_versions": [],
            "errors": ["MISSING_PEP440_HEADER"],
        }
    spec_expr = None
    raw_vers: list[str] = []
    errors: list[str] = []
    for ln in lines[1:]:
        if ln.startswith("SPEC:"):
            if spec_expr is not None:
                errors.append("DUPLICATE_SPEC")
            spec_expr = ln[5:].strip()
        elif ln.startswith("VERSIONS:"):
            raw_vers.extend([v.strip() for v in ln[9:].split(",") if v.strip()])
        else:
            errors.append("UNKNOWN_DIRECTIVE")
    if not raw_vers:
        return {
            "task_id": "std-pep440-version-sort",
            "status": "needs_more_data",
            "spec": spec_expr,
            "sorted_versions": [],
            "matched_versions": [],
            "invalid_versions": [],
            "errors": ["NO_PEP440_VERSIONS"],
        }
    parsed: list[dict[str, Any]] = []
    invalid_versions: list[str] = []
    for v in raw_vers:
        pv = _parse_pep440(v)
        if pv is None:
            invalid_versions.append(v)
            errors.append("INVALID_PEP440_VERSION")
        else:
            parsed.append(pv)
    parsed.sort(key=lambda x: x["key"])
    sorted_vers = [p["canonical"] for p in parsed]
    matched_vers: list[str] = []
    if spec_expr is not None:
        for p in parsed:
            ok, err = _pep440_matches_spec(p, spec_expr)
            if err:
                errors.append(err)
                break
            if ok:
                matched_vers.append(p["canonical"])
    else:
        matched_vers = list(sorted_vers)
    errs = sorted(set(errors))
    return {
        "task_id": "std-pep440-version-sort",
        "status": "invalid" if errs else "valid",
        "spec": spec_expr,
        "sorted_versions": sorted_vers,
        "matched_versions": matched_vers,
        "invalid_versions": invalid_versions,
        "errors": errs,
    }


# --- 6. Prometheus / OpenMetrics text exposition linter ---
def _parse_openmetrics_labels(raw: str) -> tuple[dict[str, str] | None, str | None]:
    labels: dict[str, str] = {}
    i = 0
    n = len(raw)
    while i < n:
        while i < n and raw[i] in " \t":
            i += 1
        if i >= n:
            break
        start_k = i
        while i < n and raw[i] not in "= \t":
            i += 1
        key = raw[start_k:i]
        if not _LABEL_NAME_RE.fullmatch(key) or key.startswith("__"):
            return None, "INVALID_LABEL_NAME"
        if key in labels:
            return None, "DUPLICATE_LABEL"
        while i < n and raw[i] in " \t":
            i += 1
        if i >= n or raw[i] != "=":
            return None, "MALFORMED_LABELS"
        i += 1
        while i < n and raw[i] in " \t":
            i += 1
        if i >= n or raw[i] != '"':
            return None, "MALFORMED_LABELS"
        i += 1
        chars: list[str] = []
        closed = False
        while i < n:
            ch = raw[i]
            if ch == "\\":
                if i + 1 >= n or raw[i + 1] not in ('"', "\\", "n"):
                    return None, "INVALID_LABEL_ESCAPE"
                esc = raw[i + 1]
                chars.append("\n" if esc == "n" else esc)
                i += 2
            elif ch == '"':
                closed = True
                i += 1
                break
            else:
                chars.append(ch)
                i += 1
        if not closed:
            return None, "UNTERMINATED_LABEL_VALUE"
        labels[key] = "".join(chars)
        while i < n and raw[i] in " \t":
            i += 1
        if i < n:
            if raw[i] != ",":
                return None, "MALFORMED_LABELS"
            i += 1
    return labels, None


def _render_openmetrics(doc: str) -> dict[str, Any]:
    lines = doc.split("\n")
    if not lines or not (lines[0].strip() == "OPENMETRICS" or lines[0].strip().startswith("OPENMETRICS ")):
        return {
            "task_id": "std-prometheus-openmetrics-lint",
            "status": "needs_more_data",
            "has_eof": False,
            "families": {},
            "sample_count": 0,
            "errors": ["MISSING_OPENMETRICS_HEADER"],
        }
    body = [ln for ln in lines[1:] if ln.strip() != ""]
    has_meaningful = any(
        not ln.strip().startswith("#")
        or ln.strip() == "# EOF"
        or ln.strip().startswith(("# TYPE ", "# HELP ", "# UNIT "))
        for ln in body
    )
    if not body or not has_meaningful:
        return {
            "task_id": "std-prometheus-openmetrics-lint",
            "status": "needs_more_data",
            "has_eof": False,
            "families": {},
            "sample_count": 0,
            "errors": ["NO_OPENMETRICS_LINES"],
        }
    valid_types = {"counter", "gauge", "histogram", "summary", "info", "stateset", "gaugehistogram", "unknown"}
    families: dict[str, str] = {}
    has_eof = False
    sample_count = 0
    errors: list[str] = []
    hist_buckets: dict[tuple[str, tuple[tuple[str, str], ...]], list[tuple[float, float]]] = {}
    seen_series: set[tuple[str, tuple[tuple[str, str], ...], str | None]] = set()

    for idx, ln in enumerate(body):
        s = ln.strip()
        if s == "# EOF":
            has_eof = True
            if idx != len(body) - 1:
                errors.append("CONTENT_AFTER_EOF")
            continue
        if s.startswith("# TYPE "):
            parts = s.split()
            if len(parts) != 4 or not _METRIC_NAME_RE.fullmatch(parts[2]) or parts[3] not in valid_types:
                errors.append("INVALID_TYPE_HEADER")
            elif parts[2] in families:
                errors.append("DUPLICATE_TYPE_HEADER")
            else:
                families[parts[2]] = parts[3]
            continue
        if s.startswith("# HELP ") or s.startswith("# UNIT "):
            parts = s.split(None, 3)
            if len(parts) < 4 or not _METRIC_NAME_RE.fullmatch(parts[2]):
                errors.append("INVALID_METADATA_HEADER")
            continue
        if s.startswith("#"):
            continue

        # Parse sample line
        m_brace = re.match(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(.*)\})?\s+(\S+)(?:\s+(\S+))?$", s)
        if not m_brace:
            errors.append("MALFORMED_SAMPLE_LINE")
            continue
        mname, raw_lbls, val_s, ts_s = m_brace.group(1), m_brace.group(2), m_brace.group(3), m_brace.group(4)
        labels: dict[str, str] = {}
        if raw_lbls is not None:
            parsed_l, lerr = _parse_openmetrics_labels(raw_lbls)
            if lerr:
                errors.append(lerr)
                continue
            labels = parsed_l or {}
        try:
            fval = float(val_s)
        except ValueError:
            errors.append("INVALID_SAMPLE_VALUE")
            continue
        if ts_s is not None:
            try:
                ts_f = float(ts_s)
                if not math.isfinite(ts_f):
                    raise ValueError()
            except ValueError:
                errors.append("INVALID_SAMPLE_TIMESTAMP")
                continue
        sample_count += 1
        series_key = (mname, tuple(sorted(labels.items())), ts_s)
        if series_key in seen_series:
            errors.append("DUPLICATE_METRIC_SERIES")
        else:
            seen_series.add(series_key)

        if (families.get(mname) == "counter" or (mname.endswith("_total") and families.get(mname[:-6]) == "counter")) and (
            not math.isfinite(fval) or fval < 0.0
        ):
            errors.append("INVALID_COUNTER_VALUE")

        if mname.endswith("_bucket"):
            fam = mname[:-7]
            if families.get(fam) == "histogram":
                if "le" not in labels:
                    errors.append("MISSING_HISTOGRAM_LE")
                else:
                    le_s = labels["le"]
                    try:
                        le_f = math.inf if le_s == "+Inf" else float(le_s)
                    except ValueError:
                        errors.append("INVALID_HISTOGRAM_LE")
                        continue
                    if math.isnan(le_f) or (math.isinf(le_f) and le_f < 0):
                        errors.append("INVALID_HISTOGRAM_LE")
                        continue
                    if not math.isfinite(fval) or fval < 0.0:
                        errors.append("INVALID_HISTOGRAM_VALUE")
                        continue
                    base_lbls = tuple(sorted((k, v) for k, v in labels.items() if k != "le"))
                    hist_buckets.setdefault((fam, base_lbls), []).append((le_f, fval))
        if "quantile" in labels and families.get(mname) == "summary":
            try:
                qv = float(labels["quantile"])
                if not (0.0 <= qv <= 1.0):
                    errors.append("INVALID_SUMMARY_QUANTILE")
            except ValueError:
                errors.append("INVALID_SUMMARY_QUANTILE")

    for _key, blist in hist_buckets.items():
        if not any(math.isinf(le) and le > 0 for le, _ in blist):
            errors.append("MISSING_INF_BUCKET")
        ordered = sorted(blist, key=lambda x: x[0])
        for i in range(1, len(ordered)):
            if ordered[i][0] == ordered[i - 1][0]:
                errors.append("DUPLICATE_HISTOGRAM_BUCKET")
            if ordered[i][1] < ordered[i - 1][1]:
                errors.append("HISTOGRAM_NON_MONOTONIC")
                break

    if not has_eof:
        errors.append("MISSING_EOF")
    errs = sorted(set(errors))
    return {
        "task_id": "std-prometheus-openmetrics-lint",
        "status": "invalid" if errs else "valid",
        "has_eof": has_eof,
        "families": {k: families[k] for k in sorted(families)},
        "sample_count": sample_count,
        "errors": errs,
    }


# --- 7. UK/Ireland SEDOL check digit ---
def _render_sedol(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SEDOL_CODES":
        return {
            "task_id": "std-sedol-check-digit",
            "status": "needs_more_data",
            "records": [],
            "errors": ["NO_SEDOL_CODES"],
        }
    weights = (1, 3, 1, 7, 3, 9)
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for raw in lines[1:]:
        code = raw.upper()
        if not _SEDOL_RE.fullmatch(code):
            records.append({"code": raw, "valid": False, "expected_check": None, "error": "INVALID_SEDOL_FORMAT"})
            errors.append("INVALID_SEDOL_FORMAT")
            continue
        total = 0
        for w, ch in zip(weights, code[:6]):
            val = int(ch) if ch.isdigit() else (ord(ch) - ord("A") + 10)
            total += w * val
        exp = (10 - (total % 10)) % 10
        ok = int(code[6]) == exp
        err = None if ok else "BAD_SEDOL_CHECK_DIGIT"
        if err:
            errors.append(err)
        records.append({"code": code, "valid": ok, "expected_check": exp, "error": err})
    errs = sorted(set(errors))
    return {"task_id": "std-sedol-check-digit", "status": "invalid" if errs else "valid", "records": records, "errors": errs}


# --- 8. GS1 SSCC-18 check digit ---
def _render_sscc18(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SSCC18_CODES":
        return {
            "task_id": "std-sscc18-gs1-check-digit",
            "status": "needs_more_data",
            "records": [],
            "errors": ["NO_SSCC18_CODES"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for raw in lines[1:]:
        s = raw.replace(" ", "")
        has_ai = False
        if s.startswith("(00)"):
            has_ai = True
            s = s[4:]
        elif len(s) == 20 and s.startswith("00"):
            has_ai = True
            s = s[2:]
        if not re.fullmatch(r"\d{18}", s, re.ASCII):
            records.append({"raw": raw, "valid": False, "sscc18": None, "error": "INVALID_SSCC18_FORMAT"})
            errors.append("INVALID_SSCC18_FORMAT")
            continue
        total = sum(int(ch) * (3 if idx % 2 == 0 else 1) for idx, ch in enumerate(s[:17]))
        exp = (10 - (total % 10)) % 10
        ok = int(s[17]) == exp
        err = None if ok else "BAD_SSCC18_CHECK_DIGIT"
        if err:
            errors.append(err)
        records.append(
            {
                "raw": raw,
                "sscc18": s,
                "has_ai_00": has_ai,
                "extension_digit": s[0],
                "expected_check": exp,
                "valid": ok,
                "error": err,
            }
        )
    errs = sorted(set(errors))
    return {"task_id": "std-sscc18-gs1-check-digit", "status": "invalid" if errs else "valid", "records": records, "errors": errs}


# --- 9. SNOMED CT Verhoeff check digit & partition ---
def _verhoeff_expected(body: str) -> int:
    c = 0
    for idx, ch in enumerate(reversed(body), start=1):
        c = _VERHOEFF_D[c][_VERHOEFF_P[idx % 8][int(ch)]]
    return _VERHOEFF_INV[c]


def _render_sctid(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SCTID_CODES":
        return {
            "task_id": "std-snomed-ct-verhoeff-check",
            "status": "needs_more_data",
            "records": [],
            "errors": ["NO_SCTID_CODES"],
        }
    part_map = {
        "00": ("concept", False),
        "01": ("description", False),
        "02": ("relationship", False),
        "10": ("concept", True),
        "11": ("description", True),
        "12": ("relationship", True),
    }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for raw in lines[1:]:
        if not _SCTID_RE.fullmatch(raw):
            records.append({"sctid": raw, "valid": False, "error": "INVALID_SCTID_FORMAT"})
            errors.append("INVALID_SCTID_FORMAT")
            continue
        part = raw[-3:-1]
        if part not in part_map:
            records.append({"sctid": raw, "valid": False, "partition": part, "error": "INVALID_PARTITION_ID"})
            errors.append("INVALID_PARTITION_ID")
            continue
        comp_type, has_ns = part_map[part]
        namespace = None
        if has_ns:
            if len(raw) < 11:
                records.append({"sctid": raw, "valid": False, "partition": part, "error": "MISSING_NAMESPACE"})
                errors.append("MISSING_NAMESPACE")
                continue
            namespace = raw[-10:-3]
        exp_ck = _verhoeff_expected(raw[:-1])
        ok = int(raw[-1]) == exp_ck
        err = None if ok else "BAD_VERHOEFF_CHECK_DIGIT"
        if err:
            errors.append(err)
        records.append(
            {
                "sctid": raw,
                "partition": part,
                "component_type": comp_type,
                "namespace": namespace,
                "expected_check": exp_ck,
                "valid": ok,
                "error": err,
            }
        )
    errs = sorted(set(errors))
    return {"task_id": "std-snomed-ct-verhoeff-check", "status": "invalid" if errs else "valid", "records": records, "errors": errs}


# --- 10. EPC SEPA Creditor Identifier Mod-97-10 ---
def _sepa_mod97(text: str) -> int:
    digits = "".join(str(ord(ch) - ord("A") + 10) if "A" <= ch <= "Z" else ch for ch in text)
    return int(digits) % 97


def _render_sepa_cid(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SEPA_CREDITOR_IDS":
        return {
            "task_id": "std-sepa-creditor-id-check",
            "status": "needs_more_data",
            "records": [],
            "errors": ["NO_SEPA_IDS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for raw in lines[1:]:
        compact = raw.replace(" ", "")
        m = _SEPA_RE.fullmatch(compact.upper())
        if not m or len(compact) > 35:
            records.append({"raw": raw, "valid": False, "error": "INVALID_SEPA_CID_FORMAT"})
            errors.append("INVALID_SEPA_CID_FORMAT")
            continue
        cc, zz, bbb, nat = m.group(1), m.group(2), m.group(3), m.group(4)
        if cc not in _SEPA_COUNTRIES:
            records.append({"raw": raw, "valid": False, "error": "INVALID_SEPA_CID_FORMAT"})
            errors.append("INVALID_SEPA_CID_FORMAT")
            continue
        nat_alnum = re.sub(r"[^A-Z0-9]", "", nat)
        if not nat_alnum or not nat_alnum.lstrip("0"):
            records.append({"raw": raw, "valid": False, "error": "INVALID_SEPA_CID_FORMAT"})
            errors.append("INVALID_SEPA_CID_FORMAT")
            continue
        rem = _sepa_mod97(nat_alnum + cc + zz)
        exp_zz = f"{98 - _sepa_mod97(nat_alnum + cc + '00'):02d}"
        ok = rem == 1
        err = None if ok else "BAD_SEPA_MOD97_CHECK"
        if err:
            errors.append(err)
        records.append(
            {
                "raw": raw,
                "country": cc,
                "business_code": bbb,
                "national_id": nat,
                "check_digits": zz,
                "expected_check": exp_zz,
                "valid": ok,
                "error": err,
            }
        )
    errs = sorted(set(errors))
    return {"task_id": "std-sepa-creditor-id-check", "status": "invalid" if errs else "valid", "records": records, "errors": errs}


# --- 11. SAM.gov UEI / D-U-N-S / CAGE ---
def _render_federal_ids(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "FEDERAL_ENTITY_IDS":
        return {
            "task_id": "std-sam-uei-duns-cage-parse",
            "status": "needs_more_data",
            "records": [],
            "errors": ["NO_FEDERAL_IDS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for ln in lines[1:]:
        if ":" not in ln:
            errors.append("MALFORMED_ENTITY_LINE")
            records.append({"raw": ln, "kind": None, "valid": False, "canonical": None, "error": "MALFORMED_ENTITY_LINE"})
            continue
        k, v = ln.split(":", 1)
        kind, val = k.strip().upper(), v.strip()
        if kind == "UEI":
            up = val.upper()
            ok = bool(_UEI_RE.fullmatch(up)) and not up.isdigit()
            err = None if ok else "INVALID_UEI"
            if err:
                errors.append(err)
            records.append({"raw": val, "kind": "UEI", "valid": ok, "canonical": up if ok else None, "error": err})
        elif kind == "DUNS":
            compact = val.replace("-", "")
            ok = bool(re.fullmatch(r"\d{9}", compact, re.ASCII)) and compact != "000000000" and (
                "-" not in val or bool(re.fullmatch(r"\d{2}-\d{3}-\d{4}", val, re.ASCII))
            )
            err = None if ok else "INVALID_DUNS"
            if err:
                errors.append(err)
            records.append({"raw": val, "kind": "DUNS", "valid": ok, "canonical": compact if ok else None, "error": err})
        elif kind == "CAGE":
            up = val.upper()
            ok = bool(_CAGE_RE.fullmatch(up))
            err = None if ok else "INVALID_CAGE"
            if err:
                errors.append(err)
            records.append({"raw": val, "kind": "CAGE", "valid": ok, "canonical": up if ok else None, "error": err})
        else:
            errors.append("UNKNOWN_ENTITY_KIND")
            records.append({"raw": val, "kind": kind, "valid": False, "canonical": None, "error": "UNKNOWN_ENTITY_KIND"})
    errs = sorted(set(errors))
    return {"task_id": "std-sam-uei-duns-cage-parse", "status": "invalid" if errs else "valid", "records": records, "errors": errs}


# --- 12. RFC 3492 Punycode bootstring codec ---
def _render_punycode(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "PUNYCODE_OPS":
        return {
            "task_id": "std-punycode-rfc3492-codec",
            "status": "needs_more_data",
            "operations": [],
            "errors": ["NO_PUNYCODE_OPS"],
        }
    ops: list[dict[str, Any]] = []
    errors: list[str] = []
    for ln in lines[1:]:
        parts = ln.split(None, 1)
        if len(parts) != 2:
            errors.append("MALFORMED_PUNYCODE_OP")
            ops.append({"op": parts[0] if parts else "", "valid": False, "error": "MALFORMED_PUNYCODE_OP"})
            continue
        cmd, label = parts[0], parts[1].strip()
        if cmd == "ENCODE":
            if not label or "." in label:
                errors.append("INVALID_LABEL")
                ops.append({"op": "ENCODE", "input": label, "valid": False, "error": "INVALID_LABEL"})
                continue
            try:
                boot = label.encode("punycode").decode("ascii")
            except UnicodeError:
                errors.append("PUNYCODE_ENCODE_ERROR")
                ops.append({"op": "ENCODE", "input": label, "valid": False, "error": "PUNYCODE_ENCODE_ERROR"})
                continue
            a_label = label if all(ord(c) < 128 for c in label) else f"xn--{boot}"
            if len(a_label) > 63:
                errors.append("LABEL_TOO_LONG")
                ops.append({"op": "ENCODE", "input": label, "valid": False, "error": "LABEL_TOO_LONG"})
                continue
            ops.append({"op": "ENCODE", "input": label, "bootstring": boot, "a_label": a_label, "valid": True, "error": None})
        elif cmd == "DECODE":
            if not label or "." in label or any(ord(c) <= 32 or ord(c) >= 127 for c in label):
                errors.append("INVALID_PUNYCODE")
                ops.append({"op": "DECODE", "input": label, "valid": False, "error": "INVALID_PUNYCODE"})
                continue
            is_alabel = label[:4].lower() == "xn--"
            raw_boot = label[4:] if is_alabel else label
            if not raw_boot or (
                is_alabel
                and (
                    len(label) > 63
                    or label.endswith("-")
                    or not re.fullmatch(r"[A-Za-z0-9-]+", label, re.ASCII)
                )
            ):
                errors.append("INVALID_PUNYCODE")
                ops.append({"op": "DECODE", "input": label, "valid": False, "error": "INVALID_PUNYCODE"})
                continue
            try:
                decoded = raw_boot.encode("ascii").decode("punycode")
            except UnicodeError:
                errors.append("INVALID_PUNYCODE")
                ops.append({"op": "DECODE", "input": label, "valid": False, "error": "INVALID_PUNYCODE"})
                continue
            if is_alabel:
                if (
                    not any(ord(c) >= 128 for c in decoded)
                    or decoded.startswith("-")
                    or decoded.endswith("-")
                    or "." in decoded
                    or any(ord(c) <= 32 or ord(c) == 127 for c in decoded)
                ):
                    errors.append("INVALID_PUNYCODE")
                    ops.append({"op": "DECODE", "input": label, "valid": False, "error": "INVALID_PUNYCODE"})
                    continue
                try:
                    re_enc = decoded.encode("punycode").decode("ascii")
                except UnicodeError:
                    errors.append("INVALID_PUNYCODE")
                    ops.append({"op": "DECODE", "input": label, "valid": False, "error": "INVALID_PUNYCODE"})
                    continue
                if re_enc.lower() != raw_boot.lower():
                    errors.append("INVALID_PUNYCODE")
                    ops.append({"op": "DECODE", "input": label, "valid": False, "error": "INVALID_PUNYCODE"})
                    continue
            ops.append({"op": "DECODE", "input": label, "decoded": decoded, "valid": True, "error": None})
        else:
            errors.append("UNKNOWN_PUNYCODE_OP")
            ops.append({"op": cmd, "valid": False, "error": "UNKNOWN_PUNYCODE_OP"})
    errs = sorted(set(errors))
    return {"task_id": "std-punycode-rfc3492-codec", "status": "invalid" if errs else "valid", "operations": ops, "errors": errs}


DISPATCH = {
    "std-robots-txt-rfc9309-eval": _render_robots,
    "std-security-txt-rfc9116-lint": _render_security_txt,
    "std-sip-uri-rfc3261-parse": _render_sip,
    "std-purl-package-url-parse": _render_purl,
    "std-pep440-version-sort": _render_pep440,
    "std-prometheus-openmetrics-lint": _render_openmetrics,
    "std-sedol-check-digit": _render_sedol,
    "std-sscc18-gs1-check-digit": _render_sscc18,
    "std-snomed-ct-verhoeff-check": _render_sctid,
    "std-sepa-creditor-id-check": _render_sepa_cid,
    "std-sam-uei-duns-cage-parse": _render_federal_ids,
    "std-punycode-rfc3492-codec": _render_punycode,
}


def render(raw: str) -> str:
    task_id, doc = _parse_envelope(raw)
    result = DISPATCH[task_id](doc)
    return json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except EnvelopeError as exc:
        sys.stdout.write(str(exc) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
