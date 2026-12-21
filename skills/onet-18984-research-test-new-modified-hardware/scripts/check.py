#!/usr/bin/env python3
"""Clean-room independent verifier for onet-18984-research-test-new-modified-hardware."""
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
  "onet-18984-research-test-new-modified-hardware": "onet-18984-research-test-new-modified-hardware",
  "onet-18986-use-network-computer-aided-design": "onet-18986-use-network-computer-aided-design",
  "onet-18993-document-network-support": "onet-18993-document-network-support",
  "onet-19005-create-revise-user-instructions-manuals": "onet-19005-create-revise-user-instructions-manuals",
  "onet-19006-create-update-technical-documentation-network": "onet-19006-create-update-technical-documentation-network",
  "onet-19007-document-help-desk-requests-resolutions": "onet-19007-document-help-desk-requests-resolutions",
  "onet-19008-maintain-logs-network-activity": "onet-19008-maintain-logs-network-activity",
  "onet-7389-develop-apply-time-cost-networks": "onet-7389-develop-apply-time-cost-networks",
  "sec-aws-cloudwatch-retention": "sec-aws-cloudwatch-retention",
  "sec-aws-ecs-task-def-lint": "sec-aws-ecs-task-def-lint",
  "sec-aws-lambda-mem-cost": "sec-aws-lambda-mem-cost",
  "sec-aws-nat-gw-ha-audit": "sec-aws-nat-gw-ha-audit",
  "sec-bicep-param-lint": "sec-bicep-param-lint",
  "sec-cdk-synth-diff-audit": "sec-cdk-synth-diff-audit",
  "sec-cdn-cache-key-audit": "sec-cdn-cache-key-audit",
  "sec-cdn-origin-shield-math": "sec-cdn-origin-shield-math",
  "sec-certmanager-issuer-lint": "sec-certmanager-issuer-lint",
  "sec-clickhouse-ttl-storage": "sec-clickhouse-ttl-storage",
  "sec-cloud-egress-cost-model": "sec-cloud-egress-cost-model",
  "sec-cloudflare-page-rules": "sec-cloudflare-page-rules"
}
REQ_FIELDS = {
  "onet-18984-research-test-new-modified-hardware": [
    "tests_n",
    "pass_n",
    "lat_us",
    "max_us"
  ],
  "onet-18986-use-network-computer-aided-design": [
    "old_m",
    "new_m",
    "hops_n",
    "max_hop"
  ],
  "onet-18993-document-network-support": [
    "tkts_n",
    "doc_n",
    "kb_add",
    "reop_n"
  ],
  "onet-19005-create-revise-user-instructions-manuals": [
    "secs_n",
    "rev_n",
    "read_gr",
    "max_gr"
  ],
  "onet-19006-create-update-technical-documentation-network": [
    "chgs_n",
    "upd_n",
    "lag_d",
    "sla_d"
  ],
  "onet-19007-document-help-desk-requests-resolutions": [
    "reqs_n",
    "res_n",
    "fcr_n",
    "mttr_m"
  ],
  "onet-19008-maintain-logs-network-activity": [
    "evts_k",
    "anom_n",
    "drop_n",
    "gb_day"
  ],
  "onet-7389-develop-apply-time-cost-networks": [
    "crit_d",
    "tgt_d",
    "crsh_d",
    "crsh_k"
  ],
  "sec-aws-cloudwatch-retention": [
    "grps_n",
    "inf_n",
    "gb_mo",
    "cents_gb"
  ],
  "sec-aws-ecs-task-def-lint": [
    "cpu_u",
    "mem_mb",
    "root_n",
    "log_ok"
  ],
  "sec-aws-lambda-mem-cost": [
    "inv_k",
    "dur_ms",
    "mem_mb",
    "bud_usd"
  ],
  "sec-aws-nat-gw-ha-audit": [
    "az_cnt",
    "nat_cnt",
    "xaz_rt",
    "priv_sub"
  ],
  "sec-bicep-param-lint": [
    "bicep_spec"
  ],
  "sec-cdk-synth-diff-audit": [
    "res_add",
    "res_del",
    "iam_chg",
    "wild_n"
  ],
  "sec-cdn-cache-key-audit": [
    "beh_n",
    "qry_all",
    "cok_all",
    "hit_bps"
  ],
  "sec-cdn-origin-shield-math": [
    "edge_rps",
    "hit_bps",
    "orig_cap",
    "pops_n"
  ],
  "sec-certmanager-issuer-lint": [
    "cm_spec"
  ],
  "sec-clickhouse-ttl-storage": [
    "gb_day",
    "hot_d",
    "cold_d",
    "nvme_gb"
  ],
  "sec-cloud-egress-cost-model": [
    "xaz_tb",
    "nat_tb",
    "inet_tb",
    "bud_usd"
  ],
  "sec-cloudflare-page-rules": [
    "rules_n",
    "syn_ok",
    "loops_n",
    "prio_dup"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-18984-research-test-new-modified-hardware": [
    "lat_us",
    "max_us",
    "pass_n",
    "tests_n"
  ],
  "onet-18986-use-network-computer-aided-design": [
    "hops_n",
    "max_hop",
    "new_m",
    "old_m"
  ],
  "onet-18993-document-network-support": [
    "doc_n",
    "kb_add",
    "reop_n",
    "tkts_n"
  ],
  "onet-19005-create-revise-user-instructions-manuals": [
    "max_gr",
    "read_gr",
    "rev_n",
    "secs_n"
  ],
  "onet-19006-create-update-technical-documentation-network": [
    "chgs_n",
    "lag_d",
    "sla_d",
    "upd_n"
  ],
  "onet-19007-document-help-desk-requests-resolutions": [
    "fcr_n",
    "mttr_m",
    "reqs_n",
    "res_n"
  ],
  "onet-19008-maintain-logs-network-activity": [
    "anom_n",
    "drop_n",
    "evts_k",
    "gb_day"
  ],
  "onet-7389-develop-apply-time-cost-networks": [
    "crit_d",
    "crsh_d",
    "crsh_k",
    "tgt_d"
  ],
  "sec-aws-cloudwatch-retention": [
    "cents_gb",
    "gb_mo",
    "grps_n",
    "inf_n"
  ],
  "sec-aws-ecs-task-def-lint": [
    "cpu_u",
    "log_ok",
    "mem_mb",
    "root_n"
  ],
  "sec-aws-lambda-mem-cost": [
    "bud_usd",
    "dur_ms",
    "inv_k",
    "mem_mb"
  ],
  "sec-aws-nat-gw-ha-audit": [
    "az_cnt",
    "nat_cnt",
    "priv_sub",
    "xaz_rt"
  ],
  "sec-bicep-param-lint": [
    "bicep_spec"
  ],
  "sec-cdk-synth-diff-audit": [
    "iam_chg",
    "res_add",
    "res_del",
    "wild_n"
  ],
  "sec-cdn-cache-key-audit": [
    "beh_n",
    "cok_all",
    "hit_bps",
    "qry_all"
  ],
  "sec-cdn-origin-shield-math": [
    "edge_rps",
    "hit_bps",
    "orig_cap",
    "pops_n"
  ],
  "sec-certmanager-issuer-lint": [
    "cm_spec"
  ],
  "sec-clickhouse-ttl-storage": [
    "cold_d",
    "gb_day",
    "hot_d",
    "nvme_gb"
  ],
  "sec-cloud-egress-cost-model": [
    "bud_usd",
    "inet_tb",
    "nat_tb",
    "xaz_tb"
  ],
  "sec-cloudflare-page-rules": [
    "loops_n",
    "prio_dup",
    "rules_n",
    "syn_ok"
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
        "hw_iop": "onet-18984-research-test-new-modified-hardware",
        "cad_opt": "onet-18986-use-network-computer-aided-design",
        "sup_doc": "onet-18993-document-network-support",
        "usr_man": "onet-19005-create-revise-user-instructions-manuals",
        "tec_doc": "onet-19006-create-update-technical-documentation-network",
    }

    def fn_check_iop(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tests_n"], 1, 5000)
        p = u.int_in(d["pass_n"], 0, 5000)
        l = u.int_in(d["lat_us"], 1, 1000000)
        m = u.int_in(d["max_us"], 10, 1000000)
        if any(v is None for v in (t, p, l, m)) or p > t:
            return u.inv(tid, "bad_input")
        bad = t - p
        rate = rhe(10000 * p, t)
        res = {"task_id": tid, "status": "valid"}
        res["fail_n"] = bad
        res["pass_bps"] = rate
        res["iop_ok"] = (p == t) and (l <= m)
        return res

    def fn_check_cad(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            if 2 * b > q or (2 * b == q and (a & 1)):
                a += 1
            return sg * a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["old_m"], 10, 10000000)
        n = u.int_in(d["new_m"], 10, 10000000)
        h = u.int_in(d["hops_n"], 1, 64)
        m = u.int_in(d["max_hop"], 1, 64)
        if any(v is None for v in (o, n, h, m)):
            return u.inv(tid, "bad_input")
        diff = o - n
        rate = rhe(10000 * diff, o)
        out = {"task_id": tid, "status": "valid"}
        out["saved_m"] = diff
        out["sav_bps"] = rate
        out["opt_ok"] = (o > n) and (h <= m)
        return out

    def fn_check_sup(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tkts_n"], 1, 10000)
        d0 = u.int_in(d["doc_n"], 0, 10000)
        k = u.int_in(d["kb_add"], 0, 5000)
        r = u.int_in(d["reop_n"], 0, 5000)
        if any(v is None for v in (t, d0, k, r)) or d0 > t:
            return u.inv(tid, "bad_input")
        gap = t - d0
        rate = rhe(10000 * d0, t)
        res = {"task_id": tid, "status": "valid"}
        res["undoc_n"] = gap
        res["doc_bps"] = rate
        res["sup_ok"] = (d0 == t) and (r == 0)
        return res

    def fn_check_umn(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["secs_n"], 1, 2000)
        r = u.int_in(d["rev_n"], 0, 2000)
        g = u.int_in(d["read_gr"], 1, 20)
        m = u.int_in(d["max_gr"], 4, 20)
        if any(v is None for v in (s, r, g, m)) or r > s:
            return u.inv(tid, "bad_input")
        rem = s - r
        rate = rhe(10000 * r, s)
        out = {"task_id": tid, "status": "valid"}
        out["pend_sec"] = rem
        out["rev_bps"] = rate
        out["man_ok"] = (r == s) and (g <= m)
        return out

    def fn_check_tdc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["chgs_n"], 1, 5000)
        u0 = u.int_in(d["upd_n"], 0, 5000)
        l = u.int_in(d["lag_d"], 0, 365)
        s = u.int_in(d["sla_d"], 1, 180)
        if any(v is None for v in (c, u0, l, s)) or u0 > c:
            return u.inv(tid, "bad_input")
        gap = c - u0
        rate = rhe(10000 * u0, c)
        res = {"task_id": tid, "status": "valid"}
        res["miss_upd"] = gap
        res["upd_bps"] = rate
        res["doc_curr"] = (u0 == c) and (l <= s)
        return res

    CHECK_FNS = {
        "onet-18984-research-test-new-modified-hardware": fn_check_iop,
        "onet-18986-use-network-computer-aided-design": fn_check_cad,
        "onet-18993-document-network-support": fn_check_sup,
        "onet-19005-create-revise-user-instructions-manuals": fn_check_umn,
        "onet-19006-create-update-technical-documentation-network": fn_check_tdc,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "hlp_dsk": "onet-19007-document-help-desk-requests-resolutions",
        "act_log": "onet-19008-maintain-logs-network-activity",
        "cpm_net": "onet-7389-develop-apply-time-cost-networks",
        "cw_ret": "sec-aws-cloudwatch-retention",
        "ecs_def": "sec-aws-ecs-task-def-lint",
    }

    def fn_check_hdk(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reqs_n"], 1, 50000)
        s = u.int_in(d["res_n"], 0, 50000)
        f = u.int_in(d["fcr_n"], 0, 50000)
        m = u.int_in(d["mttr_m"], 1, 10000)
        if any(v is None for v in (r, s, f, m)) or s > r or f > s:
            return u.inv(tid, "bad_input")
        rem = r - s
        rate = rhe(10000 * f, r)
        res = {"task_id": tid, "status": "valid"}
        res["open_req"] = rem
        res["fcr_bps"] = rate
        res["desk_ok"] = (s == r) and (rate >= 7500)
        return res

    def fn_check_alg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["evts_k"], 1, 1000000)
        a = u.int_in(d["anom_n"], 0, 50000)
        d0 = u.int_in(d["drop_n"], 0, 50000)
        g = u.int_in(d["gb_day"], 1, 100000)
        if any(v is None for v in (e, a, d0, g)):
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * a, 1000 * e)
        out = {"task_id": tid, "status": "valid"}
        out["anom_bps"] = rate
        out["lossless"] = not (d0 > 0)
        out["clean_log"] = (d0 == 0) and (a <= 5)
        return out

    def fn_check_cpm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["crit_d"], 1, 5000)
        t = u.int_in(d["tgt_d"], 1, 5000)
        k = u.int_in(d["crsh_d"], 0, 1000)
        p = u.int_in(d["crsh_k"], 1, 10000)
        if any(v is None for v in (c, t, k, p)):
            return u.inv(tid, "bad_input")
        gap = c - t if c > t else 0
        buy = gap if gap <= k else k
        spend = p * buy
        res = {"task_id": tid, "status": "valid"}
        res["over_d"] = gap
        res["crsh_cost"] = spend
        res["on_tgt"] = not (gap > k)
        return res

    def fn_check_cwr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["grps_n"], 1, 5000)
        i = u.int_in(d["inf_n"], 0, 5000)
        m = u.int_in(d["gb_mo"], 1, 1000000)
        c = u.int_in(d["cents_gb"], 1, 500)
        if any(v is None for v in (g, i, m, c)) or i > g:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * i, g)
        bill = c * m
        out = {"task_id": tid, "status": "valid"}
        out["inf_bps"] = rate
        out["mo_cents"] = bill
        out["ret_ok"] = not (i > 0)
        return out

    def fn_check_ecs(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cpu_u"], 256, 16384)
        m = u.int_in(d["mem_mb"], 512, 131072)
        r = u.int_in(d["root_n"], 0, 50)
        l = u.int_in(d["log_ok"], 0, 50)
        if any(v is None for v in (c, m, r, l)):
            return u.inv(tid, "bad_input")
        per = rhe(m, c)
        res = {"task_id": tid, "status": "valid"}
        res["mb_per_u"] = per
        res["non_root"] = not (r > 0)
        res["ecs_ok"] = (r == 0) and (l > 0) and (m >= 2 * c)
        return res

    CHECK_FNS = {
        "onet-19007-document-help-desk-requests-resolutions": fn_check_hdk,
        "onet-19008-maintain-logs-network-activity": fn_check_alg,
        "onet-7389-develop-apply-time-cost-networks": fn_check_cpm,
        "sec-aws-cloudwatch-retention": fn_check_cwr,
        "sec-aws-ecs-task-def-lint": fn_check_ecs,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "lmb_cst": "sec-aws-lambda-mem-cost",
        "nat_ha": "sec-aws-nat-gw-ha-audit",
        "bcp_lnt": "sec-bicep-param-lint",
        "cdk_dif": "sec-cdk-synth-diff-audit",
        "cdn_key": "sec-cdn-cache-key-audit",
    }

    def fn_check_lmb(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inv_k"], 1, 1000000)
        d0 = u.int_in(d["dur_ms"], 1, 900000)
        m = u.int_in(d["mem_mb"], 128, 10240)
        b = u.int_in(d["bud_usd"], 1, 1000000)
        if any(v is None for v in (i, d0, m, b)):
            return u.inv(tid, "bad_input")
        gbs = rhe(m * d0 * i, 1024)
        cost = rhe(167 * gbs, 10000000)
        res = {"task_id": tid, "status": "valid"}
        res["gb_sec"] = gbs
        res["est_usd"] = cost
        res["in_bud"] = not (cost > b)
        return res

    def fn_check_nat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["az_cnt"], 1, 16)
        n = u.int_in(d["nat_cnt"], 0, 32)
        x = u.int_in(d["xaz_rt"], 0, 500)
        p = u.int_in(d["priv_sub"], 1, 500)
        if any(v is None for v in (a, n, x, p)):
            return u.inv(tid, "bad_input")
        short = a - n if a > n else 0
        out = {"task_id": tid, "status": "valid"}
        out["nat_gap"] = short
        out["spof_risk"] = n <= 1
        out["ha_ok"] = (n >= a) and (n >= 2) and (x == 0)
        return out

    def fn_check_bcp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["bicep_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split(";") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        sec_kw = ("password", "secret", "token", "key", "connstr")
        deny = ("basic", "free", "f1", "b1")
        p_names = set()
        s_names = set()
        bad_it = set()
        errs = set()
        for row in rows:
            flds = [x.strip() for x in row.split("|")]
            kind = flds[0]
            if kind == "param":
                if len(flds) != 5:
                    return u.inv(tid, "bad_input")
                pn, pt, ps, pd = flds[1], flds[2], flds[3], flds[4]
                if not pn or pn in p_names or (" " in pn) or ("\t" in pn):
                    return u.inv(tid, "bad_input")
                if pt not in ("string", "int", "bool") or not pd:
                    return u.inv(tid, "bad_input")
                is_sec = u.csv_bool(ps)
                if is_sec is None:
                    return u.inv(tid, "bad_input")
                p_names.add(pn)
                pl = pn.lower()
                is_secret_name = False
                for kw in sec_kw:
                    if kw in pl:
                        is_secret_name = True
                        break
                if is_secret_name:
                    if not is_sec:
                        errs.add("unsecured_secret_param")
                        bad_it.add(pn)
                    if pd != "-":
                        errs.add("hardcoded_secret_default")
                        bad_it.add(pn)
            elif kind == "sku":
                if len(flds) != 3:
                    return u.inv(tid, "bad_input")
                rn, sk = flds[1], flds[2]
                if not rn or not sk or rn in s_names or (" " in rn) or ("\t" in rn) or (" " in sk) or ("\t" in sk):
                    return u.inv(tid, "bad_input")
                s_names.add(rn)
                if sk.lower() in deny:
                    errs.add("disallowed_sku")
                    bad_it.add(rn)
            else:
                return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "param_count": len(p_names),
            "sku_count": len(s_names),
            "flagged_items": sorted(bad_it),
            "finding_codes": sorted(errs),
            "bicep_ok": not errs,
        }

    def fn_check_cdk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["res_add"], 0, 5000)
        d0 = u.int_in(d["res_del"], 0, 5000)
        i = u.int_in(d["iam_chg"], 0, 1000)
        w = u.int_in(d["wild_n"], 0, 500)
        if any(v is None for v in (a, d0, i, w)):
            return u.inv(tid, "bad_input")
        sm = d0 + a
        delta = a - d0
        out = {"task_id": tid, "status": "valid"}
        out["res_chg"] = sm
        out["net_res"] = delta
        out["safe_dif"] = (d0 == 0) and (w == 0)
        return out

    def fn_check_cdy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beh_n"], 1, 500)
        q = u.int_in(d["qry_all"], 0, 500)
        c = u.int_in(d["cok_all"], 0, 500)
        h = u.int_in(d["hit_bps"], 0, 10000)
        if any(v is None for v in (b, q, c, h)) or q > b or c > b:
            return u.inv(tid, "bad_input")
        bad = c + q
        res = {"task_id": tid, "status": "valid"}
        res["frag_cnt"] = bad
        res["good_hit"] = not (h < 8500)
        res["key_ok"] = (bad == 0) and (h >= 8500)
        return res

    CHECK_FNS = {
        "sec-aws-lambda-mem-cost": fn_check_lmb,
        "sec-aws-nat-gw-ha-audit": fn_check_nat,
        "sec-bicep-param-lint": fn_check_bcp,
        "sec-cdk-synth-diff-audit": fn_check_cdk,
        "sec-cdn-cache-key-audit": fn_check_cdy,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "cdn_shd": "sec-cdn-origin-shield-math",
        "cm_iss": "sec-certmanager-issuer-lint",
        "ch_ttl": "sec-clickhouse-ttl-storage",
        "egr_cst": "sec-cloud-egress-cost-model",
        "cf_rul": "sec-cloudflare-page-rules",
    }

    def fn_check_shd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["edge_rps"], 10, 10000000)
        h = u.int_in(d["hit_bps"], 0, 10000)
        c = u.int_in(d["orig_cap"], 10, 1000000)
        p = u.int_in(d["pops_n"], 1, 500)
        if any(v is None for v in (e, h, c, p)):
            return u.inv(tid, "bad_input")
        miss_rps = rhe((10000 - h) * e, 10000)
        load = rhe(10000 * miss_rps, c)
        res = {"task_id": tid, "status": "valid"}
        res["orig_rps"] = miss_rps
        res["orig_bps"] = load
        res["orig_ok"] = not (miss_rps > c)
        return res

    def fn_check_cmi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["cm_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in [x.strip() for x in txt.split(";") if x.strip()]:
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        expected = ("issuer_kind", "acme_server", "duration_h", "renew_before_h", "key_algo", "key_size", "rotation_policy")
        if set(cfg) != set(expected):
            return u.inv(tid, "bad_input")
        kind = cfg["issuer_kind"]
        url = cfg["acme_server"]
        dur = u.csv_int(cfg["duration_h"], 24, 20000)
        ren = u.csv_int(cfg["renew_before_h"], 1, 10000)
        alg = cfg["key_algo"]
        bits = u.csv_int(cfg["key_size"], 128, 8192)
        rot = cfg["rotation_policy"]
        if kind not in ("Issuer", "ClusterIssuer") or alg not in ("RSA", "ECDSA") or rot not in ("Always", "Never"):
            return u.inv(tid, "bad_input")
        if (not (url.startswith("https://") or url.startswith("http://"))) or (" " in url) or ("\t" in url):
            return u.inv(tid, "bad_input")
        if any(x is None for x in (dur, ren, bits)):
            return u.inv(tid, "bad_input")
        errs = []
        if ("staging" in url.lower()) or url.startswith("http://"):
            errs.append("staging_issuer")
        if (ren >= dur) or (ren < 24):
            errs.append("bad_renew_window")
        if (alg == "RSA" and bits < 2048) or (alg == "ECDSA" and bits < 256):
            errs.append("weak_key")
        if rot != "Always":
            errs.append("no_key_rotation")
        errs_s = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "renew_lead_h": dur - ren,
            "failed_checks": errs_s,
            "cert_ok": not errs_s,
        }

    def fn_check_cht(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gb_day"], 1, 100000)
        h = u.int_in(d["hot_d"], 1, 365)
        c = u.int_in(d["cold_d"], 1, 3650)
        n = u.int_in(d["nvme_gb"], 100, 10000000)
        if any(v is None for v in (g, h, c, n)):
            return u.inv(tid, "bad_input")
        nv = h * g
        s3 = c * g
        ex = nv - n if nv > n else 0
        res = {"task_id": tid, "status": "valid"}
        res["hot_gb"] = nv
        res["cold_gb"] = s3
        res["nvme_ok"] = nv <= n
        return res

    def fn_check_egr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["xaz_tb"], 0, 100000)
        n = u.int_in(d["nat_tb"], 0, 100000)
        i = u.int_in(d["inet_tb"], 0, 100000)
        b = u.int_in(d["bud_usd"], 100, 10000000)
        if any(v is None for v in (x, n, i, b)):
            return u.inv(tid, "bad_input")
        bill = 90 * i + 45 * n + 20 * x
        left = b - bill
        out = {"task_id": tid, "status": "valid"}
        out["egr_usd"] = bill
        out["bud_rem"] = left
        out["in_bud"] = b >= bill
        return out

    def fn_check_cfr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rules_n"], 1, 500)
        s = u.int_in(d["syn_ok"], 0, 500)
        l = u.int_in(d["loops_n"], 0, 100)
        p = u.int_in(d["prio_dup"], 0, 100)
        if any(v is None for v in (r, s, l, p)) or s > r:
            return u.inv(tid, "bad_input")
        err = r - s
        rate = rhe(10000 * s, r)
        res = {"task_id": tid, "status": "valid"}
        res["syn_err"] = err
        res["syn_bps"] = rate
        res["rules_ok"] = (s == r) and (l == 0) and (p == 0)
        return res

    CHECK_FNS = {
        "sec-cdn-origin-shield-math": fn_check_shd,
        "sec-certmanager-issuer-lint": fn_check_cmi,
        "sec-clickhouse-ttl-storage": fn_check_cht,
        "sec-cloud-egress-cost-model": fn_check_egr,
        "sec-cloudflare-page-rules": fn_check_cfr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Research and test new or modified hardware or software products to determine performance and interoperability": "onet-18984-research-test-new-modified-hardware",
  "Use network computer-aided design (CAD) software packages to optimize network designs": "onet-18986-use-network-computer-aided-design",
  "Document network support activities": "onet-18993-document-network-support",
  "Create or revise user instructions, procedures, or manuals": "onet-19005-create-revise-user-instructions-manuals",
  "Create or update technical documentation for network installations or changes to existing installations": "onet-19006-create-update-technical-documentation-network",
  "Document help desk requests and resolutions": "onet-19007-document-help-desk-requests-resolutions",
  "Maintain logs of network activity": "onet-19008-maintain-logs-network-activity",
  "Develop and apply time and cost networks to plan, control, and review large projects": "onet-7389-develop-apply-time-cost-networks",
  "CloudWatch LogGroups JSON to infinite-retention cost audit": "sec-aws-cloudwatch-retention",
  "AWS ECS Task Definition JSON to Fargate CPU/Mem & log lint": "sec-aws-ecs-task-def-lint",
  "Lambda duration ms, invocations & memory sweep to GB-sec cost": "sec-aws-lambda-mem-cost",
  "VPC AZs, route tables & NAT Gateways to SPOF & cross-AZ audit": "sec-aws-nat-gw-ha-audit",
  "Azure Bicep & .bicepparam files to secure-param & SKU lint": "sec-bicep-param-lint",
  "AWS CDK diff / Cloud Assembly JSON to IAM & resource impact": "sec-cdk-synth-diff-audit",
  "CDN cache behavior JSON to query/cookie fragmentation audit": "sec-cdn-cache-key-audit",
  "Edge PoP RPS + cache-hit ratio table to origin RPS & pool size": "sec-cdn-origin-shield-math",
  "cert-manager Issuer & Certificate YAML to renewal & key lint": "sec-certmanager-issuer-lint",
  "ClickHouse daily rows, compression & TTL to NVMe/S3 tier plan": "sec-clickhouse-ttl-storage",
  "Cross-AZ, NAT Gateway & Internet egress TB table to cost rollup": "sec-cloud-egress-cost-model",
  "Cloudflare Rulesets JSON to expression syntax & loop-free audit": "sec-cloudflare-page-rules"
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
