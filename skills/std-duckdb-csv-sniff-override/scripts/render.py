#!/usr/bin/env python3
"""Deterministic renderer for std-duckdb-csv-sniff-override."""
from __future__ import annotations
from datetime import date
import json
import re
from typing import Any

_SQL_ID_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")

def _sql_id(v: Any) -> str | None:
    if type(v) is not str or _SQL_ID_RE.fullmatch(v) is None:
        return None
    return v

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
import sys

KEY_TO_TASK = {
  "std-duckdb-csv-sniff-override": "std-duckdb-csv-sniff-override",
  "std-duckdb-iceberg-delta-query": "std-duckdb-iceberg-delta-query",
  "std-entity-blocking-key-gen": "std-entity-blocking-key-gen",
  "std-entity-survivorship-rules": "std-entity-survivorship-rules",
  "std-entity-transitive-closure": "std-entity-transitive-closure",
  "std-soda-checks-yaml-gen": "std-soda-checks-yaml-gen",
  "std-spark-sql-skew-join-rewrite": "std-spark-sql-skew-join-rewrite",
  "std-spearman-pearson-corr-matrix": "std-spearman-pearson-corr-matrix",
  "std-sql-asof-point-in-time-join": "std-sql-asof-point-in-time-join",
  "std-sql-batch-chunk-delete-sql": "std-sql-batch-chunk-delete-sql"
}
REQ_FIELDS = {
  "std-duckdb-csv-sniff-override": [
    "columns"
  ],
  "std-duckdb-iceberg-delta-query": [
    "path",
    "filters"
  ],
  "std-entity-blocking-key-gen": [
    "records"
  ],
  "std-entity-survivorship-rules": [
    "records",
    "rules"
  ],
  "std-entity-transitive-closure": [
    "records",
    "pairs"
  ],
  "std-soda-checks-yaml-gen": [
    "table",
    "min_rows",
    "max_rows",
    "key_col",
    "ts_col",
    "max_age_hours",
    "columns"
  ],
  "std-spark-sql-skew-join-rewrite": [
    "left_table",
    "right_table",
    "join_key",
    "salt_col",
    "buckets",
    "hot_keys"
  ],
  "std-spearman-pearson-corr-matrix": [
    "columns",
    "data_json"
  ],
  "std-sql-asof-point-in-time-join": [
    "trades_table",
    "quotes_table",
    "symbol_col",
    "trade_ts_col",
    "quote_ts_col"
  ],
  "std-sql-batch-chunk-delete-sql": [
    "table",
    "id_col",
    "ts_col",
    "cutoff",
    "min_id",
    "max_id",
    "chunk_size"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-duckdb-csv-sniff-override": [
    "columns",
    "path",
    "rows",
    "rows_csv"
  ],
  "std-duckdb-iceberg-delta-query": [
    "filters",
    "partition_col",
    "path"
  ],
  "std-entity-blocking-key-gen": [
    "records"
  ],
  "std-entity-survivorship-rules": [
    "records",
    "rules"
  ],
  "std-entity-transitive-closure": [
    "pairs",
    "records"
  ],
  "std-soda-checks-yaml-gen": [
    "columns",
    "key_col",
    "max_age_hours",
    "max_rows",
    "min_rows",
    "table",
    "ts_col"
  ],
  "std-spark-sql-skew-join-rewrite": [
    "buckets",
    "hot_keys",
    "join_key",
    "left_table",
    "right_table",
    "salt_col"
  ],
  "std-spearman-pearson-corr-matrix": [
    "columns",
    "data_csv",
    "data_json"
  ],
  "std-sql-asof-point-in-time-join": [
    "quote_ts_col",
    "quotes_table",
    "symbol_col",
    "trade_ts_col",
    "trades_table"
  ],
  "std-sql-batch-chunk-delete-sql": [
    "chunk_size",
    "cutoff",
    "id_col",
    "max_id",
    "min_id",
    "table",
    "ts_col"
  ]
}.items()}
CSV_MODES = {
  "std-duckdb-csv-sniff-override": [
    "rows",
    "rows_csv"
  ],
  "std-spearman-pearson-corr-matrix": [
    "data_json",
    "data_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    sql_id = staticmethod(_sql_id)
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

    def fn_render_csv(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("columns") is None:
            return u.need(tid, ["columns"])
        cols = d.get("columns")
        if not isinstance(cols, list) or not (1 <= len(cols) <= 40):
            return u.inv(tid, "bad_columns")
        for c in cols:
            if not isinstance(c, str) or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", c) is None:
                return u.inv(tid, "bad_columns")
        if len(set(cols)) != len(cols):
            return u.inv(tid, "bad_columns")
        if d.get("rows_csv") is None and d.get("rows") is None:
            return u.need(tid, ["rows"])
        raw = d.get("rows_csv")
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_rows")
            rows = u.parse_csv(raw, tuple(cols), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            rows = d.get("rows")
        if not isinstance(rows, list) or len(rows) > 50:
            return u.inv(tid, "bad_rows")
        norm = []
        for r in rows:
            if not isinstance(r, list) or len(r) != len(cols) or any(not isinstance(x, str) for x in r):
                return u.inv(tid, "bad_rows")
            norm.append(list(r))
        path = d.get("path")
        if path is None:
            path = "data.csv"
        if not isinstance(path, str) or not (1 <= len(path) <= 120) or "'" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
            return u.inv(tid, "bad_path")
        rx = re.compile(r"^-?(0|[1-9][0-9]{0,17})$")
        types = {}
        for j, c in enumerate(cols):
            vals = [r[j] for r in norm if r[j] != ""]
            if c == "id" or c.lower().endswith("_id"):
                t = "VARCHAR"
            elif vals and all(u.parse_date(v) is not None for v in vals):
                t = "DATE"
            elif vals and all(rx.fullmatch(v) is not None for v in vals):
                t = "BIGINT"
            else:
                t = "VARCHAR"
            types[c] = t
        cs = ", ".join("'" + c.replace("'", "''") + "': '" + types[c] + "'" for c in cols)
        sql = ("SELECT * FROM read_csv('" + path.replace("'", "''") + "', columns={" + cs
               + "}, dateformat='%Y-%m-%d', nullstr='', delim=',', quote='\"', header=true)")
        return {"task_id": tid, "status": "valid", "sql": sql, "types": types, "row_count": len(norm)}

    def fn_render_parquet(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("path", "filters") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        path = d.get("path")
        if not isinstance(path, str) or not (1 <= len(path) <= 200) or "'" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
            return u.inv(tid, "bad_path")
        fs = d.get("filters")
        if not isinstance(fs, list) or len(fs) > 30:
            return u.inv(tid, "bad_filter")
        ops = {"=", "!=", "<", "<=", ">", ">="}
        fcols, clauses = [], []
        for f in fs:
            if not isinstance(f, list) or len(f) != 3:
                return u.inv(tid, "bad_filter")
            col, op, val = f
            if not isinstance(col, str) or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", col) is None:
                return u.inv(tid, "bad_filter")
            if not isinstance(op, str) or op not in ops or isinstance(val, bool):
                return u.inv(tid, "bad_filter")
            if isinstance(val, int):
                if val < -1000000000 or val > 1000000000:
                    return u.inv(tid, "bad_filter")
                lit = str(val)
            elif isinstance(val, str):
                if len(val) > 80 or any(ord(ch) < 32 or ord(ch) == 127 for ch in val):
                    return u.inv(tid, "bad_filter")
                lit = "'" + val.replace("'", "''") + "'"
            else:
                return u.inv(tid, "bad_filter")
            fcols.append(col)
            clauses.append(col + " " + op + " " + lit)
        pcol = d.get("partition_col")
        if pcol is not None and (not isinstance(pcol, str)
                                 or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", pcol) is None):
            return u.inv(tid, "bad_partition")
        target = path if "*" in path else path.rstrip("/") + "/**/*.parquet"
        sql = "SELECT * FROM read_parquet('" + target.replace("'", "''") + "', hive_partitioning=true)"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        pruned = [c for c in fcols if pcol is not None and c == pcol]
        return {"task_id": tid, "status": "valid", "sql": sql, "partition_key": pcol,
                "filter_columns": fcols, "partition_pruned": pruned}

    def fn_render_blocking(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("records") is None:
            return u.need(tid, ["records"])
        recs = d.get("records")
        if not isinstance(recs, list) or not (1 <= len(recs) <= 50):
            return u.inv(tid, "bad_records")
        def sx(s):
            w = [c for c in s.upper() if "A" <= c <= "Z"]
            if not w:
                return ""
            mp = {"B": "1", "F": "1", "P": "1", "V": "1", "C": "2", "G": "2", "J": "2", "K": "2",
                  "Q": "2", "S": "2", "X": "2", "Z": "2", "D": "3", "T": "3", "L": "4", "M": "5",
                  "N": "5", "R": "6"}
            out, last = [], mp.get(w[0], "")
            for ch in w[1:]:
                if ch in "AEIOU":
                    last = ""
                elif ch not in "HWY":
                    cd = mp[ch]
                    if cd != last and len(out) < 3:
                        out.append(cd)
                    last = cd
            return (w[0] + "".join(out) + "000")[:4]
        def mp(s):
            w = "".join(c for c in s.upper() if "A" <= c <= "Z")
            if not w:
                return ""
            for a, b in (("PH", "F"), ("TH", "0"), ("GH", ""), ("CK", "K"), ("DG", "J"),
                         ("GN", "N"), ("KN", "N"), ("PN", "N"), ("WR", "R"), ("QU", "K")):
                w = w.replace(a, b)
            if not w:
                return ""
            w = w.replace("X", "KS").replace("Q", "K").replace("V", "F").replace("Z", "S").replace("C", "K")
            if not w:
                return ""
            out = []
            first = w[0] if w[0] in "AEIOU" else ""
            for c in w:
                if c in "AEIOU":
                    continue
                if not out or out[-1] != c:
                    out.append(c)
            return (first + "".join(out))[:4]
        suffix = {"st", "street", "rd", "road", "ave", "avenue", "blvd", "boulevard",
                  "ln", "lane", "dr", "drive", "ct", "court", "way", "pl", "place"}
        res = []
        for rec in recs:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_records")
            rid = rec.get("id")
            if not isinstance(rid, str) or u.str_id(rid, 80) is None:
                return u.inv(tid, "bad_records")
            vals = {}
            for k in ("name", "street", "zip", "email"):
                v = rec.get(k)
                if v is not None and (not isinstance(v, str) or len(v) > 200):
                    return u.inv(tid, "bad_records")
                vals[k] = v or ""
            keys = []
            if vals["name"].strip():
                keys.append("sx:" + sx(vals["name"]))
                keys.append("mp:" + mp(vals["name"]))
                tok = re.findall(r"[a-z0-9]+", vals["name"].lower())
                if tok:
                    keys.append("px:" + tok[0][:3])
            st = re.findall(r"[a-z0-9]+", vals["street"].lower())
            while st and st[-1] in suffix:
                st.pop()
            zd = re.sub(r"[^0-9]", "", vals["zip"])
            if st and len(zd) >= 3:
                keys.append("st:" + "".join(st) + ":" + zd[:3])
            if vals["email"] and "@" in vals["email"]:
                local, dom = vals["email"].split("@", 1)
                if local and dom:
                    keys.append("dt:" + dom.lower() + "#" + local.lower())
            keys = sorted(set(keys))
            res.append({"id": rid, "soundex": sx(vals["name"]), "metaphone": mp(vals["name"]), "keys": keys})
        return {"task_id": tid, "status": "valid", "results": res, "record_count": len(recs)}

    def fn_render_survivorship(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("records", "rules") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        rules = d.get("rules")
        allowed = {"source_priority", "most_recent_non_null", "longest", "array_union"}
        if not isinstance(rules, dict) or not (1 <= len(rules) <= 30):
            return u.inv(tid, "bad_rules")
        for attr, rv in rules.items():
            if (not isinstance(attr, str) or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", attr) is None
                    or not isinstance(rv, str) or rv not in allowed):
                return u.inv(tid, "bad_rules")
        recs = d.get("records")
        if not isinstance(recs, list) or not (1 <= len(recs) <= 50):
            return u.inv(tid, "bad_records")
        parsed = []
        for rec in recs:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_records")
            pr = u.int_in(rec.get("source_priority"), 0, 1000000)
            dt = u.parse_date(rec.get("updated"))
            if pr is None or dt is None:
                return u.inv(tid, "bad_records")
            parsed.append((pr, dt, rec))
        for attr in sorted(rules):
            rv = rules[attr]
            for pr, dt, rec in parsed:
                v = rec.get(attr)
                if rv == "array_union":
                    if v is None:
                        continue
                    if not isinstance(v, list) or len(v) > 100 or any(not isinstance(x, str) for x in v):
                        return u.inv(tid, "bad_value")
                elif v is not None and not isinstance(v, str):
                    return u.inv(tid, "bad_value")
        golden = {}
        for attr in sorted(rules):
            rv = rules[attr]
            if rv == "array_union":
                bag = []
                for pr, dt, rec in parsed:
                    for x in rec.get(attr) or []:
                        if x not in bag:
                            bag.append(x)
                golden[attr] = sorted(bag)
            else:
                best, bk = None, None
                for i, (pr, dt, rec) in enumerate(parsed):
                    v = rec.get(attr)
                    if v is None:
                        continue
                    if rv == "source_priority":
                        k = (pr, i)
                    elif rv == "most_recent_non_null":
                        k = (-dt.toordinal(), pr, i)
                    else:
                        k = (-len(v), pr, i)
                    if bk is None or k < bk:
                        bk, best = k, v
                golden[attr] = best
        return {"task_id": tid, "status": "valid", "golden": golden, "record_count": len(recs)}

    def fn_render_closure(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("records", "pairs") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        raw = d.get("records")
        if not isinstance(raw, list) or not (1 <= len(raw) <= 200):
            return u.inv(tid, "bad_records")
        ids = []
        for x in raw:
            if not isinstance(x, str) or u.str_id(x, 80) is None:
                return u.inv(tid, "bad_records")
            ids.append(x)
        id_set = set(ids)
        if len(id_set) != len(ids):
            return u.inv(tid, "bad_records")
        rawp = d.get("pairs")
        if not isinstance(rawp, list) or len(rawp) > 1000:
            return u.inv(tid, "bad_pairs")
        pairs = []
        for p in rawp:
            if not isinstance(p, list) or len(p) != 2:
                return u.inv(tid, "bad_pairs")
            a, b = p
            if not isinstance(a, str) or not isinstance(b, str):
                return u.inv(tid, "bad_pairs")
            if u.str_id(a, 80) is None or u.str_id(b, 80) is None:
                return u.inv(tid, "bad_pairs")
            if a not in id_set or b not in id_set:
                return u.inv(tid, "bad_pairs")
            pairs.append((a, b))
        parent = {x: x for x in ids}
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for a, b in pairs:
            ra, rb = find(a), find(b)
            if ra != rb:
                if ra < rb:
                    parent[rb] = ra
                else:
                    parent[ra] = rb
        groups, mapping = {}, {}
        for x in ids:
            groups.setdefault(find(x), []).append(x)
        clusters = []
        for k in sorted(groups):
            members = sorted(groups[k])
            clusters.append({"key": k, "members": members})
            for m in members:
                mapping[m] = k
        return {"task_id": tid, "status": "valid", "clusters": clusters, "mapping": mapping}

    RENDER_FNS = {
        "std-duckdb-csv-sniff-override": fn_render_csv,
        "std-duckdb-iceberg-delta-query": fn_render_parquet,
        "std-entity-blocking-key-gen": fn_render_blocking,
        "std-entity-survivorship-rules": fn_render_survivorship,
        "std-entity-transitive-closure": fn_render_closure,
    }
    return RENDER_FNS


def _init_b1():

    def render_soda(tid, d, u):
        req = ('table', 'min_rows', 'max_rows', 'key_col', 'ts_col', 'max_age_hours', 'columns')
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tbl = u.sql_id(d['table'])
        kcol = u.sql_id(d['key_col'])
        tcol = u.sql_id(d['ts_col'])
        if tbl is None or kcol is None or tcol is None:
            return u.inv(tid, 'bad_id')
        lo = u.int_in(d['min_rows'], 0, 10 ** 12)
        hi = u.int_in(d['max_rows'], 0, 10 ** 12)
        age = u.int_in(d['max_age_hours'], 1, 87600)
        if lo is None or hi is None or age is None or (lo > hi):
            return u.inv(tid, 'bad_num')
        cols = d['columns']
        if type(cols) is not list or not 1 <= len(cols) <= 32:
            return u.inv(tid, 'bad_cols')
        clean = []
        for c in cols:
            s = u.sql_id(c)
            if s is None:
                return u.inv(tid, 'bad_cols')
            clean.append(s)
        if len(set(clean)) != len(clean):
            return u.inv(tid, 'bad_cols')
        lines = [
            f'checks for {tbl}:',
            f'  - row_count between {lo} and {hi}',
            f'  - missing_count({kcol}) = 0',
            f'  - duplicate_count({kcol}) = 0',
            f'  - freshness({tcol}) <= {age}h',
            '  - schema:',
            '      fail:',
            '        when required column missing:',
        ]
        for s in clean:
            lines.append(f'          - {s}')
        lines.append('        when schema changes: any')
        return {'task_id': tid, 'status': 'valid', 'checks_yaml': '\n'.join(lines), 'check_count': 5}

    def render_skew(tid, d, u):
        req = ('left_table', 'right_table', 'join_key', 'salt_col', 'buckets', 'hot_keys')
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lt = u.sql_id(d['left_table'])
        rt = u.sql_id(d['right_table'])
        jk = u.sql_id(d['join_key'])
        sc = u.sql_id(d['salt_col'])
        if lt is None or rt is None or jk is None or (sc is None):
            return u.inv(tid, 'bad_id')
        b = u.int_in(d['buckets'], 2, 64)
        if b is None:
            return u.inv(tid, 'bad_num')
        raw = d['hot_keys']
        if type(raw) is not list or not 1 <= len(raw) <= 16:
            return u.inv(tid, 'bad_keys')
        keys = []
        for x in raw:
            k = u.str_id(x, 64)
            if k is None:
                return u.inv(tid, 'bad_keys')
            keys.append(k)
        if len(set(keys)) != len(keys):
            return u.inv(tid, 'bad_keys')
        quoted = ', '.join(("'" + k.replace('\\', '\\\\').replace("'", "''") + "'" for k in keys))
        sql = (
            f'WITH\n'
            f'  salt_buckets AS (\n'
            f'    SELECT explode(sequence(0, {b} - 1)) AS __salt\n'
            f'  ),\n'
            f'  left_cold AS (\n'
            f'    SELECT * FROM {lt} WHERE {jk} IS NOT NULL AND {jk} NOT IN ({quoted})\n'
            f'  ),\n'
            f'  right_cold AS (\n'
            f'    SELECT * FROM {rt} WHERE {jk} IS NOT NULL AND {jk} NOT IN ({quoted})\n'
            f'  ),\n'
            f'  left_hot AS (\n'
            f'    SELECT *, pmod(xxhash64(CAST({sc} AS STRING)), {b}) AS __salt\n'
            f'    FROM {lt}\n'
            f'    WHERE {jk} IS NOT NULL AND {jk} IN ({quoted})\n'
            f'  ),\n'
            f'  right_hot AS (\n'
            f'    SELECT r.*, s.__salt\n'
            f'    FROM {rt} r\n'
            f'    CROSS JOIN salt_buckets s\n'
            f'    WHERE r.{jk} IS NOT NULL AND r.{jk} IN ({quoted})\n'
            f'  )\n'
            f'SELECT l.*, r.*\n'
            f'FROM left_cold l\n'
            f'JOIN right_cold r ON l.{jk} = r.{jk}\n'
            f'UNION ALL\n'
            f'SELECT * EXCEPT (l.__salt, r.__salt)\n'
            f'FROM left_hot l\n'
            f'JOIN right_hot r ON l.{jk} = r.{jk} AND l.__salt = r.__salt'
        )
        return {'task_id': tid, 'status': 'valid', 'buckets': b, 'sql': sql}

    def render_corr(tid, d, u):
        import math
        req = ('columns', 'data_json')
        miss = [k for k in req if k not in d or d[k] is None]
        if 'data_csv' in d and d['data_csv'] is not None:
            miss = [k for k in ('columns',) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cols = d['columns']
        if type(cols) is not list or not 2 <= len(cols) <= 6:
            return u.inv(tid, 'bad_cols')
        cnames = []
        for c in cols:
            s = u.str_id(c, 40)
            if s is None:
                return u.inv(tid, 'bad_cols')
            cnames.append(s)
        if len(set(cnames)) != len(cnames):
            return u.inv(tid, 'bad_cols')
        k = len(cnames)
        if 'data_csv' in d and d['data_csv'] is not None:
            parsed = u.parse_csv(d['data_csv'], tuple(cnames), max_rows=20)
            if parsed is None:
                return u.inv(tid, 'bad_csv')
            vals = []
            for r in parsed:
                row = []
                for cell in r:
                    v = u.csv_int(cell, -1000000, 1000000)
                    if v is None:
                        return u.inv(tid, 'bad_val')
                    row.append(v)
                vals.append(row)
            if len(vals) < 2:
                return u.inv(tid, 'bad_rows')
        else:
            raw = d['data_json']
            if type(raw) is not list or not 2 <= len(raw) <= 20:
                return u.inv(tid, 'bad_rows')
            vals = []
            for r in raw:
                if type(r) is not list or len(r) != k:
                    return u.inv(tid, 'bad_rows')
                row = []
                for x in r:
                    v = u.int_in(x, -1000000, 1000000)
                    if v is None:
                        return u.inv(tid, 'bad_val')
                    row.append(v)
                vals.append(row)
        n = len(vals)
        scale = 1000000

        def matrix(data):
            dstats = []
            for c in range(k):
                sx = sum((data[r][c] for r in range(n)))
                sxx = sum((data[r][c] * data[r][c] for r in range(n)))
                ss = n * sxx - sx * sx
                if ss == 0:
                    return None
                dstats.append((sx, ss))
            out = [[0] * k for _ in range(k)]
            for i in range(k):
                for j in range(k):
                    if i == j:
                        out[i][j] = scale
                        continue
                    si, vi = dstats[i]
                    sj, vj = dstats[j]
                    sxy = sum((data[r][i] * data[r][j] for r in range(n)))
                    num = n * sxy - si * sj
                    q = num * scale
                    val = math.isqrt(q * q // (vi * vj))
                    if val > scale:
                        val = scale
                    out[i][j] = -val if q < 0 else val
            return out
        ranked = [[0] * k for _ in range(n)]
        for c in range(k):
            order = sorted(range(n), key=lambda r: (vals[r][c], r))
            pos = 0
            while pos < n:
                end = pos + 1
                v0 = vals[order[pos]][c]
                while end < n and vals[order[end]][c] == v0:
                    end += 1
                rr = pos + end + 1
                for z in range(pos, end):
                    ranked[order[z]][c] = rr
                pos = end
        pmat = matrix(vals)
        smat = matrix(ranked)
        if pmat is None or smat is None:
            return u.inv(tid, 'zero_var')
        return {'task_id': tid, 'status': 'valid', 'columns': cnames, 'n_rows': n, 'scale': scale, 'pearson': pmat, 'spearman': smat}

    def render_asof(tid, d, u):
        req = ('trades_table', 'quotes_table', 'symbol_col', 'trade_ts_col', 'quote_ts_col')
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tt = u.sql_id(d['trades_table'])
        qt = u.sql_id(d['quotes_table'])
        sc = u.sql_id(d['symbol_col'])
        tts = u.sql_id(d['trade_ts_col'])
        qts = u.sql_id(d['quote_ts_col'])
        if tt is None or qt is None or sc is None or (tts is None) or (qts is None):
            return u.inv(tid, 'bad_id')
        asof_sql = f'SELECT t.*, q.*\nFROM {tt} t\nASOF LEFT JOIN {qt} q\n  ON t.{sc} = q.{sc}\n AND t.{tts} > q.{qts}'
        fallback = f'SELECT t.*, q.*\nFROM {tt} t\nLEFT JOIN {qt} q\n  ON q.{sc} = t.{sc}\n AND q.{qts} = (\n   SELECT MAX(q2.{qts}) FROM {qt} q2\n   WHERE q2.{sc} = t.{sc} AND q2.{qts} < t.{tts}\n )'
        return {'task_id': tid, 'status': 'valid', 'asof_sql': asof_sql, 'fallback_sql': fallback}

    def render_del(tid, d, u):
        req = ('table', 'id_col', 'ts_col', 'cutoff', 'min_id', 'max_id', 'chunk_size')
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tbl = u.sql_id(d['table'])
        icol = u.sql_id(d['id_col'])
        tcol = u.sql_id(d['ts_col'])
        if tbl is None or icol is None or tcol is None:
            return u.inv(tid, 'bad_id')
        day = u.parse_date(d['cutoff'])
        if day is None:
            return u.inv(tid, 'bad_date')
        lo = u.int_in(d['min_id'], 0, 10 ** 12)
        hi = u.int_in(d['max_id'], 0, 10 ** 12)
        size = u.int_in(d['chunk_size'], 1, 100000)
        if lo is None or hi is None or size is None or (lo > hi):
            return u.inv(tid, 'bad_num')
        if (hi - lo) // size + 1 > 200:
            return u.inv(tid, 'bad_range')
        ds = day.isoformat()
        batches = []
        cur = lo
        while cur <= hi:
            end = cur + size - 1
            if end > hi:
                end = hi
            batches.append(f"DELETE FROM {tbl} WHERE {icol} >= {cur} AND {icol} <= {end} AND {tcol} < '{ds}';")
            cur = end + 1
        return {'task_id': tid, 'status': 'valid', 'cutoff': ds, 'batch_count': len(batches), 'batches': batches}
    RENDER_FNS = {'std-soda-checks-yaml-gen': render_soda, 'std-spark-sql-skew-join-rewrite': render_skew, 'std-spearman-pearson-corr-matrix': render_corr, 'std-sql-asof-point-in-time-join': render_asof, 'std-sql-batch-chunk-delete-sql': render_del}
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
