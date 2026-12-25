#!/usr/bin/env python3
"""Clean-room independent verifier for std-dbt-snapshot-strategy-yaml."""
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
    if any(ord(c) < 32 or ord(c) == 127 or ord(c) in (0x85, 0x2028, 0x2029) for c in v):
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "std-dbt-snapshot-strategy-yaml": "std-dbt-snapshot-strategy-yaml",
  "std-pii-ip-subnet-anonymize": "std-pii-ip-subnet-anonymize",
  "std-pii-l-diversity-audit": "std-pii-l-diversity-audit",
  "std-polars-lazy-expr-plan": "std-polars-lazy-expr-plan",
  "std-portfolio-sharpe-sortino-mdd": "std-portfolio-sharpe-sortino-mdd",
  "std-protobuf-to-sql-ddl": "std-protobuf-to-sql-ddl",
  "std-queuing-erlang-c-mmk-calc": "std-queuing-erlang-c-mmk-calc",
  "std-roc-auc-pr-auc-trapz": "std-roc-auc-pr-auc-trapz",
  "std-sql-or-to-union-all-rewrite": "std-sql-or-to-union-all-rewrite",
  "std-sql-pivot-conditional-agg": "std-sql-pivot-conditional-agg",
  "std-sql-postgres-to-sqlite-port": "std-sql-postgres-to-sqlite-port",
  "std-sql-recursive-bom-explode": "std-sql-recursive-bom-explode",
  "std-sql-recursive-tree-rollup": "std-sql-recursive-tree-rollup",
  "std-survey-weight-rim-rake": "std-survey-weight-rim-rake",
  "std-thrift-idl-compat-audit": "std-thrift-idl-compat-audit",
  "std-time-series-dst-fold-resolve": "std-time-series-dst-fold-resolve",
  "std-trino-presto-sql-lint": "std-trino-presto-sql-lint",
  "std-weighted-percentile-rank": "std-weighted-percentile-rank",
  "std-wilson-binomial-ci-calc": "std-wilson-binomial-ci-calc",
  "std-xirr-npv-cashflow-solve": "std-xirr-npv-cashflow-solve"
}
REQ_FIELDS = {
  "std-dbt-snapshot-strategy-yaml": [
    "spec"
  ],
  "std-pii-ip-subnet-anonymize": [
    "ip_tot",
    "pfx_bits",
    "v4_cnt",
    "v6_cnt"
  ],
  "std-pii-l-diversity-audit": [
    "grp_tot",
    "min_k",
    "min_l",
    "fail_grp"
  ],
  "std-polars-lazy-expr-plan": [
    "op_tot",
    "push_cnt",
    "proj_ok",
    "col_drop"
  ],
  "std-portfolio-sharpe-sortino-mdd": [
    "ret_bps",
    "rf_bps",
    "vol_bps",
    "dd_bps"
  ],
  "std-protobuf-to-sql-ddl": [
    "proto_spec"
  ],
  "std-queuing-erlang-c-mmk-calc": [
    "arr_hr",
    "srv_hr",
    "agt_cnt",
    "cap_bps"
  ],
  "std-roc-auc-pr-auc-trapz": [
    "x0_bps",
    "x1_bps",
    "y0_bps",
    "y1_bps"
  ],
  "std-sql-or-to-union-all-rewrite": [
    "br_cnt",
    "idx_hit",
    "dup_ok",
    "cost_ms"
  ],
  "std-sql-pivot-conditional-agg": [
    "spec"
  ],
  "std-sql-postgres-to-sqlite-port": [
    "stmt_tot",
    "rew_ok",
    "unsup_cnt",
    "fk_on"
  ],
  "std-sql-recursive-bom-explode": [
    "root_part",
    "edges"
  ],
  "std-sql-recursive-tree-rollup": [
    "nodes"
  ],
  "std-survey-weight-rim-rake": [
    "cell_cnt",
    "w_min",
    "w_max",
    "iter_cnt"
  ],
  "std-thrift-idl-compat-audit": [
    "old_idl",
    "new_idl"
  ],
  "std-time-series-dst-fold-resolve": [
    "pt_tot",
    "amb_cnt",
    "gap_cnt",
    "res_ok"
  ],
  "std-trino-presto-sql-lint": [
    "partition_col",
    "sql_raw"
  ],
  "std-weighted-percentile-rank": [
    "w_below",
    "w_eq",
    "w_tot",
    "tgt_pct"
  ],
  "std-wilson-binomial-ci-calc": [
    "suc_cnt",
    "n_tot",
    "z_x100",
    "min_lb"
  ],
  "std-xirr-npv-cashflow-solve": [
    "cf_out",
    "cf_in",
    "yr_cnt",
    "hur_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-dbt-snapshot-strategy-yaml": [
    "spec"
  ],
  "std-pii-ip-subnet-anonymize": [
    "ip_tot",
    "pfx_bits",
    "v4_cnt",
    "v6_cnt"
  ],
  "std-pii-l-diversity-audit": [
    "fail_grp",
    "grp_tot",
    "min_k",
    "min_l"
  ],
  "std-polars-lazy-expr-plan": [
    "col_drop",
    "op_tot",
    "proj_ok",
    "push_cnt"
  ],
  "std-portfolio-sharpe-sortino-mdd": [
    "dd_bps",
    "ret_bps",
    "rf_bps",
    "vol_bps"
  ],
  "std-protobuf-to-sql-ddl": [
    "proto_spec"
  ],
  "std-queuing-erlang-c-mmk-calc": [
    "agt_cnt",
    "arr_hr",
    "cap_bps",
    "srv_hr"
  ],
  "std-roc-auc-pr-auc-trapz": [
    "x0_bps",
    "x1_bps",
    "y0_bps",
    "y1_bps"
  ],
  "std-sql-or-to-union-all-rewrite": [
    "br_cnt",
    "cost_ms",
    "dup_ok",
    "idx_hit"
  ],
  "std-sql-pivot-conditional-agg": [
    "spec"
  ],
  "std-sql-postgres-to-sqlite-port": [
    "fk_on",
    "rew_ok",
    "stmt_tot",
    "unsup_cnt"
  ],
  "std-sql-recursive-bom-explode": [
    "edges",
    "root_part"
  ],
  "std-sql-recursive-tree-rollup": [
    "nodes"
  ],
  "std-survey-weight-rim-rake": [
    "cell_cnt",
    "iter_cnt",
    "w_max",
    "w_min"
  ],
  "std-thrift-idl-compat-audit": [
    "new_idl",
    "old_idl"
  ],
  "std-time-series-dst-fold-resolve": [
    "amb_cnt",
    "gap_cnt",
    "pt_tot",
    "res_ok"
  ],
  "std-trino-presto-sql-lint": [
    "partition_col",
    "sql_raw"
  ],
  "std-weighted-percentile-rank": [
    "tgt_pct",
    "w_below",
    "w_eq",
    "w_tot"
  ],
  "std-wilson-binomial-ci-calc": [
    "min_lb",
    "n_tot",
    "suc_cnt",
    "z_x100"
  ],
  "std-xirr-npv-cashflow-solve": [
    "cf_in",
    "cf_out",
    "hur_bps",
    "yr_cnt"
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
    ROUTES = {
        "dbt_snap": "std-dbt-snapshot-strategy-yaml",
        "ip_anon": "std-pii-ip-subnet-anonymize",
        "pii_ldiv": "std-pii-l-diversity-audit",
        "pl_lazy": "std-polars-lazy-expr-plan",
        "pf_shrp": "std-portfolio-sharpe-sortino-mdd",
    }

    def fn_check_dbt_snap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for part in txt.split(";"):
            t = part.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            key = t[:eq].strip()
            if key in mp:
                return u.inv(tid, "bad_input")
            mp[key] = t[eq + 1:].strip()
        if set(mp.keys()) != {"name", "schema", "unique_key", "strategy", "updated_at", "check_cols", "hard_deletes"}:
            return u.inv(tid, "bad_input")
        for fld in ("name", "schema", "unique_key", "updated_at"):
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", mp[fld]):
                return u.inv(tid, "bad_input")
        cc_entries = [x.strip() for x in mp["check_cols"].split(",")]
        if not cc_entries or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", x) for x in cc_entries):
            return u.inv(tid, "bad_input")
        strat = mp["strategy"]
        hdel = mp["hard_deletes"]
        if strat not in ("timestamp", "check") or hdel not in ("invalidate", "ignore", "new_record"):
            return u.inv(tid, "bad_input")
        if strat == "timestamp" and mp["updated_at"] in ("", "none"):
            return u.inv(tid, "bad_input")
        if strat == "check" and mp["check_cols"] in ("", "none"):
            return u.inv(tid, "bad_input")
        out = [
            "snapshots:",
            "  - name: " + mp["name"],
            "    config:",
            "      target_schema: " + mp["schema"],
            "      unique_key: " + mp["unique_key"],
            "      strategy: " + strat,
            ("      updated_at: " + mp["updated_at"]) if strat == "timestamp" else ("      check_cols: [" + mp["check_cols"] + "]"),
            "      hard_deletes: " + hdel,
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "strategy": strat,
            "hard_del_on": hdel != "ignore",
            "yaml_lines": out,
            "snap_ok": True,
        }

    def fn_check_ip_anon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ip_tot"], 1, 1000000)
        p = u.int_in(d["pfx_bits"], 8, 64)
        a = u.int_in(d["v4_cnt"], 0, 1000000)
        b = u.int_in(d["v6_cnt"], 0, 1000000)
        if any(x is None for x in (t, p, a, b)) or (a + b) != t:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        pct = rhe(a * 100, t)
        s4 = (a == 0) or not (p > 24)
        s6 = (b == 0) or not (p > 48)
        return {
            "task_id": tid,
            "status": "valid",
            "v4_pct": pct,
            "anon_safe": s4 and s6,
        }

    def fn_check_pii_ldiv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["grp_tot"], 1, 100000)
        k = u.int_in(d["min_k"], 1, 1000)
        l = u.int_in(d["min_l"], 1, 100)
        f = u.int_in(d["fail_grp"], 0, 100000)
        if any(x is None for x in (g, k, l, f)) or f > g:
            return u.inv(tid, "bad_input")
        good = g - f
        return {
            "task_id": tid,
            "status": "valid",
            "pass_grps": good,
            "priv_pass": not (f >= 1) and not (k < 5) and (l > 1),
        }

    def fn_check_pl_lazy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["op_tot"], 1, 500)
        p = u.int_in(d["push_cnt"], 0, 500)
        j = u.int_in(d["proj_ok"], 0, 1)
        c = u.int_in(d["col_drop"], 0, 500)
        if any(x is None for x in (o, p, j, c)) or p > o:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        rate = rhe(p * 100, o)
        return {
            "task_id": tid,
            "status": "valid",
            "pushdown_pct": rate,
            "plan_opt": (j > 0) and (p > 0),
        }

    def fn_check_pf_shrp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ret_bps"], -9000, 20000)
        f = u.int_in(d["rf_bps"], 0, 2000)
        v = u.int_in(d["vol_bps"], 1, 20000)
        m = u.int_in(d["dd_bps"], 0, 10000)
        if any(x is None for x in (r, f, v, m)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        net = r - f
        sr = rhe(net * 100, v)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_bps": net,
            "sharpe_x100": sr,
            "mandate_ok": not (sr < 100) and not (m > 2000),
        }

    CHECK_FNS = {
        "std-dbt-snapshot-strategy-yaml": fn_check_dbt_snap,
        "std-pii-ip-subnet-anonymize": fn_check_ip_anon,
        "std-pii-l-diversity-audit": fn_check_pii_ldiv,
        "std-polars-lazy-expr-plan": fn_check_pl_lazy,
        "std-portfolio-sharpe-sortino-mdd": fn_check_pf_shrp,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "pb_ddl": "std-protobuf-to-sql-ddl",
        "mmk_q": "std-queuing-erlang-c-mmk-calc",
        "roc_trp": "std-roc-auc-pr-auc-trapz",
        "sql_uni": "std-sql-or-to-union-all-rewrite",
        "sql_piv": "std-sql-pivot-conditional-agg",
    }

    def fn_check_pb_ddl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["proto_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        sql_t = {
            "int64": "BIGINT", "int32": "INTEGER", "string": "TEXT",
            "bool": "BOOLEAN", "double": "DOUBLE PRECISION", "bytes": "BYTEA",
        }
        segs = [x.strip() for x in txt.split("|") if x.strip()]
        if len(segs) < 2 or segs[0][:8] != "message=":
            return u.inv(tid, "bad_input")
        tbl = segs[0][8:].strip().lower()
        if not tbl or not all(c.isalnum() or c == "_" for c in tbl):
            return u.inv(tid, "bad_input")
        defs = []
        pk = False
        for s in segs[1:]:
            w = s.split()
            if len(w) < 2 or len(w) > 3:
                return u.inv(tid, "bad_input")
            tp, nm = w[0], w[1]
            fl = w[2] if len(w) == 3 else ""
            if tp not in sql_t or not all(c.isalnum() or c == "_" for c in nm) or fl not in ("", "pk", "nn"):
                return u.inv(tid, "bad_input")
            col = nm + " " + sql_t[tp]
            if fl == "pk":
                col += " PRIMARY KEY"
                pk = True
            elif fl == "nn":
                col += " NOT NULL"
            defs.append(col)
        return {
            "task_id": tid,
            "status": "valid",
            "table_name": tbl,
            "col_count": len(defs),
            "has_pk": pk,
            "sql_ddl": "CREATE TABLE " + tbl + " (" + ", ".join(defs) + ");",
            "ddl_ready": pk,
        }

    def fn_check_mmk_q(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["arr_hr"], 1, 100000)
        s = u.int_in(d["srv_hr"], 1, 10000)
        g = u.int_in(d["agt_cnt"], 1, 1000)
        c = u.int_in(d["cap_bps"], 1000, 9900)
        if any(x is None for x in (a, s, g, c)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        tot = s * g
        u_bps = rhe(a * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_hr": tot,
            "util_bps": u_bps,
            "stable_q": (a < tot) and not (u_bps > c),
        }

    def fn_check_roc_trp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["x0_bps"], 0, 10000)
        b = u.int_in(d["x1_bps"], 0, 10000)
        c = u.int_in(d["y0_bps"], 0, 10000)
        e = u.int_in(d["y1_bps"], 0, 10000)
        if any(x is None for x in (a, b, c, e)) or b < a:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        w = b - a
        ar = rhe(w * (c + e), 20000)
        return {
            "task_id": tid,
            "status": "valid",
            "dx_bps": w,
            "trapz_bps": ar,
        }

    def fn_check_sql_uni(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["br_cnt"], 2, 50)
        i = u.int_in(d["idx_hit"], 0, 50)
        p = u.int_in(d["dup_ok"], 0, 1)
        c = u.int_in(d["cost_ms"], 1, 600000)
        if any(x is None for x in (b, i, p, c)) or i > b:
            return u.inv(tid, "bad_input")
        gaps = b - i
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed_br": gaps,
            "rewrite_safe": not (gaps >= 1) and (p > 0),
        }

    def fn_check_sql_piv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for part in txt.split(";"):
            p = part.strip()
            eq = p.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            mp[p[:eq].strip()] = p[eq + 1:].strip()
        if set(mp.keys()) != {"table", "grp", "piv", "val", "agg", "cats"}:
            return u.inv(tid, "bad_input")
        ag = mp["agg"].upper()
        if ag not in ("SUM", "COUNT"):
            return u.inv(tid, "bad_input")
        for k in ("table", "grp", "piv", "val"):
            if not mp[k] or not all(c.isalnum() or c == "_" for c in mp[k]):
                return u.inv(tid, "bad_input")
        cs = [x.strip() for x in mp["cats"].split(",") if x.strip()]
        if not cs or any(not all(c.isalnum() or c == "_" for c in x) for x in cs):
            return u.inv(tid, "bad_input")
        cols = ["COALESCE(" + ag + "(" + mp["val"] + ") FILTER (WHERE " + mp["piv"] + " = '" + x + "'), 0) AS " + x + "_val" for x in cs]
        q = "SELECT " + mp["grp"] + ", " + ", ".join(cols) + " FROM " + mp["table"] + " GROUP BY " + mp["grp"] + ";"
        return {
            "task_id": tid,
            "status": "valid",
            "pivot_col_count": len(cs),
            "sql_query": q,
            "pivot_safe": len(cs) < 65,
        }

    CHECK_FNS = {
        "std-protobuf-to-sql-ddl": fn_check_pb_ddl,
        "std-queuing-erlang-c-mmk-calc": fn_check_mmk_q,
        "std-roc-auc-pr-auc-trapz": fn_check_roc_trp,
        "std-sql-or-to-union-all-rewrite": fn_check_sql_uni,
        "std-sql-pivot-conditional-agg": fn_check_sql_piv,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pg_sqlt": "std-sql-postgres-to-sqlite-port",
        "bom_exp": "std-sql-recursive-bom-explode",
        "tre_rol": "std-sql-recursive-tree-rollup",
        "rim_rak": "std-survey-weight-rim-rake",
        "thrf_id": "std-thrift-idl-compat-audit",
    }

    def fn_check_pg_sqlt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stmt_tot"], 1, 5000)
        r = u.int_in(d["rew_ok"], 0, 5000)
        c = u.int_in(d["unsup_cnt"], 0, 5000)
        f = u.int_in(d["fk_on"], 0, 1)
        if any(x is None for x in (s, r, c, f)) or r + c > s:
            return u.inv(tid, "bad_input")
        rem = s - r
        return {
            "task_id": tid,
            "status": "valid",
            "unported_cnt": rem,
            "port_clean": not (rem >= 1) and not (c >= 1) and (f > 0),
        }

    def fn_check_bom_exp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        rt = u.str_id(d["root_part"], 40)
        txt = u.str_id(d["edges"], 220)
        if rt is None or txt is None or not re.fullmatch(r"[A-Za-z0-9_.-]+", rt):
            return u.inv(tid, "bad_input")
        g = {}
        for seg in txt.split("|"):
            t = seg.strip()
            gt = t.find(">")
            eq = t.find("=", gt + 1) if gt > 0 else -1
            if gt <= 0 or eq <= gt + 1:
                return u.inv(tid, "bad_input")
            p, c, q = t[:gt].strip(), t[gt + 1:eq].strip(), t[eq + 1:].strip()
            if not p or not c or not u.digits(q) or int(q) < 1:
                return u.inv(tid, "bad_input")
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", p) or not re.fullmatch(r"[A-Za-z0-9_.-]+", c):
                return u.inv(tid, "bad_input")
            g.setdefault(p, []).append((c, int(q)))
        if rt not in g:
            return u.inv(tid, "bad_input")
        totals = {}
        cyc = False
        md = 0
        stack = [(rt, 1, 0, (rt,))]
        while stack:
            nd, mul, dep, vis = stack.pop()
            if dep > md:
                md = dep
            if nd not in g:
                totals[nd] = totals.get(nd, 0) + mul
                continue
            for ch, q in g[nd]:
                if ch in vis:
                    cyc = True
                else:
                    stack.append((ch, mul * q, dep + 1, vis + (ch,)))
        l_out = [k + "=" + str(totals[k]) for k in sorted(totals)]
        cte = "WITH RECURSIVE bom AS (SELECT parent, child, qty, ARRAY[parent] AS path FROM bom_edges WHERE parent = '" + rt + "' UNION ALL SELECT e.parent, e.child, b.qty * e.qty, b.path || e.child FROM bom b JOIN bom_edges e ON b.child = e.parent WHERE NOT e.child = ANY(b.path)) SELECT child, SUM(qty) FROM bom GROUP BY child;"
        return {
            "task_id": tid,
            "status": "valid",
            "max_depth": md,
            "has_cycle": cyc,
            "leaf_net_qty": l_out,
            "sql_cte": cte,
            "bom_acyclic": not cyc,
        }

    def fn_check_tre_rol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["nodes"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        pmap = {}
        vmap = {}
        for seg in txt.split("|"):
            p = [x.strip() for x in seg.strip().split(",")]
            if len(p) != 3 or not p[0] or p[0] in pmap or not p[1] or not u.digits(p[2]):
                return u.inv(tid, "bad_input")
            pmap[p[0]] = p[1]
            vmap[p[0]] = int(p[2])
        if not pmap:
            return u.inv(tid, "bad_input")
        rts = [k for k in pmap if pmap[k] == "none"]
        orps = sorted(k for k in pmap if pmap[k] != "none" and pmap[k] not in pmap)
        kids = {k: [] for k in pmap}
        for k, par in pmap.items():
            if par in kids:
                kids[par].append(k)
        lvs = len([k for k in kids if len(kids[k]) == 0])
        seen = set()
        stk = [(r, 0) for r in rts]
        md = 0
        rsum = 0
        while stk:
            nd, dp = stk.pop()
            if nd in seen:
                continue
            seen.add(nd)
            if dp > md:
                md = dp
            rsum += vmap[nd]
            for ch in kids[nd]:
                stk.append((ch, dp + 1))
        cte = "WITH RECURSIVE tree AS (SELECT id, parent_id, val, 0 AS depth FROM nodes WHERE parent_id IS NULL UNION ALL SELECT n.id, n.parent_id, n.val, t.depth + 1 FROM nodes n JOIN tree t ON n.parent_id = t.id) SELECT MAX(depth), SUM(val) FROM tree;"
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(pmap),
            "leaf_count": lvs,
            "max_depth": md,
            "root_subtree_sum": rsum,
            "orphan_nodes": orps,
            "sql_cte": cte,
            "tree_clean": not orps and len(rts) > 0,
        }

    def fn_check_rim_rak(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cell_cnt"], 2, 1000)
        lo = u.int_in(d["w_min"], 1, 10000)
        hi = u.int_in(d["w_max"], 1, 100000)
        it = u.int_in(d["iter_cnt"], 1, 500)
        if any(x is None for x in (c, lo, hi, it)) or hi < lo:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        spread = rhe(hi * 100, lo)
        return {
            "task_id": tid,
            "status": "valid",
            "w_ratio_x100": spread,
            "converged_ok": not (spread > 500) and not (it > 50),
        }

    def fn_check_thrf_id(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o_s = u.str_id(d["old_idl"], 220)
        n_s = u.str_id(d["new_idl"], 220)
        if o_s is None or n_s is None:
            return u.inv(tid, "bad_input")

        def read_idl(txt):
            mp = {}
            for item in txt.split("|"):
                arr = [x.strip() for x in item.strip().split("/")]
                if len(arr) != 4 or not u.digits(arr[0]) or arr[1] not in ("req", "opt") or not arr[2] or not arr[3] or arr[0] in mp:
                    return None
                mp[arr[0]] = (arr[1], arr[2], arr[3])
            return mp if mp else None

        a = read_idl(o_s)
        b = read_idl(n_s)
        if a is None or b is None:
            return u.inv(tid, "bad_input")
        r_id = sorted(set(a) - set(b))
        t_id = sorted(k for k in a if k in b and a[k][1] != b[k][1])
        nr = sorted(k for k in b if k not in a and b[k][0] == "req")
        orr = sorted(k for k in a if k in b and a[k][0] == "opt" and b[k][0] == "req")
        tot = len(r_id) + len(t_id) + len(nr) + len(orr)
        return {
            "task_id": tid,
            "status": "valid",
            "removed_ids": r_id,
            "type_breaks": t_id,
            "new_required_ids": nr,
            "opt_to_req_ids": orr,
            "breaking_cnt": tot,
            "wire_compat": tot == 0,
        }

    CHECK_FNS = {
        "std-sql-postgres-to-sqlite-port": fn_check_pg_sqlt,
        "std-sql-recursive-bom-explode": fn_check_bom_exp,
        "std-sql-recursive-tree-rollup": fn_check_tre_rol,
        "std-survey-weight-rim-rake": fn_check_rim_rak,
        "std-thrift-idl-compat-audit": fn_check_thrf_id,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "ts_dst": "std-time-series-dst-fold-resolve",
        "trn_sql": "std-trino-presto-sql-lint",
        "w_pct": "std-weighted-percentile-rank",
        "wil_ci": "std-wilson-binomial-ci-calc",
        "xirr_cf": "std-xirr-npv-cashflow-solve",
    }

    def fn_check_ts_dst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pt_tot"], 1, 1000000)
        a = u.int_in(d["amb_cnt"], 0, 10000)
        g = u.int_in(d["gap_cnt"], 0, 10000)
        r = u.int_in(d["res_ok"], 0, 20000)
        if any(x is None for x in (p, a, g, r)) or a + g > p or r > a + g:
            return u.inv(tid, "bad_input")
        ev = a + g
        rem = ev - r
        return {
            "task_id": tid,
            "status": "valid",
            "dst_events": ev,
            "unresolved_cnt": rem,
            "dst_clean": not (rem >= 1),
        }

    def fn_check_trn_sql(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        pcol = u.str_id(d["partition_col"], 40)
        raw = u.str_id(d["sql_raw"], 220)
        if pcol is None or raw is None or not all(c.isalnum() or c == "_" for c in pcol):
            return u.inv(tid, "bad_input")
        norm = " ".join(raw.upper().split())
        if norm[:7] != "SELECT " or " FROM " not in norm:
            return u.inv(tid, "bad_input")
        f = []
        if "SELECT *" in norm:
            f.append("select_star")
        if "CROSS JOIN" in norm:
            f.append("cross_join")
        no_try = norm.replace("TRY_CAST(", "")
        if "CAST(" in no_try:
            f.append("unsafe_cast")
        wi = norm.find(" WHERE ")
        if wi < 0 or pcol.upper() not in norm[wi + 7:]:
            f.append("missing_partition")
        f.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lint_issues": len(f),
            "findings": f,
            "trino_clean": not f,
        }

    def fn_check_w_pct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["w_below"], 0, 10**8)
        e = u.int_in(d["w_eq"], 1, 10**8)
        t = u.int_in(d["w_tot"], 1, 10**8)
        p = u.int_in(d["tgt_pct"], 1, 100)
        if any(x is None for x in (b, e, t, p)) or b + e > t:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        pr = rhe((b * 2 + e) * 100, t * 2)
        return {
            "task_id": tid,
            "status": "valid",
            "pct_rank": pr,
            "at_or_above": not (pr < p),
        }

    def fn_check_wil_ci(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["suc_cnt"], 0, 1000000)
        n = u.int_in(d["n_tot"], 1, 1000000)
        z = u.int_in(d["z_x100"], 100, 400)
        m = u.int_in(d["min_lb"], 0, 10000)
        if any(x is None for x in (s, n, z, m)) or s > n:
            return u.inv(tid, "bad_input")

        def rhe(a, b):
            k, rem = divmod(a, b)
            if 2 * rem > b or (2 * rem == b and (k & 1)):
                k += 1
            return k

        zz = z * z
        half_z = rhe(zz, 2)
        bot = 10000 * n + zz
        mid = rhe((10000 * s + half_z) * 10000, bot)
        return {
            "task_id": tid,
            "status": "valid",
            "wilson_ctr_bps": mid,
            "ctr_above_min": not (mid < m),
        }

    def fn_check_xirr_cf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["cf_out"], 1, 10**9)
        i = u.int_in(d["cf_in"], 0, 10**9)
        y = u.int_in(d["yr_cnt"], 1, 50)
        h = u.int_in(d["hur_bps"], 0, 5000)
        if any(x is None for x in (o, i, y, h)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        prof = i - o
        rate = rhe(prof * 10000, o * y)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cf": prof,
            "ann_roi_bps": rate,
            "beats_hurdle": not (rate < h),
        }

    CHECK_FNS = {
        "std-time-series-dst-fold-resolve": fn_check_ts_dst,
        "std-trino-presto-sql-lint": fn_check_trn_sql,
        "std-weighted-percentile-rank": fn_check_w_pct,
        "std-wilson-binomial-ci-calc": fn_check_wil_ci,
        "std-xirr-npv-cashflow-solve": fn_check_xirr_cf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Entity table spec to dbt Snapshot SCD2 timestamp/check YAML config": "std-dbt-snapshot-strategy-yaml",
  "IPv4 /24 & IPv6 /48 subnet truncation preserving group join keys": "std-pii-ip-subnet-anonymize",
  "Quasi-identifier groups audited for distinct & entropy l-diversity": "std-pii-l-diversity-audit",
  "Imperative Pandas transform steps to declarative Polars LazyFrame code": "std-polars-lazy-expr-plan",
  "Daily return series to CAGR, vol, Sharpe, Sortino & max drawdown": "std-portfolio-sharpe-sortino-mdd",
  ".proto message & enum specs compiled to normalized SQL CREATE TABLE": "std-protobuf-to-sql-ddl",
  "M/M/k & Erlang-C arrival/service rates to wait prob, Wq & staffing": "std-queuing-erlang-c-mmk-calc",
  "Binary scores (y_true, y_score) to exact tie-aware ROC-AUC & PR-AUC": "std-roc-auc-pr-auc-trapz",
  "Index-hostile OR predicate rewritten to disjoint UNION / UNION ALL": "std-sql-or-to-union-all-rewrite",
  "Tall event rows to fixed-column pivoted crosstab via FILTER/CASE SQL": "std-sql-pivot-conditional-agg",
  "PostgreSQL queries (DATE_TRUNC/ILIKE/::cast) ported to SQLite 3.45+": "std-sql-postgres-to-sqlite-port",
  "Multi-level BOM table to recursive net-qty SQL with cycle guard": "std-sql-recursive-bom-explode",
  "Adjacency-list hierarchy to WITH RECURSIVE depth & subtree-sum SQL": "std-sql-recursive-tree-rollup",
  "Survey respondent table calibrated via iterative raking to marginals": "std-survey-weight-rim-rake",
  "Apache Thrift .thrift IDL diffs audited for field-ID & union breaks": "std-thrift-idl-compat-audit",
  "Local timestamp series across DST gaps/folds disambiguated to UTC": "std-time-series-dst-fold-resolve",
  "Trino/Presto SQL audited for cross-join blowups, TRY_CAST & partitions": "std-trino-presto-sql-lint",
  "Weighted sample (value, weight) table to exact weighted median & p95": "std-weighted-percentile-rank",
  "Success/trial counts to Wilson score & Clopper-Pearson binomial CIs": "std-wilson-binomial-ci-calc",
  "Irregular dated cashflows (date, cents) to exact NPV & solved XIRR": "std-xirr-npv-cashflow-solve"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            has_quoted_bullet = False
            for _ln in str(raw_input).splitlines():
                if re.match(r"^\s*-\s*[A-Za-z0-9_.-]+:\s*\"", _ln):
                    has_quoted_bullet = True
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_quoted_bullet:
                hints.append('For a memo bullet written - key: "text", the outer double quotes are memo syntax: emit "key":"text" with only the inner text, NO \\" escapes, and NO outer quote characters inside the JSON string.')
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("A value containing ';' or '|' must stay ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Copy each string value once with a single pair of JSON quotes; never trim, pad, or double-quote it.")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
