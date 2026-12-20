#!/usr/bin/env python3
"""Clean-room independent verifier for std-sql-injection-param-rewrite."""
from __future__ import annotations
import re
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "sec-release-checksum-verify": "sec-release-checksum-verify",
  "sec-renovate-json-validate": "sec-renovate-json-validate",
  "sec-restic-repo-stats-audit": "sec-restic-repo-stats-audit",
  "sec-rsyslog-syslogng-lint": "sec-rsyslog-syslogng-lint",
  "sec-runbook-command-lint": "sec-runbook-command-lint",
  "sec-thanos-ruler-retention": "sec-thanos-ruler-retention",
  "sec-traefik-accesslog-p99": "sec-traefik-accesslog-p99",
  "sec-vector-toml-pipeline": "sec-vector-toml-pipeline",
  "sec-velero-backup-schedule": "sec-velero-backup-schedule",
  "sec-zfs-pool-vdev-plan": "sec-zfs-pool-vdev-plan",
  "std-sql-injection-param-rewrite": "std-sql-injection-param-rewrite",
  "std-sql-json-extract-unnest": "std-sql-json-extract-unnest",
  "std-sql-lat-lon-bounding-filter": "std-sql-lat-lon-bounding-filter",
  "std-sql-median-percentile-cont": "std-sql-median-percentile-cont",
  "std-sql-mysql-to-postgres-port": "std-sql-mysql-to-postgres-port",
  "std-sql-regex-split-normalize": "std-sql-regex-split-normalize",
  "std-sql-rolling-7d-range-frame": "std-sql-rolling-7d-range-frame",
  "std-sql-running-balance-ledger": "std-sql-running-balance-ledger",
  "std-sql-sargable-predicate-fix": "std-sql-sargable-predicate-fix",
  "std-sql-scd-type2-merge": "std-sql-scd-type2-merge"
}
REQ_FIELDS = {
  "sec-release-checksum-verify": [
    "entries",
    "artifacts",
    "sigs"
  ],
  "sec-renovate-json-validate": [
    "automerge",
    "package_rules",
    "schedule"
  ],
  "sec-restic-repo-stats-audit": [
    "as_of",
    "snapshots",
    "repo_size_bytes",
    "prev_size_bytes",
    "locks"
  ],
  "sec-rsyslog-syslogng-lint": [
    "engine",
    "config"
  ],
  "sec-runbook-command-lint": [
    "markdown"
  ],
  "sec-thanos-ruler-retention": [
    "raw_days",
    "ds5m_days",
    "ds1h_days",
    "block_hours"
  ],
  "sec-traefik-accesslog-p99": [
    "route",
    "logs"
  ],
  "sec-vector-toml-pipeline": [
    "pipeline",
    "components"
  ],
  "sec-velero-backup-schedule": [
    "name",
    "cron",
    "ttl",
    "bsl",
    "bsls",
    "inc",
    "exc"
  ],
  "sec-zfs-pool-vdev-plan": [
    "pool",
    "ashift",
    "vdev_type",
    "disks"
  ],
  "std-sql-injection-param-rewrite": [
    "query",
    "dialect"
  ],
  "std-sql-json-extract-unnest": [
    "parent_table",
    "json_column",
    "array_key",
    "engine"
  ],
  "std-sql-lat-lon-bounding-filter": [
    "table",
    "lat_col",
    "lon_col",
    "center_lat_e6",
    "center_lon_e6",
    "radius_km",
    "top_k"
  ],
  "std-sql-median-percentile-cont": [
    "table",
    "value_col",
    "group_col",
    "engine"
  ],
  "std-sql-mysql-to-postgres-port": [
    "sql"
  ],
  "std-sql-regex-split-normalize": [
    "table",
    "row_id_col",
    "tag_col",
    "records"
  ],
  "std-sql-rolling-7d-range-frame": [
    "metric",
    "observations"
  ],
  "std-sql-running-balance-ledger": [
    "account_id",
    "opening_cents",
    "transactions"
  ],
  "std-sql-sargable-predicate-fix": [
    "column",
    "kind",
    "value"
  ],
  "std-sql-scd-type2-merge": [
    "dimension",
    "effective_date",
    "current_records",
    "delta_records"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-release-checksum-verify": [
    "artifacts",
    "entries",
    "sigs"
  ],
  "sec-renovate-json-validate": [
    "automerge",
    "package_rules",
    "schedule"
  ],
  "sec-restic-repo-stats-audit": [
    "as_of",
    "locks",
    "prev_size_bytes",
    "repo_size_bytes",
    "snapshots"
  ],
  "sec-rsyslog-syslogng-lint": [
    "config",
    "engine"
  ],
  "sec-runbook-command-lint": [
    "markdown"
  ],
  "sec-thanos-ruler-retention": [
    "block_hours",
    "ds1h_days",
    "ds5m_days",
    "raw_days"
  ],
  "sec-traefik-accesslog-p99": [
    "logs",
    "route"
  ],
  "sec-vector-toml-pipeline": [
    "components",
    "pipeline"
  ],
  "sec-velero-backup-schedule": [
    "bsl",
    "bsls",
    "cron",
    "exc",
    "inc",
    "name",
    "ttl"
  ],
  "sec-zfs-pool-vdev-plan": [
    "ashift",
    "disks",
    "pool",
    "vdev_type"
  ],
  "std-sql-injection-param-rewrite": [
    "dialect",
    "query"
  ],
  "std-sql-json-extract-unnest": [
    "array_key",
    "engine",
    "json_column",
    "parent_table"
  ],
  "std-sql-lat-lon-bounding-filter": [
    "center_lat_e6",
    "center_lon_e6",
    "lat_col",
    "lon_col",
    "radius_km",
    "table",
    "top_k"
  ],
  "std-sql-median-percentile-cont": [
    "engine",
    "group_col",
    "table",
    "value_col"
  ],
  "std-sql-mysql-to-postgres-port": [
    "sql"
  ],
  "std-sql-regex-split-normalize": [
    "records",
    "row_id_col",
    "table",
    "tag_col"
  ],
  "std-sql-rolling-7d-range-frame": [
    "metric",
    "observations"
  ],
  "std-sql-running-balance-ledger": [
    "account_id",
    "opening_cents",
    "transactions"
  ],
  "std-sql-sargable-predicate-fix": [
    "column",
    "kind",
    "value"
  ],
  "std-sql-scd-type2-merge": [
    "current_records",
    "delta_records",
    "dimension",
    "effective_date"
  ]
}.items()}
CSV_MODES = {}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_sql_param(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ["query", "dialect"]
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        query = d.get("query")
        dialect = d.get("dialect")
        if not isinstance(query, str) or query.strip() == "" or len(query) > 1000:
            return u.inv(tid, "invalid_input")
        if "\x00" in query:
            return u.inv(tid, "invalid_input")
        if not isinstance(dialect, str) or (dialect != "postgres" and dialect != "sqlite"):
            return u.inv(tid, "invalid_input")
        import re

        params = []
        bad = [False]

        def repl(m):
            if m.group(1) is not None:
                params.append(m.group(1)[1:-1].replace("''", "'"))
            else:
                if m.group(2).endswith("."):
                    bad[0] = True
                    return m.group(0)
                params.append(int(m.group(2)))
            return "$" + str(len(params)) if dialect == "postgres" else "?"

        pat = re.compile(r"('(?:[^']|'')*')|((?<![A-Za-z0-9_$.])\d+(?!\.))")
        out = pat.sub(repl, query)
        if bad[0] or "'" in query:
            if query.count("'") % 2 != 0:
                return u.inv(tid, "invalid_input")
        if re.search(r"(?<![A-Za-z0-9_$.])\d+\.\d+", out):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "sql": out, "params": params}

    def fn_check_json_unnest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ["parent_table", "json_column", "array_key", "engine"]
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        parent_table = d.get("parent_table")
        json_column = d.get("json_column")
        array_key = d.get("array_key")
        engine = d.get("engine")
        if not all(isinstance(x, str) for x in (parent_table, json_column, array_key, engine)):
            return u.inv(tid, "invalid_input")
        if engine != "sqlite" and engine != "duckdb":
            return u.inv(tid, "invalid_input")
        import re

        ident_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
        if not ident_re.match(parent_table) or not ident_re.match(json_column):
            return u.inv(tid, "invalid_input")
        if not re.match(r"^[A-Za-z0-9_.-]{1,64}$", array_key):
            return u.inv(tid, "invalid_input")
        key_path = "$." + array_key
        if engine == "sqlite":
            sql = "SELECT p.id AS parent_id, j.value AS item FROM " + parent_table + " AS p JOIN json_each(p." + json_column + ", '" + key_path + "') AS j"
        else:
            sql = "SELECT p.id AS parent_id, unnest(json_extract(p." + json_column + ", '" + key_path + "')) AS item FROM " + parent_table + " AS p"
        return {"task_id": tid, "status": "valid", "sql": sql}

    def fn_check_geo_topk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ["table", "lat_col", "lon_col", "center_lat_e6", "center_lon_e6", "radius_km", "top_k"]
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        table = d.get("table")
        lat_col = d.get("lat_col")
        lon_col = d.get("lon_col")
        for v in (table, lat_col, lon_col):
            if not isinstance(v, str):
                return u.inv(tid, "invalid_input")
        import re

        ident_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
        if not ident_re.match(table) or not ident_re.match(lat_col) or not ident_re.match(lon_col):
            return u.inv(tid, "invalid_input")
        clat = u.int_in(d.get("center_lat_e6"), -90000000, 90000000)
        clon = u.int_in(d.get("center_lon_e6"), -180000000, 180000000)
        radius = u.int_in(d.get("radius_km"), 1, 20000)
        top_k = u.int_in(d.get("top_k"), 1, 100)
        if clat is None or clon is None or radius is None or top_k is None:
            return u.inv(tid, "invalid_input")

        def fmt(e6):
            neg = e6 < 0
            av = -e6 if neg else e6
            w, f = divmod(av, 1000000)
            s = str(w)
            if f:
                s = s + "." + str(f).rjust(6, "0").rstrip("0")
            return ("-" + s) if neg else s

        la = fmt(clat)
        lo = fmt(clon)
        rs = str(radius)
        dlat = rs + " / 111.0"
        dlon = rs + " / (111.0 * cos(radians(" + la + ")))"
        sql = (
            "SELECT * FROM (SELECT *, 6371.0088 * 2 * asin(sqrt(least(1.0, "
            "power(sin(radians((" + lat_col + " - (" + la + ")) / 2)), 2) + cos(radians(" + la + ")) * cos(radians(" + lat_col + ")) * "
            "power(sin(radians((" + lon_col + " - (" + lo + ")) / 2)), 2)))) AS distance_km FROM " + table + " WHERE " + lat_col + " BETWEEN (" + la + ") - (" + dlat + ") AND (" + la + ") + (" + dlat + ") AND "
            + lon_col + " BETWEEN (" + lo + ") - (" + dlon + ") AND (" + lo + ") + (" + dlon + ")) AS nearby WHERE distance_km <= " + rs + " ORDER BY distance_km ASC, " + lat_col + " ASC, " + lon_col + " ASC LIMIT " + str(top_k)
        )
        return {"task_id": tid, "status": "valid", "sql": sql}

    def fn_check_percentile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ["table", "value_col", "group_col", "engine"]
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        table = d.get("table")
        value_col = d.get("value_col")
        group_col = d.get("group_col")
        engine = d.get("engine")
        if not all(isinstance(x, str) for x in (table, value_col, group_col, engine)):
            return u.inv(tid, "invalid_input")
        if engine not in ("duckdb", "postgres", "sqlite"):
            return u.inv(tid, "invalid_input")
        import re

        ident_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
        if not ident_re.match(table) or not ident_re.match(value_col) or not ident_re.match(group_col):
            return u.inv(tid, "invalid_input")
        if engine == "sqlite":
            sql = (
                "WITH ranked AS (SELECT " + group_col + ", " + value_col
                + ", row_number() OVER (PARTITION BY " + group_col + " ORDER BY " + value_col
                + ") AS rn, count(*) OVER (PARTITION BY " + group_col + ") AS cnt FROM " + table
                + ") SELECT " + group_col
                + ", avg(CASE WHEN rn IN ((cnt + 1) / 2, (cnt + 2) / 2) THEN " + value_col
                + " END) AS median, avg(CASE WHEN rn IN ((cnt * 95 + 99) / 100, (cnt * 95 + 100) / 100) THEN " + value_col
                + " END) AS p95 FROM ranked GROUP BY " + group_col + " ORDER BY " + group_col
            )
        else:
            sql = (
                "SELECT " + group_col
                + ", percentile_cont(0.5) WITHIN GROUP (ORDER BY " + value_col
                + ") AS median, percentile_cont(0.95) WITHIN GROUP (ORDER BY " + value_col
                + ") AS p95 FROM " + table + " GROUP BY " + group_col + " ORDER BY " + group_col
            )
        return {"task_id": tid, "status": "valid", "sql": sql}

    def fn_check_mysql_pg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "sql" not in d:
            return u.need(tid, ["sql"])
        sql = d.get("sql")
        if not isinstance(sql, str) or sql.strip() == "" or len(sql) > 1000 or "\x00" in sql:
            return u.inv(tid, "invalid_input")
        import re

        s = re.sub(r"`([A-Za-z_][A-Za-z0-9_]*)`", lambda m: '"' + m.group(1) + '"', sql)
        s = re.sub(r"\s+ON\s+DUPLICATE\s+KEY\s+UPDATE\s+", " ON CONFLICT DO UPDATE SET ", s, flags=re.I)
        s = re.sub(r"VALUES\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)", lambda m: "EXCLUDED." + m.group(1), s, flags=re.I)

        def ifnull(m):
            return "COALESCE(" + m.group(1).strip() + ", " + m.group(2).strip() + ")"

        s = re.sub(r"IFNULL\s*\(\s*([^(),]+?)\s*,\s*([^(),]+?)\s*\)", ifnull, s, flags=re.I)

        def iff(m):
            return "CASE WHEN " + m.group(1).strip() + " THEN " + m.group(2).strip() + " ELSE " + m.group(3).strip() + " END"

        s = re.sub(r"\bIF\s*\(\s*([^(),]+?)\s*,\s*([^(),]+?)\s*,\s*([^(),]+?)\s*\)", iff, s, flags=re.I)

        def datefmt(m):
            fmt = m.group(2)
            fmt = fmt.replace("%Y", "YYYY").replace("%m", "MM").replace("%d", "DD")
            fmt = fmt.replace("%H", "HH24").replace("%i", "MI").replace("%s", "SS")
            return "TO_CHAR(" + m.group(1).strip() + ", '" + fmt + "')"

        s = re.sub(r"DATE_FORMAT\s*\(\s*([^,()]+?)\s*,\s*'([^']*)'\s*\)", datefmt, s, flags=re.I)
        s = re.sub(r"GROUP_CONCAT\s*\(\s*([^()]+?)\s+SEPARATOR\s+('(?:[^']|'')*')\s*\)", lambda m: "STRING_AGG(" + m.group(1) + ", " + m.group(2) + ")", s, flags=re.I)
        s = re.sub(r"GROUP_CONCAT\s*\(\s*([^()]+?)\s*\)", lambda m: "STRING_AGG(" + m.group(1) + ", ',')", s, flags=re.I)
        return {"task_id": tid, "status": "valid", "sql": s}

    CHECK_FNS = {
        "std-sql-injection-param-rewrite": fn_check_sql_param,
        "std-sql-json-extract-unnest": fn_check_json_unnest,
        "std-sql-lat-lon-bounding-filter": fn_check_geo_topk,
        "std-sql-median-percentile-cont": fn_check_percentile,
        "std-sql-mysql-to-postgres-port": fn_check_mysql_pg,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_regex_split_normalize(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        need = []
        for k in ("table", "row_id_col", "tag_col", "records"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        tname = u.str_id(d["table"], 64)
        rcol = u.str_id(d["row_id_col"], 64)
        tcol = u.str_id(d["tag_col"], 64)
        if tname is None or rcol is None or tcol is None:
            return u.inv(tid, "bad_field")
        records = d["records"]
        if not isinstance(records, list) or len(records) > 50:
            return u.inv(tid, "bad_records")
        found = []
        for entry in records:
            if not isinstance(entry, list) or len(entry) != 2:
                return u.inv(tid, "bad_records")
            row_id = u.str_id(entry[0], 64)
            cell = entry[1]
            if row_id is None or not isinstance(cell, str) or len(cell) == 0 or len(cell) > 200:
                return u.inv(tid, "bad_records")
            for piece in cell.replace("|", ",").split(","):
                tag = piece.strip().lower()
                if tag != "":
                    found.append([row_id, tag])
        found.sort()
        bridge = []
        for item in found:
            if item not in bridge[-1:]:
                bridge.append(item)
        query = "WITH src AS (SELECT " + rcol + " AS row_id, unnest(string_split_regex(" + tcol + ", '[,|]')) AS tok FROM " + tname + "), norm AS (SELECT row_id, lower(trim(tok)) AS tag FROM src WHERE trim(tok) <> '') SELECT DISTINCT row_id, tag FROM norm ORDER BY row_id, tag"
        return {"task_id": tid, "status": "valid", "bridge_rows": bridge, "row_count": len(bridge), "sql": query}

    def fn_check_rolling_7d_range_frame(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "metric" not in d or d["metric"] is None:
            missing.append("metric")
        if "observations" not in d or d["observations"] is None:
            missing.append("observations")
        if missing:
            return u.need(tid, missing)
        metric = u.str_id(d["metric"], 64)
        if metric is None:
            return u.inv(tid, "bad_metric")
        obs = d["observations"]
        if not isinstance(obs, list) or len(obs) > 50:
            return u.inv(tid, "bad_observations")
        points = []
        dates = {}
        for item in obs:
            if not isinstance(item, list) or len(item) != 2:
                return u.inv(tid, "bad_observations")
            day = u.parse_date(item[0])
            value = u.int_in(item[1], -1000000, 1000000)
            if day is None or value is None:
                return u.inv(tid, "bad_observations")
            iso = day.isoformat()
            if iso in dates:
                return u.inv(tid, "bad_observations")
            dates[iso] = 1
            points.append([day.toordinal(), iso, value])
        points.sort()
        out = []
        for idx in range(len(points)):
            acc = 0
            n = 0
            for prior in points[:idx + 1]:
                if points[idx][0] - prior[0] <= 6:
                    acc += prior[2]
                    n += 1
            out.append([points[idx][1], acc, u.div_he(acc, n)])
        query = "SELECT day, SUM(value) OVER (ORDER BY day RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW) AS sum_7d, AVG(value) OVER (ORDER BY day RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW) AS avg_7d FROM metrics_daily WHERE metric = '" + metric + "' ORDER BY day"
        return {"task_id": tid, "status": "valid", "metric": metric, "rolling": out, "window_days": 7, "sql": query}

    def fn_check_running_balance_ledger(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for key in ("account_id", "opening_cents", "transactions"):
            if key not in d or d[key] is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        acct = u.str_id(d["account_id"], 64)
        if acct is None:
            return u.inv(tid, "bad_account")
        start = u.int_in(d["opening_cents"], -100000000, 100000000)
        if start is None:
            return u.inv(tid, "bad_opening")
        txs = d["transactions"]
        if not isinstance(txs, list) or len(txs) > 50:
            return u.inv(tid, "bad_transactions")
        entries = []
        used = {}
        for tx in txs:
            if not isinstance(tx, list) or len(tx) != 3:
                return u.inv(tid, "bad_transactions")
            ident = u.str_id(tx[0], 64)
            day = u.parse_date(tx[1])
            cents = u.int_in(tx[2], -100000000, 100000000)
            if ident is None or day is None or cents is None:
                return u.inv(tid, "bad_transactions")
            if ident in used:
                return u.inv(tid, "bad_transactions")
            used[ident] = 1
            entries.append([day.toordinal(), ident, day.isoformat(), cents])
        entries.sort()
        running = start
        out = []
        overdrafts = []
        for entry in entries:
            running += entry[3]
            mark = 1 if running < 0 else 0
            if mark == 1:
                overdrafts.append(entry[1])
            out.append([entry[1], entry[2], running, mark])
        base = str(start)
        query = "SELECT tx_id, posted_at, " + base + " + SUM(amount_cents) OVER (ORDER BY posted_at, tx_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_balance_cents, CASE WHEN " + base + " + SUM(amount_cents) OVER (ORDER BY posted_at, tx_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) < 0 THEN 1 ELSE 0 END AS is_overdraft FROM ledger WHERE account_id = '" + acct + "' ORDER BY posted_at, tx_id"
        return {"task_id": tid, "status": "valid", "account_id": acct, "ledger": out, "final_balance_cents": running, "overdraft_count": len(overdrafts), "overdraft_tx_ids": overdrafts, "sql": query}

    def fn_check_sargable_predicate_fix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for field in ("column", "kind", "value"):
            if field not in d or d[field] is None:
                missing.append(field)
        if missing:
            return u.need(tid, missing)
        col = u.str_id(d["column"], 64)
        if col is None:
            return u.inv(tid, "bad_column")
        kind = d["kind"]
        if not isinstance(kind, str) or kind not in ("year", "date", "offset_gt"):
            return u.inv(tid, "bad_kind")
        val = d["value"]
        half_open = "SELECT * FROM t WHERE " + col + " >= ? AND " + col + " < ?"
        if kind == "year":
            year = u.int_in(val, 1900, 9998)
            if year is None:
                return u.inv(tid, "bad_value")
            first = u.parse_date(str(year).zfill(4) + "-01-01")
            nxt = u.parse_date(str(year + 1).zfill(4) + "-01-01")
            if first is None or nxt is None:
                return u.inv(tid, "bad_value")
            low = first.toordinal()
            high = nxt.toordinal()
            query = half_open
        elif kind == "date":
            day = u.parse_date(val)
            if day is None:
                return u.inv(tid, "bad_value")
            low = day.toordinal()
            high = low + 1
            query = half_open
        else:
            number = u.int_in(val, -1000000, 1000000)
            if number is None:
                return u.inv(tid, "bad_value")
            low = number - 1
            high = low
            query = "SELECT * FROM t WHERE " + col + " > ?"
        return {"task_id": tid, "status": "valid", "kind": kind, "equivalent": True, "lower_ord": low, "upper_ord": high, "width_days": high - low, "sql": query}

    def fn_check_scd_type2_merge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for field in ("dimension", "effective_date", "current_records", "delta_records"):
            if field not in d or d[field] is None:
                missing.append(field)
        if missing:
            return u.need(tid, missing)
        dim = u.str_id(d["dimension"], 64)
        if dim is None:
            return u.inv(tid, "bad_dimension")
        eff = u.parse_date(d["effective_date"])
        if eff is None:
            return u.inv(tid, "bad_date")
        current = {}
        crows = d["current_records"]
        if not isinstance(crows, list) or len(crows) > 50:
            return u.inv(tid, "bad_records")
        for pair in crows:
            if not isinstance(pair, list) or len(pair) != 2:
                return u.inv(tid, "bad_records")
            k = u.str_id(pair[0], 64)
            v = u.str_id(pair[1], 80)
            if k is None or v is None:
                return u.inv(tid, "bad_records")
            if k in current:
                return u.inv(tid, "duplicate_key")
            current[k] = v
        feed = {}
        drows = d["delta_records"]
        if not isinstance(drows, list) or len(drows) > 50:
            return u.inv(tid, "bad_records")
        for pair in drows:
            if not isinstance(pair, list) or len(pair) != 2:
                return u.inv(tid, "bad_records")
            k = u.str_id(pair[0], 64)
            v = u.str_id(pair[1], 80)
            if k is None or v is None:
                return u.inv(tid, "bad_records")
            if k in feed:
                return u.inv(tid, "duplicate_key")
            feed[k] = v
        ins = 0
        upd = 0
        same = 0
        for k in feed:
            if k not in current:
                ins += 1
            elif current[k] == feed[k]:
                same += 1
            else:
                upd += 1
        query = "MERGE INTO " + dim + " AS t USING " + dim + "_delta AS s ON t.natural_key = s.natural_key AND t.is_current = 1 WHEN MATCHED AND t.attr_value <> s.attr_value THEN UPDATE SET effective_to = s.effective_date, is_current = 0; INSERT INTO " + dim + " (natural_key, attr_value, effective_from, effective_to, is_current) SELECT s.natural_key, s.attr_value, s.effective_date, NULL, 1 FROM " + dim + "_delta AS s WHERE NOT EXISTS (SELECT 1 FROM " + dim + " AS t WHERE t.natural_key = s.natural_key AND t.is_current = 1 AND t.attr_value = s.attr_value)"
        return {"task_id": tid, "status": "valid", "dimension": dim, "effective_ord": eff.toordinal(), "inserted": ins, "updated": upd, "closed": upd, "unchanged": same, "sql": query}

    CHECK_FNS = {
        "std-sql-regex-split-normalize": fn_check_regex_split_normalize,
        "std-sql-rolling-7d-range-frame": fn_check_rolling_7d_range_frame,
        "std-sql-running-balance-ledger": fn_check_running_balance_ledger,
        "std-sql-sargable-predicate-fix": fn_check_sargable_predicate_fix,
        "std-sql-scd-type2-merge": fn_check_scd_type2_merge,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_checksum(tid, d, u):
        req = ("entries", "artifacts", "sigs")
        allowed = {"entries", "artifacts", "sigs"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        ent, art, sig = d["entries"], d["artifacts"], d["sigs"]
        for value in (ent, art, sig):
            if not isinstance(value, list) or len(value) < 1 or len(value) > 100:
                return u.inv(tid, "bad_type")
        flist = []
        for row in ent:
            if not isinstance(row, dict) or set(row.keys()) != {"sha256", "file"}:
                return u.inv(tid, "bad_entry")
            digest, name = row["sha256"], row["file"]
            if not isinstance(digest, str) or len(digest) != 64:
                return u.inv(tid, "bad_sha256")
            if any(ch not in "0123456789abcdef" for ch in digest):
                return u.inv(tid, "bad_sha256")
            if not isinstance(name, str) or len(name) < 1 or len(name) > 200:
                return u.inv(tid, "bad_entry")
            flist.append(name)
        if len(set(flist)) != len(flist):
            return u.inv(tid, "duplicate_path")
        alist = []
        for item in art:
            if not isinstance(item, str) or len(item) < 1 or len(item) > 200:
                return u.inv(tid, "bad_type")
            alist.append(item)
        if len(set(alist)) != len(alist):
            return u.inv(tid, "duplicate_path")
        slist = []
        for item in sig:
            if not isinstance(item, str) or len(item) < 1 or len(item) > 240:
                return u.inv(tid, "bad_type")
            slist.append(item)
        if len(set(slist)) != len(slist):
            return u.inv(tid, "duplicate_path")
        if len(flist) != len(alist) or set(flist) != set(alist):
            return u.inv(tid, "bijection_mismatch")
        if len(slist) != len(alist) or set(slist) != {x + ".sig" for x in alist}:
            return u.inv(tid, "sig_mismatch")
        return {"task_id": tid, "status": "valid", "file_count": len(alist), "sig_count": len(slist)}

    def fn_check_renovate(tid, d, u):
        req = ("automerge", "package_rules", "schedule")
        allowed = {"automerge", "package_rules", "schedule"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        top_am = d["automerge"]
        if not isinstance(top_am, bool):
            return u.inv(tid, "bad_type")
        rules = d["package_rules"]
        if not isinstance(rules, list) or len(rules) < 1 or len(rules) > 50:
            return u.inv(tid, "bad_type")
        ok_types = {"minor", "patch", "pin", "digest", "major"}
        safe_types = {"minor", "patch", "pin", "digest"}
        ok_keys = {"match_update_types", "match_managers", "match_package_names", "automerge"}
        for rule in rules:
            if not isinstance(rule, dict):
                return u.inv(tid, "bad_rule")
            for key in rule.keys():
                if not isinstance(key, str) or key not in ok_keys:
                    return u.inv(tid, "bad_rule")
            if "match_update_types" not in rule:
                return u.inv(tid, "bad_rule")
            vals = rule["match_update_types"]
            if not isinstance(vals, list) or len(vals) < 1 or len(vals) > 20:
                return u.inv(tid, "bad_rule")
            seen_types = []
            for v in vals:
                if not isinstance(v, str) or v not in ok_types:
                    return u.inv(tid, "bad_rule")
                seen_types.append(v)
            for mk in ("match_managers", "match_package_names"):
                if mk in rule:
                    arr = rule[mk]
                    if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                        return u.inv(tid, "bad_rule")
                    for v in arr:
                        if not isinstance(v, str) or len(v) < 1 or len(v) > 100:
                            return u.inv(tid, "bad_rule")
            eff = rule.get("automerge", top_am)
            if not isinstance(eff, bool):
                return u.inv(tid, "bad_type")
            if eff:
                for v in seen_types:
                    if v not in safe_types:
                        return u.inv(tid, "unsafe_automerge")
        sched = d["schedule"]
        if not isinstance(sched, list) or len(sched) < 1 or len(sched) > 20:
            return u.inv(tid, "bad_schedule")
        for item in sched:
            if not isinstance(item, str) or len(item) < 1 or len(item) > 80:
                return u.inv(tid, "bad_schedule")
            toks = item.split()
            if len(toks) != 5:
                return u.inv(tid, "bad_schedule")
            for tok in toks:
                if tok == "" or any(ch not in "0123456789*,-/" for ch in tok):
                    return u.inv(tid, "bad_schedule")
        return {"task_id": tid, "status": "valid", "rule_count": len(rules), "schedule_count": len(sched)}

    def fn_check_restic(tid, d, u):
        req = ("as_of", "snapshots", "repo_size_bytes", "prev_size_bytes", "locks")
        allowed = {"as_of", "snapshots", "repo_size_bytes", "prev_size_bytes", "locks"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        if not isinstance(d["as_of"], str):
            return u.inv(tid, "bad_date")
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_date")
        snaps = d["snapshots"]
        if not isinstance(snaps, list) or len(snaps) > 100:
            return u.inv(tid, "bad_type")
        latest = {}
        for row in snaps:
            if not isinstance(row, dict) or set(row.keys()) != {"host", "date"}:
                return u.inv(tid, "bad_snapshot")
            host, day = row["host"], row["date"]
            if not isinstance(host, str) or len(host) < 1 or len(host) > 80 or not isinstance(day, str):
                return u.inv(tid, "bad_snapshot")
            dt = u.parse_date(day)
            if dt is None:
                return u.inv(tid, "bad_snapshot")
            if host not in latest or dt > latest[host]:
                latest[host] = dt
        repo = u.int_in(d["repo_size_bytes"], 0, 10**15)
        if repo is None:
            return u.inv(tid, "bad_int")
        prev = u.int_in(d["prev_size_bytes"], 0, 10**15)
        if prev is None:
            return u.inv(tid, "bad_int")
        locks = d["locks"]
        if not isinstance(locks, list) or len(locks) > 100:
            return u.inv(tid, "bad_type")
        for entry in locks:
            if not isinstance(entry, dict) or "stale" not in entry or not isinstance(entry["stale"], bool):
                return u.inv(tid, "bad_lock")
            if entry["stale"]:
                return u.inv(tid, "stale_lock")
        for host in latest:
            if (as_of - latest[host]).days > 2:
                return u.inv(tid, "stale_host")
        return {"task_id": tid, "status": "valid", "snapshot_count": len(snaps), "host_count": len(latest), "growth_delta": repo - prev}

    def fn_check_syslog(tid, d, u):
        import re
        req = ("engine", "config")
        allowed = {"engine", "config"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        engine = d["engine"]
        if not isinstance(engine, str) or engine not in ("rsyslog", "syslog-ng"):
            return u.inv(tid, "bad_engine")
        cfg = d["config"]
        if not isinstance(cfg, str) or len(cfg) < 1 or len(cfg) > 4000:
            return u.inv(tid, "bad_config")
        depth = 0
        for ch in cfg:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth < 0:
                    return u.inv(tid, "unbalanced_braces")
        if depth != 0:
            return u.inv(tid, "unbalanced_braces")
        low = cfg.lower()
        if "gtls" not in low and "ossl" not in low and "tls(" not in low:
            return u.inv(tid, "no_tls")
        if "queue" not in low or "disk" not in low:
            return u.inv(tid, "no_disk_queue")
        m = re.search(r'queue\.size\s*=\s*"?(\d+)"?', cfg, re.IGNORECASE)
        if not m:
            return u.inv(tid, "bad_queue")
        qs = int(m.group(1))
        if qs < 1 or qs > 100000:
            return u.inv(tid, "queue_unbounded")
        mx = re.search(r'queue\.disk\.maxsize\s*=\s*"?(\d+)([kmg])?"?', cfg, re.IGNORECASE)
        if not mx or int(mx.group(1)) < 1:
            return u.inv(tid, "queue_unbounded")
        return {"task_id": tid, "status": "valid", "queue_size": qs}

    def fn_check_runbook(tid, d, u):
        import re
        req = ("markdown",)
        allowed = {"markdown"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        md = d["markdown"]
        if not isinstance(md, str) or len(md) < 1 or len(md) > 10000:
            return u.inv(tid, "bad_markdown")
        blocks, cur = [], []
        in_block = False
        capture = False
        for line in md.splitlines():
            s = line.strip()
            if s.startswith("```"):
                if not in_block:
                    in_block = True
                    info = s[3:].strip().lower()
                    first = info.split()[0] if info else ""
                    capture = first in ("bash", "sh", "shell", "zsh")
                else:
                    in_block = False
                    if capture:
                        blocks.append("\n".join(cur))
                    cur, capture = [], False
                continue
            if in_block and capture:
                cur.append(line)
        if in_block:
            return u.inv(tid, "unclosed_block")
        if len(blocks) < 1:
            return u.inv(tid, "no_bash")
        low = md.lower()
        dry = ("dry-run" in low) or ("dry_run" in low) or ("dry run" in low)
        for b in blocks:
            for line in b.splitlines():
                tmp = re.sub(r'"[^"]*"', '""', line)
                tmp = re.sub(r"'[^']*'", "''", tmp)
                lc = tmp.lower()
                danger = bool(re.search(r'\brm\s+-[a-z]*r[a-z]*f', lc) or re.search(r'\brm\s+-[a-z]*f[a-z]*r', lc))
                danger = danger or bool(re.search(r'\bkubectl\s+delete\b', lc))
                danger = danger or bool(re.search(r'\bdrop\s+table\b', lc))
                danger = danger or bool(re.search(r'\$(?:\{[A-Za-z_][A-Za-z0-9_]*\}|[A-Za-z_][A-Za-z0-9_]*)', tmp))
                if danger and not dry:
                    return u.inv(tid, "unsafe_command")
        return {"task_id": tid, "status": "valid", "block_count": len(blocks), "dry_run": dry}

    CHECK_FNS = {
        "sec-release-checksum-verify": fn_check_checksum,
        "sec-renovate-json-validate": fn_check_renovate,
        "sec-restic-repo-stats-audit": fn_check_restic,
        "sec-rsyslog-syslogng-lint": fn_check_syslog,
        "sec-runbook-command-lint": fn_check_runbook,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_thanos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = []
        for key in ("raw_days", "ds5m_days", "ds1h_days", "block_hours"):
            if key not in d:
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        raw = u.int_in(d.get("raw_days"), 1, 3650)
        ds5 = u.int_in(d.get("ds5m_days"), 1, 3650)
        ds1 = u.int_in(d.get("ds1h_days"), 1, 3650)
        blk = u.int_in(d.get("block_hours"), 1, 240)
        if None in (raw, ds5, ds1, blk):
            return u.inv(tid, "bad_int")
        if raw > ds5 or ds5 > ds1:
            return u.inv(tid, "retention_order")
        if blk < 2 or blk > 24:
            return u.inv(tid, "block_bounds")
        return {"task_id": tid, "status": "valid", "raw_days": raw,
                "ds5m_days": ds5, "ds1h_days": ds1, "block_hours": blk}

    def fn_check_traefik(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = []
        if "route" not in d:
            absent.append("route")
        if "logs" not in d:
            absent.append("logs")
        if absent:
            return u.need(tid, absent)
        route = u.str_id(d.get("route"), cap=80)
        if route is None:
            return u.inv(tid, "bad_route")
        logs = d.get("logs")
        if not isinstance(logs, list):
            return u.inv(tid, "bad_logs")
        n = len(logs)
        if n < 1 or n > 1000:
            return u.inv(tid, "bad_logs")
        durations = []
        five = 0
        err_counts = {}
        for row in logs:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_logs")
            if not ("ms" in row and "st" in row and "ec" in row):
                return u.inv(tid, "bad_logs")
            ms = u.int_in(row.get("ms"), 0, 3600000)
            st = u.int_in(row.get("st"), 100, 599)
            ec = row.get("ec")
            if ms is None or st is None:
                return u.inv(tid, "bad_logs")
            if not isinstance(ec, str) or len(ec) < 1 or len(ec) > 40:
                return u.inv(tid, "bad_logs")
            for ch in ec:
                if ord(ch) < 33 or ord(ch) > 126:
                    return u.inv(tid, "bad_logs")
            durations.append(ms)
            if st >= 500:
                five += 1
                err_counts[ec] = err_counts.get(ec, 0) + 1
        ordered = sorted(durations)

        def rank(k):
            idx = (k * n + 99) // 100 - 1
            if idx < 0:
                idx = 0
            if idx >= n:
                idx = n - 1
            return ordered[idx]

        top_err = "none"
        top_cnt = 0
        if err_counts:
            ranked = sorted(err_counts.items(), key=lambda kv: (-kv[1], kv[0]))
            top_err = ranked[0][0]
            top_cnt = ranked[0][1]
        return {"task_id": tid, "status": "valid", "route": route, "count": n,
                "p50_ms": rank(50), "p95_ms": rank(95), "p99_ms": rank(99),
                "five_xx_pct": u.div_he(five * 100, n), "top_error": top_err,
                "top_error_count": top_cnt}

    def fn_check_vector(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = []
        if "pipeline" not in d:
            absent.append("pipeline")
        if "components" not in d:
            absent.append("components")
        if absent:
            return u.need(tid, absent)
        pipeline = u.str_id(d.get("pipeline"), cap=80)
        if pipeline is None:
            return u.inv(tid, "bad_pipeline")
        comps = d.get("components")
        if not isinstance(comps, list) or len(comps) < 1 or len(comps) > 100:
            return u.inv(tid, "bad_components")
        kind_of = {}
        deps_of = {}
        for comp in comps:
            if not isinstance(comp, dict):
                return u.inv(tid, "bad_components")
            if "name" not in comp or "kind" not in comp or "inputs" not in comp:
                return u.inv(tid, "bad_components")
            name = u.str_id(comp.get("name"), cap=80)
            kind = comp.get("kind")
            ins = comp.get("inputs")
            if name is None:
                return u.inv(tid, "bad_components")
            if kind not in ("source", "transform", "sink"):
                return u.inv(tid, "bad_kind")
            if not isinstance(ins, list):
                return u.inv(tid, "bad_components")
            if name in kind_of:
                return u.inv(tid, "dup_name")
            clean = []
            for x in ins:
                y = u.str_id(x, cap=80)
                if y is None:
                    return u.inv(tid, "bad_components")
                clean.append(y)
            if kind == "source" and len(clean) != 0:
                return u.inv(tid, "bad_source")
            kind_of[name] = kind
            deps_of[name] = clean
        all_names = list(kind_of.keys())
        for name in all_names:
            for dep in deps_of[name]:
                if dep not in kind_of:
                    return u.inv(tid, "bad_ref")
        indeg = {}
        out_map = {}
        for name in all_names:
            indeg[name] = 0
            out_map[name] = []
        for name in all_names:
            for dep in deps_of[name]:
                indeg[name] += 1
                out_map[dep].append(name)
        order = []
        left = set(all_names)
        while left:
            chosen = None
            for name in left:
                if indeg[name] == 0 and (chosen is None or name < chosen):
                    chosen = name
            if chosen is None:
                return u.inv(tid, "cycle")
            order.append(chosen)
            left.remove(chosen)
            for nxt in out_map[chosen]:
                indeg[nxt] -= 1
        sinks = []
        for name in all_names:
            if kind_of[name] != "sink":
                continue
            sinks.append(name)
            if len(deps_of[name]) == 0:
                return u.inv(tid, "dangling_sink")
            visited = set()
            todo = list(deps_of[name])
            ok = False
            while todo:
                cur = todo.pop()
                if cur in visited:
                    continue
                visited.add(cur)
                if kind_of[cur] == "source":
                    ok = True
                    break
                for nxt in deps_of[cur]:
                    if nxt not in visited:
                        todo.append(nxt)
            if not ok:
                return u.inv(tid, "dangling_sink")
        if not sinks:
            return u.inv(tid, "no_sink")
        sinks.sort()
        return {"task_id": tid, "status": "valid", "pipeline": pipeline,
                "component_count": len(all_names), "sink_count": len(sinks),
                "order": order, "sinks": sinks}

    def fn_check_velero(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("name", "cron", "ttl", "bsl", "bsls", "inc", "exc")
        absent = []
        for key in needed:
            if key not in d:
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        name = u.str_id(d.get("name"), cap=80)
        if name is None:
            return u.inv(tid, "bad_name")
        cron = d.get("cron")

        def field_ok(part, lo, hi, names):
            if not isinstance(part, str) or not part or len(part) > 80:
                return False

            def val_ok(tok):
                if not tok or len(tok) > 12:
                    return False
                if tok.isdigit():
                    for ch in tok:
                        if ch < "0" or ch > "9":
                            return False
                    v = int(tok)
                    return lo <= v <= hi
                if names is not None:
                    low = tok.lower()
                    if low in names:
                        v = names[low]
                        return lo <= v <= hi
                return False

            for item in part.split(","):
                if not item or len(item) > 40:
                    return False
                base = item
                if "/" in item:
                    if item.count("/") != 1:
                        return False
                    base, stxt = item.split("/")
                    if not stxt or not stxt.isdigit():
                        return False
                    for ch in stxt:
                        if ch < "0" or ch > "9":
                            return False
                    step = int(stxt)
                    if step < 1 or step > hi:
                        return False
                if not base:
                    return False
                if base == "*":
                    pass
                elif "-" in base:
                    if base.count("-") != 1:
                        return False
                    a, b = base.split("-")
                    if not val_ok(a) or not val_ok(b):
                        return False
                    low = int(a) if a.isdigit() else names[a.lower()]
                    high = int(b) if b.isdigit() else names[b.lower()]
                    if low > high:
                        return False
                else:
                    if not val_ok(base):
                        return False
            return True

        months = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
                  "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
        dows = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
        cron_ok = False
        if isinstance(cron, str) and len(cron) <= 120:
            parts = cron.split()
            if len(parts) == 5:
                cron_ok = (field_ok(parts[0], 0, 59, None)
                           and field_ok(parts[1], 0, 23, None)
                           and field_ok(parts[2], 1, 31, None)
                           and field_ok(parts[3], 1, 12, months)
                           and field_ok(parts[4], 0, 7, dows))
        if not cron_ok:
            return u.inv(tid, "bad_cron")
        ttl = d.get("ttl")
        ttl_hours = None
        if isinstance(ttl, str) and len(ttl) >= 2 and len(ttl) <= 12:
            unit = ttl[-1]
            numtxt = ttl[:-1]
            digits_ok = len(numtxt) >= 1 and len(numtxt) <= 6
            if digits_ok:
                for ch in numtxt:
                    if ch < "0" or ch > "9":
                        digits_ok = False
                        break
            if digits_ok and unit in ("h", "d", "w"):
                val = int(numtxt)
                if unit == "h":
                    ttl_hours = val
                elif unit == "d":
                    ttl_hours = val * 24
                else:
                    ttl_hours = val * 168
        if ttl_hours is None:
            return u.inv(tid, "bad_ttl")
        if ttl_hours < 24:
            return u.inv(tid, "ttl_short")
        bsl = u.str_id(d.get("bsl"), cap=80)
        if bsl is None:
            return u.inv(tid, "bad_bsl")
        bsls = d.get("bsls")
        if not isinstance(bsls, list) or len(bsls) < 1 or len(bsls) > 100:
            return u.inv(tid, "bad_bsl")
        bsl_set = set()
        for x in bsls:
            y = u.str_id(x, cap=80)
            if y is None or y in bsl_set:
                return u.inv(tid, "bad_bsl")
            bsl_set.add(y)
        if bsl not in bsl_set:
            return u.inv(tid, "bad_bsl")

        def clean_ns(raw):
            if not isinstance(raw, list) or len(raw) > 100:
                return None
            out = []
            seen = set()
            for x in raw:
                y = u.str_id(x, cap=80)
                if y is None or y in seen:
                    return None
                seen.add(y)
                out.append(y)
            return out

        inc = clean_ns(d.get("inc"))
        if inc is None:
            return u.inv(tid, "bad_ns")
        exc = clean_ns(d.get("exc"))
        if exc is None:
            return u.inv(tid, "bad_ns")
        inc_set = set(inc)
        for x in exc:
            if x in inc_set:
                return u.inv(tid, "ns_conflict")
        return {"task_id": tid, "status": "valid", "name": name,
                "ttl_hours": ttl_hours, "bsl": bsl, "bsl_count": len(bsl_set),
                "included_count": len(inc), "excluded_count": len(exc)}

    def fn_check_zfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = []
        for key in ("pool", "ashift", "vdev_type", "disks"):
            if key not in d:
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        pool = u.str_id(d.get("pool"), cap=80)
        if pool is None:
            return u.inv(tid, "bad_pool")
        ashift = u.int_in(d.get("ashift"), 1, 16)
        if ashift is None or ashift != 12:
            return u.inv(tid, "bad_ashift")
        vtype = d.get("vdev_type")
        if vtype not in ("mirror", "raidz2"):
            return u.inv(tid, "bad_vdev")
        disks = d.get("disks")
        if not isinstance(disks, list) or len(disks) < 1 or len(disks) > 100:
            return u.inv(tid, "bad_disks")
        seen_paths = set()
        by_size = {}
        for item in disks:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_disks")
            if "path" not in item or "gb" not in item:
                return u.inv(tid, "bad_disks")
            path = item.get("path")
            if not isinstance(path, str) or len(path) < 17 or len(path) > 200:
                return u.inv(tid, "bad_path")
            if not path.startswith("/dev/disk/by-id/") or "/dev/sd" in path:
                return u.inv(tid, "bad_path")
            for ch in path:
                if ch.isspace() or ord(ch) < 33 or ord(ch) > 126:
                    return u.inv(tid, "bad_path")
            if path in seen_paths:
                return u.inv(tid, "dup_disk")
            gb = u.int_in(item.get("gb"), 1, 1000000)
            if gb is None:
                return u.inv(tid, "bad_disks")
            seen_paths.add(path)
            by_size.setdefault(gb, []).append(path)
        width = 2 if vtype == "mirror" else 4
        layout = []
        for gb in sorted(by_size.keys(), reverse=True):
            arr = sorted(by_size[gb])
            if len(arr) < width or len(arr) % width != 0:
                return u.inv(tid, "unbalanced")
            pos = 0
            while pos < len(arr):
                layout.append({"type": vtype, "gb": gb,
                               "disks": arr[pos:pos + width]})
                pos += width
        return {"task_id": tid, "status": "valid", "pool": pool,
                "ashift": ashift, "vdev_type": vtype, "vdev_count": len(layout),
                "disk_count": len(seen_paths), "layout": layout}

    T_TH = "sec-thanos-ruler-retention"

    T_TR = "sec-traefik-accesslog-p99"

    T_VE = "sec-vector-toml-pipeline"

    T_VL = "sec-velero-backup-schedule"

    T_ZF = "sec-zfs-pool-vdev-plan"

    CHECK_FNS = {
        T_TH: fn_check_thanos,
        T_TR: fn_check_traefik,
        T_VE: fn_check_vector,
        T_VL: fn_check_velero,
        T_ZF: fn_check_zfs,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Release SHA256SUMS + binary file list to completeness check": "sec-release-checksum-verify",
  "renovate.json to automerge guardrails & cron schedule lint": "sec-renovate-json-validate",
  "restic snapshots & stats JSON to stale-host & size audit": "sec-restic-repo-stats-audit",
  "rsyslog / syslog-ng config to TLS forwarding & disk-queue lint": "sec-rsyslog-syslogng-lint",
  "SRE runbook Markdown bash blocks to destructive-command audit": "sec-runbook-command-lint",
  "Thanos/Mimir compaction YAML to downsampling retention audit": "sec-thanos-ruler-retention",
  "Traefik / Caddy JSON access logs to per-route p99 & 5xx card": "sec-traefik-accesslog-p99",
  "Vector vector.toml to acyclic DAG & sink connectivity audit": "sec-vector-toml-pipeline",
  "Velero Schedule & BackupStorageLocation YAML to TTL & cron lint": "sec-velero-backup-schedule",
  "Disk inventory (/dev/disk/by-id) to balanced ZFS vdev layout": "sec-zfs-pool-vdev-plan",
  "String-concatenated SQL templates converted to bound $1/? parameters": "std-sql-injection-param-rewrite",
  "Nested JSON array column to normalized child rows via json_each/UNNEST": "std-sql-json-extract-unnest",
  "Spatial lat/lon bounding-box & Haversine top-K nearest-store SQL": "std-sql-lat-lon-bounding-filter",
  "Numeric groups to exact SQL PERCENTILE_CONT median & p95 query": "std-sql-median-percentile-cont",
  "MySQL queries (backticks/IFNULL/DATE_FORMAT) ported to PostgreSQL": "std-sql-mysql-to-postgres-port",
  "Delimited tag column to trimmed lowercased distinct bridge-table SQL": "std-sql-regex-split-normalize",
  "Sparse daily metrics to gap-safe RANGE BETWEEN 6 DAYS rolling SQL": "std-sql-rolling-7d-range-frame",
  "Unordered account ledger to tie-broken running balance & overdraft SQL": "std-sql-running-balance-ledger",
  "Non-sargable WHERE YEAR(dt)/SUBSTR() predicates to range bounds": "std-sql-sargable-predicate-fix",
  "Dimension delta feed to SCD Type 2 effective-date SQL MERGE query": "std-sql-scd-type2-merge"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
