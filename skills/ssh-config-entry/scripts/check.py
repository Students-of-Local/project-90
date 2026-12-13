#!/usr/bin/env python3
"""Deterministic two-layer checker for the ssh-config-entry Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and candidate output (OpenSSH stanza
syntax, 4-space indentation, canonical directives, field validity, and input grounding).
Layer 2 (`grade`):   runs Layer 1 + exact ground-truth verification against case["expected"].
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ALLOWED_DIRECTIVES = ("HostName", "User", "Port", "IdentityFile")
PREAMBLE_PREFIXES = (
    "here is",
    "here's",
    "sure",
    "below is",
    "ssh config",
    "config entry:",
    "stanza:",
)
HOST_TOKEN_RE = re.compile(r"^[A-Za-z0-9._*?-]+$")
USER_RE = re.compile(r"^[A-Za-z0-9._-]+$")
DNS_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
IPV4_OCTET_RE = re.compile(r"^(?:0|[1-9][0-9]{0,2})$")
HEX_GROUP_RE = re.compile(r"^[0-9a-f]{1,4}$")
PLACEHOLDER_RE = re.compile(
    r"(?:<[^>\s]+>|/path/to/|\bTODO\b|\bCHANGEME\b|BEGIN\s+OPENSSH)", re.I
)
NULL_ID_VALUES = frozenset(
    {
        "",
        "-",
        "default",
        "n/a",
        "na",
        "nil",
        "no",
        "no identity file",
        "no key",
        "none",
        "none required",
        "not required",
        "not set",
        "not specified",
        "null",
        "omit",
        "omitted",
        "unneeded",
        "unset",
    }
)
KEY_LABEL_RE = re.compile(
    r"(?im)^[ \t]*(?:[-*+>][ \t]*)*(?P<label>"
    r"identity[\s_]?file"
    r"|private[\s_]+key(?:[\s_]+path)?"
    r"|ssh[\s_]+key(?:[\s_]+path)?"
    r"|key[\s_]+file"
    r"|key[\s_]+path"
    r"|key"
    r")[ \t]*(?:->|=>|::|:|=)[ \t]*(?P<value>.+?)[ \t]*$"
)
SSH_KEY_FLAG_RE = re.compile(r"""(?<![\w-])-i[ \t]*(?P<value>"[^"]*"|'[^']*'|\S+)""")


def _is_valid_ipv4(value: str) -> bool:
    parts = value.split(".")
    if len(parts) != 4:
        return False
    return all(
        IPV4_OCTET_RE.fullmatch(p) is not None and 0 <= int(p) <= 255 for p in parts
    )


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
            return len(hex_groups) + 2 < 8 and all(
                HEX_GROUP_RE.fullmatch(g) is not None for g in hex_groups
            )
        return len(groups) < 8 and all(
            HEX_GROUP_RE.fullmatch(g) is not None for g in groups
        )

    groups = value.split(":")
    if "." in groups[-1]:
        if not _is_valid_ipv4(groups[-1]):
            return False
        hex_groups = groups[:-1]
        return len(hex_groups) == 6 and all(
            HEX_GROUP_RE.fullmatch(g) is not None for g in hex_groups
        )
    return len(groups) == 8 and all(
        HEX_GROUP_RE.fullmatch(g) is not None for g in groups
    )


def _is_valid_hostname(value: str) -> bool:
    if not value or len(value) > 253 or value != value.lower():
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


def _parse_stanza(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one valid OpenSSH Host stanza."]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY the plain OpenSSH config stanza."
        ]
    if raw.startswith("{") or raw.startswith("["):
        return None, ["FIX: Output plain OpenSSH config stanza text, not raw JSON."]

    raw_lines = [ln.rstrip() for ln in raw.splitlines()]
    if any(not ln.strip() for ln in raw_lines):
        fixes.append("FIX: Remove blank lines inside the single Host stanza.")

    lines = [ln for ln in raw_lines if ln.strip()]
    first = lines[0]
    if any(first.strip().lower().startswith(p) for p in PREAMBLE_PREFIXES):
        return None, [
            "FIX: Remove conversational preamble. Start immediately with `Host <alias>`."
        ]
    if any(ln.lstrip().startswith("#") for ln in lines):
        fixes.append("FIX: Remove comment lines starting with `#`.")

    if first[0].isspace():
        fixes.append(
            "FIX: The first line `Host <alias>` must start at column 0 with no leading spaces."
        )
    if not first.lstrip().startswith("Host "):
        return None, fixes + [
            f"FIX: First line must start with `Host <alias>`, got {first!r}."
        ]

    host_raw = first.lstrip()[5:].strip()
    host_tokens = host_raw.split()
    if (
        not host_tokens
        or any(not HOST_TOKEN_RE.fullmatch(tok) for tok in host_tokens)
        or PLACEHOLDER_RE.search(host_raw)
    ):
        fixes.append(f"FIX: Invalid Host alias {host_raw!r}.")
    host_val = " ".join(host_tokens)

    seen_order: list[str] = []
    fields: dict[str, Any] = {
        "host": host_val,
        "hostname": None,
        "user": None,
        "port": None,
        "identity_file": None,
    }

    for idx, line in enumerate(lines[1:], start=2):
        if line.lstrip().startswith("Host ") or line.lstrip().startswith("Match "):
            fixes.append(
                f"FIX: Line {idx} starts a second stanza; output ONLY one `Host` stanza."
            )
            continue
        if not line.startswith("    ") or (len(line) > 4 and line[4].isspace()):
            fixes.append(
                f"FIX: Line {idx} ({line!r}) must be indented with exactly 4 spaces."
            )
            continue
        body = line[4:]
        if " " not in body:
            fixes.append(
                f"FIX: Line {idx} ({body!r}) must be formatted as `<Directive> <Value>`."
            )
            continue
        key, val = body.split(" ", 1)
        if not val or val[0].isspace():
            fixes.append(
                f"FIX: Line {idx} must use exactly one space between `{key}` and its value."
            )
            continue
        if key not in ALLOWED_DIRECTIVES:
            canonical_map = {d.lower(): d for d in ALLOWED_DIRECTIVES}
            if key.lower() in canonical_map:
                fixes.append(
                    f"FIX: Line {idx} keyword `{key}` must use canonical casing `{canonical_map[key.lower()]}`."
                )
            else:
                fixes.append(
                    f"FIX: Line {idx} uses unsupported directive `{key}`. Allowed: {', '.join(ALLOWED_DIRECTIVES)}."
                )
            continue
        if key in seen_order:
            fixes.append(f"FIX: Duplicate `{key}` directive on line {idx}.")
            continue
        seen_order.append(key)

        if PLACEHOLDER_RE.search(val):
            fixes.append(
                f"FIX: `{key}` contains a placeholder or secret marker ({val!r})."
            )
            continue

        if key == "HostName":
            if not _is_valid_hostname(val):
                fixes.append(
                    f"FIX: `HostName` ({val!r}) must be a valid lowercase DNS name, IPv4, or unbracketed IPv6 address."
                )
            fields["hostname"] = val
        elif key == "User":
            if not USER_RE.fullmatch(val):
                fixes.append(
                    f"FIX: `User` ({val!r}) contains invalid username characters."
                )
            fields["user"] = val
        elif key == "Port":
            if not re.fullmatch(r"[1-9][0-9]*", val):
                fixes.append(
                    f"FIX: `Port` ({val!r}) must be an integer between 1 and 65535 without leading zeros."
                )
            else:
                port_num = int(val)
                if not (1 <= port_num <= 65535):
                    fixes.append(
                        f"FIX: `Port` ({port_num}) must be between 1 and 65535."
                    )
                fields["port"] = port_num
        elif key == "IdentityFile":
            if any(ch.isspace() for ch in val):
                if not (
                    len(val) >= 3
                    and val.startswith('"')
                    and val.endswith('"')
                    and '"' not in val[1:-1]
                ):
                    fixes.append(
                        f"FIX: `IdentityFile` path with spaces ({val!r}) must be wrapped in double quotes."
                    )
                    fields["identity_file"] = val.strip('"')
                else:
                    fields["identity_file"] = val[1:-1]
            else:
                if '"' in val or "'" in val:
                    fixes.append(
                        f"FIX: `IdentityFile` path without spaces ({val!r}) should not be quoted."
                    )
                    fields["identity_file"] = val.strip("\"'")
                else:
                    fields["identity_file"] = val
            id_path = str(fields["identity_file"])
            if "/" not in id_path:
                fixes.append(
                    f"FIX: `IdentityFile` ({id_path!r}) must be a valid key path."
                )

    if fields["hostname"] is None:
        fixes.append("FIX: Stanza must include a `HostName` directive.")

    expected_order = [d for d in ALLOWED_DIRECTIVES if d in seen_order]
    if seen_order != expected_order and not fixes:
        fixes.append(f"FIX: Order directives as {', '.join(expected_order)}.")

    return fields, fixes


def _clean_labeled_value(value: str) -> str:
    """Strip sentence punctuation and paired wrappers from an input label value."""
    cleaned = value.strip().rstrip(",;")
    if cleaned.endswith(".") and not cleaned.endswith(("/.", "..")):
        cleaned = cleaned[:-1].rstrip(",;")
    for _ in range(3):
        cleaned = cleaned.strip()
        if len(cleaned) >= 4 and cleaned.startswith("**") and cleaned.endswith("**"):
            cleaned = cleaned[2:-2].strip()
            continue
        if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in "\"'`":
            cleaned = cleaned[1:-1].strip()
            continue
        if len(cleaned) >= 2 and cleaned.startswith("<") and cleaned.endswith(">"):
            cleaned = cleaned[1:-1].strip()
            continue
        break
    return cleaned


def _labeled_key_paths(input_text: str) -> list[str]:
    """Return key paths the input explicitly labels as the identity of the target."""
    paths: list[str] = []
    for match in KEY_LABEL_RE.finditer(input_text):
        value = _clean_labeled_value(match.group("value"))
        if value.lower() in NULL_ID_VALUES or "/" not in value:
            continue
        if value not in paths:
            paths.append(value)
    for line in input_text.splitlines():
        if not re.search(r"\bssh\b", line, re.I):
            continue
        for match in SSH_KEY_FLAG_RE.finditer(line):
            value = _clean_labeled_value(match.group("value"))
            if value.lower() in NULL_ID_VALUES or "/" not in value:
                continue
            if value not in paths:
                paths.append(value)
    return paths


def check_runtime(input_text: str, output: str) -> list[str]:
    fields, fixes = _parse_stanza(output)
    if fields is None:
        return fixes

    input_lower = input_text.lower()
    input_ws_collapsed = " ".join(input_text.split())

    for tok in str(fields["host"]).split():
        if tok.lower() not in input_lower:
            fixes.append(
                f"FIX: `Host` alias {tok!r} does not appear in the source input."
            )

    if fields["hostname"] is not None:
        hn = str(fields["hostname"])
        if hn.lower() not in input_lower:
            fixes.append(
                f"FIX: `HostName` ({hn!r}) does not appear in the source input."
            )

    if fields["user"] is not None:
        usr = str(fields["user"])
        if usr.lower() not in input_lower:
            fixes.append(f"FIX: `User` ({usr!r}) does not appear in the source input.")

    if fields["port"] is not None:
        port_str = str(fields["port"])
        if not re.search(rf"(?<![0-9]){re.escape(port_str)}(?![0-9])", input_text):
            fixes.append(
                f"FIX: `Port` ({port_str}) does not appear in the source input."
            )

    if fields["identity_file"] is not None:
        id_path = str(fields["identity_file"])
        if (
            id_path not in input_text
            and " ".join(id_path.split()) not in input_ws_collapsed
        ):
            fixes.append(
                f"FIX: `IdentityFile` ({id_path!r}) does not appear in the source input."
            )
    else:
        labeled_paths = _labeled_key_paths(input_text)
        if labeled_paths:
            listed = ", ".join(repr(p) for p in labeled_paths[:3])
            fixes.append(
                "FIX: The input names an identity file path for the target "
                f"({listed}) but the rendered stanza has no `IdentityFile` line. "
                "Set `identity_file` in the JSON to the target key path, copied exactly."
            )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    expected_text = str(case["expected"]).strip()
    actual_text = output.strip()
    if actual_text == expected_text:
        return []

    got_fields, _ = _parse_stanza(actual_text)
    exp_fields, exp_errs = _parse_stanza(expected_text)
    if got_fields is None or exp_fields is None or exp_errs:
        return [
            f"FAIL: Stanza does not match expected output.\nExpected:\n{expected_text}\nGot:\n{actual_text}"
        ]

    diffs: list[str] = []
    for key in ("host", "hostname", "user", "port", "identity_file"):
        if got_fields[key] != exp_fields[key]:
            diffs.append(
                f"FAIL: {key}={got_fields[key]!r} expected {exp_fields[key]!r}"
            )
    if not diffs:
        diffs.append("FAIL: Formatting differs from expected canonical stanza.")
    return diffs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
