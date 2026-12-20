#!/usr/bin/env python3
"""Clean-room independent verifier for ab-test-stats-card."""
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
  "ab-test-stats-card": "ab-test-stats-card",
  "dag-topo-cycle-check": "dag-topo-cycle-check",
  "dbt-metric-yaml": "dbt-metric-yaml",
  "funnel-cohort-math": "funnel-cohort-math",
  "grok-log-pattern-synth": "grok-log-pattern-synth",
  "onet-14644-create-maintain-databases-known-test": "onet-14644-create-maintain-databases-known-test",
  "onet-14673-identify-data-hardware-software-components": "onet-14673-identify-data-hardware-software-components",
  "onet-14704-develop-databases-support-web-applications": "onet-14704-develop-databases-support-web-applications",
  "onet-14728-document-technical-factors-server-load": "onet-14728-document-technical-factors-server-load",
  "onet-14749-track-compile-analyze-web-site": "onet-14749-track-compile-analyze-web-site",
  "onet-16101-identify-evaluate-recommend-hardware-software": "onet-16101-identify-evaluate-recommend-hardware-software",
  "onet-16104-identify-correct-deviations-database-development": "onet-16104-identify-correct-deviations-database-development",
  "onet-16105-document-communicate-database-schemas-accepted": "onet-16105-document-communicate-database-schemas-accepted",
  "onet-16106-develop-maintain-archived-procedural-codes": "onet-16106-develop-maintain-archived-procedural-codes",
  "onet-16108-develop-data-models-applications-metadata": "onet-16108-develop-data-models-applications-metadata",
  "onet-16110-design-database-applications-interfaces-data": "onet-16110-design-database-applications-interfaces-data",
  "onet-16112-create-enforce-database-development-standards": "onet-16112-create-enforce-database-development-standards",
  "onet-16114-develop-database-architectural-strategies-modelin": "onet-16114-develop-database-architectural-strategies-modelin",
  "onet-16115-develop-document-database-architectures": "onet-16115-develop-document-database-architectures",
  "onet-16116-test-software-applications-software-enhancements": "onet-16116-test-software-applications-software-enhancements"
}
REQ_FIELDS = {
  "ab-test-stats-card": [
    "ctrl_n",
    "ctrl_conv",
    "var_n",
    "var_conv"
  ],
  "dag-topo-cycle-check": [
    "nodes",
    "edge_a",
    "edge_b"
  ],
  "dbt-metric-yaml": [
    "metric_name",
    "agg_fn",
    "expr_col",
    "grain"
  ],
  "funnel-cohort-math": [
    "step1",
    "step2",
    "step3"
  ],
  "grok-log-pattern-synth": [
    "log_level",
    "status_code",
    "latency_ms"
  ],
  "onet-14644-create-maintain-databases-known-test": [
    "open_sev1",
    "open_sev2",
    "closed_wk"
  ],
  "onet-14673-identify-data-hardware-software-components": [
    "ram_gb",
    "cpu_cores",
    "req_tps"
  ],
  "onet-14704-develop-databases-support-web-applications": [
    "tables",
    "fk_links",
    "indexed_fk"
  ],
  "onet-14728-document-technical-factors-server-load": [
    "cpu_pct",
    "bw_mbps",
    "bw_cap_mbps",
    "db_ms"
  ],
  "onet-14749-track-compile-analyze-web-site": [
    "visits",
    "bounces",
    "pageviews"
  ],
  "onet-16101-identify-evaluate-recommend-hardware-software": [
    "iops_need",
    "disk_iops",
    "raid_disks"
  ],
  "onet-16104-identify-correct-deviations-database-development": [
    "checked_obj",
    "naming_err",
    "pk_missing"
  ],
  "onet-16105-document-communicate-database-schemas-accepted": [
    "entities",
    "attrs",
    "doc_attrs"
  ],
  "onet-16106-develop-maintain-archived-procedural-codes": [
    "procs_total",
    "deprecated",
    "archived"
  ],
  "onet-16108-develop-data-models-applications-metadata": [
    "base_tables",
    "views",
    "meta_cols"
  ],
  "onet-16110-design-database-applications-interfaces-data": [
    "endpoints",
    "auth_ep",
    "p99_ms"
  ],
  "onet-16112-create-enforce-database-development-standards": [
    "pr_total",
    "pr_lint_ok",
    "pr_mig_ok"
  ],
  "onet-16114-develop-database-architectural-strategies-modelin": [
    "shards",
    "rows_k",
    "max_k_per_shard"
  ],
  "onet-16115-develop-document-database-architectures": [
    "replicas",
    "rpo_sec",
    "rto_sec"
  ],
  "onet-16116-test-software-applications-software-enhancements": [
    "cases_run",
    "cases_pass",
    "crit_fail"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ab-test-stats-card": [
    "ctrl_conv",
    "ctrl_n",
    "var_conv",
    "var_n"
  ],
  "dag-topo-cycle-check": [
    "edge_a",
    "edge_b",
    "nodes"
  ],
  "dbt-metric-yaml": [
    "agg_fn",
    "expr_col",
    "grain",
    "metric_name"
  ],
  "funnel-cohort-math": [
    "step1",
    "step2",
    "step3"
  ],
  "grok-log-pattern-synth": [
    "latency_ms",
    "log_level",
    "status_code"
  ],
  "onet-14644-create-maintain-databases-known-test": [
    "closed_wk",
    "open_sev1",
    "open_sev2"
  ],
  "onet-14673-identify-data-hardware-software-components": [
    "cpu_cores",
    "ram_gb",
    "req_tps"
  ],
  "onet-14704-develop-databases-support-web-applications": [
    "fk_links",
    "indexed_fk",
    "tables"
  ],
  "onet-14728-document-technical-factors-server-load": [
    "bw_cap_mbps",
    "bw_mbps",
    "cpu_pct",
    "db_ms"
  ],
  "onet-14749-track-compile-analyze-web-site": [
    "bounces",
    "pageviews",
    "visits"
  ],
  "onet-16101-identify-evaluate-recommend-hardware-software": [
    "disk_iops",
    "iops_need",
    "raid_disks"
  ],
  "onet-16104-identify-correct-deviations-database-development": [
    "checked_obj",
    "naming_err",
    "pk_missing"
  ],
  "onet-16105-document-communicate-database-schemas-accepted": [
    "attrs",
    "doc_attrs",
    "entities"
  ],
  "onet-16106-develop-maintain-archived-procedural-codes": [
    "archived",
    "deprecated",
    "procs_total"
  ],
  "onet-16108-develop-data-models-applications-metadata": [
    "base_tables",
    "meta_cols",
    "views"
  ],
  "onet-16110-design-database-applications-interfaces-data": [
    "auth_ep",
    "endpoints",
    "p99_ms"
  ],
  "onet-16112-create-enforce-database-development-standards": [
    "pr_lint_ok",
    "pr_mig_ok",
    "pr_total"
  ],
  "onet-16114-develop-database-architectural-strategies-modelin": [
    "max_k_per_shard",
    "rows_k",
    "shards"
  ],
  "onet-16115-develop-document-database-architectures": [
    "replicas",
    "rpo_sec",
    "rto_sec"
  ],
  "onet-16116-test-software-applications-software-enhancements": [
    "cases_pass",
    "cases_run",
    "crit_fail"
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
    import math


    _AGGS = ("sum", "count", "avg", "min", "max")

    _GRAINS = ("day", "week", "month")

    _LEVELS = ("INFO", "WARN", "ERROR")

    def fn_check_ab(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n0 = u.int_in(d["ctrl_n"], 10, 10000000)
        k0 = u.int_in(d["ctrl_conv"], 0, 10000000)
        n1 = u.int_in(d["var_n"], 10, 10000000)
        k1 = u.int_in(d["var_conv"], 0, 10000000)
        if any(x is None for x in (n0, k0, n1, k1)) or k0 > n0 or k1 > n1:
            return u.inv(tid, "bad_input")
        r0 = k0 / float(n0)
        r1 = k1 / float(n1)
        pp = (k0 + k1) / float(n0 + n1)
        var_p = pp * (1.0 - pp) * (1.0 / n0 + 1.0 / n1)
        zx = 0 if var_p <= 0.0 else int(round(((r1 - r0) / math.sqrt(var_p)) * 100.0))
        cb = rhe(k0 * 10000, n0)
        vb = rhe(k1 * 10000, n1)
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_bps": cb,
            "var_bps": vb,
            "lift_bps": vb - cb,
            "z_x100": zx,
            "sig_95": abs(zx) >= 196,
        }

    def fn_check_dag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        cnt = u.int_in(d["nodes"], 2, 100)
        src = u.int_in(d["edge_a"], 0, 99)
        dst = u.int_in(d["edge_b"], 0, 99)
        if any(x is None for x in (cnt, src, dst)) or src >= cnt or dst >= cnt:
            return u.inv(tid, "bad_input")
        cyc = src == dst
        indeg_zero = cnt if cyc else cnt - 1
        return {
            "task_id": tid,
            "status": "valid",
            "has_cycle": cyc,
            "root_count": indeg_zero,
            "topo_valid": not cyc,
        }

    def fn_check_dbt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        nm = u.str_id(d["metric_name"], 64)
        ex = u.str_id(d["expr_col"], 64)
        af = d["agg_fn"]
        tg = d["grain"]
        if nm is None or ex is None or type(af) is not str or af not in _AGGS or type(tg) is not str or tg not in _GRAINS:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "metric_key": nm.lower(),
            "sql_expr": af.upper() + "(" + ex.lower() + ")",
            "time_grain": tg,
            "yaml_ready": True,
        }

    def fn_check_fun(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["step1"], 1, 100000000)
        b = u.int_in(d["step2"], 0, 100000000)
        c = u.int_in(d["step3"], 0, 100000000)
        if any(x is None for x in (a, b, c)) or b > a or c > b:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "s1_to_s2_bps": rhe(b * 10000, a),
            "s1_to_s3_bps": rhe(c * 10000, a),
            "drop_total": a - c,
        }

    def fn_check_grk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        lvl = d["log_level"]
        code = u.int_in(d["status_code"], 100, 599)
        lat = u.int_in(d["latency_ms"], 0, 600000)
        if type(lvl) is not str or lvl not in _LEVELS or any(x is None for x in (code, lat)):
            return u.inv(tid, "bad_input")
        if lvl == "ERROR" or code >= 500:
            tier = 3
        elif lvl == "WARN" or code >= 400 or lat >= 1000:
            tier = 2
        else:
            tier = 1
        return {
            "task_id": tid,
            "status": "valid",
            "grok_fields": 3,
            "severity": tier,
            "alert": tier >= 3,
        }

    CHECK_FNS = {
        "ab-test-stats-card": fn_check_ab,
        "dag-topo-cycle-check": fn_check_dag,
        "dbt-metric-yaml": fn_check_dbt,
        "funnel-cohort-math": fn_check_fun,
        "grok-log-pattern-synth": fn_check_grk,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_def(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["open_sev1"], 0, 10000)
        b = u.int_in(d["open_sev2"], 0, 10000)
        c = u.int_in(d["closed_wk"], 0, 10000)
        if any(x is None for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        op = a + b
        return {
            "task_id": tid,
            "status": "valid",
            "open_total": op,
            "risk_points": 5 * a + 2 * b,
            "net_backlog": op - c,
            "release_blocked": a != 0,
        }

    def fn_check_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["ram_gb"], 1, 4096)
        cr = u.int_in(d["cpu_cores"], 1, 512)
        tp = u.int_in(d["req_tps"], 1, 1000000)
        if any(x is None for x in (rm, cr, tp)):
            return u.inv(tid, "bad_input")
        c_cpu = cr * 250
        c_ram = rm * 100
        cap = c_cpu if c_cpu <= c_ram else c_ram
        return {
            "task_id": tid,
            "status": "valid",
            "cap_tps": cap,
            "headroom_tps": cap - tp,
            "meets_sla": cap >= tp,
        }

    def fn_check_wdb(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tables"], 1, 5000)
        f = u.int_in(d["fk_links"], 0, 20000)
        i = u.int_in(d["indexed_fk"], 0, 20000)
        if any(x is None for x in (t, f, i)) or i > f:
            return u.inv(tid, "bad_input")
        bps = 10000 if f == 0 else rhe(i * 10000, f)
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed_fk": f - i,
            "fk_cov_bps": bps,
            "schema_ok": f - i == 0,
        }

    def fn_check_srv(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cpu_pct"], 0, 100)
        b = u.int_in(d["bw_mbps"], 0, 100000)
        m = u.int_in(d["bw_cap_mbps"], 1, 100000)
        l = u.int_in(d["db_ms"], 0, 60000)
        if any(x is None for x in (c, b, m, l)) or b > m:
            return u.inv(tid, "bad_input")
        util = rhe(b * 10000, m)
        return {
            "task_id": tid,
            "status": "valid",
            "bw_util_bps": util,
            "overloaded": (c >= 80) or (util >= 8000) or (l >= 200),
        }

    def fn_check_wtr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["visits"], 1, 100000000)
        b = u.int_in(d["bounces"], 0, 100000000)
        p = u.int_in(d["pageviews"], 1, 1000000000)
        if any(x is None for x in (v, b, p)) or b > v or p < v:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "bounce_bps": rhe(b * 10000, v),
            "pv_per_visit_x100": rhe(p * 100, v),
        }

    CHECK_FNS = {
        "onet-14644-create-maintain-databases-known-test": fn_check_def,
        "onet-14673-identify-data-hardware-software-components": fn_check_cmp,
        "onet-14704-develop-databases-support-web-applications": fn_check_wdb,
        "onet-14728-document-technical-factors-server-load": fn_check_srv,
        "onet-14749-track-compile-analyze-web-site": fn_check_wtr,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_hw(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["iops_need"], 1, 10000000)
        dk = u.int_in(d["disk_iops"], 1, 1000000)
        rn = u.int_in(d["raid_disks"], 1, 128)
        if any(x is None for x in (nd, dk, rn)):
            return u.inv(tid, "bad_input")
        tot = dk * rn
        return {
            "task_id": tid,
            "status": "valid",
            "total_iops": tot,
            "util_bps": rhe(nd * 10000, tot),
            "meets_iops": tot >= nd,
        }

    def fn_check_dev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["checked_obj"], 1, 100000)
        n = u.int_in(d["naming_err"], 0, 100000)
        p = u.int_in(d["pk_missing"], 0, 100000)
        if any(x is None for x in (c, n, p)) or n > c or p > c:
            return u.inv(tid, "bad_input")
        err = n + p
        return {
            "task_id": tid,
            "status": "valid",
            "total_deviations": err,
            "pk_fail": p != 0,
            "compliant": err == 0,
        }

    def fn_check_doc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["entities"], 1, 5000)
        a = u.int_in(d["attrs"], 1, 100000)
        dc = u.int_in(d["doc_attrs"], 0, 100000)
        if any(x is None for x in (e, a, dc)) or dc > a:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "doc_cov_bps": rhe(dc * 10000, a),
            "undoc_attrs": a - dc,
            "attrs_per_ent_x10": rhe(a * 10, e),
        }

    def fn_check_prc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["procs_total"], 1, 50000)
        p = u.int_in(d["deprecated"], 0, 50000)
        a = u.int_in(d["archived"], 0, 50000)
        if any(x is None for x in (t, p, a)) or p > t or a > p:
            return u.inv(tid, "bad_input")
        rem = p - a
        return {
            "task_id": tid,
            "status": "valid",
            "active_procs": t - p,
            "pending_archive": rem,
            "archive_done": rem == 0,
        }

    def fn_check_mdl(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_tables"], 1, 5000)
        v = u.int_in(d["views"], 0, 5000)
        m = u.int_in(d["meta_cols"], 0, 100000)
        if any(x is None for x in (b, v, m)):
            return u.inv(tid, "bad_input")
        ob = b + v
        return {
            "task_id": tid,
            "status": "valid",
            "total_objects": ob,
            "view_share_bps": rhe(v * 10000, ob),
            "meta_per_table_x10": rhe(m * 10, b),
        }

    CHECK_FNS = {
        "onet-16101-identify-evaluate-recommend-hardware-software": fn_check_hw,
        "onet-16104-identify-correct-deviations-database-development": fn_check_dev,
        "onet-16105-document-communicate-database-schemas-accepted": fn_check_doc,
        "onet-16106-develop-maintain-archived-procedural-codes": fn_check_prc,
        "onet-16108-develop-data-models-applications-metadata": fn_check_mdl,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_app(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["endpoints"], 1, 5000)
        a = u.int_in(d["auth_ep"], 0, 5000)
        p = u.int_in(d["p99_ms"], 1, 60000)
        if any(x is None for x in (e, a, p)) or a > e:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "auth_cov_bps": rhe(a * 10000, e),
            "unauth_ep": e - a,
            "fast_enough": p <= 250,
        }

    def fn_check_std(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["pr_total"], 1, 50000)
        l = u.int_in(d["pr_lint_ok"], 0, 50000)
        m = u.int_in(d["pr_mig_ok"], 0, 50000)
        if any(x is None for x in (t, l, m)) or l > t or m > t:
            return u.inv(tid, "bad_input")
        lb = rhe(l * 10000, t)
        mb = rhe(m * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "lint_bps": lb,
            "mig_bps": mb,
            "gate_pass": (lb >= 9500) and (mb == 10000),
        }

    def fn_check_str(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["shards"], 1, 1024)
        r = u.int_in(d["rows_k"], 1, 100000000)
        m = u.int_in(d["max_k_per_shard"], 1, 10000000)
        if any(x is None for x in (s, r, m)):
            return u.inv(tid, "bad_input")
        q, rem = divmod(r, m)
        need = q + (1 if rem else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_k_per_shard": rhe(r, s),
            "min_shards_needed": need,
            "rebalance_needed": s < need,
        }

    def fn_check_arc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["replicas"], 1, 16)
        po = u.int_in(d["rpo_sec"], 0, 86400)
        to = u.int_in(d["rto_sec"], 1, 86400)
        if any(x is None for x in (n, po, to)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "quorum_size": n // 2 + 1,
            "tier1_ha": (n >= 3) and (po <= 60) and (to <= 300),
        }

    def fn_check_tst(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["cases_run"], 1, 1000000)
        p = u.int_in(d["cases_pass"], 0, 1000000)
        c = u.int_in(d["crit_fail"], 0, 1000000)
        if any(x is None for x in (r, p, c)) or p > r or c > r - p:
            return u.inv(tid, "bad_input")
        bps = rhe(p * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": bps,
            "failed_cases": r - p,
            "ship_ready": (c == 0) and (bps >= 9800),
        }

    CHECK_FNS = {
        "onet-16110-design-database-applications-interfaces-data": fn_check_app,
        "onet-16112-create-enforce-database-development-standards": fn_check_std,
        "onet-16114-develop-database-architectural-strategies-modelin": fn_check_str,
        "onet-16115-develop-document-database-architectures": fn_check_arc,
        "onet-16116-test-software-applications-software-enhancements": fn_check_tst,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Control vs variant counts to verified lift & z-test JSON": "ab-test-stats-card",
  "Pipeline task dependency list to valid topological execution order": "dag-topo-cycle-check",
  "SQL aggregation & spec to valid dbt schema/semantic YAML": "dbt-metric-yaml",
  "Raw step counts to exact conversion & drop-off funnel JSON": "funnel-cohort-math",
  "Sample raw log lines to verified named-capture regex/Grok pattern": "grok-log-pattern-synth",
  "Create or maintain databases of known test defects": "onet-14644-create-maintain-databases-known-test",
  "Identify system data, hardware, or software components required to meet user needs": "onet-14673-identify-data-hardware-software-components",
  "Develop databases that support Web applications and Web sites": "onet-14704-develop-databases-support-web-applications",
  "Document technical factors such as server load, bandwidth, database performance, and browser and device types": "onet-14728-document-technical-factors-server-load",
  "Track, compile, and analyze Web site usage data": "onet-14749-track-compile-analyze-web-site",
  "Identify, evaluate and recommend hardware or software technologies to achieve desired database performance": "onet-16101-identify-evaluate-recommend-hardware-software",
  "Identify and correct deviations from database development standards": "onet-16104-identify-correct-deviations-database-development",
  "Document and communicate database schemas, using accepted notations": "onet-16105-document-communicate-database-schemas-accepted",
  "Develop or maintain archived procedures, procedural codes, or queries for applications": "onet-16106-develop-maintain-archived-procedural-codes",
  "Develop data models for applications, metadata tables, views or related database structures": "onet-16108-develop-data-models-applications-metadata",
  "Design database applications": "onet-16110-design-database-applications-interfaces-data",
  "Create and enforce database development standards": "onet-16112-create-enforce-database-development-standards",
  "Develop database architectural strategies at the modeling": "onet-16114-develop-database-architectural-strategies-modelin",
  "Develop and document database architectures": "onet-16115-develop-document-database-architectures",
  "Test software systems or applications for software enhancements or new products": "onet-16116-test-software-applications-software-enhancements"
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
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
