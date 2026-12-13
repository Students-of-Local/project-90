#!/usr/bin/env python3
"""Deterministic two-layer checker for the sql-schema-transform Project 90 skill.

Layer 1 (`runtime`): parses TABLES from case["input"], normalizes the rendered
query plan, and executes it in pure Python.  It rejects malformed plans with FIX
lines but never looks at the expected answer.

Layer 2 (`grade`): re-runs Layer 1, executes the plan against TABLES, and compares
the actual computed result rows to case["expected"]["rows"].  This is true
execution verification (P vs NP): finding the plan is the hard part, executing and
comparing is cheap and exact.  stdlib only, no sqlite3.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = {"from_table", "join", "where", "group_by", "select", "order_by", "limit"}
OPS = {"=", "!=", ">", "<", ">=", "<="}
COL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# A column reference is a plain name (amount) or a table-qualified name (orders.amount),
# which is ordinary SQL once a join brings two tables into scope.
REF_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?$")
AGG_STAR_RE = re.compile(r"^(COUNT)\(\s*\*\s*\)$", re.I)
AGG_COL_RE = re.compile(
    r"^(SUM|AVG|MIN|MAX)\(\s*([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)\s*\)$",
    re.I,
)


class PlanError(Exception):
    """A rejected query plan with a student-facing FIX message."""


def _fix(msg: str) -> str:
    return "FIX: " + msg


def _extract_tables(input_text: Any) -> tuple[dict | None, str | None]:
    if isinstance(input_text, dict):
        if isinstance(input_text.get("TABLES"), dict):
            return input_text["TABLES"], None
        return None, _fix(
            'Input must be text with a "TABLES:" section followed by a JSON object.'
        )
    if not isinstance(input_text, str):
        return None, _fix(
            'Input must be text with a "TABLES:" section followed by a JSON object.'
        )
    marker = input_text.find("TABLES:")
    if marker < 0:
        return None, _fix('Input is missing the "TABLES:" section.')
    start = input_text.find("{", marker)
    if start < 0:
        return None, _fix('The "TABLES:" section must contain a JSON object.')
    depth = 0
    in_str = False
    escaped = False
    end = -1
    for pos in range(start, len(input_text)):
        ch = input_text[pos]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = pos
                    break
    if end < 0:
        return None, _fix("The TABLES JSON object is not closed.")
    fragment = input_text[start : end + 1]
    try:
        tables = json.loads(fragment)
    except json.JSONDecodeError as exc:
        return None, _fix(f"The TABLES JSON is invalid ({exc}).")
    if not isinstance(tables, dict):
        return None, _fix(
            "TABLES must be a JSON object mapping table names to row lists."
        )
    return tables, None


def _extract_plan(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, [
            _fix("Output is empty. Emit the rendered plan JSON with keys sql and plan.")
        ]
    if "```" in text:
        return None, [
            _fix("Remove markdown code fences. Output only the rendered plan JSON.")
        ]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, [
            _fix(
                "Output is not valid JSON. Emit the rendered plan JSON with keys sql and plan."
            )
        ]
    if not isinstance(obj, dict):
        return None, [_fix("Output must be a JSON object with keys sql and plan.")]
    plan = obj.get("plan")
    if isinstance(plan, dict):
        if not isinstance(obj.get("sql"), str) or not obj["sql"].strip():
            return None, [_fix('Rendered output is missing a non-empty "sql" string.')]
        return plan, []
    if "from_table" in obj and "select" in obj:
        return obj, []
    return None, [
        _fix(
            'Output must contain a "plan" object (or a raw plan with from_table and select).'
        )
    ]


def _canon_expr(expr: str) -> str | None:
    text = " ".join(expr.split())
    m = AGG_STAR_RE.match(text)
    if m:
        return "COUNT(*)"
    m = AGG_COL_RE.match(text)
    if m:
        return f"{m.group(1).upper()}({m.group(2)})"
    if REF_RE.match(text):
        return text
    return None


def _bare_column(ref: str) -> str:
    """The column a reference names, without its table qualifier."""
    return ref.rsplit(".", 1)[-1]


def _default_alias(expr: str) -> str:
    if expr == "COUNT(*)":
        return "count"
    m = AGG_COL_RE.match(expr)
    if m:
        return f"{m.group(1).lower()}_{_bare_column(m.group(2))}"
    return _bare_column(expr)


def _norm_op(op: Any) -> str | None:
    if not isinstance(op, str):
        return None
    text = op.strip()
    if text == "==":
        return "="
    if text == "<>":
        return "!="
    return text if text in OPS else None


def _norm_dir(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if text in {"asc", "ascending"}:
        return "asc"
    if text in {"desc", "descending"}:
        return "desc"
    return None


def _normalize_plan(card: dict) -> tuple[dict | None, list[str]]:
    fixes: list[str] = []
    extra = sorted(set(card) - TOP_KEYS)
    if extra:
        return None, [
            _fix(
                f"Unexpected plan key(s): {', '.join(extra)}. Use only from_table, join, where, group_by, select, order_by, limit."
            )
        ]

    from_table = card.get("from_table")
    if not isinstance(from_table, str) or not from_table.strip():
        return None, [_fix('"from_table" must be a non-empty table name.')]
    plan: dict = {"from_table": from_table.strip()}

    join = card.get("join")
    if join is not None:
        if not isinstance(join, dict) or set(join) - {"table", "left_key", "right_key"}:
            return None, [_fix('"join" must be exactly {table, left_key, right_key}.')]
        parts = []
        for key in ("table", "left_key", "right_key"):
            val = join.get(key)
            if not isinstance(val, str) or not val.strip():
                return None, [_fix(f'"join.{key}" must be a non-empty name.')]
            parts.append(val.strip())
        plan["join"] = {"table": parts[0], "left_key": parts[1], "right_key": parts[2]}

    where = card.get("where")
    if where is not None:
        if not isinstance(where, list):
            return None, [
                _fix('"where" must be a list of {col, op, value} or omitted.')
            ]
        conds = []
        for i, cond in enumerate(where):
            if not isinstance(cond, dict) or set(cond) - {"col", "op", "value"}:
                return None, [
                    _fix(f"where[{i}] must be an object with exactly col, op, value.")
                ]
            col = cond.get("col")
            op = _norm_op(cond.get("op"))
            if not isinstance(col, str) or not REF_RE.match(col.strip()):
                return None, [_fix(f"where[{i}].col must be a column name.")]
            if op is None:
                return None, [
                    _fix(f"where[{i}].op must be one of =, !=, >, <, >=, <=.")
                ]
            if "value" not in cond:
                return None, [_fix(f"where[{i}].value is required.")]
            conds.append({"col": col.strip(), "op": op, "value": cond["value"]})
        if conds:
            plan["where"] = conds

    group_by = card.get("group_by")
    if group_by is not None:
        if not isinstance(group_by, list):
            return None, [_fix('"group_by" must be a list of column names or omitted.')]
        cols: list[str] = []
        for i, col in enumerate(group_by):
            if not isinstance(col, str) or not REF_RE.match(col.strip()):
                return None, [_fix(f"group_by[{i}] must be a column name.")]
            if col.strip() not in cols:
                cols.append(col.strip())
        if cols:
            plan["group_by"] = cols

    select = card.get("select")
    if not isinstance(select, list) or not select:
        return None, [_fix('"select" must be a non-empty list of {expr, alias}.')]
    selects = []
    seen: set[str] = set()
    for i, item in enumerate(select):
        if not isinstance(item, dict) or set(item) - {"expr", "alias"}:
            return None, [
                _fix(f"select[{i}] must be an object with exactly expr, alias.")
            ]
        expr_raw = item.get("expr")
        if not isinstance(expr_raw, str):
            return None, [
                _fix(f"select[{i}].expr must be a string like amount or SUM(amount).")
            ]
        expr = _canon_expr(expr_raw)
        if expr is None:
            return None, [_fix(f"select[{i}].expr is unsupported: {expr_raw!r}.")]
        alias = item.get("alias")
        if alias is None or (isinstance(alias, str) and not alias.strip()):
            alias = _default_alias(expr)
        if not isinstance(alias, str) or not COL_RE.match(alias.strip()):
            return None, [_fix(f"select[{i}].alias must be a simple identifier.")]
        alias = alias.strip()
        if alias in seen:
            return None, [_fix(f"Duplicate select alias {alias!r}.")]
        seen.add(alias)
        selects.append({"expr": expr, "alias": alias})
    plan["select"] = selects

    order_by = card.get("order_by")
    if order_by is not None:
        if not isinstance(order_by, list):
            return None, [_fix('"order_by" must be a list of {col, dir} or omitted.')]
        orders = []
        for i, spec in enumerate(order_by):
            if not isinstance(spec, dict) or set(spec) - {"col", "dir"}:
                return None, [
                    _fix(f"order_by[{i}] must be an object with exactly col, dir.")
                ]
            col = spec.get("col")
            if not isinstance(col, str) or not col.strip():
                return None, [_fix(f"order_by[{i}].col must be a non-empty name.")]
            direction = _norm_dir(spec.get("dir", "asc"))
            if direction is None:
                return None, [
                    _fix(f"order_by[{i}].dir must be ascending or descending.")
                ]
            orders.append({"col": col.strip(), "dir": direction})
        if orders:
            plan["order_by"] = orders

    limit = card.get("limit")
    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            return None, [_fix('"limit" must be a non-negative integer or omitted.')]
        if limit > 0:
            plan["limit"] = limit

    return plan, fixes


def _hashable(value: Any) -> Any:
    try:
        hash(value)
        return value
    except TypeError:
        return repr(value)


def _table_rows(tables: dict, name: str) -> list[dict]:
    if name not in tables:
        raise PlanError(f"table {name!r} is not present in TABLES.")
    rows = tables[name]
    if not isinstance(rows, list):
        raise PlanError(f"table {name!r} must be a list of row objects.")
    for row in rows:
        if not isinstance(row, dict):
            raise PlanError(f"table {name!r} contains a row that is not an object.")
    return rows


def _table_cols(rows: list[dict]) -> set[str]:
    cols: set[str] = set()
    for row in rows:
        cols.update(row.keys())
    return cols


def _apply_op(left: Any, right: Any, op: str) -> bool:
    if op == "=":
        return left == right
    if op == "!=":
        return left != right
    if op == ">":
        return left > right
    if op == "<":
        return left < right
    if op == ">=":
        return left >= right
    return left <= right


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _compare(cell: Any, raw: Any, op: str) -> bool:
    if isinstance(cell, (int, float)) and not isinstance(cell, bool):
        number = _as_number(raw)
        if number is None:
            raise PlanError(
                f"value {raw!r} is not numeric for numeric column comparison."
            )
        return _apply_op(float(cell), number, op)
    if isinstance(cell, str):
        if not isinstance(raw, str):
            if isinstance(raw, bool):
                raw = "true" if raw else "false"
            elif isinstance(raw, (int, float)):
                cell_num = _as_number(cell)
                if cell_num is not None:
                    return _apply_op(cell_num, float(raw), op)
                raw = str(raw)
            else:
                raw = str(raw)
        return _apply_op(cell, raw, op)
    raise PlanError(f"cannot compare a value of type {type(cell).__name__}.")


def _numeric(value: Any, col: str) -> float:
    number = _as_number(value)
    if number is None:
        raise PlanError(f"column {col!r} is not numeric, so SUM and AVG cannot use it.")
    return number


def _qualified(row: dict, table: str) -> dict:
    """The row's values under table.column names, so one shared column name stays exact per table."""
    return {f"{table}.{key}": value for key, value in row.items()}


def _join_rows(
    base: list[dict], base_table: str, tables: dict, join: dict
) -> list[dict]:
    base_cols = _table_cols(base)
    if join["left_key"] not in base_cols:
        raise PlanError(
            f"join.left_key {join['left_key']!r} is not a column of the base table."
        )
    right = _table_rows(tables, join["table"])
    right_table = join["table"]
    right_cols = _table_cols(right)
    if join["right_key"] not in right_cols:
        raise PlanError(
            f"join.right_key {join['right_key']!r} is not a column of {join['table']!r}."
        )
    index: dict[Any, list[dict]] = {}
    for row in right:
        index.setdefault(_hashable(row.get(join["right_key"])), []).append(row)
    merged: list[dict] = []
    for left_row in base:
        for right_row in index.get(_hashable(left_row.get(join["left_key"])), []):
            # Qualified names (table.column) always read their own table's value. A plain name
            # keeps the base table's value when both tables have that column.
            combined = {**left_row, **_qualified(left_row, base_table)}
            for key, value in right_row.items():
                combined.setdefault(key, value)
            combined.update(_qualified(right_row, right_table))
            merged.append(combined)
    return merged


def _table_reference_keys(table: str, cols: set[str]) -> set[str]:
    return {f"{table}.{col}" for col in cols}


def _column_key(
    ref: str,
    base_table: str,
    base_cols: set[str],
    join_table: str | None,
    right_cols: set[str],
) -> tuple[str, str]:
    """The (table, column) a reference names, after resolving a plain name the way row reads do."""
    if "." in ref:
        table, col = ref.split(".", 1)
        return (table, col)
    if ref in base_cols:
        return (base_table, ref)
    if join_table is not None and ref in right_cols:
        return (join_table, ref)
    return ("", ref)


def _execute_plan(tables: dict, plan: dict) -> list[list[Any]]:
    base_table = plan["from_table"]
    base = _table_rows(tables, base_table)
    base_cols = _table_cols(base)
    join = plan.get("join")
    if join:
        right_table = join["table"]
        rows = _join_rows(base, base_table, tables, join)
        right_cols = _table_cols(_table_rows(tables, right_table))
        schema = (
            set(base_cols)
            | set(right_cols)
            | _table_reference_keys(base_table, base_cols)
            | _table_reference_keys(right_table, right_cols)
        )
    else:
        right_table = None
        right_cols: set[str] = set()
        rows = [{**row, **_qualified(row, base_table)} for row in base]
        schema = set(base_cols) | _table_reference_keys(base_table, base_cols)

    where = plan.get("where") or []
    for cond in where:
        if cond["col"] not in schema:
            raise PlanError(
                f"where column {cond['col']!r} does not exist in the queried table(s)."
            )
    if where:
        rows = [
            row
            for row in rows
            if all(_compare(row.get(c["col"]), c["value"], c["op"]) for c in where)
        ]

    group_by = plan.get("group_by") or []
    for col in group_by:
        if col not in schema:
            raise PlanError(
                f"group_by column {col!r} does not exist in the queried table(s)."
            )

    selects = plan["select"]
    mode = "select"
    for item in selects:
        expr = item["expr"]
        if expr == "COUNT(*)":
            continue
        m = AGG_COL_RE.match(expr)
        ref = m.group(2) if m else expr
        if ref not in schema:
            label = "aggregate column" if m else "select column"
            raise PlanError(f"{label} {ref!r} does not exist in the queried table(s).")

    # A select entry that is not an aggregate must read one of the grouped columns, whichever
    # spelling (category or products.category) the plan used for it.
    grouped = {
        _column_key(col, base_table, base_cols, right_table, right_cols)
        for col in group_by
    }

    has_agg = any(
        item["expr"] == "COUNT(*)" or AGG_COL_RE.match(item["expr"]) for item in selects
    )
    groups: list[list[dict]] = []
    if group_by:
        buckets: dict[Any, list[dict]] = {}
        for row in rows:
            key = tuple(_hashable(row.get(col)) for col in group_by)
            buckets.setdefault(key, []).append(row)
        groups = list(buckets.values())
    elif has_agg:
        groups = [rows]
    else:
        groups = [[row] for row in rows]

    result: list[dict[str, Any]] = []
    for group in groups:
        out_row: dict[str, Any] = {}
        for item in selects:
            expr = item["expr"]
            if expr == "COUNT(*)":
                value: Any = len(group)
            else:
                m = AGG_COL_RE.match(expr)
                if m:
                    fn, col = m.group(1).upper(), m.group(2)
                    values = [row.get(col) for row in group]
                    if fn == "SUM":
                        value = sum(_numeric(v, col) for v in values)
                    elif fn == "AVG":
                        value = (
                            sum(_numeric(v, col) for v in values) / len(values)
                            if values
                            else None
                        )
                    elif fn == "MIN":
                        value = min(values) if values else None
                    else:
                        value = max(values) if values else None
                else:
                    if group_by and (
                        _column_key(
                            expr, base_table, base_cols, right_table, right_cols
                        )
                        not in grouped
                    ):
                        raise PlanError(
                            f"select column {expr!r} must appear in group_by or be wrapped in an aggregate."
                        )
                    if not group:
                        value = None
                    else:
                        value = group[0].get(expr)
            out_row[item["alias"]] = value
        result.append(out_row)

    order_by = plan.get("order_by") or []
    aliases = [item["alias"] for item in selects]
    for spec in order_by:
        if spec["col"] not in aliases:
            raise PlanError(
                f"order_by column {spec['col']!r} must match a select alias: {', '.join(aliases)}."
            )
    for spec in reversed(order_by):
        col = spec["col"]
        reverse = spec["dir"] == "desc"
        result.sort(key=lambda row, c=col: _sort_key(row[c]), reverse=reverse)

    limit = plan.get("limit")
    if isinstance(limit, int) and limit > 0:
        result = result[:limit]

    return [[row[alias] for alias in aliases] for row in result]


def _sort_key(value: Any) -> tuple:
    if isinstance(value, bool):
        return (0, int(value))
    if isinstance(value, (int, float)):
        return (1, float(value))
    if value is None:
        return (3, "")
    return (2, str(value))


def _values_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return bool(left) is bool(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return abs(float(left) - float(right)) <= 1e-9 * max(
            1.0, abs(float(left)), abs(float(right))
        )
    return left == right


def _rows_equal(left: list, right: list) -> bool:
    return len(left) == len(right) and all(
        _values_equal(a, b) for a, b in zip(left, right)
    )


def _row_key(row: list) -> str:
    def canon(value: Any) -> Any:
        if isinstance(value, bool):
            return ["b", value]
        if isinstance(value, (int, float)):
            return ["n", round(float(value), 9)]
        if value is None:
            return ["z"]
        return ["s", str(value)]

    return json.dumps(
        [canon(value) for value in row], sort_keys=True, separators=(",", ":")
    )


def _rows_match(
    computed: list[list[Any]], expected: list[list[Any]], ordered: bool
) -> bool:
    if len(computed) != len(expected):
        return False
    if ordered:
        return all(_rows_equal(c, e) for c, e in zip(computed, expected))
    return sorted(_row_key(r) for r in computed) == sorted(
        _row_key(r) for r in expected
    )


def check_runtime(input_text: str, output: str) -> list[str]:
    tables, error = _extract_tables(input_text)
    if error:
        return [error]
    plan, fixes = _extract_plan(output)
    if plan is None:
        return fixes
    normalized, fixes = _normalize_plan(plan)
    if normalized is None:
        return fixes
    try:
        _execute_plan(tables, normalized)
    except PlanError as exc:
        return [_fix(str(exc))]
    except (TypeError, ValueError, KeyError, ZeroDivisionError) as exc:
        return [_fix(f"the query plan could not be executed against TABLES ({exc}).")]
    return []


def check_grade(case: dict, output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors
    tables, _ = _extract_tables(case["input"])
    plan, _ = _extract_plan(output)
    normalized, _ = _normalize_plan(plan)
    try:
        computed = _execute_plan(tables, normalized)
    except PlanError as exc:
        return [_fix(str(exc))]
    expected = case.get("expected", {})
    expected_rows = expected.get("rows") if isinstance(expected, dict) else None
    if not isinstance(expected_rows, list) or not all(
        isinstance(r, list) for r in expected_rows
    ):
        return ["FAIL: case expected must contain a rows list of value lists."]
    ordered = bool(expected.get("ordered", False))
    if not _rows_match(computed, expected_rows, ordered):
        return [
            f"FAIL: computed result rows {computed!r} do not match the expected rows."
        ]
    return []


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
