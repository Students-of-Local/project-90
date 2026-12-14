#!/usr/bin/env python3
"""Deterministic renderer for Suite 23 (16 ANSI/SQLite SQL synthesis standards)."""
from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
import json
import re
import sys
from pathlib import Path
from typing import Any

TASKS = (
    "std-sql-anti-join-not-exists",
    "std-sql-batch-chunk-delete-sql",
    "std-sql-calendar-spine-left-join",
    "std-sql-cumulative-pareto-8020",
    "std-sql-data-masking-view-gen",
    "std-sql-dedup-latest-tiebreak",
    "std-sql-first-last-value-frame",
    "std-sql-full-outer-reconcile",
    "std-sql-funnel-ordered-steps",
    "std-sql-gaps-and-islands",
    "std-sql-interval-coalesce-merge",
    "std-sql-interval-overlap-detect",
    "std-sql-keyset-cursor-pagination",
    "std-sql-moving-weighted-vwap",
    "std-sql-ntile-quartile-buckets",
    "std-sql-pivot-conditional-agg",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "anti_join": "std-sql-anti-join-not-exists",
    "batch_delete": "std-sql-batch-chunk-delete-sql",
    "calendar_spine": "std-sql-calendar-spine-left-join",
    "pareto_spec": "std-sql-cumulative-pareto-8020",
    "masking_view": "std-sql-data-masking-view-gen",
    "dedup_spec": "std-sql-dedup-latest-tiebreak",
    "first_last_frame": "std-sql-first-last-value-frame",
    "reconcile_spec": "std-sql-full-outer-reconcile",
    "funnel_spec": "std-sql-funnel-ordered-steps",
    "gaps_islands": "std-sql-gaps-and-islands",
    "interval_merge": "std-sql-interval-coalesce-merge",
    "interval_overlap": "std-sql-interval-overlap-detect",
    "keyset_page": "std-sql-keyset-cursor-pagination",
    "vwap_spec": "std-sql-moving-weighted-vwap",
    "ntile_spec": "std-sql-ntile-quartile-buckets",
    "pivot_spec": "std-sql-pivot-conditional-agg",
}

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
_CUTOFF_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})(?:T([0-9]{2}):([0-9]{2}):([0-9]{2})Z)?$")
_RESERVED = frozenset({
    "ABORT", "ACTION", "ADD", "AFTER", "ALL", "ALTER", "ALWAYS", "ANALYZE", "AND",
    "AS", "ASC", "ATTACH", "AUTOINCREMENT", "BEFORE", "BEGIN", "BETWEEN", "BY",
    "CASCADE", "CASE", "CAST", "CHECK", "COLLATE", "COLUMN", "COMMIT", "CONFLICT",
    "CONSTRAINT", "CREATE", "CROSS", "CURRENT", "CURRENT_DATE", "CURRENT_TIME",
    "CURRENT_TIMESTAMP", "DATABASE", "DEFAULT", "DEFERRABLE", "DEFERRED", "DELETE",
    "DESC", "DETACH", "DISTINCT", "DO", "DROP", "EACH", "ELSE", "END", "ESCAPE",
    "EXCEPT", "EXCLUDE", "EXCLUSIVE", "EXISTS", "EXPLAIN", "FAIL", "FALSE", "FILTER",
    "FIRST", "FOLLOWING", "FOR", "FOREIGN", "FROM", "FULL", "GENERATED", "GLOB",
    "GROUP", "GROUPS", "HAVING", "IF", "IGNORE", "IMMEDIATE", "IN", "INDEX",
    "INDEXED", "INITIALLY", "INNER", "INSERT", "INSTEAD", "INTERSECT", "INTO", "IS",
    "ISNULL", "JOIN", "KEY", "LAST", "LEFT", "LIKE", "LIMIT", "MATCH", "MATERIALIZED",
    "NATURAL", "NO", "NOT", "NOTHING", "NOTNULL", "NULL", "NULLS", "OF", "OFFSET",
    "ON", "OR", "ORDER", "OTHERS", "OUTER", "OVER", "PARTITION", "PLAN", "PRAGMA",
    "PRECEDING", "PRIMARY", "QUERY", "RAISE", "RANGE", "RECURSIVE", "REFERENCES",
    "REGEXP", "REINDEX", "RELEASE", "RENAME", "REPLACE", "RESTRICT", "RETURNING",
    "RIGHT", "ROLLBACK", "ROW", "ROWS", "SAVEPOINT", "SELECT", "SET", "TABLE", "TEMP",
    "TEMPORARY", "THEN", "TIES", "TO", "TRANSACTION", "TRIGGER", "TRUE", "UNBOUNDED",
    "UNION", "UNIQUE", "UPDATE", "USING", "VACUUM", "VALUES", "VIEW", "VIRTUAL",
    "WHEN", "WHERE", "WINDOW", "WITH", "WITHOUT",
})
MAX_LIST = 64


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


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


def _ident(v: Any) -> str | None:
    if not isinstance(v, str) or not _IDENT_RE.fullmatch(v):
        return None
    if v.upper() in _RESERVED:
        return None
    return v


def _ident_list(v: Any, min_len: int = 1) -> list[str] | None:
    if not isinstance(v, list) or len(v) < min_len or len(v) > MAX_LIST:
        return None
    out: list[str] = []
    seen: set[str] = set()
    for x in v:
        ix = _ident(x)
        if ix is None or ix.lower() in seen:
            return None
        seen.add(ix.lower())
        out.append(ix)
    return out


def _pos_int(v: Any, hi: int = 10_000_000) -> int | None:
    return v if type(v) is int and 1 <= v <= hi else None


def _iso_date(v: Any) -> date | None:
    if not isinstance(v, str):
        return None
    m = _DATE_RE.fullmatch(v)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _valid_cutoff(v: Any) -> bool:
    if not isinstance(v, str):
        return False
    m = _CUTOFF_RE.fullmatch(v)
    if not m:
        return False
    try:
        date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return False
    if m.group(4) is not None:
        hh, mm, ss = int(m.group(4)), int(m.group(5)), int(m.group(6))
        if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
            return False
    return True


def _sql_str(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


# --- 1. Correlated NOT EXISTS Anti-Join ---
def _t_anti_join(raw: str) -> dict[str, Any]:
    tid = "std-sql-anti-join-not-exists"
    sp = _sloads(raw).get("anti_join")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    pt = _ident(sp.get("parent_table"))
    ct = _ident(sp.get("child_table"))
    pk = _ident(sp.get("parent_key"))
    ck = _ident(sp.get("child_key"))
    cols = sp.get("select_cols")
    if cols is not None and isinstance(cols, list) and len(cols) == 0:
        return _err(tid, "needs_more_data", "EMPTY_SELECT_COLS")
    scols = _ident_list(cols) if cols is not None else ([pk] if pk else None)
    if not all((pt, ct, pk, ck, scols)):
        return _err(tid, "invalid", "BAD_ANTI_JOIN_SPEC")
    proj = ", ".join(f"p.{c}" for c in scols)  # type: ignore[union-attr]
    sql = (
        f"SELECT {proj} FROM {pt} AS p "
        f"WHERE NOT EXISTS (SELECT 1 FROM {ct} AS c WHERE c.{ck} = p.{pk}) "
        f"ORDER BY p.{pk} ASC;"
    )
    return {"null_safe": True, "sql": sql, "status": "valid", "task_id": tid}


# --- 2. Key-Range Chunked Batch DELETE ---
def _t_batch_delete(raw: str) -> dict[str, Any]:
    tid = "std-sql-batch-chunk-delete-sql"
    sp = _sloads(raw).get("batch_delete")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    pk = _ident(sp.get("pk_col"))
    ts_col = _ident(sp.get("ts_col"))
    cutoff = sp.get("cutoff_iso")
    chunk = _pos_int(sp.get("chunk_size"), 1_000_000)
    if cutoff is None:
        return _err(tid, "needs_more_data", "MISSING_CUTOFF")
    if not all((tbl, pk, ts_col, chunk)) or not _valid_cutoff(cutoff):
        return _err(tid, "invalid", "BAD_DELETE_SPEC")
    sql = (
        f"DELETE FROM {tbl} WHERE {pk} IN ("
        f"SELECT {pk} FROM {tbl} WHERE {ts_col} < {_sql_str(cutoff)} "
        f"ORDER BY {pk} ASC LIMIT {chunk});"
    )
    return {"chunk_size": chunk, "idempotent": True, "sql": sql, "status": "valid", "task_id": tid}


# --- 3. Calendar Spine LEFT JOIN ---
def _t_calendar_spine(raw: str) -> dict[str, Any]:
    tid = "std-sql-calendar-spine-left-join"
    sp = _sloads(raw).get("calendar_spine")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    dcol = _ident(sp.get("date_col"))
    mcol = _ident(sp.get("metric_col"))
    sd_raw, ed_raw = sp.get("start_date"), sp.get("end_date")
    if sd_raw is None or ed_raw is None:
        return _err(tid, "needs_more_data", "MISSING_DATE_RANGE")
    sd, ed = _iso_date(sd_raw), _iso_date(ed_raw)
    if (
        not all((tbl, dcol, mcol))
        or tbl.lower() == "spine"  # type: ignore[union-attr]
        or dcol.lower() == mcol.lower()  # type: ignore[union-attr]
        or sd is None
        or ed is None
        or sd > ed
        or (ed - sd).days > 3660
    ):
        return _err(tid, "invalid", "BAD_SPINE_SPEC")
    days = (ed - sd).days + 1
    sql = (
        f"WITH RECURSIVE spine(day_date) AS ("
        f"SELECT {_sql_str(sd_raw)} "
        f"UNION ALL "
        f"SELECT date(day_date, '+1 day') FROM spine WHERE day_date < {_sql_str(ed_raw)}"
        f") "
        f"SELECT s.day_date, COALESCE(SUM(t.{mcol}), 0) AS total_metric "
        f"FROM spine AS s LEFT JOIN {tbl} AS t ON t.{dcol} = s.day_date "
        f"GROUP BY s.day_date ORDER BY s.day_date ASC;"
    )
    return {"day_count": days, "sql": sql, "status": "valid", "task_id": tid}


# --- 4. Cumulative Pareto 80/20 A/B/C ---
def _t_pareto(raw: str) -> dict[str, Any]:
    tid = "std-sql-cumulative-pareto-8020"
    sp = _sloads(raw).get("pareto_spec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    key = _ident(sp.get("item_col"))
    rev = _ident(sp.get("revenue_col"))
    if (
        not all((tbl, key, rev))
        or tbl.lower() in ("agg", "ranked")  # type: ignore[union-attr]
        or key.lower() == rev.lower()  # type: ignore[union-attr]
        or key.lower() in ("rev", "cum_share", "cum_pct", "abc_class")  # type: ignore[union-attr]
    ):
        return _err(tid, "invalid", "BAD_PARETO_SPEC")
    sql = (
        f"WITH agg AS ("
        f"SELECT {key}, SUM({rev}) AS rev FROM {tbl} GROUP BY {key}"
        f"), ranked AS ("
        f"SELECT {key}, rev, "
        f"CAST(SUM(rev) OVER (ORDER BY rev DESC, {key} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS REAL) / "
        f"NULLIF(SUM(rev) OVER (), 0) AS cum_share "
        f"FROM agg"
        f") SELECT {key}, rev, ROUND(cum_share * 100.0, 4) AS cum_pct, "
        f"CASE WHEN cum_share <= 0.80 THEN 'A' WHEN cum_share <= 0.95 THEN 'B' ELSE 'C' END AS abc_class "
        f"FROM ranked ORDER BY rev DESC, {key} ASC;"
    )
    return {"sql": sql, "status": "valid", "task_id": tid, "thresholds_pct": [80, 95]}


# --- 5. PII Data Masking View ---
def _t_masking_view(raw: str) -> dict[str, Any]:
    tid = "std-sql-data-masking-view-gen"
    sp = _sloads(raw).get("masking_view")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    src = _ident(sp.get("source_table"))
    vname = _ident(sp.get("view_name"))
    pub = sp.get("public_cols", [])
    pii = sp.get("pii_rules")
    if not src or not vname or src.lower() == vname.lower() or not isinstance(pub, list) or not isinstance(pii, dict):
        return _err(tid, "invalid", "BAD_MASKING_SPEC")
    if not pii:
        return _err(tid, "needs_more_data", "EMPTY_PII_RULES")
    pub_clean = _ident_list(pub, min_len=0)
    if pub_clean is None or len(pii) > MAX_LIST:
        return _err(tid, "invalid", "BAD_COLUMN_LIST")
    seen = {c.lower() for c in pub_clean}
    exprs = [c for c in pub_clean]
    masked_cols: list[str] = []
    for col in sorted(pii):
        cid = _ident(col)
        rule = pii[col]
        if cid is None or cid.lower() in seen or rule not in ("mask_email", "redact_token", "truncate_month"):
            return _err(tid, "invalid", "BAD_PII_RULE")
        seen.add(cid.lower())
        masked_cols.append(cid)
        if rule == "mask_email":
            exprs.append(f"CASE WHEN {cid} IS NULL THEN NULL WHEN instr({cid}, '@') > 0 THEN '***' || substr({cid}, instr({cid}, '@')) ELSE '***' END AS {cid}")
        elif rule == "redact_token":
            exprs.append(f"CASE WHEN {cid} IS NULL THEN NULL ELSE 'REDACTED_' || length({cid}) END AS {cid}")
        else:
            exprs.append(f"CASE WHEN {cid} IS NULL THEN NULL ELSE substr({cid}, 1, 7) || '-01' END AS {cid}")
    sql = f"CREATE VIEW {vname} AS SELECT {', '.join(exprs)} FROM {src};"
    return {"masked_columns": masked_cols, "public_columns": pub_clean, "sql": sql, "status": "valid", "task_id": tid}


# --- 6. Latest-Row Dedup with 3-Key Tiebreak ---
def _t_dedup(raw: str) -> dict[str, Any]:
    tid = "std-sql-dedup-latest-tiebreak"
    sp = _sloads(raw).get("dedup_spec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    nks = sp.get("natural_keys")
    if isinstance(nks, list) and len(nks) == 0:
        return _err(tid, "needs_more_data", "EMPTY_NATURAL_KEYS")
    keys = _ident_list(nks)
    upd = _ident(sp.get("updated_col", "updated_at"))
    seq = _ident(sp.get("seq_col", "seq_no"))
    del_c = _ident(sp.get("deleted_col", "is_deleted"))
    if (
        not all((tbl, keys, upd, seq, del_c))
        or tbl.lower() == "ranked"  # type: ignore[union-attr]
        or len({upd.lower(), seq.lower(), del_c.lower()}) != 3  # type: ignore[union-attr]
        or "rn" in {c.lower() for c in [*keys, upd, seq, del_c]}  # type: ignore[misc,union-attr]
    ):
        return _err(tid, "invalid", "BAD_DEDUP_SPEC")
    part_by = ", ".join(keys)  # type: ignore[arg-type]
    sql = (
        f"WITH ranked AS ("
        f"SELECT *, ROW_NUMBER() OVER (PARTITION BY {part_by} ORDER BY {upd} DESC, {seq} DESC, {del_c} ASC) AS rn "
        f"FROM {tbl}"
        f") SELECT * FROM ranked WHERE rn = 1 ORDER BY {part_by} ASC;"
    )
    return {"sql": sql, "status": "valid", "task_id": tid}


# --- 7. FIRST_VALUE / LAST_VALUE Explicit Full Frame ---
def _t_first_last(raw: str) -> dict[str, Any]:
    tid = "std-sql-first-last-value-frame"
    sp = _sloads(raw).get("first_last_frame")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    pcol = _ident(sp.get("partition_col"))
    ocol = _ident(sp.get("order_col"))
    vcol = _ident(sp.get("value_col"))
    if (
        not all((tbl, pcol, ocol, vcol))
        or len({pcol.lower(), ocol.lower(), vcol.lower()}) != 3  # type: ignore[union-attr]
        or any(c.lower() in ("first_val", "last_val") for c in (pcol, ocol, vcol))  # type: ignore[union-attr]
    ):
        return _err(tid, "invalid", "BAD_FRAME_SPEC")
    frame = f"PARTITION BY {pcol} ORDER BY {ocol} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING"
    sql = (
        f"SELECT {pcol}, {ocol}, {vcol}, "
        f"FIRST_VALUE({vcol}) OVER ({frame}) AS first_val, "
        f"LAST_VALUE({vcol}) OVER ({frame}) AS last_val "
        f"FROM {tbl} ORDER BY {pcol} ASC, {ocol} ASC;"
    )
    return {"explicit_full_frame": True, "sql": sql, "status": "valid", "task_id": tid}


# --- 8. Full Outer Reconciliation ---
def _t_reconcile(raw: str) -> dict[str, Any]:
    tid = "std-sql-full-outer-reconcile"
    sp = _sloads(raw).get("reconcile_spec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    lt = _ident(sp.get("left_table"))
    rt = _ident(sp.get("right_table"))
    key = _ident(sp.get("key_col"))
    ccols = sp.get("compare_cols")
    if isinstance(ccols, list) and len(ccols) == 0:
        return _err(tid, "needs_more_data", "EMPTY_COMPARE_COLS")
    cols = _ident_list(ccols)
    if not all((lt, rt, key, cols)):
        return _err(tid, "invalid", "BAD_RECONCILE_SPEC")
    diff_pred = " OR ".join(f"l.{c} IS NOT r.{c}" for c in cols)  # type: ignore[union-attr]
    sql = (
        f"SELECT COALESCE(l.{key}, r.{key}) AS rec_key, "
        f"CASE "
        f"WHEN l.{key} IS NULL THEN 'right_only' "
        f"WHEN r.{key} IS NULL THEN 'left_only' "
        f"WHEN {diff_pred} THEN 'value_mismatch' "
        f"ELSE 'matched' END AS recon_status "
        f"FROM {lt} AS l FULL OUTER JOIN {rt} AS r ON l.{key} = r.{key} "
        f"ORDER BY rec_key ASC;"
    )
    return {"compare_cols": cols, "sql": sql, "status": "valid", "task_id": tid}


# --- 9. Ordered Multi-Step Funnel ---
def _t_funnel(raw: str) -> dict[str, Any]:
    tid = "std-sql-funnel-ordered-steps"
    sp = _sloads(raw).get("funnel_spec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    ucol = _ident(sp.get("user_col"))
    ecol = _ident(sp.get("event_col"))
    tcol = _ident(sp.get("ts_col"))
    steps = sp.get("steps")
    win = _pos_int(sp.get("window_seconds"), 31_536_000)
    if isinstance(steps, list) and len(steps) < 2:
        return _err(tid, "needs_more_data", "NEED_2_STEPS")
    cte_names = {f"s{i}" for i in range(1, 11)}
    ts_names = {f"t{i}" for i in range(1, 11)}
    if (
        not all((tbl, ucol, ecol, tcol, win))
        or tbl.lower() in cte_names  # type: ignore[union-attr]
        or len({ucol.lower(), ecol.lower(), tcol.lower()}) != 3  # type: ignore[union-attr]
        or ucol.lower() in ts_names  # type: ignore[union-attr]
        or not isinstance(steps, list)
        or len(steps) > 10
    ):
        return _err(tid, "invalid", "BAD_FUNNEL_SPEC")
    if (
        not all(isinstance(s, str) and s and s == s.strip() and all(ord(ch) >= 32 for ch in s) and len(s) <= 64 for s in steps)
        or len(set(steps)) != len(steps)
    ):
        return _err(tid, "invalid", "BAD_FUNNEL_STEPS")

    ctes = [f"s1 AS (SELECT {ucol}, MIN({tcol}) AS t1 FROM {tbl} WHERE {ecol} = {_sql_str(steps[0])} GROUP BY {ucol})"]
    for idx in range(2, len(steps) + 1):
        prev = idx - 1
        ctes.append(
            f"s{idx} AS (SELECT p.{ucol}, p.t1, MIN(e.{tcol}) AS t{idx} "
            f"FROM s{prev} AS p JOIN {tbl} AS e ON e.{ucol} = p.{ucol} "
            f"AND e.{ecol} = {_sql_str(steps[idx - 1])} "
            f"AND e.{tcol} > p.t{prev} AND e.{tcol} <= p.t1 + {win} "
            f"GROUP BY p.{ucol}, p.t1)"
        )
    selects = [f"(SELECT COUNT(*) FROM s{i}) AS step{i}_users" for i in range(1, len(steps) + 1)]
    sql = f"WITH {', '.join(ctes)} SELECT {', '.join(selects)};"
    return {"sql": sql, "status": "valid", "step_count": len(steps), "task_id": tid, "window_seconds": win}


# --- 10. Gaps and Islands ---
def _t_gaps_islands(raw: str) -> dict[str, Any]:
    tid = "std-sql-gaps-and-islands"
    sp = _sloads(raw).get("gaps_islands")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    gcol = _ident(sp.get("group_col"))
    scol = _ident(sp.get("seq_col"))
    kind = sp.get("seq_kind", "integer")
    if (
        not all((tbl, gcol, scol))
        or tbl.lower() in ("dedup", "tagged")  # type: ignore[union-attr]
        or gcol.lower() == scol.lower()  # type: ignore[union-attr]
        or any(c.lower() in ("island_id", "island_start", "island_end", "island_len") for c in (gcol, scol))  # type: ignore[union-attr]
        or kind not in ("integer", "date")
    ):
        return _err(tid, "invalid", "BAD_GAPS_SPEC")
    diff_expr = (
        f"({scol} - ROW_NUMBER() OVER (PARTITION BY {gcol} ORDER BY {scol} ASC))"
        if kind == "integer"
        else f"(CAST(julianday({scol}) AS INTEGER) - ROW_NUMBER() OVER (PARTITION BY {gcol} ORDER BY {scol} ASC))"
    )
    sql = (
        f"WITH dedup AS (SELECT DISTINCT {gcol}, {scol} FROM {tbl}), "
        f"tagged AS (SELECT {gcol}, {scol}, {diff_expr} AS island_id FROM dedup) "
        f"SELECT {gcol}, MIN({scol}) AS island_start, MAX({scol}) AS island_end, COUNT(*) AS island_len "
        f"FROM tagged GROUP BY {gcol}, island_id ORDER BY {gcol} ASC, island_start ASC;"
    )
    return {"seq_kind": kind, "sql": sql, "status": "valid", "task_id": tid}


# --- 11. Interval Coalesce Merge ---
def _t_interval_merge(raw: str) -> dict[str, Any]:
    tid = "std-sql-interval-coalesce-merge"
    sp = _sloads(raw).get("interval_merge")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    acol = _ident(sp.get("account_col"))
    scol = _ident(sp.get("start_col"))
    ecol = _ident(sp.get("end_col"))
    if (
        not all((tbl, acol, scol, ecol))
        or tbl.lower() in ("ordered", "flagged", "grouped")  # type: ignore[union-attr]
        or len({acol.lower(), scol.lower(), ecol.lower()}) != 3  # type: ignore[union-attr]
        or any(c.lower() in ("prev_max_end", "is_new", "grp", "merged_start", "merged_end") for c in (acol, scol, ecol))  # type: ignore[union-attr]
    ):
        return _err(tid, "invalid", "BAD_INTERVAL_MERGE_SPEC")
    sql = (
        f"WITH ordered AS ("
        f"SELECT {acol}, {scol}, {ecol}, "
        f"MAX({ecol}) OVER (PARTITION BY {acol} ORDER BY {scol} ASC, {ecol} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_max_end "
        f"FROM {tbl}"
        f"), flagged AS ("
        f"SELECT {acol}, {scol}, {ecol}, "
        f"CASE WHEN prev_max_end IS NULL OR {scol} > prev_max_end THEN 1 ELSE 0 END AS is_new "
        f"FROM ordered"
        f"), grouped AS ("
        f"SELECT {acol}, {scol}, {ecol}, "
        f"SUM(is_new) OVER (PARTITION BY {acol} ORDER BY {scol} ASC, {ecol} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS grp "
        f"FROM flagged"
        f") SELECT {acol}, MIN({scol}) AS merged_start, MAX({ecol}) AS merged_end "
        f"FROM grouped GROUP BY {acol}, grp ORDER BY {acol} ASC, merged_start ASC;"
    )
    return {"sql": sql, "status": "valid", "task_id": tid}


# --- 12. Half-Open Interval Overlap Detection ---
def _t_interval_overlap(raw: str) -> dict[str, Any]:
    tid = "std-sql-interval-overlap-detect"
    sp = _sloads(raw).get("interval_overlap")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    id_c = _ident(sp.get("id_col"))
    res_c = _ident(sp.get("resource_col"))
    s_c = _ident(sp.get("start_col"))
    e_c = _ident(sp.get("end_col"))
    if (
        not all((tbl, id_c, res_c, s_c, e_c))
        or len({id_c.lower(), res_c.lower(), s_c.lower(), e_c.lower()}) != 4  # type: ignore[union-attr]
    ):
        return _err(tid, "invalid", "BAD_OVERLAP_SPEC")
    sql = (
        f"SELECT a.{res_c}, a.{id_c} AS left_id, b.{id_c} AS right_id "
        f"FROM {tbl} AS a JOIN {tbl} AS b "
        f"ON a.{res_c} = b.{res_c} AND a.{id_c} < b.{id_c} "
        f"AND a.{s_c} < b.{e_c} AND b.{s_c} < a.{e_c} "
        f"ORDER BY a.{res_c} ASC, left_id ASC, right_id ASC;"
    )
    return {"half_open": True, "sql": sql, "status": "valid", "task_id": tid}


# --- 13. Keyset Cursor Pagination ---
def _t_keyset(raw: str) -> dict[str, Any]:
    tid = "std-sql-keyset-cursor-pagination"
    sp = _sloads(raw).get("keyset_page")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    ts_c = _ident(sp.get("sort_col"))
    id_c = _ident(sp.get("id_col"))
    direction = sp.get("direction", "ASC")
    limit = _pos_int(sp.get("page_size"), 10_000)
    if (
        not all((tbl, ts_c, id_c, limit))
        or ts_c.lower() == id_c.lower()  # type: ignore[union-attr]
        or direction not in ("ASC", "DESC")
    ):
        return _err(tid, "invalid", "BAD_KEYSET_SPEC")
    op = ">" if direction == "ASC" else "<"
    sql = (
        f"SELECT * FROM {tbl} "
        f"WHERE ({ts_c} {op} :cursor_sort) OR ({ts_c} = :cursor_sort AND {id_c} {op} :cursor_id) "
        f"ORDER BY {ts_c} {direction}, {id_c} {direction} LIMIT {limit};"
    )
    return {"direction": direction, "page_size": limit, "sql": sql, "status": "valid", "task_id": tid}


# --- 14. Moving Weighted VWAP ---
def _t_vwap(raw: str) -> dict[str, Any]:
    tid = "std-sql-moving-weighted-vwap"
    sp = _sloads(raw).get("vwap_spec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    sym = _ident(sp.get("symbol_col"))
    ts_c = _ident(sp.get("ts_col"))
    id_c = _ident(sp.get("id_col"))
    px_c = _ident(sp.get("price_col"))
    qty_c = _ident(sp.get("qty_col"))
    win = _pos_int(sp.get("window_trades"), 10_000)
    if (
        not all((tbl, sym, ts_c, id_c, px_c, qty_c, win))
        or len({sym.lower(), ts_c.lower(), id_c.lower(), px_c.lower(), qty_c.lower()}) != 5  # type: ignore[union-attr]
    ):
        return _err(tid, "invalid", "BAD_VWAP_SPEC")
    prec = win - 1  # type: ignore[operator]
    frame = f"PARTITION BY {sym} ORDER BY {ts_c} ASC, {id_c} ASC ROWS BETWEEN {prec} PRECEDING AND CURRENT ROW"
    sql = (
        f"SELECT {sym}, {ts_c}, {id_c}, "
        f"ROUND(CAST(SUM({px_c} * {qty_c}) OVER ({frame}) AS REAL) / NULLIF(SUM({qty_c}) OVER ({frame}), 0), 6) AS vwap "
        f"FROM {tbl} ORDER BY {sym} ASC, {ts_c} ASC, {id_c} ASC;"
    )
    return {"sql": sql, "status": "valid", "task_id": tid, "window_trades": win}


# --- 15. NTILE Quartile / Quantile Buckets ---
def _t_ntile(raw: str) -> dict[str, Any]:
    tid = "std-sql-ntile-quartile-buckets"
    sp = _sloads(raw).get("ntile_spec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    id_c = _ident(sp.get("id_col"))
    m_c = _ident(sp.get("metric_col"))
    buckets = _pos_int(sp.get("buckets"), 100)
    if (
        not all((tbl, id_c, m_c, buckets))
        or tbl.lower() == "bucketed"  # type: ignore[union-attr]
        or id_c.lower() == m_c.lower()  # type: ignore[union-attr]
        or any(c.lower() in ("bucket_id", "row_count", "min_val", "max_val", "total_val") for c in (id_c, m_c))  # type: ignore[union-attr]
        or buckets < 2  # type: ignore[operator]
    ):
        return _err(tid, "invalid", "BAD_NTILE_SPEC")
    sql = (
        f"WITH bucketed AS ("
        f"SELECT {id_c}, {m_c}, NTILE({buckets}) OVER (ORDER BY {m_c} ASC, {id_c} ASC) AS bucket_id "
        f"FROM {tbl}"
        f") SELECT bucket_id, COUNT(*) AS row_count, MIN({m_c}) AS min_val, MAX({m_c}) AS max_val, SUM({m_c}) AS total_val "
        f"FROM bucketed GROUP BY bucket_id ORDER BY bucket_id ASC;"
    )
    return {"buckets": buckets, "sql": sql, "status": "valid", "task_id": tid}


# --- 16. Portable CASE Conditional Aggregation Pivot ---
def _t_pivot(raw: str) -> dict[str, Any]:
    tid = "std-sql-pivot-conditional-agg"
    sp = _sloads(raw).get("pivot_spec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tbl = _ident(sp.get("table"))
    gcol = _ident(sp.get("group_col"))
    pcol = _ident(sp.get("pivot_col"))
    mcol = _ident(sp.get("measure_col"))
    vals = sp.get("values")
    if isinstance(vals, list) and len(vals) == 0:
        return _err(tid, "needs_more_data", "EMPTY_PIVOT_VALUES")
    if (
        not all((tbl, gcol, pcol, mcol))
        or len({gcol.lower(), pcol.lower(), mcol.lower()}) != 3  # type: ignore[union-attr]
        or not isinstance(vals, list)
        or len(vals) > MAX_LIST
    ):
        return _err(tid, "invalid", "BAD_PIVOT_SPEC")
    seen: set[str] = set()
    agg_parts: list[str] = []
    out_cols: list[str] = []
    for v in vals:
        if not isinstance(v, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,32}", v) or v.lower() in seen:
            return _err(tid, "invalid", "BAD_PIVOT_VALUE")
        seen.add(v.lower())
        alias = f"val_{v.lower()}"
        if alias == gcol.lower():  # type: ignore[union-attr]
            return _err(tid, "invalid", "BAD_PIVOT_VALUE")
        out_cols.append(alias)
        agg_parts.append(f"SUM(CASE WHEN {pcol} = {_sql_str(v)} THEN {mcol} ELSE 0 END) AS {alias}")
    sql = f"SELECT {gcol}, {', '.join(agg_parts)} FROM {tbl} GROUP BY {gcol} ORDER BY {gcol} ASC;"
    return {"pivot_columns": out_cols, "sql": sql, "status": "valid", "task_id": tid}


DISPATCH = {
    "std-sql-anti-join-not-exists": _t_anti_join,
    "std-sql-batch-chunk-delete-sql": _t_batch_delete,
    "std-sql-calendar-spine-left-join": _t_calendar_spine,
    "std-sql-cumulative-pareto-8020": _t_pareto,
    "std-sql-data-masking-view-gen": _t_masking_view,
    "std-sql-dedup-latest-tiebreak": _t_dedup,
    "std-sql-first-last-value-frame": _t_first_last,
    "std-sql-full-outer-reconcile": _t_reconcile,
    "std-sql-funnel-ordered-steps": _t_funnel,
    "std-sql-gaps-and-islands": _t_gaps_islands,
    "std-sql-interval-coalesce-merge": _t_interval_merge,
    "std-sql-interval-overlap-detect": _t_interval_overlap,
    "std-sql-keyset-cursor-pagination": _t_keyset,
    "std-sql-moving-weighted-vwap": _t_vwap,
    "std-sql-ntile-quartile-buckets": _t_ntile,
    "std-sql-pivot-conditional-agg": _t_pivot,
}


def _detect(body: str) -> str | None:
    try:
        obj = _sloads(body)
    except ValueError:
        return None
    if not isinstance(obj, dict) or len(obj) != 1:
        return None
    k = next(iter(obj))
    return KEY_TO_TASK.get(k)


def _parse_json_request(text: str) -> tuple[str | None, str | None, str | None]:
    invalid = (None, None, "FIX: return only task_id and the complete input object.")
    try:
        obj = _sloads(text)
        if not isinstance(obj, dict) or set(obj) != {"task_id", "input"}:
            return invalid
        task = obj["task_id"]
        if not isinstance(task, str) or task not in TASK_SET or not isinstance(obj["input"], dict):
            return invalid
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
    while lines and not lines[-1]:
        lines.pop()
    if len(lines) < 3 or not lines[0].startswith("TASK: "):
        return None, None, "FIX: return one structured JSON object with task_id and input."
    tid = lines[0][6:].strip()
    if tid not in TASK_SET or lines[1] != "BEGIN_DOC" or lines[-1] != "END_DOC":
        return None, None, "FIX: bad envelope."
    if any(ln in ("BEGIN_DOC", "END_DOC") or ln.startswith("TASK: ") for ln in lines[2:-1]):
        return None, None, "FIX: emit a single envelope."
    return tid, "\n".join(lines[2:-1]), None


def render(text: str) -> str:
    tid, body, err = _parse_envelope(text)
    if err is not None or tid is None or body is None:
        raise ValueError(err or "FIX: bad request")
    det = _detect(body)
    if det is None:
        raise ValueError("FIX: expected one JSON object with one unambiguous task key.")
    if det != tid:
        raise ValueError(f"FIX: input matches task {det!r}, not {tid!r}. Set task_id to {det!r}.")
    return json.dumps(DISPATCH[tid](body), sort_keys=True, ensure_ascii=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(Path(args.input).read_text(encoding="utf-8")))
        return 0
    except ValueError as exc:
        print(str(exc))
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
