#!/usr/bin/env python3
"""Independent checker for Suite 23 (16 ANSI/SQLite SQL synthesis standards)."""
from __future__ import annotations

import argparse
from datetime import date
import json
import re
import sys
from pathlib import Path
from typing import Any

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

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
CUTOFF_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})(?:T([0-9]{2}):([0-9]{2}):([0-9]{2})Z)?$")
RESERVED = frozenset({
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
MAX_ITEMS = 64


def _reject_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok!r}")


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in pairs:
        if k in res:
            raise ValueError(f"duplicate key {k!r}")
        res[k] = v
    return res


def _strict_loads(text: str) -> Any:
    return json.loads(text, parse_constant=_reject_const, object_pairs_hook=_no_dups)


def _ok_ident(val: Any) -> str | None:
    if type(val) is not str or not IDENT_RE.fullmatch(val) or val.upper() in RESERVED:
        return None
    return val


def _ok_ident_seq(val: Any, min_items: int = 1) -> list[str] | None:
    if not isinstance(val, list) or len(val) < min_items or len(val) > MAX_ITEMS:
        return None
    out: list[str] = []
    seen: set[str] = set()
    for item in val:
        cid = _ok_ident(item)
        if cid is None or cid.lower() in seen:
            return None
        seen.add(cid.lower())
        out.append(cid)
    return out


def _ok_int(val: Any, upper: int) -> int | None:
    return val if type(val) is int and 1 <= val <= upper else None


def _ok_date(val: Any) -> date | None:
    if type(val) is not str:
        return None
    m = DATE_RE.fullmatch(val)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _ok_cutoff(val: Any) -> bool:
    if type(val) is not str:
        return False
    m = CUTOFF_RE.fullmatch(val)
    if not m:
        return False
    try:
        date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return False
    if m.group(4) is not None:
        h, mi, s = int(m.group(4)), int(m.group(5)), int(m.group(6))
        if not (0 <= h <= 23 and 0 <= mi <= 59 and 0 <= s <= 59):
            return False
    return True


def _q(val: str) -> str:
    return "'" + val.replace("'", "''") + "'"


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


def _recompute(raw_input: str) -> dict[str, Any]:
    root = _strict_loads(raw_input)
    if not isinstance(root, dict) or len(root) != 1:
        raise ValueError("expected single task key")
    key = next(iter(root))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        raise ValueError("unknown task key")
    sp = root[key]
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")

    if key == "anti_join":
        pt, ct = _ok_ident(sp.get("parent_table")), _ok_ident(sp.get("child_table"))
        pk, ck = _ok_ident(sp.get("parent_key")), _ok_ident(sp.get("child_key"))
        raw_cols = sp.get("select_cols")
        if isinstance(raw_cols, list) and not raw_cols:
            return _fail(tid, "needs_more_data", "EMPTY_SELECT_COLS")
        cols = _ok_ident_seq(raw_cols) if raw_cols is not None else ([pk] if pk else None)
        if not all((pt, ct, pk, ck, cols)):
            return _fail(tid, "invalid", "BAD_ANTI_JOIN_SPEC")
        proj = ", ".join(f"p.{c}" for c in cols)  # type: ignore[union-attr]
        sql = f"SELECT {proj} FROM {pt} AS p WHERE NOT EXISTS (SELECT 1 FROM {ct} AS c WHERE c.{ck} = p.{pk}) ORDER BY p.{pk} ASC;"
        return {"null_safe": True, "sql": sql, "status": "valid", "task_id": tid}

    if key == "batch_delete":
        tbl = _ok_ident(sp.get("table"))
        pk = _ok_ident(sp.get("pk_col"))
        ts = _ok_ident(sp.get("ts_col"))
        cut = sp.get("cutoff_iso")
        ch = _ok_int(sp.get("chunk_size"), 1_000_000)
        if cut is None:
            return _fail(tid, "needs_more_data", "MISSING_CUTOFF")
        if not all((tbl, pk, ts, ch)) or not _ok_cutoff(cut):
            return _fail(tid, "invalid", "BAD_DELETE_SPEC")
        sql = f"DELETE FROM {tbl} WHERE {pk} IN (SELECT {pk} FROM {tbl} WHERE {ts} < {_q(cut)} ORDER BY {pk} ASC LIMIT {ch});"
        return {"chunk_size": ch, "idempotent": True, "sql": sql, "status": "valid", "task_id": tid}

    if key == "calendar_spine":
        tbl = _ok_ident(sp.get("table"))
        dc = _ok_ident(sp.get("date_col"))
        mc = _ok_ident(sp.get("metric_col"))
        sd_s, ed_s = sp.get("start_date"), sp.get("end_date")
        if sd_s is None or ed_s is None:
            return _fail(tid, "needs_more_data", "MISSING_DATE_RANGE")
        sd, ed = _ok_date(sd_s), _ok_date(ed_s)
        if (
            not all((tbl, dc, mc))
            or tbl.lower() == "spine"  # type: ignore[union-attr]
            or dc.lower() == mc.lower()  # type: ignore[union-attr]
            or sd is None
            or ed is None
            or sd > ed
            or (ed - sd).days > 3660
        ):
            return _fail(tid, "invalid", "BAD_SPINE_SPEC")
        sql = (
            f"WITH RECURSIVE spine(day_date) AS (SELECT {_q(sd_s)} UNION ALL "
            f"SELECT date(day_date, '+1 day') FROM spine WHERE day_date < {_q(ed_s)}) "
            f"SELECT s.day_date, COALESCE(SUM(t.{mc}), 0) AS total_metric "
            f"FROM spine AS s LEFT JOIN {tbl} AS t ON t.{dc} = s.day_date "
            f"GROUP BY s.day_date ORDER BY s.day_date ASC;"
        )
        return {"day_count": (ed - sd).days + 1, "sql": sql, "status": "valid", "task_id": tid}

    if key == "pareto_spec":
        tbl = _ok_ident(sp.get("table"))
        ic = _ok_ident(sp.get("item_col"))
        rc = _ok_ident(sp.get("revenue_col"))
        if (
            not all((tbl, ic, rc))
            or tbl.lower() in ("agg", "ranked")  # type: ignore[union-attr]
            or ic.lower() == rc.lower()  # type: ignore[union-attr]
            or ic.lower() in ("rev", "cum_share", "cum_pct", "abc_class")  # type: ignore[union-attr]
        ):
            return _fail(tid, "invalid", "BAD_PARETO_SPEC")
        sql = (
            f"WITH agg AS (SELECT {ic}, SUM({rc}) AS rev FROM {tbl} GROUP BY {ic}), "
            f"ranked AS (SELECT {ic}, rev, CAST(SUM(rev) OVER (ORDER BY rev DESC, {ic} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS REAL) / "
            f"NULLIF(SUM(rev) OVER (), 0) AS cum_share FROM agg) "
            f"SELECT {ic}, rev, ROUND(cum_share * 100.0, 4) AS cum_pct, "
            f"CASE WHEN cum_share <= 0.80 THEN 'A' WHEN cum_share <= 0.95 THEN 'B' ELSE 'C' END AS abc_class "
            f"FROM ranked ORDER BY rev DESC, {ic} ASC;"
        )
        return {"sql": sql, "status": "valid", "task_id": tid, "thresholds_pct": [80, 95]}

    if key == "masking_view":
        src = _ok_ident(sp.get("source_table"))
        vn = _ok_ident(sp.get("view_name"))
        pub = sp.get("public_cols", [])
        pii = sp.get("pii_rules")
        if not src or not vn or src.lower() == vn.lower() or not isinstance(pub, list) or not isinstance(pii, dict):
            return _fail(tid, "invalid", "BAD_MASKING_SPEC")
        if not pii:
            return _fail(tid, "needs_more_data", "EMPTY_PII_RULES")
        pub_c = _ok_ident_seq(pub, min_items=0)
        if pub_c is None or len(pii) > MAX_ITEMS:
            return _fail(tid, "invalid", "BAD_COLUMN_LIST")
        seen = {c.lower() for c in pub_c}
        exprs = list(pub_c)
        masked: list[str] = []
        for col in sorted(pii):
            cid = _ok_ident(col)
            rule = pii[col]
            if cid is None or cid.lower() in seen or rule not in ("mask_email", "redact_token", "truncate_month"):
                return _fail(tid, "invalid", "BAD_PII_RULE")
            seen.add(cid.lower())
            masked.append(cid)
            if rule == "mask_email":
                exprs.append(f"CASE WHEN {cid} IS NULL THEN NULL WHEN instr({cid}, '@') > 0 THEN '***' || substr({cid}, instr({cid}, '@')) ELSE '***' END AS {cid}")
            elif rule == "redact_token":
                exprs.append(f"CASE WHEN {cid} IS NULL THEN NULL ELSE 'REDACTED_' || length({cid}) END AS {cid}")
            else:
                exprs.append(f"CASE WHEN {cid} IS NULL THEN NULL ELSE substr({cid}, 1, 7) || '-01' END AS {cid}")
        sql = f"CREATE VIEW {vn} AS SELECT {', '.join(exprs)} FROM {src};"
        return {"masked_columns": masked, "public_columns": pub_c, "sql": sql, "status": "valid", "task_id": tid}

    if key == "dedup_spec":
        tbl = _ok_ident(sp.get("table"))
        raw_k = sp.get("natural_keys")
        if isinstance(raw_k, list) and not raw_k:
            return _fail(tid, "needs_more_data", "EMPTY_NATURAL_KEYS")
        ks = _ok_ident_seq(raw_k)
        u = _ok_ident(sp.get("updated_col", "updated_at"))
        s = _ok_ident(sp.get("seq_col", "seq_no"))
        d = _ok_ident(sp.get("deleted_col", "is_deleted"))
        if (
            not all((tbl, ks, u, s, d))
            or tbl.lower() == "ranked"  # type: ignore[union-attr]
            or len({u.lower(), s.lower(), d.lower()}) != 3  # type: ignore[union-attr]
            or "rn" in {c.lower() for c in [*ks, u, s, d]}  # type: ignore[misc,union-attr]
        ):
            return _fail(tid, "invalid", "BAD_DEDUP_SPEC")
        pb = ", ".join(ks)  # type: ignore[arg-type]
        sql = f"WITH ranked AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY {pb} ORDER BY {u} DESC, {s} DESC, {d} ASC) AS rn FROM {tbl}) SELECT * FROM ranked WHERE rn = 1 ORDER BY {pb} ASC;"
        return {"sql": sql, "status": "valid", "task_id": tid}

    if key == "first_last_frame":
        tbl = _ok_ident(sp.get("table"))
        pc = _ok_ident(sp.get("partition_col"))
        oc = _ok_ident(sp.get("order_col"))
        vc = _ok_ident(sp.get("value_col"))
        if (
            not all((tbl, pc, oc, vc))
            or len({pc.lower(), oc.lower(), vc.lower()}) != 3  # type: ignore[union-attr]
            or any(c.lower() in ("first_val", "last_val") for c in (pc, oc, vc))  # type: ignore[union-attr]
        ):
            return _fail(tid, "invalid", "BAD_FRAME_SPEC")
        fr = f"PARTITION BY {pc} ORDER BY {oc} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING"
        sql = f"SELECT {pc}, {oc}, {vc}, FIRST_VALUE({vc}) OVER ({fr}) AS first_val, LAST_VALUE({vc}) OVER ({fr}) AS last_val FROM {tbl} ORDER BY {pc} ASC, {oc} ASC;"
        return {"explicit_full_frame": True, "sql": sql, "status": "valid", "task_id": tid}

    if key == "reconcile_spec":
        lt = _ok_ident(sp.get("left_table"))
        rt = _ok_ident(sp.get("right_table"))
        kc = _ok_ident(sp.get("key_col"))
        raw_c = sp.get("compare_cols")
        if isinstance(raw_c, list) and not raw_c:
            return _fail(tid, "needs_more_data", "EMPTY_COMPARE_COLS")
        cs = _ok_ident_seq(raw_c)
        if not all((lt, rt, kc, cs)):
            return _fail(tid, "invalid", "BAD_RECONCILE_SPEC")
        dp = " OR ".join(f"l.{c} IS NOT r.{c}" for c in cs)  # type: ignore[union-attr]
        sql = (
            f"SELECT COALESCE(l.{kc}, r.{kc}) AS rec_key, "
            f"CASE WHEN l.{kc} IS NULL THEN 'right_only' WHEN r.{kc} IS NULL THEN 'left_only' "
            f"WHEN {dp} THEN 'value_mismatch' ELSE 'matched' END AS recon_status "
            f"FROM {lt} AS l FULL OUTER JOIN {rt} AS r ON l.{kc} = r.{kc} ORDER BY rec_key ASC;"
        )
        return {"compare_cols": cs, "sql": sql, "status": "valid", "task_id": tid}

    if key == "funnel_spec":
        tbl = _ok_ident(sp.get("table"))
        uc = _ok_ident(sp.get("user_col"))
        ec = _ok_ident(sp.get("event_col"))
        tc = _ok_ident(sp.get("ts_col"))
        steps = sp.get("steps")
        win = _ok_int(sp.get("window_seconds"), 31_536_000)
        if isinstance(steps, list) and len(steps) < 2:
            return _fail(tid, "needs_more_data", "NEED_2_STEPS")
        if (
            not all((tbl, uc, ec, tc, win))
            or tbl.lower() in {f"s{i}" for i in range(1, 11)}  # type: ignore[union-attr]
            or len({uc.lower(), ec.lower(), tc.lower()}) != 3  # type: ignore[union-attr]
            or uc.lower() in {f"t{i}" for i in range(1, 11)}  # type: ignore[union-attr]
            or not isinstance(steps, list)
            or len(steps) > 10
        ):
            return _fail(tid, "invalid", "BAD_FUNNEL_SPEC")
        if (
            not all(type(x) is str and x and x == x.strip() and all(ord(ch) >= 32 for ch in x) and len(x) <= 64 for x in steps)
            or len(set(steps)) != len(steps)
        ):
            return _fail(tid, "invalid", "BAD_FUNNEL_STEPS")
        ctes = [f"s1 AS (SELECT {uc}, MIN({tc}) AS t1 FROM {tbl} WHERE {ec} = {_q(steps[0])} GROUP BY {uc})"]
        for i in range(2, len(steps) + 1):
            ctes.append(
                f"s{i} AS (SELECT p.{uc}, p.t1, MIN(e.{tc}) AS t{i} FROM s{i-1} AS p JOIN {tbl} AS e "
                f"ON e.{uc} = p.{uc} AND e.{ec} = {_q(steps[i-1])} AND e.{tc} > p.t{i-1} AND e.{tc} <= p.t1 + {win} "
                f"GROUP BY p.{uc}, p.t1)"
            )
        sels = [f"(SELECT COUNT(*) FROM s{i}) AS step{i}_users" for i in range(1, len(steps) + 1)]
        sql = f"WITH {', '.join(ctes)} SELECT {', '.join(sels)};"
        return {"sql": sql, "status": "valid", "step_count": len(steps), "task_id": tid, "window_seconds": win}

    if key == "gaps_islands":
        tbl = _ok_ident(sp.get("table"))
        gc = _ok_ident(sp.get("group_col"))
        sc = _ok_ident(sp.get("seq_col"))
        kind = sp.get("seq_kind", "integer")
        if (
            not all((tbl, gc, sc))
            or tbl.lower() in ("dedup", "tagged")  # type: ignore[union-attr]
            or gc.lower() == sc.lower()  # type: ignore[union-attr]
            or any(c.lower() in ("island_id", "island_start", "island_end", "island_len") for c in (gc, sc))  # type: ignore[union-attr]
            or kind not in ("integer", "date")
        ):
            return _fail(tid, "invalid", "BAD_GAPS_SPEC")
        de = (
            f"({sc} - ROW_NUMBER() OVER (PARTITION BY {gc} ORDER BY {sc} ASC))"
            if kind == "integer"
            else f"(CAST(julianday({sc}) AS INTEGER) - ROW_NUMBER() OVER (PARTITION BY {gc} ORDER BY {sc} ASC))"
        )
        sql = (
            f"WITH dedup AS (SELECT DISTINCT {gc}, {sc} FROM {tbl}), "
            f"tagged AS (SELECT {gc}, {sc}, {de} AS island_id FROM dedup) "
            f"SELECT {gc}, MIN({sc}) AS island_start, MAX({sc}) AS island_end, COUNT(*) AS island_len "
            f"FROM tagged GROUP BY {gc}, island_id ORDER BY {gc} ASC, island_start ASC;"
        )
        return {"seq_kind": kind, "sql": sql, "status": "valid", "task_id": tid}

    if key == "interval_merge":
        tbl = _ok_ident(sp.get("table"))
        ac = _ok_ident(sp.get("account_col"))
        sc = _ok_ident(sp.get("start_col"))
        ec = _ok_ident(sp.get("end_col"))
        if (
            not all((tbl, ac, sc, ec))
            or tbl.lower() in ("ordered", "flagged", "grouped")  # type: ignore[union-attr]
            or len({ac.lower(), sc.lower(), ec.lower()}) != 3  # type: ignore[union-attr]
            or any(c.lower() in ("prev_max_end", "is_new", "grp", "merged_start", "merged_end") for c in (ac, sc, ec))  # type: ignore[union-attr]
        ):
            return _fail(tid, "invalid", "BAD_INTERVAL_MERGE_SPEC")
        sql = (
            f"WITH ordered AS (SELECT {ac}, {sc}, {ec}, MAX({ec}) OVER (PARTITION BY {ac} ORDER BY {sc} ASC, {ec} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_max_end FROM {tbl}), "
            f"flagged AS (SELECT {ac}, {sc}, {ec}, CASE WHEN prev_max_end IS NULL OR {sc} > prev_max_end THEN 1 ELSE 0 END AS is_new FROM ordered), "
            f"grouped AS (SELECT {ac}, {sc}, {ec}, SUM(is_new) OVER (PARTITION BY {ac} ORDER BY {sc} ASC, {ec} ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS grp FROM flagged) "
            f"SELECT {ac}, MIN({sc}) AS merged_start, MAX({ec}) AS merged_end FROM grouped GROUP BY {ac}, grp ORDER BY {ac} ASC, merged_start ASC;"
        )
        return {"sql": sql, "status": "valid", "task_id": tid}

    if key == "interval_overlap":
        tbl = _ok_ident(sp.get("table"))
        ic = _ok_ident(sp.get("id_col"))
        rc = _ok_ident(sp.get("resource_col"))
        sc = _ok_ident(sp.get("start_col"))
        ec = _ok_ident(sp.get("end_col"))
        if not all((tbl, ic, rc, sc, ec)) or len({ic.lower(), rc.lower(), sc.lower(), ec.lower()}) != 4:  # type: ignore[union-attr]
            return _fail(tid, "invalid", "BAD_OVERLAP_SPEC")
        sql = f"SELECT a.{rc}, a.{ic} AS left_id, b.{ic} AS right_id FROM {tbl} AS a JOIN {tbl} AS b ON a.{rc} = b.{rc} AND a.{ic} < b.{ic} AND a.{sc} < b.{ec} AND b.{sc} < a.{ec} ORDER BY a.{rc} ASC, left_id ASC, right_id ASC;"
        return {"half_open": True, "sql": sql, "status": "valid", "task_id": tid}

    if key == "keyset_page":
        tbl = _ok_ident(sp.get("table"))
        sc = _ok_ident(sp.get("sort_col"))
        ic = _ok_ident(sp.get("id_col"))
        dr = sp.get("direction", "ASC")
        lim = _ok_int(sp.get("page_size"), 10_000)
        if not all((tbl, sc, ic, lim)) or sc.lower() == ic.lower() or dr not in ("ASC", "DESC"):  # type: ignore[union-attr]
            return _fail(tid, "invalid", "BAD_KEYSET_SPEC")
        op = ">" if dr == "ASC" else "<"
        sql = f"SELECT * FROM {tbl} WHERE ({sc} {op} :cursor_sort) OR ({sc} = :cursor_sort AND {ic} {op} :cursor_id) ORDER BY {sc} {dr}, {ic} {dr} LIMIT {lim};"
        return {"direction": dr, "page_size": lim, "sql": sql, "status": "valid", "task_id": tid}

    if key == "vwap_spec":
        tbl = _ok_ident(sp.get("table"))
        sy = _ok_ident(sp.get("symbol_col"))
        tc = _ok_ident(sp.get("ts_col"))
        ic = _ok_ident(sp.get("id_col"))
        pc = _ok_ident(sp.get("price_col"))
        qc = _ok_ident(sp.get("qty_col"))
        win = _ok_int(sp.get("window_trades"), 10_000)
        if not all((tbl, sy, tc, ic, pc, qc, win)) or len({sy.lower(), tc.lower(), ic.lower(), pc.lower(), qc.lower()}) != 5:  # type: ignore[union-attr]
            return _fail(tid, "invalid", "BAD_VWAP_SPEC")
        fr = f"PARTITION BY {sy} ORDER BY {tc} ASC, {ic} ASC ROWS BETWEEN {win - 1} PRECEDING AND CURRENT ROW"  # type: ignore[operator]
        sql = f"SELECT {sy}, {tc}, {ic}, ROUND(CAST(SUM({pc} * {qc}) OVER ({fr}) AS REAL) / NULLIF(SUM({qc}) OVER ({fr}), 0), 6) AS vwap FROM {tbl} ORDER BY {sy} ASC, {tc} ASC, {ic} ASC;"
        return {"sql": sql, "status": "valid", "task_id": tid, "window_trades": win}

    if key == "ntile_spec":
        tbl = _ok_ident(sp.get("table"))
        ic = _ok_ident(sp.get("id_col"))
        mc = _ok_ident(sp.get("metric_col"))
        bk = _ok_int(sp.get("buckets"), 100)
        if (
            not all((tbl, ic, mc, bk))
            or tbl.lower() == "bucketed"  # type: ignore[union-attr]
            or ic.lower() == mc.lower()  # type: ignore[union-attr]
            or any(c.lower() in ("bucket_id", "row_count", "min_val", "max_val", "total_val") for c in (ic, mc))  # type: ignore[union-attr]
            or bk < 2  # type: ignore[operator]
        ):
            return _fail(tid, "invalid", "BAD_NTILE_SPEC")
        sql = f"WITH bucketed AS (SELECT {ic}, {mc}, NTILE({bk}) OVER (ORDER BY {mc} ASC, {ic} ASC) AS bucket_id FROM {tbl}) SELECT bucket_id, COUNT(*) AS row_count, MIN({mc}) AS min_val, MAX({mc}) AS max_val, SUM({mc}) AS total_val FROM bucketed GROUP BY bucket_id ORDER BY bucket_id ASC;"
        return {"buckets": bk, "sql": sql, "status": "valid", "task_id": tid}

    if key == "pivot_spec":
        tbl = _ok_ident(sp.get("table"))
        gc = _ok_ident(sp.get("group_col"))
        pc = _ok_ident(sp.get("pivot_col"))
        mc = _ok_ident(sp.get("measure_col"))
        vals = sp.get("values")
        if isinstance(vals, list) and not vals:
            return _fail(tid, "needs_more_data", "EMPTY_PIVOT_VALUES")
        if not all((tbl, gc, pc, mc)) or len({gc.lower(), pc.lower(), mc.lower()}) != 3 or not isinstance(vals, list) or len(vals) > MAX_ITEMS:  # type: ignore[union-attr]
            return _fail(tid, "invalid", "BAD_PIVOT_SPEC")
        seen_v: set[str] = set()
        parts: list[str] = []
        aliases: list[str] = []
        for v in vals:
            if type(v) is not str or not re.fullmatch(r"[A-Za-z0-9_]{1,32}", v) or v.lower() in seen_v:
                return _fail(tid, "invalid", "BAD_PIVOT_VALUE")
            seen_v.add(v.lower())
            al = f"val_{v.lower()}"
            if al == gc.lower():  # type: ignore[union-attr]
                return _fail(tid, "invalid", "BAD_PIVOT_VALUE")
            aliases.append(al)
            parts.append(f"SUM(CASE WHEN {pc} = {_q(v)} THEN {mc} ELSE 0 END) AS {al}")
        sql = f"SELECT {gc}, {', '.join(parts)} FROM {tbl} GROUP BY {gc} ORDER BY {gc} ASC;"
        return {"pivot_columns": aliases, "sql": sql, "status": "valid", "task_id": tid}

    raise ValueError("unhandled key")


def _strict_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def check_output(phase: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        actual = _strict_loads(output_text)
    except ValueError:
        return False, "FIX: output must be a single valid JSON object."
    if not isinstance(actual, dict):
        return False, "FIX: output must be a JSON object."

    if phase == "runtime":
        try:
            ref = _recompute(case["input"])
        except Exception:
            return False, "FIX: unable to verify input payload."
        if not _strict_equal(actual, ref):
            return False, "FIX: rendered result does not match the input payload; verify task_id and copy the input JSON verbatim."
        return True, "PASS"

    if phase == "grade":
        expected = case.get("expected")
        if not isinstance(expected, dict):
            return False, "FIX: missing expected grade reference."
        if not _strict_equal(actual, expected):
            return False, "FIX: graded output does not match expected result."
        try:
            ref = _recompute(case["input"])
        except Exception:
            return False, "FIX: unable to verify input payload."
        if not _strict_equal(actual, ref):
            return False, "FIX: graded output disagrees with deterministic verification."
        return True, "PASS"

    return False, "FIX: unsupported verification phase."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    ok, msg = check_output(args.phase, case, out)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
