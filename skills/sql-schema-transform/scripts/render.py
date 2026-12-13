#!/usr/bin/env python3
"""Deterministic renderer for the sql-schema-transform Project 90 skill.

The <=3B student only maps a natural-language analytics request over the supplied
TABLES to a bounded JSON query-plan card.  This script validates that card,
normalizes it, and compiles the equivalent canonical ANSI SQL string.

Verified against src/p90/script_runner.py: a non-frozen renderer receives ONLY
--input (the raw student reply).  It cannot see the case TABLES, so it does not
execute the plan here.  Execution and grading happen in scripts/check.py, which
receives case["input"] because the manifest sets runtime_reads_input=true.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOP_KEYS = {"from_table", "join", "where", "group_by", "select", "order_by", "limit"}
AGGS = ("COUNT", "SUM", "AVG", "MIN", "MAX")
OPS = {"=", "!=", ">", "<", ">=", "<="}
COL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# A column reference is a plain name (amount) or a table-qualified name (orders.amount).
REF_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?$")
AGG_STAR_RE = re.compile(r"^(COUNT)\(\s*\*\s*\)$", re.I)
AGG_COL_RE = re.compile(
    r"^(SUM|AVG|MIN|MAX)\(\s*([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)\s*\)$",
    re.I,
)
NUM_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")


def _fix(msg: str) -> str:
    return "FIX: " + msg


def _extract_card(raw_text: str) -> tuple[dict | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [_fix("Output is empty. Emit one raw JSON query-plan object.")]
    if "```" in raw:
        return None, [
            _fix("Remove markdown code fences. Output ONLY the raw JSON object.")
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            _fix(
                "Output must be one raw JSON object starting with { and ending with }."
            )
        ]
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [_fix(f"Invalid JSON syntax ({exc}). Emit strictly valid JSON.")]
    if not isinstance(obj, dict):
        return None, [_fix("Top-level value must be a JSON object with plan keys.")]
    return obj, []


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


def _norm_op(op) -> str | None:
    if not isinstance(op, str):
        return None
    text = op.strip()
    if text == "==":
        return "="
    if text == "<>":
        return "!="
    return text if text in OPS else None


def _norm_dir(value) -> str | None:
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
                f"Unexpected top-level key(s): {', '.join(extra)}. Use only: from_table, join, where, group_by, select, order_by, limit."
            )
        ]

    from_table = card.get("from_table")
    if not isinstance(from_table, str) or not from_table.strip():
        return None, [_fix('"from_table" must be a non-empty table name string.')]
    plan: dict = {"from_table": from_table.strip()}

    join = card.get("join")
    if join is not None:
        if not isinstance(join, dict):
            return None, [
                _fix(
                    '"join" must be an object {table, left_key, right_key} or omitted.'
                )
            ]
        jkeys = {"table", "left_key", "right_key"}
        if set(join) - jkeys:
            return None, [_fix('"join" may only contain table, left_key, right_key.')]
        parts = []
        for key in ("table", "left_key", "right_key"):
            val = join.get(key)
            if not isinstance(val, str) or not val.strip():
                return None, [
                    _fix(f'"join.{key}" must be a non-empty column or table name.')
                ]
            parts.append(val.strip())
        plan["join"] = {"table": parts[0], "left_key": parts[1], "right_key": parts[2]}

    where = card.get("where")
    if where is not None:
        if not isinstance(where, list):
            return None, [
                _fix('"where" must be a list of {col, op, value} objects or omitted.')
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
        return None, [
            _fix('"select" must be a non-empty list of {expr, alias} objects.')
        ]
    selects = []
    seen_aliases: set[str] = set()
    for i, item in enumerate(select):
        if not isinstance(item, dict) or set(item) - {"expr", "alias"}:
            return None, [
                _fix(f"select[{i}] must be an object with exactly expr and alias.")
            ]
        expr_raw = item.get("expr")
        if not isinstance(expr_raw, str):
            return None, [
                _fix(
                    f'select[{i}].expr must be a string like "amount" or "SUM(amount)".'
                )
            ]
        expr = _canon_expr(expr_raw)
        if expr is None:
            return None, [
                _fix(
                    f"select[{i}].expr is not a supported column or aggregate: {expr_raw!r}."
                )
            ]
        alias = item.get("alias")
        if alias is None or (isinstance(alias, str) and not alias.strip()):
            alias = _default_alias(expr)
        if not isinstance(alias, str) or not COL_RE.match(alias.strip()):
            return None, [_fix(f"select[{i}].alias must be a simple identifier.")]
        alias = alias.strip()
        if alias in seen_aliases:
            return None, [
                _fix(f"Duplicate select alias {alias!r}; every alias must be unique.")
            ]
        seen_aliases.add(alias)
        selects.append({"expr": expr, "alias": alias})
    plan["select"] = selects

    order_by = card.get("order_by")
    if order_by is not None:
        if not isinstance(order_by, list):
            return None, [
                _fix('"order_by" must be a list of {col, dir} objects or omitted.')
            ]
        orders = []
        for i, spec in enumerate(order_by):
            if not isinstance(spec, dict) or set(spec) - {"col", "dir"}:
                return None, [
                    _fix(f"order_by[{i}] must be an object with exactly col and dir.")
                ]
            col = spec.get("col")
            if not isinstance(col, str) or not col.strip():
                return None, [_fix(f"order_by[{i}].col must be a non-empty name.")]
            direction = _norm_dir(spec.get("dir", "asc"))
            if direction is None:
                return None, [
                    _fix(f'order_by[{i}].dir must be "ascending" or "descending".')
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


def _sql_literal(value) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (
            str(int(value))
            if isinstance(value, float) and value.is_integer()
            else str(value)
        )
    text = str(value)
    if NUM_RE.match(text):
        return text
    return "'" + text.replace("'", "''") + "'"


def compile_sql(plan: dict) -> str:
    parts = [
        "SELECT " + ", ".join(f"{s['expr']} AS {s['alias']}" for s in plan["select"])
    ]
    parts.append("FROM " + plan["from_table"])
    join = plan.get("join")
    if join:
        parts.append(
            f"INNER JOIN {join['table']} ON {plan['from_table']}.{join['left_key']} = "
            f"{join['table']}.{join['right_key']}"
        )
    where = plan.get("where") or []
    if where:
        conds = " AND ".join(
            f"{c['col']} {c['op']} {_sql_literal(c['value'])}" for c in where
        )
        parts.append("WHERE " + conds)
    group_by = plan.get("group_by") or []
    if group_by:
        parts.append("GROUP BY " + ", ".join(group_by))
    order_by = plan.get("order_by") or []
    if order_by:
        parts.append(
            "ORDER BY " + ", ".join(f"{o['col']} {o['dir'].upper()}" for o in order_by)
        )
    if plan.get("limit"):
        parts.append(f"LIMIT {plan['limit']}")
    return " ".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    card, fixes = _extract_card(raw)
    if card is None:
        for line in fixes:
            print(line)
        return 1
    plan, fixes = _normalize_plan(card)
    if plan is None:
        for line in fixes:
            print(line)
        return 1

    artifact = {"sql": compile_sql(plan), "plan": plan}
    print(
        json.dumps(artifact, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
