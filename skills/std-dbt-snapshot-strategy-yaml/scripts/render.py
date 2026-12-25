#!/usr/bin/env python3
"""Deterministic renderer for std-dbt-snapshot-strategy-yaml."""
from __future__ import annotations
from datetime import date
import json
import re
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
import sys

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

    def fn_render_dbt_snap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            ks = k.strip()
            if ks in kv:
                return u.inv(tid, "bad_input")
            kv[ks] = v.strip()
        if set(kv) != {"name", "schema", "unique_key", "strategy", "updated_at", "check_cols", "hard_deletes"}:
            return u.inv(tid, "bad_input")
        for fld in ("name", "schema", "unique_key", "updated_at"):
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", kv[fld]):
                return u.inv(tid, "bad_input")
        cc_entries = [x.strip() for x in kv["check_cols"].split(",")]
        if not cc_entries or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", x) for x in cc_entries):
            return u.inv(tid, "bad_input")
        st = kv["strategy"]
        hd = kv["hard_deletes"]
        if st not in ("timestamp", "check") or hd not in ("invalidate", "ignore", "new_record"):
            return u.inv(tid, "bad_input")
        if st == "timestamp" and (kv["updated_at"] == "none" or not kv["updated_at"]):
            return u.inv(tid, "bad_input")
        if st == "check" and (kv["check_cols"] == "none" or not kv["check_cols"]):
            return u.inv(tid, "bad_input")
        yl = [
            "snapshots:",
            "  - name: " + kv["name"],
            "    config:",
            "      target_schema: " + kv["schema"],
            "      unique_key: " + kv["unique_key"],
            "      strategy: " + st,
        ]
        if st == "timestamp":
            yl.append("      updated_at: " + kv["updated_at"])
        else:
            yl.append("      check_cols: [" + kv["check_cols"] + "]")
        yl.append("      hard_deletes: " + hd)
        return {
            "task_id": tid,
            "status": "valid",
            "strategy": st,
            "hard_del_on": hd != "ignore",
            "yaml_lines": yl,
            "snap_ok": True,
        }

    def fn_render_ip_anon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["ip_tot"], 1, 1000000)
        pb = u.int_in(d["pfx_bits"], 8, 64)
        v4 = u.int_in(d["v4_cnt"], 0, 1000000)
        v6 = u.int_in(d["v6_cnt"], 0, 1000000)
        if None in (it, pb, v4, v6) or v4 + v6 != it:
            return u.inv(tid, "bad_input")
        v4_ok = pb <= 24 if v4 > 0 else True
        v6_ok = pb <= 48 if v6 > 0 else True
        return {
            "task_id": tid,
            "status": "valid",
            "v4_pct": u.div_he(v4 * 100, it),
            "anon_safe": v4_ok and v6_ok,
        }

    def fn_render_pii_ldiv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gt = u.int_in(d["grp_tot"], 1, 100000)
        mk = u.int_in(d["min_k"], 1, 1000)
        ml = u.int_in(d["min_l"], 1, 100)
        fg = u.int_in(d["fail_grp"], 0, 100000)
        if None in (gt, mk, ml, fg) or fg > gt:
            return u.inv(tid, "bad_input")
        ok_g = gt - fg
        return {
            "task_id": tid,
            "status": "valid",
            "pass_grps": ok_g,
            "priv_pass": fg == 0 and mk >= 5 and ml >= 2,
        }

    def fn_render_pl_lazy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["op_tot"], 1, 500)
        pc = u.int_in(d["push_cnt"], 0, 500)
        po = u.int_in(d["proj_ok"], 0, 1)
        cd = u.int_in(d["col_drop"], 0, 500)
        if None in (ot, pc, po, cd) or pc > ot:
            return u.inv(tid, "bad_input")
        ppct = u.div_he(pc * 100, ot)
        return {
            "task_id": tid,
            "status": "valid",
            "pushdown_pct": ppct,
            "plan_opt": po == 1 and pc >= 1,
        }

    def fn_render_pf_shrp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rb = u.int_in(d["ret_bps"], -9000, 20000)
        rf = u.int_in(d["rf_bps"], 0, 2000)
        vb = u.int_in(d["vol_bps"], 1, 20000)
        db = u.int_in(d["dd_bps"], 0, 10000)
        if None in (rb, rf, vb, db):
            return u.inv(tid, "bad_input")
        exc = rb - rf
        sh_x100 = u.div_he(exc * 100, vb)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_bps": exc,
            "sharpe_x100": sh_x100,
            "mandate_ok": sh_x100 >= 100 and db <= 2000,
        }

    RENDER_FNS = {
        "std-dbt-snapshot-strategy-yaml": fn_render_dbt_snap,
        "std-pii-ip-subnet-anonymize": fn_render_ip_anon,
        "std-pii-l-diversity-audit": fn_render_pii_ldiv,
        "std-polars-lazy-expr-plan": fn_render_pl_lazy,
        "std-portfolio-sharpe-sortino-mdd": fn_render_pf_shrp,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "pb_ddl": "std-protobuf-to-sql-ddl",
        "mmk_q": "std-queuing-erlang-c-mmk-calc",
        "roc_trp": "std-roc-auc-pr-auc-trapz",
        "sql_uni": "std-sql-or-to-union-all-rewrite",
        "sql_piv": "std-sql-pivot-conditional-agg",
    }

    def fn_render_pb_ddl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["proto_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        tmap = {
            "int64": "BIGINT", "int32": "INTEGER", "string": "TEXT",
            "bool": "BOOLEAN", "double": "DOUBLE PRECISION", "bytes": "BYTEA",
        }
        lines = [s.strip() for s in raw.split("|") if s.strip()]
        if len(lines) < 2 or not lines[0].startswith("message="):
            return u.inv(tid, "bad_input")
        tname = lines[0][8:].strip().lower()
        if not tname or any(not (c.isalnum() or c == "_") for c in tname):
            return u.inv(tid, "bad_input")
        cols = []
        has_pk = False
        for ln in lines[1:]:
            parts = ln.split()
            if len(parts) not in (2, 3):
                return u.inv(tid, "bad_input")
            pt, cn = parts[0], parts[1]
            mod = parts[2] if len(parts) == 3 else ""
            if pt not in tmap or any(not (c.isalnum() or c == "_") for c in cn):
                return u.inv(tid, "bad_input")
            if mod not in ("", "pk", "nn"):
                return u.inv(tid, "bad_input")
            sq = cn + " " + tmap[pt]
            if mod == "pk":
                sq += " PRIMARY KEY"
                has_pk = True
            elif mod == "nn":
                sq += " NOT NULL"
            cols.append(sq)
        ddl = f"CREATE TABLE {tname} ({', '.join(cols)});"
        return {
            "task_id": tid,
            "status": "valid",
            "table_name": tname,
            "col_count": len(cols),
            "has_pk": has_pk,
            "sql_ddl": ddl,
            "ddl_ready": has_pk,
        }

    def fn_render_mmk_q(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["arr_hr"], 1, 100000)
        sr = u.int_in(d["srv_hr"], 1, 10000)
        ag = u.int_in(d["agt_cnt"], 1, 1000)
        cb = u.int_in(d["cap_bps"], 1000, 9900)
        if None in (ar, sr, ag, cb):
            return u.inv(tid, "bad_input")
        cap = sr * ag
        rho = u.div_he(ar * 10000, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_hr": cap,
            "util_bps": rho,
            "stable_q": ar < cap and rho <= cb,
        }

    def fn_render_roc_trp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        x0 = u.int_in(d["x0_bps"], 0, 10000)
        x1 = u.int_in(d["x1_bps"], 0, 10000)
        y0 = u.int_in(d["y0_bps"], 0, 10000)
        y1 = u.int_in(d["y1_bps"], 0, 10000)
        if None in (x0, x1, y0, y1) or x1 < x0:
            return u.inv(tid, "bad_input")
        dx = x1 - x0
        area = u.div_he(dx * (y0 + y1), 20000)
        return {
            "task_id": tid,
            "status": "valid",
            "dx_bps": dx,
            "trapz_bps": area,
        }

    def fn_render_sql_uni(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["br_cnt"], 2, 50)
        ih = u.int_in(d["idx_hit"], 0, 50)
        do = u.int_in(d["dup_ok"], 0, 1)
        cm = u.int_in(d["cost_ms"], 1, 600000)
        if None in (bc, ih, do, cm) or ih > bc:
            return u.inv(tid, "bad_input")
        miss_i = bc - ih
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed_br": miss_i,
            "rewrite_safe": miss_i == 0 and do == 1,
        }

    def fn_render_sql_piv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            kv[k.strip()] = v.strip()
        if set(kv) != {"table", "grp", "piv", "val", "agg", "cats"}:
            return u.inv(tid, "bad_input")
        tbl, grp, piv, val, agg = kv["table"], kv["grp"], kv["piv"], kv["val"], kv["agg"].upper()
        if agg not in ("SUM", "COUNT") or any(not w or any(not (c.isalnum() or c == "_") for c in w) for w in (tbl, grp, piv, val)):
            return u.inv(tid, "bad_input")
        cats = [x.strip() for x in kv["cats"].split(",") if x.strip()]
        if not cats or any(any(not (c.isalnum() or c == "_") for c in ct) for ct in cats):
            return u.inv(tid, "bad_input")
        exprs = [f"COALESCE({agg}({val}) FILTER (WHERE {piv} = '{ct}'), 0) AS {ct}_val" for ct in cats]
        sql = f"SELECT {grp}, {', '.join(exprs)} FROM {tbl} GROUP BY {grp};"
        return {
            "task_id": tid,
            "status": "valid",
            "pivot_col_count": len(cats),
            "sql_query": sql,
            "pivot_safe": len(cats) <= 64,
        }

    RENDER_FNS = {
        "std-protobuf-to-sql-ddl": fn_render_pb_ddl,
        "std-queuing-erlang-c-mmk-calc": fn_render_mmk_q,
        "std-roc-auc-pr-auc-trapz": fn_render_roc_trp,
        "std-sql-or-to-union-all-rewrite": fn_render_sql_uni,
        "std-sql-pivot-conditional-agg": fn_render_sql_piv,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pg_sqlt": "std-sql-postgres-to-sqlite-port",
        "bom_exp": "std-sql-recursive-bom-explode",
        "tre_rol": "std-sql-recursive-tree-rollup",
        "rim_rak": "std-survey-weight-rim-rake",
        "thrf_id": "std-thrift-idl-compat-audit",
    }

    def fn_render_pg_sqlt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stmt_tot"], 1, 5000)
        ro = u.int_in(d["rew_ok"], 0, 5000)
        uc = u.int_in(d["unsup_cnt"], 0, 5000)
        fk = u.int_in(d["fk_on"], 0, 1)
        if None in (st, ro, uc, fk) or ro + uc > st:
            return u.inv(tid, "bad_input")
        gap = st - ro
        return {
            "task_id": tid,
            "status": "valid",
            "unported_cnt": gap,
            "port_clean": gap == 0 and uc == 0 and fk == 1,
        }

    def fn_render_bom_exp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        root = u.str_id(d["root_part"], 40)
        raw = u.str_id(d["edges"], 220)
        if root is None or raw is None or not re.fullmatch(r"[A-Za-z0-9_.-]+", root):
            return u.inv(tid, "bad_input")
        adj = {}
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or ">" not in s or "=" not in s:
                return u.inv(tid, "bad_input")
            par, rest = s.split(">", 1)
            if "=" not in rest:
                return u.inv(tid, "bad_input")
            ch, qs = rest.split("=", 1)
            par, ch, qs = par.strip(), ch.strip(), qs.strip()
            if not par or not ch or not u.digits(qs) or int(qs) < 1:
                return u.inv(tid, "bad_input")
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", par) or not re.fullmatch(r"[A-Za-z0-9_.-]+", ch):
                return u.inv(tid, "bad_input")
            adj.setdefault(par, []).append((ch, int(qs)))
        if root not in adj:
            return u.inv(tid, "bad_input")
        leaf_qty = {}
        has_cycle = False
        max_dep = 0

        def walk(node, mult, depth, path):
            nonlocal has_cycle, max_dep
            if depth > max_dep:
                max_dep = depth
            if node not in adj:
                leaf_qty[node] = leaf_qty.get(node, 0) + mult
                return
            for ch, q in adj[node]:
                if ch in path:
                    has_cycle = True
                    continue
                walk(ch, mult * q, depth + 1, path | {ch})

        walk(root, 1, 0, {root})
        leaves = [f"{k}={leaf_qty[k]}" for k in sorted(leaf_qty)]
        sql = f"WITH RECURSIVE bom AS (SELECT parent, child, qty, ARRAY[parent] AS path FROM bom_edges WHERE parent = '{root}' UNION ALL SELECT e.parent, e.child, b.qty * e.qty, b.path || e.child FROM bom b JOIN bom_edges e ON b.child = e.parent WHERE NOT e.child = ANY(b.path)) SELECT child, SUM(qty) FROM bom GROUP BY child;"
        return {
            "task_id": tid,
            "status": "valid",
            "max_depth": max_dep,
            "has_cycle": has_cycle,
            "leaf_net_qty": leaves,
            "sql_cte": sql,
            "bom_acyclic": not has_cycle,
        }

    def fn_render_tre_rol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["nodes"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        nodes = {}
        for seg in raw.split("|"):
            cols = [c.strip() for c in seg.strip().split(",")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            nid, par, vs = cols
            if not nid or nid in nodes or not par or not u.digits(vs):
                return u.inv(tid, "bad_input")
            nodes[nid] = (par, int(vs))
        if not nodes:
            return u.inv(tid, "bad_input")
        roots = [n for n, (p, _) in nodes.items() if p == "none"]
        orphans = sorted(n for n, (p, _) in nodes.items() if p != "none" and p not in nodes)
        children = {n: [] for n in nodes}
        for n, (p, _) in nodes.items():
            if p in children:
                children[p].append(n)
        leaf_cnt = sum(1 for n in nodes if not children[n])
        max_dep = 0
        root_sum = 0
        visited = set()
        q = [(r, 0) for r in roots]
        while q:
            cur, dep = q.pop(0)
            if cur in visited:
                continue
            visited.add(cur)
            if dep > max_dep:
                max_dep = dep
            root_sum += nodes[cur][1]
            for ch in children[cur]:
                q.append((ch, dep + 1))
        sql = "WITH RECURSIVE tree AS (SELECT id, parent_id, val, 0 AS depth FROM nodes WHERE parent_id IS NULL UNION ALL SELECT n.id, n.parent_id, n.val, t.depth + 1 FROM nodes n JOIN tree t ON n.parent_id = t.id) SELECT MAX(depth), SUM(val) FROM tree;"
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(nodes),
            "leaf_count": leaf_cnt,
            "max_depth": max_dep,
            "root_subtree_sum": root_sum,
            "orphan_nodes": orphans,
            "sql_cte": sql,
            "tree_clean": len(orphans) == 0 and len(roots) >= 1,
        }

    def fn_render_rim_rak(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cell_cnt"], 2, 1000)
        wn = u.int_in(d["w_min"], 1, 10000)
        wx = u.int_in(d["w_max"], 1, 100000)
        ic = u.int_in(d["iter_cnt"], 1, 500)
        if None in (cc, wn, wx, ic) or wx < wn:
            return u.inv(tid, "bad_input")
        rat = u.div_he(wx * 100, wn)
        return {
            "task_id": tid,
            "status": "valid",
            "w_ratio_x100": rat,
            "converged_ok": rat <= 500 and ic <= 50,
        }

    def fn_render_thrf_id(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oi = u.str_id(d["old_idl"], 220)
        ni = u.str_id(d["new_idl"], 220)
        if oi is None or ni is None:
            return u.inv(tid, "bad_input")

        def parse_idl(raw_s):
            out = {}
            for seg in raw_s.split("|"):
                parts = [p.strip() for p in seg.strip().split("/")]
                if len(parts) != 4:
                    return None
                fid, rq, tp, nm = parts
                if not u.digits(fid) or rq not in ("req", "opt") or not tp or not nm or fid in out:
                    return None
                out[fid] = (rq, tp, nm)
            return out if out else None

        om = parse_idl(oi)
        nm_ = parse_idl(ni)
        if om is None or nm_ is None:
            return u.inv(tid, "bad_input")
        rem = sorted(k for k in om if k not in nm_)
        tbrk = sorted(k for k in om if k in nm_ and om[k][1] != nm_[k][1])
        new_req = sorted(k for k in nm_ if k not in om and nm_[k][0] == "req")
        opt_req = sorted(k for k in om if k in nm_ and om[k][0] == "opt" and nm_[k][0] == "req")
        brk = len(rem) + len(tbrk) + len(new_req) + len(opt_req)
        return {
            "task_id": tid,
            "status": "valid",
            "removed_ids": rem,
            "type_breaks": tbrk,
            "new_required_ids": new_req,
            "opt_to_req_ids": opt_req,
            "breaking_cnt": brk,
            "wire_compat": brk == 0,
        }

    RENDER_FNS = {
        "std-sql-postgres-to-sqlite-port": fn_render_pg_sqlt,
        "std-sql-recursive-bom-explode": fn_render_bom_exp,
        "std-sql-recursive-tree-rollup": fn_render_tre_rol,
        "std-survey-weight-rim-rake": fn_render_rim_rak,
        "std-thrift-idl-compat-audit": fn_render_thrf_id,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "ts_dst": "std-time-series-dst-fold-resolve",
        "trn_sql": "std-trino-presto-sql-lint",
        "w_pct": "std-weighted-percentile-rank",
        "wil_ci": "std-wilson-binomial-ci-calc",
        "xirr_cf": "std-xirr-npv-cashflow-solve",
    }

    def fn_render_ts_dst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pt_tot"], 1, 1000000)
        ac = u.int_in(d["amb_cnt"], 0, 10000)
        gc = u.int_in(d["gap_cnt"], 0, 10000)
        ro = u.int_in(d["res_ok"], 0, 20000)
        if None in (pt, ac, gc, ro) or ac + gc > pt or ro > ac + gc:
            return u.inv(tid, "bad_input")
        unres = (ac + gc) - ro
        return {
            "task_id": tid,
            "status": "valid",
            "dst_events": ac + gc,
            "unresolved_cnt": unres,
            "dst_clean": unres == 0,
        }

    def fn_render_trn_sql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.str_id(d["partition_col"], 40)
        sql = u.str_id(d["sql_raw"], 220)
        if pc is None or sql is None or any(not (c.isalnum() or c == "_") for c in pc):
            return u.inv(tid, "bad_input")
        up = " ".join(sql.upper().split())
        if not up.startswith("SELECT ") or " FROM " not in up:
            return u.inv(tid, "bad_input")
        findings = []
        if "SELECT *" in up:
            findings.append("select_star")
        if "CROSS JOIN" in up:
            findings.append("cross_join")
        # Check raw CAST( not preceded by TRY_
        pos = 0
        raw_cast = False
        while True:
            idx = up.find("CAST(", pos)
            if idx == -1:
                break
            if idx < 4 or up[idx - 4:idx] != "TRY_":
                raw_cast = True
                break
            pos = idx + 5
        if raw_cast:
            findings.append("unsafe_cast")
        wh_i = up.find(" WHERE ")
        has_part = (wh_i != -1) and (pc.upper() in up[wh_i + 7:])
        if not has_part:
            findings.append("missing_partition")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lint_issues": len(findings),
            "findings": findings,
            "trino_clean": len(findings) == 0,
        }

    def fn_render_w_pct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wb = u.int_in(d["w_below"], 0, 10**8)
        we = u.int_in(d["w_eq"], 1, 10**8)
        wt = u.int_in(d["w_tot"], 1, 10**8)
        tp = u.int_in(d["tgt_pct"], 1, 100)
        if None in (wb, we, wt, tp) or wb + we > wt:
            return u.inv(tid, "bad_input")
        rnk = u.div_he((2 * wb + we) * 100, 2 * wt)
        return {
            "task_id": tid,
            "status": "valid",
            "pct_rank": rnk,
            "at_or_above": rnk >= tp,
        }

    def fn_render_wil_ci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["suc_cnt"], 0, 1000000)
        nt = u.int_in(d["n_tot"], 1, 1000000)
        zx = u.int_in(d["z_x100"], 100, 400)
        ml = u.int_in(d["min_lb"], 0, 10000)
        if None in (sc, nt, zx, ml) or sc > nt:
            return u.inv(tid, "bad_input")
        z2 = zx * zx
        den = nt * 10000 + z2
        ctr = u.div_he((sc * 10000 + u.div_he(z2, 2)) * 10000, den)
        return {
            "task_id": tid,
            "status": "valid",
            "wilson_ctr_bps": ctr,
            "ctr_above_min": ctr >= ml,
        }

    def fn_render_xirr_cf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        co = u.int_in(d["cf_out"], 1, 10**9)
        ci = u.int_in(d["cf_in"], 0, 10**9)
        yc = u.int_in(d["yr_cnt"], 1, 50)
        hb = u.int_in(d["hur_bps"], 0, 5000)
        if None in (co, ci, yc, hb):
            return u.inv(tid, "bad_input")
        net = ci - co
        ann = u.div_he(net * 10000, co * yc)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cf": net,
            "ann_roi_bps": ann,
            "beats_hurdle": ann >= hb,
        }

    RENDER_FNS = {
        "std-time-series-dst-fold-resolve": fn_render_ts_dst,
        "std-trino-presto-sql-lint": fn_render_trn_sql,
        "std-weighted-percentile-rank": fn_render_w_pct,
        "std-wilson-binomial-ci-calc": fn_render_wil_ci,
        "std-xirr-npv-cashflow-solve": fn_render_xirr_cf,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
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
