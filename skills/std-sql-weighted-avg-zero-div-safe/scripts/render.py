#!/usr/bin/env python3
"""Deterministic renderer for standalone SQL Weighted Average & Zero-Division Safety Rewrite (split from PR #278 0a3b6fae)."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import re
import sys
from typing import Any

TASKS = (
    "std-sql-weighted-avg-zero-div-safe",
)
TASK_SET = frozenset(TASKS)


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def _sloads(raw: str) -> Any:
    return json.loads(raw, parse_constant=_deny, object_pairs_hook=_nd)



# ---- SQL lexical scanner (preserves string literals & strips comments safely) ----

def _tokenize_sql_segments(sql: str) -> list[tuple[str, str]]:
    """Split SQL into tagged segments: ('code'|'sq'|'dq'|'comment', text)."""
    segs: list[tuple[str, str]] = []
    n = len(sql)
    i = 0
    buf: list[str] = []

    def flush_code() -> None:
        if buf:
            segs.append(("code", "".join(buf)))
            buf.clear()

    while i < n:
        ch = sql[i]
        if ch == "$" and (tag := re.compile(r"\$(?:[A-Za-z_]\w*)?\$", re.ASCII).match(sql, i)):
            flush_code()
            delim = tag.group()
            close = sql.find(delim, tag.end())
            j = n if close < 0 else close + len(delim)
            segs.append(("sq", sql[i:j]))
            i = j
        elif ch == "'":
            flush_code()
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            segs.append(("sq", sql[i:j]))
            i = j
        elif ch == '"':
            flush_code()
            j = i + 1
            while j < n:
                if sql[j] == '"':
                    if j + 1 < n and sql[j + 1] == '"':
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            segs.append(("dq", sql[i:j]))
            i = j
        elif ch == "-" and i + 1 < n and sql[i + 1] == "-":
            flush_code()
            j = sql.find("\n", i + 2)
            j = n if j == -1 else j + 1
            segs.append(("comment", sql[i:j]))
            i = j
        elif ch == "/" and i + 1 < n and sql[i + 1] == "*":
            flush_code()
            depth, j = 1, i + 2
            while j < n and depth:
                if sql.startswith("/*", j):
                    depth += 1
                    j += 2
                elif sql.startswith("*/", j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            segs.append(("comment", sql[i:j]))
            i = j
        else:
            buf.append(ch)
            i += 1
    flush_code()
    return segs


def _sql_structure(sql: str) -> str:
    return "".join(txt if kind == "code" else " " * len(txt) for kind, txt in _tokenize_sql_segments(sql))



def _detect(raw: str) -> str | None:
    s = raw.strip()
    if not s.startswith("{"):
        return None
    try:
        d = _sloads(s)
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    if "div_audit_sql" in d:
        return "std-sql-weighted-avg-zero-div-safe"
    return None


def _find_top_level_keyword(struct: str, kw_pat: re.Pattern[str], start: int = 0) -> re.Match[str] | None:
    depth = 0
    i = start
    n = len(struct)
    found: re.Match[str] | None = None
    while i < n:
        ch = struct[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
        elif depth == 0 and found is None:
            m = kw_pat.match(struct, i)
            if m:
                found = m
        i += 1
    return found if depth == 0 else None



def _statements_match_head(sql: str, head_re: re.Pattern[str]) -> bool:
    if not isinstance(sql, str):
        return False
    struct = _sql_structure(sql)
    stmts = [s.strip() for s in struct.split(";") if s.strip()]
    for statement in stmts:
        if not head_re.match(statement):
            return False
        if re.match(r"WITH\b", statement, re.I):
            # This profile accepts read queries only, including the CTE bodies.
            if re.search(r"\b(?:UPDATE|INSERT|DELETE|MERGE)\b", statement, re.I):
                return False
            if not _find_top_level_keyword(statement, re.compile(r"\bSELECT\b", re.I)):
                return False
    return bool(stmts)



def _t_div_safe(raw: str) -> dict[str, Any]:
    tid = "std-sql-weighted-avg-zero-div-safe"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("div_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["div_audit_sql"]
    if not _statements_match_head(sql, re.compile(r"^(?:WITH|SELECT)\b", re.I)):
        return {"task_id": tid, "status": "invalid", "error": "NOT_A_SELECT_QUERY"}
    # Match a complete ratio between known expression boundaries. A clause,
    # window name or cast suffix must never become a numerator by accident.
    invalid = {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_DIVISION"}
    if "\x00" in sql:
        return invalid
    before = set("SELECT DISTINCT ALL WHEN THEN ELSE AND OR WHERE ON HAVING BY BETWEEN".split())
    after = set("AS FROM WHERE AND OR GROUP HAVING ORDER LIMIT OFFSET UNION EXCEPT INTERSECT THEN ELSE END ASC DESC IS BETWEEN".split())
    calls = set("ABS AVG CAST CEIL CEILING COALESCE COUNT FLOOR MAX MIN NULLIF ROUND SUM".split())
    reserved = before | after | {"CASE", "FILTER", "OVER", "NOT", "IN", "LIKE", "COLLATE", "AT"}
    ident = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
    tokens = []
    pos = 0
    for part, (kind, text) in enumerate(_tokenize_sql_segments(sql)):
        if kind == "code":
            for match in re.finditer(r"[A-Za-z_][A-Za-z0-9_.]*|<>|<=|>=|!=|\S", text):
                tokens.append((match[0].upper(), pos + match.start(), pos + match.end(), part))
        elif kind != "comment":
            tokens.append(("\x00", pos, pos + len(text), part))
        pos += len(text)
    words = [t[0] for t in tokens]
    stack, pairs, divisions = [], {}, []
    for i, word in enumerate(words):
        if word == "(":
            stack.append(i)
        elif word == ")":
            if not stack:
                return invalid
            j = stack.pop()
            pairs[j], pairs[i] = i, j
        elif word == "/":
            divisions.append(i)
        elif word == ";" and stack:
            return invalid
    if stack:
        return invalid

    def is_double_cast(lo: int, hi: int) -> bool:
        return (
            hi >= lo + 5
            and words[lo] == "CAST"
            and words[lo + 1] == "("
            and pairs.get(lo + 1) == hi
            and words[hi - 3 : hi] == ["AS", "DOUBLE", "PRECISION"]
        )

    def is_zero_nullif(lo: int, hi: int) -> bool:
        if hi < lo + 5 or words[lo] != "NULLIF" or words[lo + 1] != "(" or pairs.get(lo + 1) != hi:
            return False
        depth = 0
        commas: list[int] = []
        for k in range(lo + 2, hi):
            w = words[k]
            if w == "(":
                depth += 1
            elif w == ")":
                depth -= 1
            elif w == "," and depth == 0:
                commas.append(k)
        return commas == [hi - 2] and hi - 2 > lo + 2 and words[hi - 1] == "0"

    def operand(lo: int, hi: int, *, is_den: bool) -> bool:
        if lo < 0 or hi >= len(words) or not ident.fullmatch(sql[tokens[lo][1]:tokens[lo][2]]):
            return False
        if lo == hi:
            return words[lo] not in reserved
        if words[lo] not in calls or hi <= lo + 2 or pairs.get(lo + 1) != hi:
            return False
        # Allow one extra nesting level only for an already-applied outer safety wrapper
        # (CAST(... AS DOUBLE PRECISION) on numerators, NULLIF(..., 0) on denominators)
        # so rewriting any 1-nested-call query is strictly idempotent.
        max_nesting = 2 if ((not is_den and is_double_cast(lo, hi)) or (is_den and is_zero_nullif(lo, hi))) else 1
        nesting = 0
        commas = []
        for k in range(lo + 2, hi):
            w = words[k]
            if w == "(":
                nesting += 1
                if nesting > max_nesting:
                    return False
            elif w == ")":
                nesting -= 1
            elif w == "," and nesting == 0:
                commas.append(k)
            elif w in {"\x00", "/", ":", "[", "]", "OVER", "FILTER", "CASE", "SELECT"}:
                return False
        if words[lo] == "NULLIF":
            if len(commas) != 1 or commas[0] <= lo + 2 or commas[0] >= hi - 1:
                return False
            if is_den:
                return commas[0] == hi - 2 and words[hi - 1] == "0"
        return True

    chunks, pos, rewrites = [], 0, 0
    for i in divisions:
        if i == 0 or i + 1 >= len(tokens):
            return invalid
        start = pairs[i - 1] - 1 if words[i - 1] == ")" else i - 1
        stop = pairs[i + 2] if words[i + 2:i + 3] == ["("] else i + 1
        if start <= 0 or tokens[start][3] != tokens[stop][3] or tokens[start][1] < pos:
            return invalid
        if words[start - 1] not in before | {"(", ",", "+", "-", "*", "=", "<", ">", "<=", ">=", "<>", "!="}:
            return invalid
        if stop + 1 < len(words) and words[stop + 1] not in after | {")", ",", ";", "+", "-", "*", "=", "<", ">", "<=", ">=", "<>", "!="}:
            return invalid
        if not operand(start, i - 1, is_den=False) or not operand(i + 1, stop, is_den=True):
            return invalid
        num = sql[tokens[start][1]:tokens[i - 1][2]]
        den = sql[tokens[i + 1][1]:tokens[stop][2]]
        num_safe = is_double_cast(start, i - 1)
        den_safe = is_zero_nullif(i + 1, stop)
        if num_safe and den_safe:
            continue
        new_num = num if num_safe else f"CAST({num} AS DOUBLE PRECISION)"
        new_den = den if den_safe else f"NULLIF({den}, 0)"
        chunks.extend((sql[pos:tokens[start][1]], f"{new_num} / {new_den}"))
        pos = tokens[stop][2]
        rewrites += 1
    return {"task_id": tid, "status": "valid", "rewrites": rewrites, "rewritten_sql": "".join(chunks) + sql[pos:]}



DISPATCH = {
    "std-sql-weighted-avg-zero-div-safe": _t_div_safe,
}


def _parse_json_request(text: str) -> tuple[str | None, str | None, str | None]:
    """Keep the payload's original numeric lexemes. Never round-trip through float."""
    invalid = (None, None, "FIX: return only task_id and the complete input object.")
    try:
        obj = _sloads(text)
        if not isinstance(obj, dict) or set(obj) != {"task_id", "input"}:
            return invalid
        task = obj["task_id"]
        if not isinstance(task, str) or task not in TASK_SET or not isinstance(obj["input"], dict):
            return invalid
        # The strict parse above already rejected duplicate keys and extra text.
        # Walk only the two outer pairs to retain the exact source slice.
        decoder = json.JSONDecoder(parse_float=Decimal, parse_constant=_deny, object_pairs_hook=_nd)
        pos = text.index("{") + 1
        for _ in range(2):
            key, end = decoder.raw_decode(text, text.index('"', pos))
            start = text.index(":", end) + 1
            while text[start].isspace():
                start += 1
            _, pos = decoder.raw_decode(text, start)
            if key == "input":
                return task, text[start:pos], None
    except (ValueError, ArithmeticError, RecursionError):
        return invalid
    return invalid


def _parse_envelope(text: str) -> tuple[str | None, str | None, str | None]:
    if text.lstrip().startswith("{"):
        return _parse_json_request(text)
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = norm.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines or not lines[0].startswith("TASK:"):
        return None, None, 'FIX: return one JSON object with exactly two keys: {"task_id": "<exact task_id>", "input": <original input object>} (no markdown fences or extra prose).'
    if len(lines) < 3:
        return None, None, "FIX: output TASK: <task_id>, BEGIN_DOC, exact input, END_DOC."
    tid = lines[0][5:].strip()
    if tid not in TASK_SET:
        return None, None, f"FIX: unknown TASK id {tid!r}. Use an exact task_id from SKILL.md."
    if lines[1].strip() != "BEGIN_DOC":
        return None, None, "FIX: line 2 must be 'BEGIN_DOC'."
    end_positions = [i for i in range(2, len(lines)) if lines[i].strip() == "END_DOC"]
    if not end_positions:
        return None, None, "FIX: missing closing 'END_DOC' line."
    if len(end_positions) > 1 or end_positions[0] != len(lines) - 1:
        return None, None, "FIX: stop immediately after the first and only 'END_DOC' line."
    if any(ln.strip() == "BEGIN_DOC" or ln.startswith("TASK:") for ln in lines[2:-1]):
        return None, None, "FIX: return a single envelope."
    return tid, "\n".join(lines[2 : end_positions[0]]), None


def render(text: str) -> str:
    tid, body, err = _parse_envelope(text)
    if err is not None or tid is None or body is None:
        raise ValueError(err or "FIX: invalid envelope")
    det = _detect(body)
    if det is None:
        raise ValueError("FIX: expected one JSON object with one unambiguous SQL task.")
    if det != tid:
        raise ValueError(f"FIX: input matches task {det!r}, not {tid!r}. Set task_id to {det!r}.")
    return json.dumps(DISPATCH[tid](body), sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render standalone SQL zero-division safety rewrite report")
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(open(args.input, encoding="utf-8").read()))
        return 0
    except ValueError as exc:
        print(str(exc))
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
