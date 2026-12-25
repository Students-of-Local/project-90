#!/usr/bin/env python3
"""Clean-room independent verifier for sw-db-pg-plan-skew-nodes."""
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

    def fn_check_pg_skew(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["est_rows"], 1, 10**8)
        a = u.int_in(d["act_rows"], 1, 10**8)
        m = u.int_in(d["max_rat"], 2, 1000)
        n = u.int_in(d["nod_cnt"], 1, 500)
        if any(x is None for x in (e, a, m, n)):
            return u.inv(tid, "bad_input")

        def rhe(num, den):
            k, rem = divmod(num, den)
            if 2 * rem > den or (2 * rem == den and (k & 1)):
                k += 1
            return k

        big = e if e >= a else a
        sml = a if e >= a else e
        r = rhe(big, sml)
        return {
            "task_id": tid,
            "status": "valid",
            "skew_ratio": r,
            "needs_analyze": not (r <= m),
        }

    def fn_check_pii_col(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ds = u.str_id(d["ddl"], 220)
        cs = u.str_id(d["catalog"], 220)
        if ds is None or cs is None:
            return u.inv(tid, "bad_input")
        dset = set()
        for item in ds.split("|"):
            s = item.strip()
            if not s or "(" not in s or not s.endswith(")"):
                return u.inv(tid, "bad_ddl")
            i = s.find("(")
            t = s[:i].strip().lower()
            cs_l = [x.strip().lower() for x in s[i + 1:-1].split(",") if x.strip()]
            if not t or not cs_l:
                return u.inv(tid, "bad_ddl")
            for x in cs_l:
                dset.add(f"{t}.{x}")
        ok_cls = {"public", "internal", "confidential", "pii", "restricted"}
        cset = set()
        for item in cs.split("|"):
            s = item.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_cat")
            k, v = s.split("=", 1)
            k, v = k.strip().lower(), v.strip().lower()
            if "." not in k or v not in ok_cls:
                return u.inv(tid, "bad_cat")
            cset.add(k)
        unc = sorted(x for x in dset if x not in cset)
        stl = sorted(x for x in cset if x not in dset)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cols": len(dset),
            "unclassified_cols": unc,
            "stale_catalog_cols": stl,
            "catalog_ok": len(unc) == 0 and len(stl) == 0,
        }

    def fn_check_pg_lck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["sql"], 240)
        if src is None:
            return u.inv(tid, "bad_sql")
        lines = [" ".join(x.strip().upper().split()) for x in src.split(";") if x.strip()]
        if not lines:
            return u.inv(tid, "bad_sql")
        bad = set()
        alt = lt = False
        for ln in lines:
            if ln.startswith("SET LOCK_TIMEOUT"):
                lt = True
            elif (ln.startswith("CREATE INDEX") or ln.startswith("CREATE UNIQUE INDEX")) and "CONCURRENTLY" not in ln:
                bad.add("non_conc_idx")
            elif ln.startswith("DROP INDEX") and "CONCURRENTLY" not in ln:
                bad.add("non_conc_drop")
            elif ln.startswith("ALTER TABLE"):
                alt = True
                if "ALTER COLUMN" in ln and "TYPE " in ln:
                    bad.add("table_rewrite")
                if "ADD CONSTRAINT" in ln and "NOT VALID" not in ln:
                    bad.add("unval_constr")
        if alt and not lt:
            bad.add("no_lock_to")
        hl = sorted(bad)
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(lines),
            "hazards": hl,
            "ddl_online": not hl,
        }

    def fn_check_rep_lag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        rt = u.str_id(d["replicas"], 160)
        et = u.str_id(d["endpoints"], 220)
        if rt is None or et is None:
            return u.inv(tid, "bad_input")
        rnames = set()
        best_r = "none"
        best_l = -1
        for rec in rt.split("|"):
            ps = rec.strip().split(";")
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            nm, lg_s, st = (x.strip() for x in ps)
            lg = u.csv_int(lg_s, 0, 60000)
            if not nm or nm in rnames or lg is None or st not in ("up", "down"):
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            rnames.add(nm)
            if st == "up" and (best_l < 0 or lg < best_l or (lg == best_l and nm < best_r)):
                best_l = lg
                best_r = nm
        if not rnames:
            return u.inv(tid, "bad_input")
        eps = set()
        p_list = []
        r_list = []
        f_list = []
        n = 0
        for rec in et.split("|"):
            ps = rec.strip().split(";")
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            ep, kd, tol_s = (x.strip() for x in ps)
            tol = u.csv_int(tol_s, 0, 60000)
            if not ep or ep in eps or kd not in ("write", "ryw", "read", "analytics") or tol is None:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-/") for c in ep):
                return u.inv(tid, "bad_input")
            eps.add(ep)
            n += 1
            if kd == "write" or kd == "ryw":
                p_list.append(ep)
            elif best_l >= 0 and best_l <= tol:
                r_list.append(ep)
            else:
                p_list.append(ep)
                f_list.append(ep)
        if n < 1:
            return u.inv(tid, "bad_input")
        p_list.sort()
        r_list.sort()
        f_list.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "endpoint_count": n,
            "best_replica": best_r,
            "primary_routes": p_list,
            "replica_routes": r_list,
            "lag_fallbacks": f_list,
            "replica_used": bool(r_list),
        }

    def fn_check_sed_top(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["tables"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        deps = {}
        for item in arr:
            st = u.str_id(item, 100)
            if st is None or "|" not in st:
                return u.inv(tid, "bad_tbl")
            t, pcsv = st.split("|", 1)
            t = t.strip().lower()
            if not t or t in deps:
                return u.inv(tid, "bad_tbl")
            deps[t] = {x.strip().lower() for x in pcsv.split(",") if x.strip()}
        mp = sorted({p for s in deps.values() for p in s if p not in deps})
        placed = []
        placed_set = set()
        rem = set(deps.keys())
        while True:
            avail = sorted(t for t in rem if all(p in placed_set for p in deps[t] if p in deps))
            if not avail:
                break
            nxt = avail[0]
            placed.append(nxt)
            placed_set.add(nxt)
            rem.remove(nxt)
        cyc = sorted(rem)
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": len(deps),
            "insert_order": placed,
            "missing_parents": mp,
            "cycle_tables": cyc,
            "topo_valid": len(cyc) == 0 and len(mp) == 0,
        }

    CHECK_FNS = {
        "sw-db-pg-plan-skew-nodes": fn_check_pg_skew,
        "sw-db-pii-column-catalog-audit": fn_check_pii_col,
        "sw-db-postgres-lock-hazard-lint": fn_check_pg_lck,
        "sw-db-read-replica-lag-routing": fn_check_rep_lag,
        "sw-db-seed-topo-insert-order": fn_check_sed_top,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "skp_lck": "sw-db-skip-locked-queue-lint",
        "sql_bnd": "sw-db-sql-bind-param-audit",
        "sqlt_st": "sw-db-sqlite-strict-audit",
        "trg_map": "sw-db-trigger-side-effect-map",
        "vw_dag": "sw-db-view-dependency-dag",
    }

    def fn_check_skp_lck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["worker_sql"], 240)
        ix = d["indexes"]
        if src is None or type(ix) is not list or len(ix) > 20 or not all(u.str_id(x, 80) is not None for x in ix):
            return u.inv(tid, "bad_input")
        norm = " ".join(src.upper().split())
        if not norm.startswith("SELECT "):
            return u.inv(tid, "bad_sql")
        iss = []
        if "FOR UPDATE" not in norm:
            iss.append("no_for_upd")
        if "SKIP LOCKED" not in norm:
            iss.append("no_skip_lck")
        if "LIMIT " not in norm:
            iss.append("no_limit")
        if "ORDER BY " not in norm:
            iss.append("no_order_by")
        if not any(("state" in s.lower() or "status" in s.lower()) for s in ix):
            iss.append("no_q_idx")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "findings": iss,
            "queue_safe": not iss,
        }

    def fn_check_sql_bnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["sql"], 220)
        ar, ex = d["args"], d["expected_types"]
        if src is None or type(ar) is not list or type(ex) is not list or len(ar) > 20 or len(ex) > 20:
            return u.inv(tid, "bad_input")
        ok_t = {"int", "str", "bool", "date", "uuid"}
        if not all(type(x) is str and x in ok_t for x in ar) or not all(type(x) is str and x in ok_t for x in ex):
            return u.inv(tid, "bad_type")
        sq = False
        p_set = set()
        p, ln = 0, len(src)
        while p < ln:
            ch = src[p]
            if ch == "'":
                sq = not sq
                p += 1
            elif not sq and ch == "$":
                q = p + 1
                while q < ln and "0" <= src[q] <= "9":
                    q += 1
                if q > p + 1:
                    p_set.add(int(src[p + 1:q]))
                p = q
            else:
                p += 1
        if sq:
            return u.inv(tid, "bad_sql")
        hi = max(p_set) if p_set else 0
        iss = []
        if "%s" in src or "||" in src or "{0}" in src:
            iss.append("raw_interp")
        if p_set and (0 in p_set or len(p_set) != hi):
            iss.append("gap_params")
        if len(ar) != hi or len(ex) != hi:
            iss.append("arity_err")
        elif any(a != b for a, b in zip(ar, ex)):
            iss.append("type_err")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "param_count": hi,
            "arg_count": len(ar),
            "findings": iss,
            "bind_clean": not iss,
        }

    def fn_check_sqlt_st(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tables"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        valid_t = ("INT", "INTEGER", "REAL", "TEXT", "BLOB", "ANY")
        tbls = set()
        ms = []
        bt = []
        wr = []
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 4:
                return u.inv(tid, "bad_input")
            tn, col_raw, pk, opt_raw = (x.strip() for x in ps)
            if not tn or tn in tbls or pk not in ("int", "text", "composite", "none") or not opt_raw:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c == "_") for c in tn):
                return u.inv(tid, "bad_input")
            oset = set()
            if opt_raw != "none":
                for tok in opt_raw.split(","):
                    ot = tok.strip().lower()
                    if ot not in ("strict", "without_rowid"):
                        return u.inv(tid, "bad_input")
                    oset.add(ot)
            if "without_rowid" in oset and pk == "none":
                return u.inv(tid, "bad_input")
            seen_c = set()
            for tok in col_raw.split(","):
                t = tok.strip()
                cl = t.find(":")
                if cl <= 0:
                    return u.inv(tid, "bad_input")
                cn, tp = t[:cl].strip(), t[cl + 1:].strip().upper()
                if not cn or cn in seen_c or not tp or any(not (c.isalnum() or c == "_") for c in cn + tp):
                    return u.inv(tid, "bad_input")
                seen_c.add(cn)
                if tp not in valid_t:
                    bt.append(f"{tn}.{cn}")
            if not seen_c:
                return u.inv(tid, "bad_input")
            tbls.add(tn)
            n += 1
            if "strict" not in oset:
                ms.append(tn)
            if pk in ("text", "composite") and "without_rowid" not in oset:
                wr.append(tn)
        if n < 1:
            return u.inv(tid, "bad_input")
        ms.sort()
        bt.sort()
        wr.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": n,
            "missing_strict": ms,
            "non_strict_types": bt,
            "without_rowid_candidates": wr,
            "strict_ok": not (ms or bt),
        }

    def fn_check_trg_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["triggers"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        g = {}
        ed = set()
        for item in arr:
            st = u.str_id(item, 100)
            if st is None:
                return u.inv(tid, "bad_trg")
            ps = st.split("|")
            if len(ps) != 3 or not ps[0].strip() or not ps[1].strip():
                return u.inv(tid, "bad_trg")
            a = ps[1].strip().lower()
            g.setdefault(a, set())
            for b in ps[2].split(","):
                b = b.strip().lower()
                if b:
                    g[a].add(b)
                    g.setdefault(b, set())
                    ed.add(f"{a}->{b}")
        nodes = sorted(g)
        idx = {nm: i for i, nm in enumerate(nodes)}
        n = len(nodes)
        rm = [[False] * n for _ in range(n)]
        for i, nm in enumerate(nodes):
            for nb in g[nm]:
                rm[i][idx[nb]] = True
        for k in range(n):
            for i in range(n):
                if rm[i][k]:
                    for j in range(n):
                        if rm[k][j]:
                            rm[i][j] = True
        cyc = [nodes[i] for i in range(n) if rm[i][i]]
        if cyc:
            md = n
        else:
            # Longest path in DAG via iterative relaxation
            dist = {nm: 0 for nm in nodes}
            for _ in range(n):
                changed = False
                for nm in nodes:
                    for nb in g[nm]:
                        if dist[nm] + 1 > dist[nb]:
                            dist[nb] = dist[nm] + 1
                            changed = True
                if not changed:
                    break
            md = max(dist.values()) if dist else 0
        return {
            "task_id": tid,
            "status": "valid",
            "trigger_count": len(arr),
            "edges": sorted(ed),
            "max_cascade_depth": md,
            "recursive_tables": cyc,
            "trg_safe": len(cyc) == 0 and md <= 3,
        }

    def fn_check_vw_dag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["views"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        mp = {}
        hi_c = 0
        for item in arr:
            st = u.str_id(item, 100)
            if st is None:
                return u.inv(tid, "bad_view")
            ps = st.split("|")
            if len(ps) != 3 or not ps[0].strip() or not u.digits(ps[2].strip()):
                return u.inv(tid, "bad_view")
            vn, cd = ps[0].strip().lower(), int(ps[2].strip())
            if vn in mp or cd > 20:
                return u.inv(tid, "bad_view")
            hi_c = cd if cd > hi_c else hi_c
            mp[vn] = {x.strip().lower() for x in ps[1].split(",") if x.strip()}
        out = []
        done = set()
        rem = set(mp)
        while True:
            av = sorted(v for v in rem if all(p in done for p in mp[v] if p in mp))
            if not av:
                break
            nxt = av[0]
            out.append(nxt)
            done.add(nxt)
            rem.remove(nxt)
        cy = sorted(rem)
        return {
            "task_id": tid,
            "status": "valid",
            "view_count": len(mp),
            "rebuild_order": out,
            "cyclic_views": cy,
            "max_cte_depth": hi_c,
            "dag_healthy": len(cy) == 0 and hi_c <= 4,
        }

    CHECK_FNS = {
        "sw-db-skip-locked-queue-lint": fn_check_skp_lck,
        "sw-db-sql-bind-param-audit": fn_check_sql_bnd,
        "sw-db-sqlite-strict-audit": fn_check_sqlt_st,
        "sw-db-trigger-side-effect-map": fn_check_trg_map,
        "sw-db-view-dependency-dag": fn_check_vw_dag,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "crn_dst": "sw-dist-cron-dst-fire-table",
        "kfk_sz": "sw-dist-kafka-topic-sizing",
        "lck_fnc": "sw-dist-lock-fencing-audit",
        "out_cdc": "sw-dist-outbox-cdc-audit",
        "sqs_dlq": "sw-dist-sqs-dlq-timeout-audit",
    }

    def fn_check_crn_dst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        cr = u.str_id(d["cron"], 60)
        tz = u.str_id(d["tz"], 40)
        sdate = u.parse_date(d["start_date"])
        n_want = u.int_in(d["count"], 1, 8)
        if any(x is None for x in (cr, tz, sdate, n_want)) or tz not in ("UTC", "America/New_York", "America/Chicago", "Europe/London"):
            return u.inv(tid, "bad_input")
        flds = cr.split()
        if len(flds) != 5:
            return u.inv(tid, "bad_cron")

        def expand(s, lo, hi):
            out = set()
            for p in s.split(","):
                if p == "*":
                    for v in range(lo, hi + 1):
                        out.add(v)
                elif p.startswith("*/") and u.digits(p[2:]) and int(p[2:]) >= 1:
                    for v in range(lo, hi + 1, int(p[2:])):
                        out.add(v)
                elif u.digits(p) and lo <= int(p) <= hi:
                    out.add(int(p))
                else:
                    return None
            return sorted(out) if out else None

        ms = expand(flds[0], 0, 59)
        hs = expand(flds[1], 0, 23)
        ds = expand(flds[2], 1, 31)
        mos = expand(flds[3], 1, 12)
        ws = expand(flds[4], 0, 6)
        if any(x is None for x in (ms, hs, ds, mos, ws)):
            return u.inv(tid, "bad_cron")

        from datetime import date, timedelta

        def dst_info(y, z):
            if z == "UTC":
                return None, None, -1, -1
            if z == "Europe/London":
                d1 = date(y, 3, 31)
                while d1.weekday() != 6:
                    d1 -= timedelta(days=1)
                d2 = date(y, 10, 31)
                while d2.weekday() != 6:
                    d2 -= timedelta(days=1)
                return d1, d2, 1, 1
            d1 = date(y, 3, 1)
            suns = 0
            while True:
                if d1.weekday() == 6:
                    suns += 1
                    if suns == 2:
                        break
                d1 += timedelta(days=1)
            d2 = date(y, 11, 1)
            while d2.weekday() != 6:
                d2 += timedelta(days=1)
            return d1, d2, 2, 1

        res = []
        sk = am = 0
        day = sdate
        for _ in range(400):
            if len(res) == n_want:
                break
            dow = 0 if day.weekday() == 6 else day.weekday() + 1
            if day.month in mos and day.day in ds and dow in ws:
                sp, fl, sh, fh = dst_info(day.year, tz)
                for h in hs:
                    for m in ms:
                        if len(res) == n_want:
                            break
                        if sp and day == sp and h == sh:
                            sk += 1
                            continue
                        if fl and day == fl and h == fh:
                            am += 1
                        res.append(f"{day.isoformat()} {h:02d}:{m:02d} {tz}")
            day += timedelta(days=1)
        if len(res) < n_want:
            return u.inv(tid, "no_fires")
        return {
            "task_id": tid,
            "status": "valid",
            "tz": tz,
            "fires": res,
            "skipped_count": sk,
            "ambiguous_count": am,
            "cron_dst_safe": (sk + am) == 0,
        }

    def fn_check_kfk_sz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mb_sec"], 1, 10000)
        p = u.int_in(d["prt_mb"], 1, 500)
        r = u.int_in(d["rf_cnt"], 1, 7)
        h = u.int_in(d["ret_hr"], 1, 8760)
        if any(x is None for x in (m, p, r, h)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        q, rem = divmod(m, p)
        cnt = q + (1 if rem > 0 else 0)
        cap_g = rhe(m * r * h * 3600, 1024)
        return {
            "task_id": tid,
            "status": "valid",
            "min_parts": cnt,
            "disk_gb": cap_g,
            "rf_durable": not (r < 3),
        }

    def fn_check_lck_fnc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["tok_cur"], 1, 10**9)
        h = u.int_in(d["tok_hi"], 1, 10**9)
        l = u.int_in(d["lease_ms"], 100, 600000)
        s = u.int_in(d["skew_ms"], 0, 60000)
        if any(x is None for x in (c, h, l, s)):
            return u.inv(tid, "bad_input")
        gap = c - h
        return {
            "task_id": tid,
            "status": "valid",
            "tok_delta": gap,
            "accept_write": not (gap < 0) and (l > s + s),
        }

    def fn_check_out_cdc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["evt_tot"], 1, 10**7)
        p = u.int_in(d["pub_cnt"], 0, 10**7)
        q = u.int_in(d["pend_cnt"], 0, 10**7)
        dp = u.int_in(d["dup_cnt"], 0, 10**7)
        if any(x is None for x in (e, p, q, dp)) or (p + q) != e or dp > p:
            return u.inv(tid, "bad_input")

        def rhe(n, den):
            k, rem = divmod(n, den)
            if 2 * rem > den or (2 * rem == den and (k & 1)):
                k += 1
            return k

        rate = rhe(p * 100, e)
        return {
            "task_id": tid,
            "status": "valid",
            "pub_pct": rate,
            "cdc_caught_up": not (q >= 1),
        }

    def fn_check_sqs_dlq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vis_sec"], 1, 43200)
        r = u.int_in(d["run_sec"], 1, 7200)
        m = u.int_in(d["max_rcv"], 1, 100)
        dl = u.int_in(d["dlq_on"], 0, 1)
        if any(x is None for x in (v, r, m, dl)):
            return u.inv(tid, "bad_input")
        floor_v = 6 * r
        return {
            "task_id": tid,
            "status": "valid",
            "min_vis_sec": floor_v,
            "sqs_safe": not (v < floor_v) and not (m > 5) and (dl > 0),
        }

    CHECK_FNS = {
        "sw-dist-cron-dst-fire-table": fn_check_crn_dst,
        "sw-dist-kafka-topic-sizing": fn_check_kfk_sz,
        "sw-dist-lock-fencing-audit": fn_check_lck_fnc,
        "sw-dist-outbox-cdc-audit": fn_check_out_cdc,
        "sw-dist-sqs-dlq-timeout-audit": fn_check_sqs_dlq,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "log_pii": "sw-obs-json-log-pii-redaction",
        "prm_crd": "sw-obs-prom-metric-cardinality",
        "trc_hdr": "sw-obs-traceparent-header-vectors",
        "wh_hmac": "webhook-hmac-test-vectors",
        "wh_rty": "webhook-retry-backoff-plan",
    }

    def fn_check_log_pii(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["logs"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        sens = ("password", "secret", "token", "api_key", "ssn", "auth")
        eids = set()
        sl = []
        el = []
        pl = []
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 2:
                return u.inv(tid, "bad_input")
            eid, body = ps[0].strip(), ps[1].strip()
            if not eid or eid in eids or not body or any(not (c.isalnum() or c in "_-") for c in eid):
                return u.inv(tid, "bad_input")
            flds = set()
            for tok in body.split(","):
                s = tok.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in flds or any(not (c.isalnum() or c in "_-") for c in k):
                    return u.inv(tid, "bad_input")
                flds.add(k)
                if v == "[REDACTED]" or v == "***":
                    continue
                ref = f"{eid}:{k}"
                if k.lower() in sens:
                    sl.append(ref)
                at = v.find("@")
                if at > 0 and v.count("@") == 1 and " " not in v:
                    dm = v[at + 1:]
                    if "." in dm and dm[0] != "." and dm[-1] != ".":
                        el.append(ref)
                ssn = (
                    len(v) == 11 and v[3] == "-" and v[6] == "-"
                    and u.digits(v[:3]) and u.digits(v[4:6]) and u.digits(v[7:])
                )
                if ssn or v[:8] == "sk_live_" or v[:4] == "ghp_" or v[:4] == "AKIA":
                    pl.append(ref)
            if not flds:
                return u.inv(tid, "bad_input")
            eids.add(eid)
            n += 1
        if n < 1:
            return u.inv(tid, "bad_input")
        sl.sort()
        el.sort()
        pl.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": n,
            "secret_leaks": sl,
            "email_leaks": el,
            "pattern_leaks": pl,
            "redaction_ok": not (sl or el or pl),
        }

    def fn_check_prm_crd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["lbl_a"], 1, 10000)
        b = u.int_in(d["lbl_b"], 1, 10000)
        c = u.int_in(d["lbl_c"], 1, 10000)
        m = u.int_in(d["cap_ser"], 100, 10**7)
        if any(x is None for x in (a, b, c, m)):
            return u.inv(tid, "bad_input")
        prod = a * b * c
        return {
            "task_id": tid,
            "status": "valid",
            "series_cnt": prod,
            "card_safe": not (prod > m),
        }

    def fn_check_trc_hdr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["headers"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        hexchars = "0123456789abcdef"
        def is_lhex(s, n):
            return len(s) == n and all(c in hexchars for c in s)
        ids = set()
        ok_ids = []
        bad_ids = []
        errs = []
        samp = 0
        total = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 2:
                return u.inv(tid, "bad_input")
            hid, val = ps[0].strip(), ps[1].strip()
            if not hid or hid in ids or not val or " " in val or any(not (c.isalnum() or c in "_-") for c in hid):
                return u.inv(tid, "bad_input")
            ids.add(hid)
            total += 1
            segs = val.split("-")
            why = ""
            if len(segs) != 4:
                why = "format"
            elif not is_lhex(segs[0], 2) or segs[0] == "ff":
                why = "version"
            elif not is_lhex(segs[1], 32) or all(c == "0" for c in segs[1]):
                why = "trace_id"
            elif not is_lhex(segs[2], 16) or all(c == "0" for c in segs[2]):
                why = "parent_id"
            elif not is_lhex(segs[3], 2):
                why = "flags"
            if not why:
                ok_ids.append(hid)
                if (int(segs[3], 16) % 2) == 1:
                    samp += 1
            else:
                bad_ids.append(hid)
                errs.append(f"{hid}:{why}")
        if total < 1:
            return u.inv(tid, "bad_input")
        ok_ids.sort()
        bad_ids.sort()
        errs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "header_count": total,
            "valid_ids": ok_ids,
            "invalid_ids": bad_ids,
            "error_reasons": errs,
            "sampled_count": samp,
            "all_valid": not bad_ids,
        }

    def fn_check_wh_hmac(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vec_tot"], 1, 500)
        s = u.int_in(d["sig_ok"], 0, 500)
        k = u.int_in(d["skew_s"], 0, 3600)
        m = u.int_in(d["max_skew"], 30, 3600)
        if any(x is None for x in (v, s, k, m)) or s > v:
            return u.inv(tid, "bad_input")
        bad = v - s
        return {
            "task_id": tid,
            "status": "valid",
            "sig_fails": bad,
            "hmac_pass": not (bad >= 1) and not (k > m),
        }

    def fn_check_wh_rty(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_s"], 1, 300)
        a = u.int_in(d["att_num"], 1, 12)
        c = u.int_in(d["cap_s"], 10, 86400)
        m = u.int_in(d["max_att"], 1, 20)
        if any(x is None for x in (b, a, c, m)):
            return u.inv(tid, "bad_input")
        raw = b * (2 ** (a - 1))
        wait = c if raw > c else raw
        return {
            "task_id": tid,
            "status": "valid",
            "delay_sec": wait,
            "can_retry": not (a > m),
        }

    CHECK_FNS = {
        "sw-obs-json-log-pii-redaction": fn_check_log_pii,
        "sw-obs-prom-metric-cardinality": fn_check_prm_crd,
        "sw-obs-traceparent-header-vectors": fn_check_trc_hdr,
        "webhook-hmac-test-vectors": fn_check_wh_hmac,
        "webhook-retry-backoff-plan": fn_check_wh_rty,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Database query-plan JSON tree to >=10x row-estimate skew & spill audit": "sw-db-pg-plan-skew-nodes",
  "Database schema DDL + data-classification YAML to unclassified-column diff": "sw-db-pii-column-catalog-audit",
  "Postgres migration SQL files to ACCESS EXCLUSIVE lock-hazard report": "sw-db-postgres-lock-hazard-lint",
  "Endpoint list (read-your-writes vs analytics) to primary/replica route map": "sw-db-read-replica-lag-routing",
  "SQL table DDL + seed JSON fixtures to FK-safe topological insert order": "sw-db-seed-topo-insert-order",
  "Postgres job-queue table DDL & worker SQL to SKIP LOCKED safety audit": "sw-db-skip-locked-queue-lint",
  "Parameterized SQL files + callsite arg tuples to arity & type mismatch": "sw-db-sql-bind-param-audit",
  "SQLite CREATE TABLE DDL to STRICT mode & WITHOUT ROWID eligibility": "sw-db-sqlite-strict-audit",
  "SQL CREATE TRIGGER & function definitions to table-mutation DAG": "sw-db-trigger-side-effect-map",
  "SQL CREATE VIEW definitions to ordered rebuild DAG & CTE depth check": "sw-db-view-dependency-dag",
  "5-field cron expression + IANA timezone to DST-aware next-N timestamps": "sw-dist-cron-dst-fire-table",
  "Throughput MB/s, consumers & retention days to Kafka topic config JSON": "sw-dist-kafka-topic-sizing",
  "Distributed lock acquire/renew/release spec to fencing-token safety check": "sw-dist-lock-fencing-audit",
  "Transactional outbox DDL + consumer handlers to idempotency & index check": "sw-dist-outbox-cdc-audit",
  "SQS/worker lambda configs to visibility-timeout & DLQ redrive audit": "sw-dist-sqs-dlq-timeout-audit",
  "Structured JSON log samples to unredacted PII & secret token report": "sw-obs-json-log-pii-redaction",
  "Prometheus metric definitions + label specs to cardinality & naming lint": "sw-obs-prom-metric-cardinality",
  "W3C traceparent / tracestate specs to valid & malformed parser vectors": "sw-obs-traceparent-header-vectors",
  "Webhook secret & sample JSON bodies to exact SHA-256 HMAC test vectors": "webhook-hmac-test-vectors",
  "SLA & max-window spec to exponential-backoff & jitter schedule table": "webhook-retry-backoff-plan"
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
