#!/usr/bin/env python3
"""Deterministic renderer for the config-format-normalize Project 90 skill.

The <=3B student only transports text: it copies the FORMAT word and every physical line
of TEXT, unchanged, into one small JSON card.  This script owns the parsing that a small
model gets wrong: YAML indentation, block lists and nesting; TOML tables, arrays of
tables and inline values; INI sections and separators; HCL attribute blocks and labels;
one shared scalar typing pass; and 1-based line diagnostics for duplicate keys, bad
indentation and syntax errors.

Input  (--input): the student's raw JSON card `{"format": ..., "source_lines": [...]}`.
Output (stdout):  the exact `{"config": ..., "diagnostics": [...]}` JSON, or `FIX: ...`
                  lines with exit 1 when the card itself is not usable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FORMATS = ("yaml", "toml", "ini", "hcl")
CARD_KEYS = {"format", "source_lines"}
DUP_KEY = "DUP_KEY"
BAD_INDENT = "BAD_INDENT"
SYNTAX = "SYNTAX"

_INT_RE = re.compile(r"-?(?:0|[1-9][0-9]*)\Z")
_FLOAT_RE = re.compile(
    r"-?(?:(?:0|[1-9][0-9]*)\.[0-9]+|(?:0|[1-9][0-9]*)(?:\.[0-9]+)?[eE][+-]?[0-9]+)\Z"
)
_BARE_KEY_RE = re.compile(r"[A-Za-z0-9_.-]+\Z")
_TOML_KEY_RE = re.compile(r"[A-Za-z0-9_-]+\Z")
_HCL_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*\Z")
_HCL_BLOCK_RE = re.compile(
    r'([A-Za-z_][A-Za-z0-9_-]*)((?:\s+"(?:[^"\\]|\\.)*")*)\s*\{\Z'
)
_HCL_LABEL_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


class CardError(Exception):
    """The card itself cannot be rendered; the student must re-emit it."""


class Fatal(Exception):
    """The first fatal config line; parsing stops here."""

    def __init__(self, line: int, code: str, message: str) -> None:
        super().__init__(message)
        self.line = line
        self.code = code
        self.message = message


def _diag(line: int, code: str, message: str) -> dict[str, object]:
    return {"line": line, "code": code, "message": message}


# --- shared lexical helpers -------------------------------------------------


def _unescape_double(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            if nxt in ('"', "\\"):
                out.append(nxt)
                i += 2
                continue
            if nxt == "n":
                out.append("\n")
                i += 2
                continue
            if nxt == "t":
                out.append("\t")
                i += 2
                continue
            out.append("\\")
            out.append(nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _unquote(token: str) -> str:
    text = token.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return _unescape_double(text[1:-1])
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1].replace("''", "'")
    return text


def _split_items(text: str, sep: str = ",") -> list[str]:
    """Split on a top-level separator, respecting quotes and bracket depth."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quote = None
    escaped = False
    for ch in text:
        if quote is not None:
            buf.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\" and quote == '"':
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "[{(":
            depth += 1
            buf.append(ch)
        elif ch in "]})":
            depth -= 1
            buf.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def _strip_comment(text: str, markers: tuple[str, ...], after_space: bool = True) -> str:
    """Cut at a comment marker outside quotes; markers may be multi-character."""
    quote = None
    escaped = False
    i = 0
    while i < len(text):
        ch = text[i]
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\" and quote == '"':
                escaped = True
            elif ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            i += 1
            continue
        for marker in markers:
            if text.startswith(marker, i):
                if not after_space or i == 0 or text[i - 1].isspace():
                    return text[:i]
        i += 1
    return text


def _find_sep(text: str, chars: str) -> int:
    """Index of the first separator character outside quotes, or -1."""
    quote = None
    escaped = False
    for i, ch in enumerate(text):
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\" and quote == '"':
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in chars:
            return i
    return -1


def parse_scalar(token: str) -> object:
    text = token.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return _unescape_double(text[1:-1])
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if text == "" or text == "~" or text.lower() == "null":
        return None
    low = text.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if _INT_RE.fullmatch(text):
        return int(text)
    if _FLOAT_RE.fullmatch(text):
        return float(text)
    return text


def _parse_inline_table(inner: str, line: int, seps: str) -> dict[str, object]:
    obj: dict[str, object] = {}
    for part in _split_items(inner):
        if not part.strip():
            continue
        sep = _find_sep(part, seps)
        if sep < 0:
            raise Fatal(line, SYNTAX, "inline table entry has no separator")
        key = _unquote(part[:sep])
        if not key:
            raise Fatal(line, SYNTAX, "inline table entry has an empty key")
        obj[key] = parse_value(part[sep + 1 :], line, True, seps)
    return obj


def parse_value(token: str, line: int, inline_tables: bool = False, seps: str = "=") -> object:
    text = token.strip()
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [parse_value(part, line, inline_tables, seps) for part in _split_items(inner) if part.strip()]
    if inline_tables and text.startswith("{") and text.endswith("}"):
        return _parse_inline_table(text[1:-1], line, seps)
    return parse_scalar(text)


# --- YAML -------------------------------------------------------------------


def _yaml_records(lines: list[str]) -> list[tuple[int, int, str]]:
    records: list[tuple[int, int, str]] = []
    for number, raw in enumerate(lines, start=1):
        raw = raw.rstrip("\r")
        if not raw.strip():
            continue
        body = _strip_comment(raw, ("#",)).rstrip()
        if not body.strip():
            continue
        lead = body[: len(body) - len(body.lstrip(" \t"))]
        if "\t" in lead:
            raise Fatal(number, BAD_INDENT, "tabs are not allowed in YAML indentation")
        indent = len(lead)
        if indent % 2:
            raise Fatal(number, BAD_INDENT, "indentation must be an even number of spaces")
        records.append((number, indent, body[indent:].rstrip()))
    return records


def _yaml_key(token: str, line: int) -> str:
    text = token.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return _unquote(text)
    if _BARE_KEY_RE.fullmatch(text):
        return text
    raise Fatal(line, SYNTAX, "invalid YAML key")


def _yaml_list(records: list[tuple[int, int, str]], start: int, indent: int, diags: list[dict[str, object]]) -> tuple[list[object], int]:
    items: list[object] = []
    i = start
    while i < len(records) and records[i][1] == indent:
        line, _, text = records[i]
        if text != "-" and not text.startswith("- "):
            raise Fatal(line, SYNTAX, "expected a list item")
        items.append(parse_scalar(text[1:]))
        i += 1
        if i < len(records) and records[i][1] > indent:
            raise Fatal(records[i][0], BAD_INDENT, "a list item holds only a scalar")
    return items, i


def _yaml_map(records: list[tuple[int, int, str]], start: int, indent: int, diags: list[dict[str, object]]) -> tuple[dict[str, object], int]:
    obj: dict[str, object] = {}
    i = start
    while i < len(records) and records[i][1] == indent:
        line, _, text = records[i]
        if text == "-" or text.startswith("- "):
            raise Fatal(line, SYNTAX, "list item where a key is expected")
        sep = _find_sep(text, ":")
        if sep < 0:
            raise Fatal(line, SYNTAX, "line has no key/value separator")
        key = _yaml_key(text[:sep], line)
        if not key:
            raise Fatal(line, SYNTAX, "empty key")
        rest = text[sep + 1 :].strip()
        duplicate = key in obj
        if duplicate:
            diags.append(_diag(line, DUP_KEY, f"duplicate key {key}"))
        if rest:
            obj[key] = parse_value(rest, line)
            i += 1
            if i < len(records) and records[i][1] > indent:
                raise Fatal(records[i][0], BAD_INDENT, "indentation increases without an open key")
            continue
        i += 1
        if i < len(records) and records[i][1] > indent:
            if records[i][1] != indent + 2:
                raise Fatal(records[i][0], BAD_INDENT, "indentation jumps a level")
            child_line, _, child_text = records[i]
            if child_text == "-" or child_text.startswith("- "):
                child, i = _yaml_list(records, i, indent + 2, diags)
            else:
                child, i = _yaml_map(records, i, indent + 2, diags)
            obj[key] = child
        else:
            obj[key] = None
    return obj, i


def _parse_yaml(lines: list[str]) -> tuple[object, list[dict[str, object]]]:
    records = _yaml_records(lines)
    diags: list[dict[str, object]] = []
    if not records:
        return {}, diags
    line, indent, text = records[0]
    if indent != 0:
        raise Fatal(line, BAD_INDENT, "root entries start at column 1")
    if text == "-" or text.startswith("- "):
        raise Fatal(line, SYNTAX, "the root must be a mapping")
    config, _ = _yaml_map(records, 0, 0, diags)
    return config, diags


# --- TOML -------------------------------------------------------------------


def _toml_segments(text: str, line: int) -> list[str]:
    segments: list[str] = []
    for part in _split_items(text, "."):
        token = part.strip()
        if not token:
            raise Fatal(line, SYNTAX, "empty table path segment")
        if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
            segments.append(_unquote(token))
        elif _TOML_KEY_RE.fullmatch(token):
            segments.append(token)
        else:
            raise Fatal(line, SYNTAX, "invalid table path segment")
    return segments


def _toml_navigate(root: dict[str, object], segments: list[str], line: int) -> dict[str, object]:
    node = root
    for segment in segments:
        value = node.get(segment)
        if value is None:
            value = {}
            node[segment] = value
        if isinstance(value, list):
            if not value or not isinstance(value[-1], dict):
                raise Fatal(line, SYNTAX, "table path conflicts with an array value")
            node = value[-1]
        elif isinstance(value, dict):
            node = value
        else:
            raise Fatal(line, SYNTAX, "table path conflicts with a value")
    return node


def _parse_toml(lines: list[str]) -> tuple[object, list[dict[str, object]]]:
    root: dict[str, object] = {}
    diags: list[dict[str, object]] = []
    current = root
    declared: set[tuple[str, ...]] = set()
    for number, raw in enumerate(lines, start=1):
        body = _strip_comment(raw.rstrip("\r"), ("#",), after_space=False).strip()
        if not body:
            continue
        if body.startswith("[["):
            if not body.endswith("]]"):
                raise Fatal(number, SYNTAX, "unclosed array-of-tables header")
            segments = _toml_segments(body[2:-2], number)
            parent = _toml_navigate(root, segments[:-1], number)
            last = segments[-1]
            existing = parent.get(last)
            if existing is None:
                parent[last] = [{}]
                current = parent[last][0]
            elif isinstance(existing, list):
                existing.append({})
                current = existing[-1]
            else:
                raise Fatal(number, SYNTAX, "array of tables conflicts with a value")
            continue
        if body.startswith("["):
            if not body.endswith("]"):
                raise Fatal(number, SYNTAX, "unclosed table header")
            segments = _toml_segments(body[1:-1], number)
            parent = _toml_navigate(root, segments[:-1], number)
            last = segments[-1]
            existing = parent.get(last)
            if existing is not None and not isinstance(existing, dict):
                raise Fatal(number, SYNTAX, "table conflicts with a value")
            if tuple(segments) in declared:
                diags.append(_diag(number, DUP_KEY, f"duplicate table {'.'.join(segments)}"))
            declared.add(tuple(segments))
            if existing is None:
                parent[last] = {}
            current = parent[last]
            continue
        sep = _find_sep(body, "=")
        if sep < 0:
            raise Fatal(number, SYNTAX, "line has no '='")
        raw_key = body[:sep].strip()
        if len(raw_key) >= 2 and raw_key[0] == raw_key[-1] and raw_key[0] in "\"'":
            key = _unquote(raw_key)
        elif _TOML_KEY_RE.fullmatch(raw_key):
            key = raw_key
        else:
            raise Fatal(number, SYNTAX, "invalid key; quote a key that contains a dot")
        if key in current:
            diags.append(_diag(number, DUP_KEY, f"duplicate key {key}"))
        current[key] = parse_value(body[sep + 1 :], number, True)
    return root, diags


# --- INI --------------------------------------------------------------------


def _parse_ini(lines: list[str]) -> tuple[object, list[dict[str, object]]]:
    root: dict[str, object] = {}
    diags: list[dict[str, object]] = []
    current = root
    sections: dict[str, dict[str, object]] = {}
    seen: set[str] = set()
    for number, raw in enumerate(lines, start=1):
        body = _strip_comment(raw.rstrip("\r"), (";", "#")).strip()
        if not body:
            continue
        if body.startswith("["):
            if not body.endswith("]"):
                raise Fatal(number, SYNTAX, "unclosed section header")
            name = body[1:-1].strip()
            if not name:
                raise Fatal(number, SYNTAX, "empty section name")
            if name in seen:
                diags.append(_diag(number, DUP_KEY, f"duplicate section {name}"))
                current = sections[name]
                continue
            seen.add(name)
            existing = root.get(name)
            if existing is not None and not isinstance(existing, dict):
                raise Fatal(number, SYNTAX, "section name conflicts with a value")
            if existing is None:
                root[name] = {}
            current = root[name]
            sections[name] = current
            continue
        sep = _find_sep(body, "=:")
        if sep < 0:
            raise Fatal(number, SYNTAX, "no key/value separator")
        key = body[:sep].strip()
        if not key:
            raise Fatal(number, SYNTAX, "empty key")
        if key in current:
            diags.append(_diag(number, DUP_KEY, f"duplicate key {key}"))
        current[key] = parse_value(body[sep + 1 :], number)
    return root, diags


# --- HCL --------------------------------------------------------------------


def _hcl_clean(lines: list[str]) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    in_block = False
    for number, raw in enumerate(lines, start=1):
        raw = raw.rstrip("\r")
        buf: list[str] = []
        quote = None
        escaped = False
        i = 0
        while i < len(raw):
            if in_block:
                if raw.startswith("*/", i):
                    in_block = False
                    i += 2
                else:
                    i += 1
                continue
            ch = raw[i]
            if quote is not None:
                buf.append(ch)
                if escaped:
                    escaped = False
                elif ch == "\\" and quote == '"':
                    escaped = True
                elif ch == quote:
                    quote = None
                i += 1
                continue
            if ch in "\"'":
                quote = ch
                buf.append(ch)
                i += 1
                continue
            if ch == "#":
                break
            if raw.startswith("//", i):
                break
            if raw.startswith("/*", i):
                in_block = True
                i += 2
                continue
            buf.append(ch)
            i += 1
        out.append((number, "".join(buf)))
    return out


def _parse_hcl(lines: list[str]) -> tuple[object, list[dict[str, object]]]:
    root: dict[str, object] = {}
    diags: list[dict[str, object]] = []
    stack: list[tuple[dict[str, object], int]] = [(root, 0)]
    for number, raw in _hcl_clean(lines):
        text = raw.strip()
        if not text:
            continue
        if text == "}":
            if len(stack) == 1:
                raise Fatal(number, SYNTAX, "stray closing brace")
            stack.pop()
            continue
        if text.startswith("}"):
            raise Fatal(number, SYNTAX, "text after a closing brace")
        if text.endswith("{"):
            match = _HCL_BLOCK_RE.fullmatch(text)
            if match is None:
                raise Fatal(number, SYNTAX, "invalid block header")
            segments = [match.group(1)]
            segments.extend(_unescape_double(label) for label in _HCL_LABEL_RE.findall(match.group(2)))
            node = stack[-1][0]
            for segment in segments:
                value = node.get(segment)
                if value is None:
                    node[segment] = {}
                elif not isinstance(value, dict):
                    raise Fatal(number, SYNTAX, "block conflicts with a value")
                node = node[segment]
            stack.append((node, number))
            continue
        sep = _find_sep(text, "=")
        if sep < 0:
            raise Fatal(number, SYNTAX, "line is neither an attribute nor a block")
        key = text[:sep].strip()
        if not _HCL_NAME_RE.fullmatch(key):
            raise Fatal(number, SYNTAX, "invalid attribute name")
        current = stack[-1][0]
        if key in current:
            diags.append(_diag(number, DUP_KEY, f"duplicate key {key}"))
        current[key] = parse_value(text[sep + 1 :], number, True, "=:")
    if len(stack) > 1:
        raise Fatal(stack[1][1], SYNTAX, "unclosed block")
    return root, diags


# --- card handling ----------------------------------------------------------


def _card_lines(card: dict[str, object]) -> list[str]:
    assert isinstance(card["source_lines"], list)
    lines = [str(line).rstrip("\r") for line in card["source_lines"]]
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def render(raw: str) -> str:
    try:
        card = json.loads(raw)
    except ValueError as exc:
        raise CardError("the card is not valid JSON") from exc
    if not isinstance(card, dict):
        raise CardError("the card must be one JSON object")
    if set(card) != CARD_KEYS:
        raise CardError("the card must have exactly format and source_lines")
    fmt = card["format"]
    if not isinstance(fmt, str) or fmt.strip().lower() not in FORMATS:
        raise CardError("format must be yaml, toml, ini or hcl")
    lines_raw = card["source_lines"]
    if not isinstance(lines_raw, list) or not lines_raw or not all(isinstance(line, str) for line in lines_raw):
        raise CardError("source_lines must be a non-empty array of strings")
    fmt = fmt.strip().lower()
    lines = _card_lines(card)
    parser = {"yaml": _parse_yaml, "toml": _parse_toml, "ini": _parse_ini, "hcl": _parse_hcl}[fmt]
    try:
        config, diags = parser(lines)
    except Fatal as exc:
        config, diags = None, [_diag(exc.line, exc.code, exc.message)]
    return json.dumps({"config": config, "diagnostics": diags}, ensure_ascii=False, sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: Could not read the card file. Output the card as one file.")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(f"FIX: {exc}. Output one JSON object with format and source_lines.")
        return 1
    except Exception:  # noqa: BLE001 - any unforeseen input still gets a FIX line, never a traceback
        print("FIX: The card could not be rendered. Output one JSON object with format and source_lines.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
