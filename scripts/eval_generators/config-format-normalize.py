#!/usr/bin/env python3
"""Deterministic heldout generator for the config-format-normalize P90 skill.

The reference normalizer below implements the subset documented in SKILL.md. Heldout
cases are fixed inputs; `expected` is computed from this reference parser, never by
running the skill. Stdlib only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

INT_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)$")
FLOAT_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)\.[0-9]+$")
EXP_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?[eE][+-]?[0-9]+$")
BARE_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
HCL_KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class Fatal(Exception):
    def __init__(self, line: int, code: str, message: str) -> None:
        super().__init__(message)
        self.line = line
        self.code = code
        self.message = message


def diag(line: int, code: str, message: str) -> dict:
    return {"line": line, "code": code, "message": message}


def _unescape_double(body: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            mapping = {"\\": "\\", '"': '"', "n": "\n", "t": "\t", "r": "\r"}
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
            out.append("\\" + nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _whole_quote(tok: str) -> tuple[str, str] | None:
    if len(tok) >= 2 and tok[0] == '"' and tok[-1] == '"':
        return ('"', _unescape_double(tok[1:-1]))
    if len(tok) >= 2 and tok[0] == "'" and tok[-1] == "'":
        return ("'", tok[1:-1].replace("''", "'"))
    return None


def _scan_quotes(tok: str) -> bool:
    """True when quotes inside tok are balanced (simple double/single quote scan)."""
    quote = None
    i = 0
    while i < len(tok):
        ch = tok[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < len(tok):
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        i += 1
    return quote is None


def split_flow(body: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quote = None
    i = 0
    while i < len(body):
        ch = body[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < len(body):
                buf.append(body[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "[{(":
            depth += 1
            buf.append(ch)
        elif ch in "]})":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def parse_value(tok: str) -> object:
    tok = tok.strip()
    if tok == "":
        return None
    quoted = _whole_quote(tok)
    if quoted is not None:
        return quoted[1]
    if tok[0] == "[" and tok[-1] == "]":
        return [parse_value(p) for p in split_flow(tok[1:-1])]
    if tok[0] == "{" and tok[-1] == "}":
        return parse_inline_object(tok[1:-1])
    low = tok.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~"):
        return None
    if INT_RE.match(tok):
        return int(tok)
    if FLOAT_RE.match(tok) or EXP_RE.match(tok):
        return float(tok)
    return tok


def parse_inline_object(body: str) -> dict:
    obj: dict = {}
    for part in split_flow(body):
        if part == "":
            continue
        idx = _find_sep(part, ("=", ":"))
        if idx is None:
            raise Fatal(0, "SYNTAX", "inline object entry has no '='")
        key = part[:idx].strip()
        quoted = _whole_quote(key)
        key = quoted[1] if quoted else key
        obj[key] = parse_value(part[idx + 1 :])
    return obj


def _find_sep(text: str, seps: tuple[str, ...]) -> int | None:
    quote = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < len(text):
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in seps and i > 0:
            return i
        i += 1
    return None


def _strip_comment(line: str, char: str) -> str:
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < len(line):
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == char and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
        i += 1
    return line


def _strip_ini_comment(line: str) -> str:
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < len(line):
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in ";#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
        i += 1
    return line


# ---------------------------------------------------------------- YAML


def normalize_yaml(text: str) -> tuple[object, list[dict]]:
    diags: list[dict] = []
    entries: list[list] = []
    for number, raw in enumerate(text.splitlines(), 1):
        lead = raw[: len(raw) - len(raw.lstrip(" \t"))]
        if "\t" in lead:
            raise Fatal(number, "BAD_INDENT", "tab indentation")
        clean = _strip_comment(raw, "#")
        body = clean.strip()
        if not body:
            continue
        indent = len(clean) - len(clean.lstrip(" "))
        if indent % 2:
            raise Fatal(
                number, "BAD_INDENT", "indentation is not a multiple of two spaces"
            )
        entries.append([number, indent // 2, body])

    if not entries:
        return {}, diags
    if entries[0][1] != 0:
        raise Fatal(entries[0][0], "BAD_INDENT", "first line must not be indented")
    if entries[0][2].startswith("- "):
        raise Fatal(entries[0][0], "SYNTAX", "top level must be a mapping")

    def parse_block(start: int, level: int):
        if entries[start][1] != level:
            raise Fatal(entries[start][0], "BAD_INDENT", "unexpected indentation")
        if entries[start][2].startswith("- "):
            out: list = []
            idx = start
            while idx < len(entries) and entries[idx][1] >= level:
                number, lv, body = entries[idx]
                if lv > level:
                    raise Fatal(
                        number, "BAD_INDENT", "list item cannot contain a nested block"
                    )
                if not body.startswith("- "):
                    raise Fatal(number, "SYNTAX", "mixed mapping and list at one level")
                out.append(parse_value(body[2:]))
                idx += 1
            return out, idx

        out_map: dict = {}
        idx = start
        while idx < len(entries):
            number, lv, body = entries[idx]
            if lv < level:
                break
            if lv > level:
                raise Fatal(number, "BAD_INDENT", "unexpected indentation")
            if body.startswith("- "):
                raise Fatal(number, "SYNTAX", "mixed mapping and list at one level")
            sep = _find_sep(body, (":",))
            if sep is None:
                raise Fatal(number, "SYNTAX", "mapping line has no colon")
            key = body[:sep].strip()
            if key == "":
                raise Fatal(number, "SYNTAX", "empty key")
            quoted = _whole_quote(key)
            if quoted is not None:
                key = quoted[1]
            elif not BARE_RE.match(key):
                raise Fatal(number, "SYNTAX", "key is not a bare word")
            rest = body[sep + 1 :].strip()
            if rest == "":
                if idx + 1 < len(entries) and entries[idx + 1][1] > level:
                    if entries[idx + 1][1] != level + 1:
                        raise Fatal(
                            entries[idx + 1][0],
                            "BAD_INDENT",
                            "indentation jumps a level",
                        )
                    value, idx = parse_block(idx + 1, level + 1)
                else:
                    value = None
                    idx += 1
            else:
                value = parse_value(rest)
                idx += 1
            if key in out_map:
                diags.append(diag(number, "DUP_KEY", f"duplicate key {key}"))
            out_map[key] = value
        return out_map, idx

    config, _ = parse_block(0, 0)
    return config, diags


# ---------------------------------------------------------------- TOML


def _split_dots(raw: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    quote = None
    i = 0
    while i < len(raw):
        ch = raw[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < len(raw):
                buf.append(raw[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch == ".":
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    parts.append("".join(buf).strip())
    return parts


def _parse_dotted(raw: str, number: int) -> list[str]:
    parts = _split_dots(raw)
    segs: list[str] = []
    for part in parts:
        part = part.strip()
        if part == "":
            raise Fatal(number, "SYNTAX", "empty table path segment")
        quoted = _whole_quote(part)
        if quoted is not None:
            segs.append(quoted[1])
        elif BARE_RE.match(part):
            segs.append(part)
        else:
            raise Fatal(number, "SYNTAX", "bad table path segment")
    return segs


def _ensure_table(root: dict, path: list[str], number: int) -> dict:
    node = root
    for seg in path:
        nxt = node.get(seg)
        if nxt is None:
            nxt = {}
            node[seg] = nxt
        elif isinstance(nxt, list):
            nxt = nxt[-1]
        elif not isinstance(nxt, dict):
            raise Fatal(number, "SYNTAX", f"{seg} is already a value")
        node = nxt
    return node


def normalize_toml(text: str) -> tuple[object, list[dict]]:
    diags: list[dict] = []
    root: dict = {}
    cur = root
    declared: set[tuple] = set()
    for number, raw in enumerate(text.splitlines(), 1):
        body = _strip_comment(raw, "#").strip()
        if not body:
            continue
        if body.startswith("[["):
            if not body.endswith("]]"):
                raise Fatal(number, "SYNTAX", "unterminated array-of-tables header")
            path = _parse_dotted(body[2:-2], number)
            parent = _ensure_table(root, path[:-1], number)
            name = path[-1]
            bucket = parent.setdefault(name, [])
            if not isinstance(bucket, list):
                raise Fatal(number, "SYNTAX", f"{name} is already a table")
            fresh: dict = {}
            bucket.append(fresh)
            cur = fresh
        elif body.startswith("["):
            if not body.endswith("]"):
                raise Fatal(number, "SYNTAX", "unterminated table header")
            path = _parse_dotted(body[1:-1], number)
            key = tuple(path)
            if key in declared:
                diags.append(diag(number, "DUP_KEY", "duplicate table header"))
            declared.add(key)
            cur = _ensure_table(root, path, number)
        else:
            sep = _find_sep(body, ("=",))
            if sep is None:
                raise Fatal(number, "SYNTAX", "line has no equals sign")
            key = body[:sep].strip()
            quoted = _whole_quote(key)
            if quoted is not None:
                key = quoted[1]
            elif not BARE_RE.match(key) or "." in key:
                raise Fatal(number, "SYNTAX", "bad key")
            value = parse_value(body[sep + 1 :])
            if key in cur:
                diags.append(diag(number, "DUP_KEY", f"duplicate key {key}"))
            cur[key] = value
    return root, diags


# ---------------------------------------------------------------- INI


def normalize_ini(text: str) -> tuple[object, list[dict]]:
    diags: list[dict] = []
    root: dict = {}
    cur = root
    seen: set[str] = set()
    for number, raw in enumerate(text.splitlines(), 1):
        body = _strip_ini_comment(raw).strip()
        if not body:
            continue
        if body.startswith("["):
            if not body.endswith("]"):
                raise Fatal(number, "SYNTAX", "unterminated section header")
            name = body[1:-1].strip()
            if name == "":
                raise Fatal(number, "SYNTAX", "empty section name")
            if name in seen:
                diags.append(diag(number, "DUP_KEY", "duplicate section"))
            seen.add(name)
            node = root.setdefault(name, {})
            if not isinstance(node, dict):
                raise Fatal(number, "SYNTAX", f"{name} is already a key")
            cur = node
        else:
            sep = _find_sep(body, ("=", ":"))
            if sep is None:
                raise Fatal(number, "SYNTAX", "line has no separator")
            key = body[:sep].strip()
            if key == "":
                raise Fatal(number, "SYNTAX", "empty key")
            quoted = _whole_quote(key)
            if quoted is not None:
                key = quoted[1]
            if key in cur:
                diags.append(diag(number, "DUP_KEY", f"duplicate key {key}"))
            cur[key] = parse_value(body[sep + 1 :])
    return root, diags


# ---------------------------------------------------------------- HCL


def _strip_hcl(lines: list[str]) -> list[str]:
    out: list[str] = []
    in_block = False
    for raw in lines:
        buf: list[str] = []
        quote = None
        i = 0
        while i < len(raw):
            ch = raw[i]
            if in_block:
                if ch == "*" and i + 1 < len(raw) and raw[i + 1] == "/":
                    in_block = False
                    i += 2
                    continue
                i += 1
                continue
            if quote:
                buf.append(ch)
                if ch == "\\" and quote == '"' and i + 1 < len(raw):
                    buf.append(raw[i + 1])
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in "\"'":
                quote = ch
                buf.append(ch)
                i += 1
                continue
            if ch == "/" and i + 1 < len(raw) and raw[i + 1] == "/":
                break
            if ch == "/" and i + 1 < len(raw) and raw[i + 1] == "*":
                in_block = True
                i += 2
                continue
            if ch == "#":
                break
            buf.append(ch)
            i += 1
        out.append("".join(buf))
    return out


def _hcl_block_header(body: str) -> tuple[str, list[str]] | None:
    if not body.endswith("{"):
        return None
    head = body[:-1].strip()
    pos = 0
    match = re.match(r"[A-Za-z0-9_-]+", head)
    if not match:
        return None
    kind = match.group(0)
    pos = match.end()
    labels: list[str] = []
    while pos < len(head):
        while pos < len(head) and head[pos] in " \t":
            pos += 1
        if pos >= len(head):
            break
        if head[pos] != '"':
            return None
        end = pos + 1
        while end < len(head):
            if head[end] == "\\" and end + 1 < len(head):
                end += 2
                continue
            if head[end] == '"':
                break
            end += 1
        if end >= len(head):
            return None
        labels.append(_unescape_double(head[pos + 1 : end]))
        pos = end + 1
    return kind, labels


def normalize_hcl(text: str) -> tuple[object, list[dict]]:
    diags: list[dict] = []
    root: dict = {}
    stack: list[dict] = [root]
    lines = _strip_hcl(text.splitlines())
    for number, raw in enumerate(lines, 1):
        body = raw.strip()
        if not body:
            continue
        if body == "}":
            if len(stack) == 1:
                raise Fatal(number, "SYNTAX", "unmatched closing brace")
            stack.pop()
            continue
        if body.startswith("}"):
            raise Fatal(number, "SYNTAX", "closing brace must be on its own line")
        header = _hcl_block_header(body)
        if header is not None:
            kind, labels = header
            node = stack[-1]
            for seg in [kind] + labels:
                nxt = node.get(seg)
                if nxt is None:
                    nxt = {}
                    node[seg] = nxt
                elif not isinstance(nxt, dict):
                    raise Fatal(number, "SYNTAX", f"{seg} is already a value")
                node = nxt
            stack.append(node)
            continue
        sep = _find_sep(body, ("=",))
        if sep is None:
            raise Fatal(number, "SYNTAX", "line is neither an attribute nor a block")
        key = body[:sep].strip()
        if not HCL_KEY_RE.match(key) or "." in key:
            raise Fatal(number, "SYNTAX", "bad attribute name")
        value = parse_value(body[sep + 1 :])
        table = stack[-1]
        if key in table:
            diags.append(diag(number, "DUP_KEY", f"duplicate attribute {key}"))
        table[key] = value
    if len(stack) != 1:
        raise Fatal(len(lines), "SYNTAX", "unclosed block")
    return root, diags


NORMALIZERS = {
    "yaml": normalize_yaml,
    "toml": normalize_toml,
    "ini": normalize_ini,
    "hcl": normalize_hcl,
}


def normalize(fmt: str, text: str) -> dict:
    try:
        config, diags = NORMALIZERS[fmt](text)
    except Fatal as exc:
        return {"config": None, "diagnostics": [diag(exc.line, exc.code, exc.message)]}
    return {"config": config, "diagnostics": diags}


# ---------------------------------------------------------------- heldout


HELDOUT: list[tuple[str, str, str]] = [
    (
        "heldout-yaml-nested-db",
        "yaml",
        "# service config\n"
        "service:\n"
        "  name: billing\n"
        "  replicas: 3\n"
        "  database:\n"
        "    host: db.internal\n"
        "    port: 5432\n"
        "    ssl: true\n"
        "  debug: false\n",
    ),
    (
        "heldout-yaml-list-and-types",
        "yaml",
        "queue:\n"
        "  name: events\n"
        "  workers: 8\n"
        "  topics:\n"
        "    - orders\n"
        "    - invoices\n"
        "  retry_after: 2.5\n"
        "  owner: null\n",
    ),
    (
        "heldout-yaml-quoted-escape",
        "yaml",
        "message: \"line one\\nline two\"\npath: 'C:\\temp'\nnote: '# not a comment'\n",
    ),
    (
        "heldout-yaml-duplicate",
        "yaml",
        "server:\n  host: old.example\n  port: 80\n  host: new.example\n",
    ),
    (
        "heldout-yaml-bad-indent",
        "yaml",
        "root:\n  child: 1\n   sibling: 2\n",
    ),
    (
        "heldout-yaml-syntax",
        "yaml",
        "server:\n  host localhost\n",
    ),
    (
        "heldout-toml-tables",
        "toml",
        "# app settings\n"
        'title = "edge cache"\n'
        "workers = 4\n"
        "\n"
        "[server]\n"
        'host = "0.0.0.0"\n'
        "port = 8080\n"
        "\n"
        "[server.tls]\n"
        "enabled = true\n"
        "min_version = 1.2\n",
    ),
    (
        "heldout-toml-array",
        "toml",
        "[build]\n"
        'targets = ["linux", "macos", "windows"]\n'
        'flags = ["-O2", "-g"]\n'
        "jobs = 6\n",
    ),
    (
        "heldout-toml-inline-table",
        "toml",
        "[limits]\ncpu = { cores = 4, burst = 8 }\nmemory = 512\n",
    ),
    (
        "heldout-toml-duplicate",
        "toml",
        "[cache]\nttl = 60\nttl = 120\nsize = 256\n",
    ),
    (
        "heldout-toml-duplicate-table",
        "toml",
        '[server]\nport = 80\n\n[server]\nhost = "localhost"\n',
    ),
    (
        "heldout-toml-syntax",
        "toml",
        "[server]\nport 8080\n",
    ),
    (
        "heldout-ini-sections",
        "ini",
        "; app config\n"
        "name = gateway\n"
        "\n"
        "[server]\n"
        "host = 10.0.0.5\n"
        "port = 8443\n"
        "enabled = true\n"
        "\n"
        "[logging]\n"
        "level = debug\n"
        "file = \n",
    ),
    (
        "heldout-ini-quoted",
        "ini",
        "[auth]\nrealm = \"internal zone\"\nnote = 'use # carefully'\nmode = oauth\n",
    ),
    (
        "heldout-ini-duplicate",
        "ini",
        "[server]\nport = 80\nport = 8080\ntimeout = 30\n",
    ),
    (
        "heldout-ini-syntax",
        "ini",
        "[server]\njust a sentence\n",
    ),
    (
        "heldout-hcl-block",
        "hcl",
        "# edge node\n"
        'region = "us-east-1"\n'
        "replicas = 2\n"
        "\n"
        'service "web" {\n'
        "  port = 8080\n"
        "  tls = true\n"
        "}\n",
    ),
    (
        "heldout-hcl-nested",
        "hcl",
        'resource "aws_instance" "web" {\n'
        '  ami = "ami-123"\n'
        "  count = 3\n"
        '  tags = { Name = "web", Env = "prod" }\n'
        "  root_block_device {\n"
        "    size = 40\n"
        "    encrypted = true\n"
        "  }\n"
        "}\n",
    ),
]


def build() -> list[dict]:
    rows: list[dict] = []
    for case_id, fmt, text in HELDOUT:
        rows.append(
            {
                "id": case_id,
                "input": json.dumps({"FORMAT": fmt, "TEXT": text}, ensure_ascii=False),
                "expected": normalize(fmt, text),
            }
        )
    return rows


def main() -> int:
    out = (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "config-format-normalize"
        / "evals"
        / "heldout.jsonl"
    )
    rows = build()
    out.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(rows)} heldout cases to {out}")
    for row in rows:
        print(row["id"], "->", json.dumps(row["expected"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
