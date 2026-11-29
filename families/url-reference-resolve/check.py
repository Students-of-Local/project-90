#!/usr/bin/env python3
"""Deterministic checker for url-reference-resolve (RFC 3986 §5.2 + §5.4)."""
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

REQUIRED_INPUTS = ["base_uri", "reference"]
URI_RE = re.compile(r"^(?:([^:/?#]+):)?(?://([^/?#]*))?([^?#]*)(?:\?([^#]*))?(?:#(.*))?$")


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
            nxt = inp.find("/", 1) if inp.startswith("/") else inp.find("/")
            if nxt == -1:
                out.append(inp)
                inp = ""
            else:
                out.append(inp[:nxt])
                inp = inp[nxt:]
    return "".join(out)


def _merge(base_auth: str | None, base_path: str, ref_path: str) -> str:
    if base_auth is not None and not base_path:
        return "/" + ref_path
    idx = base_path.rfind("/")
    if idx == -1:
        return ref_path
    return base_path[: idx + 1] + ref_path


def resolve_reference_rfc3986(base_uri: str, reference: str) -> str:
    """Strict RFC 3986 §5.2.2 Reference Resolution (strict parser)."""
    mb = URI_RE.match(base_uri)
    mr = URI_RE.match(reference)
    assert mb is not None and mr is not None
    b_scheme, b_auth, b_path, b_query, _ = mb.groups()
    r_scheme, r_auth, r_path, r_query, r_frag = mr.groups()

    if r_scheme is not None:
        t_scheme = r_scheme
        t_auth = r_auth
        t_path = remove_dot_segments(r_path)
        t_query = r_query
    else:
        if r_auth is not None:
            t_auth = r_auth
            t_path = remove_dot_segments(r_path)
            t_query = r_query
        else:
            if not r_path:
                t_path = b_path
                t_query = r_query if r_query is not None else b_query
            else:
                if r_path.startswith("/"):
                    t_path = remove_dot_segments(r_path)
                else:
                    t_path = remove_dot_segments(_merge(b_auth, b_path, r_path))
                t_query = r_query
            t_auth = b_auth
        t_scheme = b_scheme
    t_frag = r_frag

    # RFC 3986 §5.3 Component Recomposition
    res: list[str] = []
    if t_scheme is not None:
        res.append(t_scheme + ":")
    if t_auth is not None:
        res.append("//" + t_auth)
    res.append(t_path)
    if t_query is not None:
        res.append("?" + t_query)
    if t_frag is not None:
        res.append("#" + t_frag)
    return "".join(res)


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
        return ["FIX: Resolved URI must not contain spaces or extra prose."]
    m = URI_RE.match(raw)
    if not m or not m.group(1):
        return ["FIX: Resolved target URI must include a scheme."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    if got != case["expected"]:
        return [f"FAIL: Expected resolved URI {case['expected']!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
