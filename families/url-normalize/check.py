#!/usr/bin/env python3
"""Deterministic checker for url-normalize (RFC 3986 §6.2.2 + §5.2.4 syntax normalization only)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    check_single_line_string,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["url", "normalization_level"]
# RFC 3986 Appendix B URI regex
URI_RE = re.compile(r"^(?:([^:/?#]+):)?(?://([^/?#]*))?([^?#]*)(?:\?([^#]*))?(?:#(.*))?$")
PCT_RE = re.compile(r"%([0-9a-fA-F]{2})")
UNRESERVED = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def remove_dot_segments(path: str) -> str:
    """RFC 3986 §5.2.4 Remove Dot Segments exact algorithm."""
    inp = path
    out: list[str] = []
    while inp:
        if inp.startswith("../"):
            inp = inp[3:]
        elif inp.startswith("./"):
            inp = inp[2:]
        elif inp.startswith("/./"):
            inp = "/" + inp[3:]
        elif inp == "/.":
            inp = "/"
        elif inp.startswith("/../"):
            inp = "/" + inp[4:]
            if out:
                out.pop()
        elif inp == "/..":
            inp = "/"
            if out:
                out.pop()
        elif inp in (".", ".."):
            inp = ""
        else:
            if inp.startswith("/"):
                nxt = inp.find("/", 1)
            else:
                nxt = inp.find("/")
            if nxt == -1:
                out.append(inp)
                inp = ""
            else:
                out.append(inp[:nxt])
                inp = inp[nxt:]
    return "".join(out)


def _norm_pct(s: str) -> str:
    def _repl(m: re.Match[str]) -> str:
        hx = m.group(1).upper()
        val = int(hx, 16)
        ch = chr(val)
        if ch in UNRESERVED:
            return ch
        return f"%{hx}"

    return PCT_RE.sub(_repl, s)


def normalize_url_rfc3986(url: str) -> str:
    """RFC 3986 §6.2.2 syntax-based normalization (case, percent-encoding, dot-segments; NO §6.2.3 scheme rules)."""
    m = URI_RE.match(url.strip())
    assert m is not None
    scheme, authority, path, query, fragment = m.groups()
    out: list[str] = []
    if scheme is not None:
        out.append(scheme.lower() + ":")
    if authority is not None:
        # Preserve userinfo case, lowercase host only, preserve explicit port
        if "@" in authority:
            userinfo, hostport = authority.rsplit("@", 1)
            userinfo = _norm_pct(userinfo)
        else:
            userinfo, hostport = None, authority
        if hostport.startswith("["):
            end_b = hostport.find("]")
            host = hostport[: end_b + 1].lower()
            rest = hostport[end_b + 1 :]
            hostport = host + rest
        elif ":" in hostport:
            host, port = hostport.rsplit(":", 1)
            hostport = _norm_pct(host).lower() + ":" + port
        else:
            hostport = _norm_pct(hostport).lower()
        auth_norm = f"{userinfo}@{hostport}" if userinfo is not None else hostport
        out.append("//" + auth_norm)
    norm_path = remove_dot_segments(_norm_pct(path))
    out.append(norm_path)
    if query is not None:
        out.append("?" + _norm_pct(query))
    if fragment is not None:
        out.append("#" + _norm_pct(fragment))
    return "".join(out)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    if " " in raw or "\t" in raw:
        return ["FIX: Normalized URL must not contain unencoded whitespace or extra prose."]
    m = URI_RE.match(raw)
    if not m or not m.group(1):
        return ["FIX: Output must be a complete URI with a scheme."]
    # Idempotence check: a normalized URL must already be in RFC 3986 §6.2.2 normal form
    re_norm = normalize_url_rfc3986(raw)
    if re_norm != raw:
        return [f"FIX: URL is not in RFC 3986 §6.2.2 normal form (normalized: {re_norm!r})."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    if got != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
