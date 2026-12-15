#!/usr/bin/env python3
"""Independent verification checker for standalone SQL Weighted Average & Zero-Division Safety Rewrite (split from PR #278 0a3b6fae)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

KNOWN_TASKS = (
    "std-sql-weighted-avg-zero-div-safe",
)
KNOWN_SET = frozenset(KNOWN_TASKS)


def _reject_const(tok: str) -> Any:
    raise ValueError(tok)


def _unique_obj(items: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in items:
        if k in res:
            raise ValueError(f"dup:{k}")
        res[k] = v
    return res


def _load_strict(s: str) -> Any:
    return json.loads(s, parse_constant=_reject_const, object_pairs_hook=_unique_obj)



def _lex_sql(text: str) -> list[tuple[bool, bool, str]]:
    """Return list of (is_code, is_comment, chunk)."""
    out: list[tuple[bool, bool, str]] = []
    pos, end = 0, len(text)
    code_start = 0

    def emit_code(upto: int) -> None:
        nonlocal code_start
        if upto > code_start:
            out.append((True, False, text[code_start:upto]))

    while pos < end:
        c = text[pos]
        nxt = text[pos + 1] if pos + 1 < end else ""
        if c == "$" and (tag := re.match(r"\$(?:[A-Za-z_][A-Za-z_0-9]*)?\$", text[pos:])):
            emit_code(pos)
            delim = tag.group()
            close = text.find(delim, pos + len(delim))
            j = end if close < 0 else close + len(delim)
            out.append((False, False, text[pos:j]))
            pos = code_start = j
        elif c == "'" or c == '"':
            emit_code(pos)
            q = c
            j = pos + 1
            while j < end:
                if text[j] == q:
                    if j + 1 < end and text[j + 1] == q:
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append((False, False, text[pos:j]))
            pos = code_start = j
        elif c == "-" and nxt == "-":
            emit_code(pos)
            nl = text.find("\n", pos + 2)
            j = end if nl < 0 else nl + 1
            out.append((False, True, text[pos:j]))
            pos = code_start = j
        elif c == "/" and nxt == "*":
            emit_code(pos)
            depth, j = 1, end
            for token in re.compile(r"/\*|\*/").finditer(text, pos + 2):
                depth += 1 if token.group() == "/*" else -1
                if not depth:
                    j = token.end()
                    break
            out.append((False, True, text[pos:j]))
            pos = code_start = j
        else:
            pos += 1
    emit_code(end)
    return out


def _sql_structure(text: str) -> str:
    return "".join(seg if code else " " * len(seg) for code, _, seg in _lex_sql(text))



def _route_task(raw: str) -> str | None:
    s = raw.strip()
    if not s.startswith("{"):
        return None
    try:
        obj = _load_strict(s)
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    if "div_audit_sql" in obj:
        return "std-sql-weighted-avg-zero-div-safe"
    return None


def _check_stmt_heads(sql: Any, pat: re.Pattern[str]) -> bool:
    if not isinstance(sql, str):
        return False
    stmts = [s.strip() for s in _sql_structure(sql).split(";") if s.strip()]
    for stmt in stmts:
        if not pat.match(stmt):
            return False
        if re.match(r"WITH\b", stmt, re.I):
            depth = 0
            outer_select = False
            for token in re.findall(r"[()]|\b[A-Za-z_]\w*\b", stmt.upper()):
                if token in {"UPDATE", "INSERT", "DELETE", "MERGE"}:
                    return False
                if depth == 0 and token == "SELECT":
                    outer_select = True
                depth += (token == "(") - (token == ")")
                if depth < 0:
                    return False
            if depth != 0 or not outer_select:
                return False
    return bool(stmts)



def _v_div(raw: str) -> dict[str, Any]:
    tid = "std-sql-weighted-avg-zero-div-safe"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("div_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["div_audit_sql"]
    if not _check_stmt_heads(sql, re.compile(r"^(?:WITH|SELECT)\b", re.I)):
        return {"task_id": tid, "status": "invalid", "error": "NOT_A_SELECT_QUERY"}
    bad = {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_DIVISION"}
    if "\x00" in sql:
        return bad
    # Parse each ratio with an independent, anchored operand grammar. Keep
    # literal boundaries visible and never join code across comments.
    layout = []
    blocks = []
    for section, (code, comment, chunk) in enumerate(_lex_sql(sql)):
        layout.append(chunk if code else (" " if comment else "\x00") * len(chunk))
        blocks.extend([section] * len(chunk))
    text = "".join(layout)
    tokens = list(re.finditer(r"[A-Za-z_][A-Za-z0-9_.]*|<=|>=|<>|!=|\S", text))
    starts = {m.start(): i for i, m in enumerate(tokens)}
    ends = {m.end(): i for i, m in enumerate(tokens)}
    balance = 0
    for m in tokens:
        balance += (m[0] == "(") - (m[0] == ")")
        if balance < 0 or (balance and m[0] == ";"):
            return bad
    if balance:
        return bad
    before = set("SELECT ALL DISTINCT WHERE WHEN THEN ELSE HAVING ON AND OR BY BETWEEN ( , + - * = < > <= >= <> !=".split())
    after = set("AS FROM WHERE GROUP HAVING ORDER LIMIT OFFSET UNION EXCEPT INTERSECT THEN ELSE END ASC DESC AND OR IS BETWEEN ) , ; + - * = < > <= >= <> !=".split())
    keywords = before | after | set("FILTER OVER CASE NOT IN LIKE AT COLLATE".split())
    name = r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*"
    p1 = r"(?:[^()/\x00]|\([^()/\x00]*\))+"
    p2 = rf"(?:[^()/\x00]|\({p1}\))+"
    call1 = rf"(?:ABS|AVG|CAST|CEIL|CEILING|COALESCE|COUNT|FLOOR|MAX|MIN|NULLIF|ROUND|SUM)\s*\({p1}\)"
    cast_wrap = rf"CAST\s*\({p2}\bAS\s+DOUBLE\s+PRECISION\s*\)"
    nullif_wrap = rf"NULLIF\s*\({p2},\s*0\s*\)"
    num_term = rf"(?:{cast_wrap}|{call1}|{name})"
    den_term = rf"(?:{nullif_wrap}|{call1}|{name})"
    ratio = re.compile(rf"(?<![A-Za-z0-9_.])({num_term})\s*/\s*({den_term})(?![A-Za-z0-9_.])", re.I | re.ASCII)

    def _split_top_commas(body: str) -> list[str]:
        parts: list[str] = []
        depth = 0
        start = 0
        for idx, ch in enumerate(body):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                parts.append(body[start:idx])
                start = idx + 1
        parts.append(body[start:])
        return parts

    def _is_cast_double(s: str) -> bool:
        if "(" not in s:
            return False
        fn, body = s[:-1].split("(", 1)
        if fn.strip().upper() != "CAST":
            return False
        return bool(re.search(r"\bAS\s+DOUBLE\s+PRECISION\s*$", body, re.I)) and bool(re.sub(r"\bAS\s+DOUBLE\s+PRECISION\s*$", "", body, flags=re.I).strip())

    def _is_nullif_zero(s: str) -> bool:
        if "(" not in s:
            return False
        fn, body = s[:-1].split("(", 1)
        if fn.strip().upper() != "NULLIF":
            return False
        parts = _split_top_commas(body.strip())
        return len(parts) == 2 and bool(parts[0].strip()) and parts[1].strip() == "0"

    def allowed(s: str, *, is_den: bool) -> bool:
        if "(" not in s:
            return s.upper() not in keywords
        fn, body = s[:-1].split("(", 1)
        fn_up = fn.strip().upper()
        arg = body.strip()
        if not arg or re.search(r"[:\[\]\x00]|(?<![.\w])(?:FILTER|OVER|CASE|SELECT)(?![.\w])", arg, re.I | re.ASCII):
            return False
        # Verify nesting cap: max 1 normally, max 2 only for outer CAST(... AS DOUBLE PRECISION)
        # on numerator or outer NULLIF(..., 0) on denominator.
        max_nest = 2 if ((not is_den and _is_cast_double(s)) or (is_den and _is_nullif_zero(s))) else 1
        nest = 0
        for ch in arg:
            if ch == "(":
                nest += 1
                if nest > max_nest:
                    return False
            elif ch == ")":
                nest -= 1
                if nest < 0:
                    return False
        if nest != 0:
            return False
        if fn_up == "NULLIF":
            parts = _split_top_commas(arg)
            if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                return False
            if is_den:
                return parts[1].strip() == "0"
        return True

    edits = []
    seen = 0
    for match in ratio.finditer(text):
        seen += 1
        i, j = starts.get(match.start()), ends.get(match.end())
        if not i or j is None or blocks[match.start()] != blocks[match.end() - 1]:
            return bad
        if tokens[i - 1][0].upper() not in before or (j + 1 < len(tokens) and tokens[j + 1][0].upper() not in after):
            return bad
        a, b = match.groups()
        if not allowed(a, is_den=False) or not allowed(b, is_den=True):
            return bad
        num_safe = _is_cast_double(a)
        den_safe = _is_nullif_zero(b)
        if num_safe and den_safe:
            continue
        new_a = a if num_safe else "CAST(" + a + " AS DOUBLE PRECISION)"
        new_b = b if den_safe else "NULLIF(" + b + ", 0)"
        edits.append((match.start(), match.end(), new_a + " / " + new_b))
    if seen != text.count("/"):
        return bad
    chunks, pos = [], 0
    for start, end, replacement in edits:
        chunks += [sql[pos:start], replacement]
        pos = end
    return {"task_id": tid, "status": "valid", "rewritten_sql": "".join(chunks) + sql[pos:], "rewrites": len(edits)}



RECOMPUTE = {
    "std-sql-weighted-avg-zero-div-safe": _v_div,
}


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    try:
        out = _load_strict(output_text)
    except Exception as exc:
        return [f"FIX: output must be valid JSON ({exc})"]
    if not isinstance(out, dict):
        return ["FIX: output must be a JSON object"]
    tid = out.get("task_id")
    if not isinstance(tid, str) or tid not in KNOWN_SET:
        return [f"FIX: unknown task_id {tid!r}"]
    det = _route_task(raw_input)
    if det != tid:
        return ["FIX: task_id does not match the input payload format."]
    expected = RECOMPUTE[tid](raw_input)
    if json.dumps(out, sort_keys=True) != json.dumps(expected, sort_keys=True):
        return ["FIX: computed output disagrees with deterministic verification."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _load_strict(output_text)
    exp = case_obj.get("expected")
    if isinstance(exp, dict) and json.dumps(out, sort_keys=True) != json.dumps(exp, sort_keys=True):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check standalone SQL zero-division safety rewrite report")
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(open(args.case, encoding="utf-8").read())
    out_text = open(args.output, encoding="utf-8").read()
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
