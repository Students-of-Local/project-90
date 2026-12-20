#!/usr/bin/env python3
"""Deterministic renderer for ab-test-stats-card."""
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

    def fn_render_ab(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["ctrl_n"], 10, 10000000)
        cc = u.int_in(d["ctrl_conv"], 0, 10000000)
        vn = u.int_in(d["var_n"], 10, 10000000)
        vc = u.int_in(d["var_conv"], 0, 10000000)
        if None in (cn, cc, vn, vc) or cc > cn or vc > vn:
            return u.inv(tid, "bad_input")
        p1 = cc / float(cn)
        p2 = vc / float(vn)
        p_pool = (cc + vc) / float(cn + vn)
        se = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / cn + 1.0 / vn))
        z_x100 = 0 if se == 0.0 else int(round(((p2 - p1) / se) * 100.0))
        c_bps = u.div_he(cc * 10000, cn)
        v_bps = u.div_he(vc * 10000, vn)
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_bps": c_bps,
            "var_bps": v_bps,
            "lift_bps": v_bps - c_bps,
            "z_x100": z_x100,
            "sig_95": abs(z_x100) >= 196,
        }

    def fn_render_dag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nodes"], 2, 100)
        ea = u.int_in(d["edge_a"], 0, 99)
        eb = u.int_in(d["edge_b"], 0, 99)
        if None in (n, ea, eb) or ea >= n or eb >= n:
            return u.inv(tid, "bad_input")
        self_loop = ea == eb
        return {
            "task_id": tid,
            "status": "valid",
            "has_cycle": self_loop,
            "root_count": n if self_loop else n - 1,
            "topo_valid": not self_loop,
        }

    def fn_render_dbt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mn = u.str_id(d["metric_name"], 64)
        col = u.str_id(d["expr_col"], 64)
        ag = d["agg_fn"]
        gr = d["grain"]
        if mn is None or col is None or not isinstance(ag, str) or ag not in _AGGS or not isinstance(gr, str) or gr not in _GRAINS:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "metric_key": mn.lower(),
            "sql_expr": f"{ag.upper()}({col.lower()})",
            "time_grain": gr,
            "yaml_ready": True,
        }

    def fn_render_fun(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        s1 = u.int_in(d["step1"], 1, 100000000)
        s2 = u.int_in(d["step2"], 0, 100000000)
        s3 = u.int_in(d["step3"], 0, 100000000)
        if None in (s1, s2, s3) or s2 > s1 or s3 > s2:
            return u.inv(tid, "bad_input")
        c12 = u.div_he(s2 * 10000, s1)
        c13 = u.div_he(s3 * 10000, s1)
        return {
            "task_id": tid,
            "status": "valid",
            "s1_to_s2_bps": c12,
            "s1_to_s3_bps": c13,
            "drop_total": s1 - s3,
        }

    def fn_render_grk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lv = d["log_level"]
        sc = u.int_in(d["status_code"], 100, 599)
        ms = u.int_in(d["latency_ms"], 0, 600000)
        if not isinstance(lv, str) or lv not in _LEVELS or None in (sc, ms):
            return u.inv(tid, "bad_input")
        sev = 3 if (lv == "ERROR" or sc >= 500) else (2 if (lv == "WARN" or sc >= 400 or ms >= 1000) else 1)
        return {
            "task_id": tid,
            "status": "valid",
            "grok_fields": 3,
            "severity": sev,
            "alert": sev >= 3,
        }

    RENDER_FNS = {
        "ab-test-stats-card": fn_render_ab,
        "dag-topo-cycle-check": fn_render_dag,
        "dbt-metric-yaml": fn_render_dbt,
        "funnel-cohort-math": fn_render_fun,
        "grok-log-pattern-synth": fn_render_grk,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_def(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        s1 = u.int_in(d["open_sev1"], 0, 10000)
        s2 = u.int_in(d["open_sev2"], 0, 10000)
        cl = u.int_in(d["closed_wk"], 0, 10000)
        if None in (s1, s2, cl):
            return u.inv(tid, "bad_input")
        tot_open = s1 + s2
        risk_pts = s1 * 5 + s2 * 2
        return {
            "task_id": tid,
            "status": "valid",
            "open_total": tot_open,
            "risk_points": risk_pts,
            "net_backlog": tot_open - cl,
            "release_blocked": s1 > 0,
        }

    def fn_render_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ram = u.int_in(d["ram_gb"], 1, 4096)
        cpu = u.int_in(d["cpu_cores"], 1, 512)
        tps = u.int_in(d["req_tps"], 1, 1000000)
        if None in (ram, cpu, tps):
            return u.inv(tid, "bad_input")
        cap_tps = min(cpu * 250, ram * 100)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_tps": cap_tps,
            "headroom_tps": cap_tps - tps,
            "meets_sla": cap_tps >= tps,
        }

    def fn_render_wdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tables"], 1, 5000)
        fk = u.int_in(d["fk_links"], 0, 20000)
        ix = u.int_in(d["indexed_fk"], 0, 20000)
        if None in (tb, fk, ix) or ix > fk:
            return u.inv(tid, "bad_input")
        cov_bps = 10000 if fk == 0 else u.div_he(ix * 10000, fk)
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed_fk": fk - ix,
            "fk_cov_bps": cov_bps,
            "schema_ok": fk == ix,
        }

    def fn_render_srv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cpu = u.int_in(d["cpu_pct"], 0, 100)
        bw = u.int_in(d["bw_mbps"], 0, 100000)
        cap = u.int_in(d["bw_cap_mbps"], 1, 100000)
        db = u.int_in(d["db_ms"], 0, 60000)
        if None in (cpu, bw, cap, db) or bw > cap:
            return u.inv(tid, "bad_input")
        bw_bps = u.div_he(bw * 10000, cap)
        hot = cpu >= 80 or bw_bps >= 8000 or db >= 200
        return {
            "task_id": tid,
            "status": "valid",
            "bw_util_bps": bw_bps,
            "overloaded": hot,
        }

    def fn_render_wtr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vis = u.int_in(d["visits"], 1, 100000000)
        bnc = u.int_in(d["bounces"], 0, 100000000)
        pv = u.int_in(d["pageviews"], 1, 1000000000)
        if None in (vis, bnc, pv) or bnc > vis or pv < vis:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "bounce_bps": u.div_he(bnc * 10000, vis),
            "pv_per_visit_x100": u.div_he(pv * 100, vis),
        }

    RENDER_FNS = {
        "onet-14644-create-maintain-databases-known-test": fn_render_def,
        "onet-14673-identify-data-hardware-software-components": fn_render_cmp,
        "onet-14704-develop-databases-support-web-applications": fn_render_wdb,
        "onet-14728-document-technical-factors-server-load": fn_render_srv,
        "onet-14749-track-compile-analyze-web-site": fn_render_wtr,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_hw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        need = u.int_in(d["iops_need"], 1, 10000000)
        di = u.int_in(d["disk_iops"], 1, 1000000)
        rd = u.int_in(d["raid_disks"], 1, 128)
        if None in (need, di, rd):
            return u.inv(tid, "bad_input")
        cap = di * rd
        return {
            "task_id": tid,
            "status": "valid",
            "total_iops": cap,
            "util_bps": u.div_he(need * 10000, cap),
            "meets_iops": cap >= need,
        }

    def fn_render_dev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["checked_obj"], 1, 100000)
        ne = u.int_in(d["naming_err"], 0, 100000)
        pk = u.int_in(d["pk_missing"], 0, 100000)
        if None in (ch, ne, pk) or ne > ch or pk > ch:
            return u.inv(tid, "bad_input")
        tot_err = ne + pk
        return {
            "task_id": tid,
            "status": "valid",
            "total_deviations": tot_err,
            "pk_fail": pk > 0,
            "compliant": tot_err == 0,
        }

    def fn_render_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entities"], 1, 5000)
        at = u.int_in(d["attrs"], 1, 100000)
        da = u.int_in(d["doc_attrs"], 0, 100000)
        if None in (en, at, da) or da > at:
            return u.inv(tid, "bad_input")
        cov = u.div_he(da * 10000, at)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_cov_bps": cov,
            "undoc_attrs": at - da,
            "attrs_per_ent_x10": u.div_he(at * 10, en),
        }

    def fn_render_prc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["procs_total"], 1, 50000)
        dp = u.int_in(d["deprecated"], 0, 50000)
        ar = u.int_in(d["archived"], 0, 50000)
        if None in (pt, dp, ar) or dp > pt or ar > dp:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "active_procs": pt - dp,
            "pending_archive": dp - ar,
            "archive_done": dp == ar,
        }

    def fn_render_mdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["base_tables"], 1, 5000)
        vw = u.int_in(d["views"], 0, 5000)
        mc = u.int_in(d["meta_cols"], 0, 100000)
        if None in (bt, vw, mc):
            return u.inv(tid, "bad_input")
        tot = bt + vw
        return {
            "task_id": tid,
            "status": "valid",
            "total_objects": tot,
            "view_share_bps": u.div_he(vw * 10000, tot),
            "meta_per_table_x10": u.div_he(mc * 10, bt),
        }

    RENDER_FNS = {
        "onet-16101-identify-evaluate-recommend-hardware-software": fn_render_hw,
        "onet-16104-identify-correct-deviations-database-development": fn_render_dev,
        "onet-16105-document-communicate-database-schemas-accepted": fn_render_doc,
        "onet-16106-develop-maintain-archived-procedural-codes": fn_render_prc,
        "onet-16108-develop-data-models-applications-metadata": fn_render_mdl,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_app(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ep = u.int_in(d["endpoints"], 1, 5000)
        au = u.int_in(d["auth_ep"], 0, 5000)
        p99 = u.int_in(d["p99_ms"], 1, 60000)
        if None in (ep, au, p99) or au > ep:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "auth_cov_bps": u.div_he(au * 10000, ep),
            "unauth_ep": ep - au,
            "fast_enough": p99 <= 250,
        }

    def fn_render_std(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pr_total"], 1, 50000)
        lo = u.int_in(d["pr_lint_ok"], 0, 50000)
        mo = u.int_in(d["pr_mig_ok"], 0, 50000)
        if None in (pt, lo, mo) or lo > pt or mo > pt:
            return u.inv(tid, "bad_input")
        lb = u.div_he(lo * 10000, pt)
        mb = u.div_he(mo * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "lint_bps": lb,
            "mig_bps": mb,
            "gate_pass": lb >= 9500 and mb == 10000,
        }

    def fn_render_str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shards"], 1, 1024)
        rk = u.int_in(d["rows_k"], 1, 100000000)
        mk = u.int_in(d["max_k_per_shard"], 1, 10000000)
        if None in (sh, rk, mk):
            return u.inv(tid, "bad_input")
        avg_k = u.div_he(rk, sh)
        min_sh = (rk + mk - 1) // mk
        return {
            "task_id": tid,
            "status": "valid",
            "avg_k_per_shard": avg_k,
            "min_shards_needed": min_sh,
            "rebalance_needed": sh < min_sh,
        }

    def fn_render_arc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["replicas"], 1, 16)
        rpo = u.int_in(d["rpo_sec"], 0, 86400)
        rto = u.int_in(d["rto_sec"], 1, 86400)
        if None in (rp, rpo, rto):
            return u.inv(tid, "bad_input")
        ha = rp >= 3 and rpo <= 60 and rto <= 300
        return {
            "task_id": tid,
            "status": "valid",
            "quorum_size": (rp // 2) + 1,
            "tier1_ha": ha,
        }

    def fn_render_tst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["cases_run"], 1, 1000000)
        cp = u.int_in(d["cases_pass"], 0, 1000000)
        cf = u.int_in(d["crit_fail"], 0, 1000000)
        if None in (cr, cp, cf) or cp > cr or cf > (cr - cp):
            return u.inv(tid, "bad_input")
        pb = u.div_he(cp * 10000, cr)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pb,
            "failed_cases": cr - cp,
            "ship_ready": cf == 0 and pb >= 9800,
        }

    RENDER_FNS = {
        "onet-16110-design-database-applications-interfaces-data": fn_render_app,
        "onet-16112-create-enforce-database-development-standards": fn_render_std,
        "onet-16114-develop-database-architectural-strategies-modelin": fn_render_str,
        "onet-16115-develop-document-database-architectures": fn_render_arc,
        "onet-16116-test-software-applications-software-enhancements": fn_render_tst,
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
