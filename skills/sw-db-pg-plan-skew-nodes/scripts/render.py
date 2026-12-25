#!/usr/bin/env python3
"""Deterministic renderer for sw-db-pg-plan-skew-nodes."""
from __future__ import annotations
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
  "sw-db-pg-plan-skew-nodes": "sw-db-pg-plan-skew-nodes",
  "sw-db-pii-column-catalog-audit": "sw-db-pii-column-catalog-audit",
  "sw-db-postgres-lock-hazard-lint": "sw-db-postgres-lock-hazard-lint",
  "sw-db-read-replica-lag-routing": "sw-db-read-replica-lag-routing",
  "sw-db-seed-topo-insert-order": "sw-db-seed-topo-insert-order",
  "sw-db-skip-locked-queue-lint": "sw-db-skip-locked-queue-lint",
  "sw-db-sql-bind-param-audit": "sw-db-sql-bind-param-audit",
  "sw-db-sqlite-strict-audit": "sw-db-sqlite-strict-audit",
  "sw-db-trigger-side-effect-map": "sw-db-trigger-side-effect-map",
  "sw-db-view-dependency-dag": "sw-db-view-dependency-dag",
  "sw-dist-cron-dst-fire-table": "sw-dist-cron-dst-fire-table",
  "sw-dist-kafka-topic-sizing": "sw-dist-kafka-topic-sizing",
  "sw-dist-lock-fencing-audit": "sw-dist-lock-fencing-audit",
  "sw-dist-outbox-cdc-audit": "sw-dist-outbox-cdc-audit",
  "sw-dist-sqs-dlq-timeout-audit": "sw-dist-sqs-dlq-timeout-audit",
  "sw-obs-json-log-pii-redaction": "sw-obs-json-log-pii-redaction",
  "sw-obs-prom-metric-cardinality": "sw-obs-prom-metric-cardinality",
  "sw-obs-traceparent-header-vectors": "sw-obs-traceparent-header-vectors",
  "webhook-hmac-test-vectors": "webhook-hmac-test-vectors",
  "webhook-retry-backoff-plan": "webhook-retry-backoff-plan"
}
REQ_FIELDS = {
  "sw-db-pg-plan-skew-nodes": [
    "est_rows",
    "act_rows",
    "max_rat",
    "nod_cnt"
  ],
  "sw-db-pii-column-catalog-audit": [
    "ddl",
    "catalog"
  ],
  "sw-db-postgres-lock-hazard-lint": [
    "sql"
  ],
  "sw-db-read-replica-lag-routing": [
    "replicas",
    "endpoints"
  ],
  "sw-db-seed-topo-insert-order": [
    "tables"
  ],
  "sw-db-skip-locked-queue-lint": [
    "worker_sql",
    "indexes"
  ],
  "sw-db-sql-bind-param-audit": [
    "sql",
    "args",
    "expected_types"
  ],
  "sw-db-sqlite-strict-audit": [
    "tables"
  ],
  "sw-db-trigger-side-effect-map": [
    "triggers"
  ],
  "sw-db-view-dependency-dag": [
    "views"
  ],
  "sw-dist-cron-dst-fire-table": [
    "cron",
    "tz",
    "start_date",
    "count"
  ],
  "sw-dist-kafka-topic-sizing": [
    "mb_sec",
    "prt_mb",
    "rf_cnt",
    "ret_hr"
  ],
  "sw-dist-lock-fencing-audit": [
    "tok_cur",
    "tok_hi",
    "lease_ms",
    "skew_ms"
  ],
  "sw-dist-outbox-cdc-audit": [
    "evt_tot",
    "pub_cnt",
    "pend_cnt",
    "dup_cnt"
  ],
  "sw-dist-sqs-dlq-timeout-audit": [
    "vis_sec",
    "run_sec",
    "max_rcv",
    "dlq_on"
  ],
  "sw-obs-json-log-pii-redaction": [
    "logs"
  ],
  "sw-obs-prom-metric-cardinality": [
    "lbl_a",
    "lbl_b",
    "lbl_c",
    "cap_ser"
  ],
  "sw-obs-traceparent-header-vectors": [
    "headers"
  ],
  "webhook-hmac-test-vectors": [
    "vec_tot",
    "sig_ok",
    "skew_s",
    "max_skew"
  ],
  "webhook-retry-backoff-plan": [
    "base_s",
    "att_num",
    "cap_s",
    "max_att"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-db-pg-plan-skew-nodes": [
    "act_rows",
    "est_rows",
    "max_rat",
    "nod_cnt"
  ],
  "sw-db-pii-column-catalog-audit": [
    "catalog",
    "ddl"
  ],
  "sw-db-postgres-lock-hazard-lint": [
    "sql"
  ],
  "sw-db-read-replica-lag-routing": [
    "endpoints",
    "replicas"
  ],
  "sw-db-seed-topo-insert-order": [
    "tables"
  ],
  "sw-db-skip-locked-queue-lint": [
    "indexes",
    "worker_sql"
  ],
  "sw-db-sql-bind-param-audit": [
    "args",
    "expected_types",
    "sql"
  ],
  "sw-db-sqlite-strict-audit": [
    "tables"
  ],
  "sw-db-trigger-side-effect-map": [
    "triggers"
  ],
  "sw-db-view-dependency-dag": [
    "views"
  ],
  "sw-dist-cron-dst-fire-table": [
    "count",
    "cron",
    "start_date",
    "tz"
  ],
  "sw-dist-kafka-topic-sizing": [
    "mb_sec",
    "prt_mb",
    "ret_hr",
    "rf_cnt"
  ],
  "sw-dist-lock-fencing-audit": [
    "lease_ms",
    "skew_ms",
    "tok_cur",
    "tok_hi"
  ],
  "sw-dist-outbox-cdc-audit": [
    "dup_cnt",
    "evt_tot",
    "pend_cnt",
    "pub_cnt"
  ],
  "sw-dist-sqs-dlq-timeout-audit": [
    "dlq_on",
    "max_rcv",
    "run_sec",
    "vis_sec"
  ],
  "sw-obs-json-log-pii-redaction": [
    "logs"
  ],
  "sw-obs-prom-metric-cardinality": [
    "cap_ser",
    "lbl_a",
    "lbl_b",
    "lbl_c"
  ],
  "sw-obs-traceparent-header-vectors": [
    "headers"
  ],
  "webhook-hmac-test-vectors": [
    "max_skew",
    "sig_ok",
    "skew_s",
    "vec_tot"
  ],
  "webhook-retry-backoff-plan": [
    "att_num",
    "base_s",
    "cap_s",
    "max_att"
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
        "pg_skew": "sw-db-pg-plan-skew-nodes",
        "pii_col": "sw-db-pii-column-catalog-audit",
        "pg_lck": "sw-db-postgres-lock-hazard-lint",
        "rep_lag": "sw-db-read-replica-lag-routing",
        "sed_top": "sw-db-seed-topo-insert-order",
    }

    def fn_render_pg_skew(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        er = u.int_in(d["est_rows"], 1, 10**8)
        ar = u.int_in(d["act_rows"], 1, 10**8)
        mr = u.int_in(d["max_rat"], 2, 1000)
        nd = u.int_in(d["nod_cnt"], 1, 500)
        if None in (er, ar, mr, nd):
            return u.inv(tid, "bad_input")
        hi = max(er, ar)
        lo = min(er, ar)
        rat = u.div_he(hi, lo)
        return {
            "task_id": tid,
            "status": "valid",
            "skew_ratio": rat,
            "needs_analyze": rat > mr,
        }

    def fn_render_pii_col(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        ddl = u.str_id(d["ddl"], 220)
        cat = u.str_id(d["catalog"], 220)
        if ddl is None or cat is None:
            return u.inv(tid, "bad_input")
        ddl_cols = set()
        for seg in ddl.split("|"):
            seg = seg.strip()
            if not seg or "(" not in seg or not seg.endswith(")"):
                return u.inv(tid, "bad_ddl")
            lp = seg.find("(")
            tbl = seg[:lp].strip().lower()
            cols = [c.strip().lower() for c in seg[lp + 1:-1].split(",") if c.strip()]
            if not tbl or not cols:
                return u.inv(tid, "bad_ddl")
            for c in cols:
                ddl_cols.add(f"{tbl}.{c}")
        CLASSES = {"public", "internal", "confidential", "pii", "restricted"}
        cat_cols = set()
        for seg in cat.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_cat")
            k, v = seg.split("=", 1)
            kl, vl = k.strip().lower(), v.strip().lower()
            if "." not in kl or vl not in CLASSES:
                return u.inv(tid, "bad_cat")
            cat_cols.add(kl)
        uncls = sorted(ddl_cols - cat_cols)
        stale = sorted(cat_cols - ddl_cols)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cols": len(ddl_cols),
            "unclassified_cols": uncls,
            "stale_catalog_cols": stale,
            "catalog_ok": not uncls and not stale,
        }

    def fn_render_pg_lck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        sql = u.str_id(d["sql"], 240)
        if sql is None:
            return u.inv(tid, "bad_sql")
        stmts = [s.strip() for s in sql.split(";") if s.strip()]
        if not stmts:
            return u.inv(tid, "bad_sql")
        haz = set()
        has_alter = False
        has_timeout = False
        for st in stmts:
            up = " ".join(st.upper().split())
            if up.startswith("SET LOCK_TIMEOUT"):
                has_timeout = True
            elif up.startswith("CREATE INDEX") or up.startswith("CREATE UNIQUE INDEX"):
                if "CONCURRENTLY" not in up:
                    haz.add("non_conc_idx")
            elif up.startswith("DROP INDEX"):
                if "CONCURRENTLY" not in up:
                    haz.add("non_conc_drop")
            elif up.startswith("ALTER TABLE"):
                has_alter = True
                if "ALTER COLUMN" in up and "TYPE " in up:
                    haz.add("table_rewrite")
                if "ADD CONSTRAINT" in up and "NOT VALID" not in up:
                    haz.add("unval_constr")
        if has_alter and not has_timeout:
            haz.add("no_lock_to")
        hl = sorted(haz)
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(stmts),
            "hazards": hl,
            "ddl_online": len(hl) == 0,
        }

    def fn_render_rep_lag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        r_raw = u.str_id(d["replicas"], 160)
        e_raw = u.str_id(d["endpoints"], 220)
        if r_raw is None or e_raw is None:
            return u.inv(tid, "bad_input")
        r_seen = set()
        up_reps = []
        for seg in r_raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            rn, lag_s, st = cols
            lag = u.csv_int(lag_s, 0, 60000)
            if not rn or rn in r_seen or lag is None or st not in ("up", "down"):
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch in "_-" for ch in rn):
                return u.inv(tid, "bad_input")
            r_seen.add(rn)
            if st == "up":
                up_reps.append((lag, rn))
        if not r_seen:
            return u.inv(tid, "bad_input")
        up_reps.sort()
        best_lag, best_rep = (up_reps[0][0], up_reps[0][1]) if up_reps else (None, "none")
        e_seen = set()
        prim = []
        repl = []
        fall = []
        cnt = 0
        for seg in e_raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            ep, kind, ms_s = cols
            ms = u.csv_int(ms_s, 0, 60000)
            if not ep or ep in e_seen or kind not in ("write", "ryw", "read", "analytics") or ms is None:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch in "_-/" for ch in ep):
                return u.inv(tid, "bad_input")
            e_seen.add(ep)
            cnt += 1
            if kind in ("write", "ryw"):
                prim.append(ep)
            elif best_lag is not None and best_lag <= ms:
                repl.append(ep)
            else:
                prim.append(ep)
                fall.append(ep)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        prim.sort()
        repl.sort()
        fall.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "endpoint_count": cnt,
            "best_replica": best_rep,
            "primary_routes": prim,
            "replica_routes": repl,
            "lag_fallbacks": fall,
            "replica_used": len(repl) > 0,
        }

    def fn_render_sed_top(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        tbls = d["tables"]
        if type(tbls) is not list or not tbls or len(tbls) > 20:
            return u.inv(tid, "bad_input")
        parents = {}
        for rec in tbls:
            s = u.str_id(rec, 100)
            if s is None or "|" not in s:
                return u.inv(tid, "bad_tbl")
            nm, ps = s.split("|", 1)
            nm = nm.strip().lower()
            if not nm or nm in parents:
                return u.inv(tid, "bad_tbl")
            parents[nm] = sorted({p.strip().lower() for p in ps.split(",") if p.strip()})
        miss_p = sorted({p for ps in parents.values() for p in ps if p not in parents})
        indeg = {t: len([p for p in ps if p in parents]) for t, ps in parents.items()}
        children = {t: [] for t in parents}
        for t, ps in parents.items():
            for p in ps:
                if p in children:
                    children[p].append(t)
        order = []
        ready = sorted(t for t, dg in indeg.items() if dg == 0)
        while ready:
            cur = ready.pop(0)
            order.append(cur)
            for ch in children[cur]:
                indeg[ch] -= 1
                if indeg[ch] == 0:
                    ready.append(ch)
                    ready.sort()
        cyc = sorted(t for t in parents if t not in order)
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": len(parents),
            "insert_order": order,
            "missing_parents": miss_p,
            "cycle_tables": cyc,
            "topo_valid": not cyc and not miss_p,
        }

    RENDER_FNS = {
        "sw-db-pg-plan-skew-nodes": fn_render_pg_skew,
        "sw-db-pii-column-catalog-audit": fn_render_pii_col,
        "sw-db-postgres-lock-hazard-lint": fn_render_pg_lck,
        "sw-db-read-replica-lag-routing": fn_render_rep_lag,
        "sw-db-seed-topo-insert-order": fn_render_sed_top,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "skp_lck": "sw-db-skip-locked-queue-lint",
        "sql_bnd": "sw-db-sql-bind-param-audit",
        "sqlt_st": "sw-db-sqlite-strict-audit",
        "trg_map": "sw-db-trigger-side-effect-map",
        "vw_dag": "sw-db-view-dependency-dag",
    }

    def fn_render_skp_lck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        sql = u.str_id(d["worker_sql"], 240)
        idxs = d["indexes"]
        if sql is None or type(idxs) is not list or len(idxs) > 20 or any(u.str_id(x, 80) is None for x in idxs):
            return u.inv(tid, "bad_input")
        up = " ".join(sql.upper().split())
        if not up.startswith("SELECT "):
            return u.inv(tid, "bad_sql")
        findings = []
        if "FOR UPDATE" not in up:
            findings.append("no_for_upd")
        if "SKIP LOCKED" not in up:
            findings.append("no_skip_lck")
        if "LIMIT " not in up:
            findings.append("no_limit")
        if "ORDER BY " not in up:
            findings.append("no_order_by")
        has_q_idx = any("state" in ix.lower() or "status" in ix.lower() for ix in idxs)
        if not has_q_idx:
            findings.append("no_q_idx")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "findings": findings,
            "queue_safe": len(findings) == 0,
        }

    def fn_render_sql_bnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        sql = u.str_id(d["sql"], 220)
        args = d["args"]
        et = d["expected_types"]
        if sql is None or type(args) is not list or type(et) is not list or len(args) > 20 or len(et) > 20:
            return u.inv(tid, "bad_input")
        TYPES = {"int", "str", "bool", "date", "uuid"}
        if any(type(x) is not str or x not in TYPES for x in args) or any(type(x) is not str or x not in TYPES for x in et):
            return u.inv(tid, "bad_type")
        # Scan $N outside single-quoted literals
        in_sq = False
        nums = set()
        raw_interp = ("%s" in sql) or ("||" in sql) or ("{0}" in sql)
        i, n = 0, len(sql)
        while i < n:
            c = sql[i]
            if c == "'":
                in_sq = not in_sq
                i += 1
                continue
            if not in_sq and c == "$":
                j = i + 1
                while j < n and (sql[j].isascii() and sql[j].isdigit()):
                    j += 1
                if j > i + 1:
                    nums.add(int(sql[i + 1:j]))
                i = j
                continue
            i += 1
        if in_sq:
            return u.inv(tid, "bad_sql")
        max_p = max(nums) if nums else 0
        findings = []
        if raw_interp:
            findings.append("raw_interp")
        if nums and (0 in nums or nums != set(range(1, max_p + 1))):
            findings.append("gap_params")
        if len(args) != max_p or len(et) != max_p:
            findings.append("arity_err")
        elif args != et:
            findings.append("type_err")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "param_count": max_p,
            "arg_count": len(args),
            "findings": findings,
            "bind_clean": len(findings) == 0,
        }

    def fn_render_sqlt_st(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tables"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        strict_types = {"INT", "INTEGER", "REAL", "TEXT", "BLOB", "ANY"}
        seen = set()
        miss_st = []
        bad_t = []
        cand = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            tbl, c_csv, pk, opts_s = cols
            if not tbl or tbl in seen or pk not in ("int", "text", "composite", "none") or not opts_s:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch == "_" for ch in tbl):
                return u.inv(tid, "bad_input")
            opts = set()
            if opts_s != "none":
                for o in opts_s.split(","):
                    os = o.strip().lower()
                    if os not in ("strict", "without_rowid"):
                        return u.inv(tid, "bad_input")
                    opts.add(os)
            if "without_rowid" in opts and pk == "none":
                return u.inv(tid, "bad_input")
            cnames = set()
            for cs in c_csv.split(","):
                ct = cs.strip()
                if ":" not in ct:
                    return u.inv(tid, "bad_input")
                cn, ctp = ct.split(":", 1)
                cn, ctp = cn.strip(), ctp.strip().upper()
                if not cn or cn in cnames or not ctp or not all(ch.isalnum() or ch == "_" for ch in cn) or not all(ch.isalnum() or ch == "_" for ch in ctp):
                    return u.inv(tid, "bad_input")
                cnames.add(cn)
                if ctp not in strict_types:
                    bad_t.append(tbl + "." + cn)
            if not cnames:
                return u.inv(tid, "bad_input")
            seen.add(tbl)
            cnt += 1
            if "strict" not in opts:
                miss_st.append(tbl)
            if pk in ("text", "composite") and "without_rowid" not in opts:
                cand.append(tbl)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        miss_st.sort()
        bad_t.sort()
        cand.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": cnt,
            "missing_strict": miss_st,
            "non_strict_types": bad_t,
            "without_rowid_candidates": cand,
            "strict_ok": (not miss_st) and (not bad_t),
        }

    def fn_render_trg_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        trgs = d["triggers"]
        if type(trgs) is not list or not trgs or len(trgs) > 20:
            return u.inv(tid, "bad_input")
        adj = {}
        edges = set()
        for rec in trgs:
            s = u.str_id(rec, 100)
            if s is None:
                return u.inv(tid, "bad_trg")
            cols = s.split("|")
            if len(cols) != 3 or not cols[0].strip() or not cols[1].strip():
                return u.inv(tid, "bad_trg")
            src = cols[1].strip().lower()
            dsts = [x.strip().lower() for x in cols[2].split(",") if x.strip()]
            adj.setdefault(src, set())
            for dst in dsts:
                adj[src].add(dst)
                adj.setdefault(dst, set())
                edges.add(f"{src}->{dst}")
        # Recursive tables: can reach self in >= 1 step
        rec_t = []
        for st in sorted(adj):
            vis = set()
            stk = list(adj[st])
            while stk:
                cur = stk.pop()
                if cur == st:
                    rec_t.append(st)
                    break
                if cur not in vis:
                    vis.add(cur)
                    stk.extend(adj[cur])
        # Max simple cascade depth
        max_d = 0
        if not rec_t:
            memo = {}
            def depth(node):
                if node in memo:
                    return memo[node]
                best = 0
                for nb in adj[node]:
                    best = max(best, 1 + depth(nb))
                memo[node] = best
                return best
            for nd in adj:
                max_d = max(max_d, depth(nd))
        else:
            max_d = len(adj)
        return {
            "task_id": tid,
            "status": "valid",
            "trigger_count": len(trgs),
            "edges": sorted(edges),
            "max_cascade_depth": max_d,
            "recursive_tables": rec_t,
            "trg_safe": not rec_t and max_d <= 3,
        }

    def fn_render_vw_dag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        vws = d["views"]
        if type(vws) is not list or not vws or len(vws) > 20:
            return u.inv(tid, "bad_input")
        deps = {}
        max_cte = 0
        for rec in vws:
            s = u.str_id(rec, 100)
            if s is None:
                return u.inv(tid, "bad_view")
            cols = s.split("|")
            if len(cols) != 3 or not cols[0].strip() or not u.digits(cols[2].strip()):
                return u.inv(tid, "bad_view")
            nm = cols[0].strip().lower()
            cd = int(cols[2].strip())
            if nm in deps or cd > 20:
                return u.inv(tid, "bad_view")
            if cd > max_cte:
                max_cte = cd
            deps[nm] = sorted({x.strip().lower() for x in cols[1].split(",") if x.strip()})
        indeg = {v: len([p for p in ps if p in deps]) for v, ps in deps.items()}
        children = {v: [] for v in deps}
        for v, ps in deps.items():
            for p in ps:
                if p in children:
                    children[p].append(v)
        order = []
        ready = sorted(v for v, dg in indeg.items() if dg == 0)
        while ready:
            cur = ready.pop(0)
            order.append(cur)
            for ch in children[cur]:
                indeg[ch] -= 1
                if indeg[ch] == 0:
                    ready.append(ch)
                    ready.sort()
        cyc = sorted(v for v in deps if v not in order)
        return {
            "task_id": tid,
            "status": "valid",
            "view_count": len(deps),
            "rebuild_order": order,
            "cyclic_views": cyc,
            "max_cte_depth": max_cte,
            "dag_healthy": not cyc and max_cte <= 4,
        }

    RENDER_FNS = {
        "sw-db-skip-locked-queue-lint": fn_render_skp_lck,
        "sw-db-sql-bind-param-audit": fn_render_sql_bnd,
        "sw-db-sqlite-strict-audit": fn_render_sqlt_st,
        "sw-db-trigger-side-effect-map": fn_render_trg_map,
        "sw-db-view-dependency-dag": fn_render_vw_dag,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "crn_dst": "sw-dist-cron-dst-fire-table",
        "kfk_sz": "sw-dist-kafka-topic-sizing",
        "lck_fnc": "sw-dist-lock-fencing-audit",
        "out_cdc": "sw-dist-outbox-cdc-audit",
        "sqs_dlq": "sw-dist-sqs-dlq-timeout-audit",
    }

    def fn_render_crn_dst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        cron = u.str_id(d["cron"], 60)
        tz = u.str_id(d["tz"], 40)
        sd = u.parse_date(d["start_date"])
        cnt = u.int_in(d["count"], 1, 8)
        if None in (cron, tz, sd, cnt) or tz not in ("UTC", "America/New_York", "America/Chicago", "Europe/London"):
            return u.inv(tid, "bad_input")
        parts = cron.split()
        if len(parts) != 5:
            return u.inv(tid, "bad_cron")

        def parse_f(tok, lo, hi):
            vals = set()
            for seg in tok.split(","):
                if seg == "*":
                    vals.update(range(lo, hi + 1))
                elif seg.startswith("*/") and u.digits(seg[2:]):
                    st = int(seg[2:])
                    if st < 1:
                        return None
                    vals.update(range(lo, hi + 1, st))
                elif u.digits(seg):
                    v = int(seg)
                    if not (lo <= v <= hi):
                        return None
                    vals.add(v)
                else:
                    return None
            return sorted(vals) if vals else None

        mins = parse_f(parts[0], 0, 59)
        hrs = parse_f(parts[1], 0, 23)
        doms = parse_f(parts[2], 1, 31)
        mons = parse_f(parts[3], 1, 12)
        dows = parse_f(parts[4], 0, 6)
        if None in (mins, hrs, doms, mons, dows):
            return u.inv(tid, "bad_cron")

        from datetime import date, timedelta

        def dst_dates(yr, zone):
            if zone == "UTC":
                return None, None, -1, -1
            if zone in ("America/New_York", "America/Chicago"):
                # 2nd Sunday in March (skip hour 2), 1st Sunday in Nov (ambig hour 1)
                m1 = date(yr, 3, 1)
                sun1 = 1 + (6 - m1.weekday()) % 7
                sp = date(yr, 3, sun1 + 7)
                n1 = date(yr, 11, 1)
                fl = date(yr, 11, 1 + (6 - n1.weekday()) % 7)
                return sp, fl, 2, 1
            # Europe/London: last Sunday in March (skip hour 1), last Sunday in Oct (ambig hour 1)
            m31 = date(yr, 3, 31)
            sp = m31 - timedelta(days=(m31.weekday() + 1) % 7)
            o31 = date(yr, 10, 31)
            fl = o31 - timedelta(days=(o31.weekday() + 1) % 7)
            return sp, fl, 1, 1

        fires = []
        skipped = 0
        ambig = 0
        dom_set, mon_set, dow_set = set(doms), set(mons), set(dows)
        cur = sd
        for _ in range(400):
            if len(fires) >= cnt:
                break
            # Cron dow: 0=Sunday..6=Saturday; Python weekday(): Mon=0..Sun=6
            c_dow = (cur.weekday() + 1) % 7
            if cur.month in mon_set and cur.day in dom_set and c_dow in dow_set:
                sp, fl, sp_h, fl_h = dst_dates(cur.year, tz)
                for hh in hrs:
                    for mm in mins:
                        if len(fires) >= cnt:
                            break
                        if sp is not None and cur == sp and hh == sp_h:
                            skipped += 1
                            continue
                        if fl is not None and cur == fl and hh == fl_h:
                            ambig += 1
                        fires.append(f"{cur.isoformat()} {hh:02d}:{mm:02d} {tz}")
            cur = cur + timedelta(days=1)
        if len(fires) < cnt:
            return u.inv(tid, "no_fires")
        return {
            "task_id": tid,
            "status": "valid",
            "tz": tz,
            "fires": fires,
            "skipped_count": skipped,
            "ambiguous_count": ambig,
            "cron_dst_safe": skipped == 0 and ambig == 0,
        }

    def fn_render_kfk_sz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ms = u.int_in(d["mb_sec"], 1, 10000)
        pm = u.int_in(d["prt_mb"], 1, 500)
        rf = u.int_in(d["rf_cnt"], 1, 7)
        rh = u.int_in(d["ret_hr"], 1, 8760)
        if None in (ms, pm, rf, rh):
            return u.inv(tid, "bad_input")
        prts = (ms + pm - 1) // pm
        gb = u.div_he(ms * 3600 * rh * rf, 1024)
        return {
            "task_id": tid,
            "status": "valid",
            "min_parts": prts,
            "disk_gb": gb,
            "rf_durable": rf >= 3,
        }

    def fn_render_lck_fnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tok_cur"], 1, 10**9)
        th = u.int_in(d["tok_hi"], 1, 10**9)
        lm = u.int_in(d["lease_ms"], 100, 600000)
        sm = u.int_in(d["skew_ms"], 0, 60000)
        if None in (tc, th, lm, sm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tok_delta": tc - th,
            "accept_write": tc >= th and lm > 2 * sm,
        }

    def fn_render_out_cdc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["evt_tot"], 1, 10**7)
        pc = u.int_in(d["pub_cnt"], 0, 10**7)
        pn = u.int_in(d["pend_cnt"], 0, 10**7)
        dc = u.int_in(d["dup_cnt"], 0, 10**7)
        if None in (et, pc, pn, dc) or pc + pn != et or dc > pc:
            return u.inv(tid, "bad_input")
        pct = u.div_he(pc * 100, et)
        return {
            "task_id": tid,
            "status": "valid",
            "pub_pct": pct,
            "cdc_caught_up": pn == 0,
        }

    def fn_render_sqs_dlq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["vis_sec"], 1, 43200)
        rs = u.int_in(d["run_sec"], 1, 7200)
        mr = u.int_in(d["max_rcv"], 1, 100)
        do = u.int_in(d["dlq_on"], 0, 1)
        if None in (vs, rs, mr, do):
            return u.inv(tid, "bad_input")
        rec_v = rs * 6
        return {
            "task_id": tid,
            "status": "valid",
            "min_vis_sec": rec_v,
            "sqs_safe": vs >= rec_v and mr <= 5 and do == 1,
        }

    RENDER_FNS = {
        "sw-dist-cron-dst-fire-table": fn_render_crn_dst,
        "sw-dist-kafka-topic-sizing": fn_render_kfk_sz,
        "sw-dist-lock-fencing-audit": fn_render_lck_fnc,
        "sw-dist-outbox-cdc-audit": fn_render_out_cdc,
        "sw-dist-sqs-dlq-timeout-audit": fn_render_sqs_dlq,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "log_pii": "sw-obs-json-log-pii-redaction",
        "prm_crd": "sw-obs-prom-metric-cardinality",
        "trc_hdr": "sw-obs-traceparent-header-vectors",
        "wh_hmac": "webhook-hmac-test-vectors",
        "wh_rty": "webhook-retry-backoff-plan",
    }

    def fn_render_log_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["logs"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        sec_keys = {"password", "secret", "token", "api_key", "ssn", "auth"}
        seen_e = set()
        sec_l = []
        em_l = []
        pat_l = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 2:
                return u.inv(tid, "bad_input")
            eid, kvs = cols
            if not eid or eid in seen_e or not kvs or not all(ch.isalnum() or ch in "_-" for ch in eid):
                return u.inv(tid, "bad_input")
            seen_k = set()
            for pair in kvs.split(","):
                p = pair.strip()
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in seen_k or not all(ch.isalnum() or ch in "_-" for ch in k):
                    return u.inv(tid, "bad_input")
                seen_k.add(k)
                if v in ("[REDACTED]", "***"):
                    continue
                tag = eid + ":" + k
                if k.lower() in sec_keys:
                    sec_l.append(tag)
                if "@" in v and v.count("@") == 1 and " " not in v:
                    loc, dom = v.split("@", 1)
                    if loc and "." in dom and not dom.startswith(".") and not dom.endswith("."):
                        em_l.append(tag)
                is_ssn = (
                    len(v) == 11 and v[3] == "-" and v[6] == "-"
                    and u.digits(v[0:3]) and u.digits(v[4:6]) and u.digits(v[7:11])
                )
                if is_ssn or v.startswith("sk_live_") or v.startswith("ghp_") or v.startswith("AKIA"):
                    pat_l.append(tag)
            if not seen_k:
                return u.inv(tid, "bad_input")
            seen_e.add(eid)
            cnt += 1
        if cnt == 0:
            return u.inv(tid, "bad_input")
        sec_l.sort()
        em_l.sort()
        pat_l.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": cnt,
            "secret_leaks": sec_l,
            "email_leaks": em_l,
            "pattern_leaks": pat_l,
            "redaction_ok": (not sec_l) and (not em_l) and (not pat_l),
        }

    def fn_render_prm_crd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        la = u.int_in(d["lbl_a"], 1, 10000)
        lb = u.int_in(d["lbl_b"], 1, 10000)
        lc = u.int_in(d["lbl_c"], 1, 10000)
        cs = u.int_in(d["cap_ser"], 100, 10**7)
        if None in (la, lb, lc, cs):
            return u.inv(tid, "bad_input")
        ser = la * lb * lc
        return {
            "task_id": tid,
            "status": "valid",
            "series_cnt": ser,
            "card_safe": ser <= cs,
        }

    def fn_render_trc_hdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["headers"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        hx = set("0123456789abcdef")
        seen = set()
        valids = []
        invalids = []
        reasons = []
        sampled = 0
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 2:
                return u.inv(tid, "bad_input")
            hid, tp = cols
            if not hid or hid in seen or not tp or not all(ch.isalnum() or ch in "_-" for ch in hid) or " " in tp:
                return u.inv(tid, "bad_input")
            seen.add(hid)
            cnt += 1
            parts = tp.split("-")
            err = None
            if len(parts) != 4:
                err = "format"
            else:
                ver, trid, pid, flg = parts
                if len(ver) != 2 or not set(ver).issubset(hx) or ver == "ff":
                    err = "version"
                elif len(trid) != 32 or not set(trid).issubset(hx) or trid == "0" * 32:
                    err = "trace_id"
                elif len(pid) != 16 or not set(pid).issubset(hx) or pid == "0" * 16:
                    err = "parent_id"
                elif len(flg) != 2 or not set(flg).issubset(hx):
                    err = "flags"
            if err is None:
                valids.append(hid)
                if int(parts[3], 16) & 1:
                    sampled += 1
            else:
                invalids.append(hid)
                reasons.append(hid + ":" + err)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        valids.sort()
        invalids.sort()
        reasons.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "header_count": cnt,
            "valid_ids": valids,
            "invalid_ids": invalids,
            "error_reasons": reasons,
            "sampled_count": sampled,
            "all_valid": len(invalids) == 0,
        }

    def fn_render_wh_hmac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["vec_tot"], 1, 500)
        so = u.int_in(d["sig_ok"], 0, 500)
        sk = u.int_in(d["skew_s"], 0, 3600)
        ms = u.int_in(d["max_skew"], 30, 3600)
        if None in (vt, so, sk, ms) or so > vt:
            return u.inv(tid, "bad_input")
        fail = vt - so
        return {
            "task_id": tid,
            "status": "valid",
            "sig_fails": fail,
            "hmac_pass": fail == 0 and sk <= ms,
        }

    def fn_render_wh_rty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bs = u.int_in(d["base_s"], 1, 300)
        an = u.int_in(d["att_num"], 1, 12)
        cs = u.int_in(d["cap_s"], 10, 86400)
        ma = u.int_in(d["max_att"], 1, 20)
        if None in (bs, an, cs, ma):
            return u.inv(tid, "bad_input")
        delay = min(cs, bs * (1 << (an - 1)))
        return {
            "task_id": tid,
            "status": "valid",
            "delay_sec": delay,
            "can_retry": an <= ma,
        }

    RENDER_FNS = {
        "sw-obs-json-log-pii-redaction": fn_render_log_pii,
        "sw-obs-prom-metric-cardinality": fn_render_prm_crd,
        "sw-obs-traceparent-header-vectors": fn_render_trc_hdr,
        "webhook-hmac-test-vectors": fn_render_wh_hmac,
        "webhook-retry-backoff-plan": fn_render_wh_rty,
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
