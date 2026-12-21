#!/usr/bin/env python3
"""Deterministic renderer for onet-18984-research-test-new-modified-hardware."""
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

    def fn_render_iop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tests_n"], 1, 5000)
        pn = u.int_in(d["pass_n"], 0, 5000)
        lu = u.int_in(d["lat_us"], 1, 1000000)
        mu = u.int_in(d["max_us"], 10, 1000000)
        if None in (tn, pn, lu, mu) or pn > tn:
            return u.inv(tid, "bad_input")
        fl = tn - pn
        pb = u.div_he(pn * 10000, tn)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_n": fl,
            "pass_bps": pb,
            "iop_ok": fl == 0 and lu <= mu,
        }

    def fn_render_cad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        om = u.int_in(d["old_m"], 10, 10000000)
        nm = u.int_in(d["new_m"], 10, 10000000)
        hn = u.int_in(d["hops_n"], 1, 64)
        mh = u.int_in(d["max_hop"], 1, 64)
        if None in (om, nm, hn, mh):
            return u.inv(tid, "bad_input")
        sav = om - nm
        sb = u.div_he(sav * 10000, om)
        return {
            "task_id": tid,
            "status": "valid",
            "saved_m": sav,
            "sav_bps": sb,
            "opt_ok": sav > 0 and hn <= mh,
        }

    def fn_render_sup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tkts_n"], 1, 10000)
        dn = u.int_in(d["doc_n"], 0, 10000)
        ka = u.int_in(d["kb_add"], 0, 5000)
        rn = u.int_in(d["reop_n"], 0, 5000)
        if None in (tn, dn, ka, rn) or dn > tn:
            return u.inv(tid, "bad_input")
        ms = tn - dn
        db = u.div_he(dn * 10000, tn)
        return {
            "task_id": tid,
            "status": "valid",
            "undoc_n": ms,
            "doc_bps": db,
            "sup_ok": ms == 0 and rn == 0,
        }

    def fn_render_umn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["secs_n"], 1, 2000)
        rn = u.int_in(d["rev_n"], 0, 2000)
        rg = u.int_in(d["read_gr"], 1, 20)
        mg = u.int_in(d["max_gr"], 4, 20)
        if None in (sn, rn, rg, mg) or rn > sn:
            return u.inv(tid, "bad_input")
        pd = sn - rn
        rb = u.div_he(rn * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_sec": pd,
            "rev_bps": rb,
            "man_ok": pd == 0 and rg <= mg,
        }

    def fn_render_tdc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["chgs_n"], 1, 5000)
        un = u.int_in(d["upd_n"], 0, 5000)
        ld = u.int_in(d["lag_d"], 0, 365)
        sd = u.int_in(d["sla_d"], 1, 180)
        if None in (cn, un, ld, sd) or un > cn:
            return u.inv(tid, "bad_input")
        ms = cn - un
        ub = u.div_he(un * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_upd": ms,
            "upd_bps": ub,
            "doc_curr": ms == 0 and ld <= sd,
        }

    RENDER_FNS = {
        "onet-18984-research-test-new-modified-hardware": fn_render_iop,
        "onet-18986-use-network-computer-aided-design": fn_render_cad,
        "onet-18993-document-network-support": fn_render_sup,
        "onet-19005-create-revise-user-instructions-manuals": fn_render_umn,
        "onet-19006-create-update-technical-documentation-network": fn_render_tdc,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "hlp_dsk": "onet-19007-document-help-desk-requests-resolutions",
        "act_log": "onet-19008-maintain-logs-network-activity",
        "cpm_net": "onet-7389-develop-apply-time-cost-networks",
        "cw_ret": "sec-aws-cloudwatch-retention",
        "ecs_def": "sec-aws-ecs-task-def-lint",
    }

    def fn_render_hdk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["reqs_n"], 1, 50000)
        rs = u.int_in(d["res_n"], 0, 50000)
        fc = u.int_in(d["fcr_n"], 0, 50000)
        mm = u.int_in(d["mttr_m"], 1, 10000)
        if None in (rn, rs, fc, mm) or rs > rn or fc > rs:
            return u.inv(tid, "bad_input")
        op = rn - rs
        fb = u.div_he(fc * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "open_req": op,
            "fcr_bps": fb,
            "desk_ok": op == 0 and fb >= 7500,
        }

    def fn_render_alg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ek = u.int_in(d["evts_k"], 1, 1000000)
        an = u.int_in(d["anom_n"], 0, 50000)
        dn = u.int_in(d["drop_n"], 0, 50000)
        gd = u.int_in(d["gb_day"], 1, 100000)
        if None in (ek, an, dn, gd):
            return u.inv(tid, "bad_input")
        ab = u.div_he(an * 10000, ek * 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "anom_bps": ab,
            "lossless": dn == 0,
            "clean_log": dn == 0 and an <= 5,
        }

    def fn_render_cpm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = u.int_in(d["crit_d"], 1, 5000)
        td = u.int_in(d["tgt_d"], 1, 5000)
        kd = u.int_in(d["crsh_d"], 0, 1000)
        ck = u.int_in(d["crsh_k"], 1, 10000)
        if None in (cd, td, kd, ck):
            return u.inv(tid, "bad_input")
        over = max(0, cd - td)
        use = min(over, kd)
        cost = use * ck
        return {
            "task_id": tid,
            "status": "valid",
            "over_d": over,
            "crsh_cost": cost,
            "on_tgt": over <= kd,
        }

    def fn_render_cwr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gn = u.int_in(d["grps_n"], 1, 5000)
        ifn = u.int_in(d["inf_n"], 0, 5000)
        gm = u.int_in(d["gb_mo"], 1, 1000000)
        cg = u.int_in(d["cents_gb"], 1, 500)
        if None in (gn, ifn, gm, cg) or ifn > gn:
            return u.inv(tid, "bad_input")
        ib = u.div_he(ifn * 10000, gn)
        mo_c = gm * cg
        return {
            "task_id": tid,
            "status": "valid",
            "inf_bps": ib,
            "mo_cents": mo_c,
            "ret_ok": ifn == 0,
        }

    def fn_render_ecs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cu = u.int_in(d["cpu_u"], 256, 16384)
        mm = u.int_in(d["mem_mb"], 512, 131072)
        rn = u.int_in(d["root_n"], 0, 50)
        lo = u.int_in(d["log_ok"], 0, 50)
        if None in (cu, mm, rn, lo):
            return u.inv(tid, "bad_input")
        rat = u.div_he(mm, cu)
        return {
            "task_id": tid,
            "status": "valid",
            "mb_per_u": rat,
            "non_root": rn == 0,
            "ecs_ok": rn == 0 and lo >= 1 and mm >= cu * 2,
        }

    RENDER_FNS = {
        "onet-19007-document-help-desk-requests-resolutions": fn_render_hdk,
        "onet-19008-maintain-logs-network-activity": fn_render_alg,
        "onet-7389-develop-apply-time-cost-networks": fn_render_cpm,
        "sec-aws-cloudwatch-retention": fn_render_cwr,
        "sec-aws-ecs-task-def-lint": fn_render_ecs,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "lmb_cst": "sec-aws-lambda-mem-cost",
        "nat_ha": "sec-aws-nat-gw-ha-audit",
        "bcp_lnt": "sec-bicep-param-lint",
        "cdk_dif": "sec-cdk-synth-diff-audit",
        "cdn_key": "sec-cdn-cache-key-audit",
    }

    def fn_render_lmb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ik = u.int_in(d["inv_k"], 1, 1000000)
        dm = u.int_in(d["dur_ms"], 1, 900000)
        mm = u.int_in(d["mem_mb"], 128, 10240)
        bu = u.int_in(d["bud_usd"], 1, 1000000)
        if None in (ik, dm, mm, bu):
            return u.inv(tid, "bad_input")
        gb_s = u.div_he(ik * dm * mm, 1024)
        usd = u.div_he(gb_s * 167, 10000000)
        return {
            "task_id": tid,
            "status": "valid",
            "gb_sec": gb_s,
            "est_usd": usd,
            "in_bud": usd <= bu,
        }

    def fn_render_nat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        az = u.int_in(d["az_cnt"], 1, 16)
        nt = u.int_in(d["nat_cnt"], 0, 32)
        xr = u.int_in(d["xaz_rt"], 0, 500)
        ps = u.int_in(d["priv_sub"], 1, 500)
        if None in (az, nt, xr, ps):
            return u.inv(tid, "bad_input")
        gap = max(0, az - nt)
        return {
            "task_id": tid,
            "status": "valid",
            "nat_gap": gap,
            "spof_risk": nt < 2,
            "ha_ok": gap == 0 and nt >= 2 and xr == 0,
        }

    def fn_render_bcp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["bicep_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        entries = [e.strip() for e in s.split(";") if e.strip()]
        if not entries:
            return u.inv(tid, "bad_input")
        secret_words = ("password", "secret", "token", "key", "connstr")
        bad_skus = {"basic", "free", "f1", "b1"}
        seen_p = set()
        seen_s = set()
        flagged = set()
        codes = set()
        for ent in entries:
            cols = [c.strip() for c in ent.split("|")]
            if cols[0] == "param":
                if len(cols) != 5:
                    return u.inv(tid, "bad_input")
                nm, ptype, sec_s, dflt = cols[1], cols[2], cols[3], cols[4]
                if not nm or nm in seen_p or any(c.isspace() for c in nm):
                    return u.inv(tid, "bad_input")
                if ptype not in ("string", "int", "bool") or not dflt:
                    return u.inv(tid, "bad_input")
                sec_b = u.csv_bool(sec_s)
                if sec_b is None:
                    return u.inv(tid, "bad_input")
                seen_p.add(nm)
                low = nm.lower()
                if any(w in low for w in secret_words):
                    if not sec_b:
                        codes.add("unsecured_secret_param")
                        flagged.add(nm)
                    if dflt != "-":
                        codes.add("hardcoded_secret_default")
                        flagged.add(nm)
            elif cols[0] == "sku":
                if len(cols) != 3:
                    return u.inv(tid, "bad_input")
                rname, skuname = cols[1], cols[2]
                if not rname or not skuname or rname in seen_s or any(c.isspace() for c in rname) or any(c.isspace() for c in skuname):
                    return u.inv(tid, "bad_input")
                seen_s.add(rname)
                if skuname.lower() in bad_skus:
                    codes.add("disallowed_sku")
                    flagged.add(rname)
            else:
                return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "param_count": len(seen_p),
            "sku_count": len(seen_s),
            "flagged_items": sorted(flagged),
            "finding_codes": sorted(codes),
            "bicep_ok": len(codes) == 0,
        }

    def fn_render_cdk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["res_add"], 0, 5000)
        rd = u.int_in(d["res_del"], 0, 5000)
        ic = u.int_in(d["iam_chg"], 0, 1000)
        wn = u.int_in(d["wild_n"], 0, 500)
        if None in (ra, rd, ic, wn):
            return u.inv(tid, "bad_input")
        tot = ra + rd
        net = ra - rd
        return {
            "task_id": tid,
            "status": "valid",
            "res_chg": tot,
            "net_res": net,
            "safe_dif": rd == 0 and wn == 0,
        }

    def fn_render_cdy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bn = u.int_in(d["beh_n"], 1, 500)
        qa = u.int_in(d["qry_all"], 0, 500)
        ca = u.int_in(d["cok_all"], 0, 500)
        hb = u.int_in(d["hit_bps"], 0, 10000)
        if None in (bn, qa, ca, hb) or qa > bn or ca > bn:
            return u.inv(tid, "bad_input")
        frag = qa + ca
        return {
            "task_id": tid,
            "status": "valid",
            "frag_cnt": frag,
            "good_hit": hb >= 8500,
            "key_ok": frag == 0 and hb >= 8500,
        }

    RENDER_FNS = {
        "sec-aws-lambda-mem-cost": fn_render_lmb,
        "sec-aws-nat-gw-ha-audit": fn_render_nat,
        "sec-bicep-param-lint": fn_render_bcp,
        "sec-cdk-synth-diff-audit": fn_render_cdk,
        "sec-cdn-cache-key-audit": fn_render_cdy,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "cdn_shd": "sec-cdn-origin-shield-math",
        "cm_iss": "sec-certmanager-issuer-lint",
        "ch_ttl": "sec-clickhouse-ttl-storage",
        "egr_cst": "sec-cloud-egress-cost-model",
        "cf_rul": "sec-cloudflare-page-rules",
    }

    def fn_render_shd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        er = u.int_in(d["edge_rps"], 10, 10000000)
        hb = u.int_in(d["hit_bps"], 0, 10000)
        oc = u.int_in(d["orig_cap"], 10, 1000000)
        pn = u.int_in(d["pops_n"], 1, 500)
        if None in (er, hb, oc, pn):
            return u.inv(tid, "bad_input")
        org = u.div_he(er * (10000 - hb), 10000)
        ub = u.div_he(org * 10000, oc)
        return {
            "task_id": tid,
            "status": "valid",
            "orig_rps": org,
            "orig_bps": ub,
            "orig_ok": org <= oc,
        }

    def fn_render_cmi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["cm_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in [p.strip() for p in s.split(";") if p.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        req_k = {"issuer_kind", "acme_server", "duration_h", "renew_before_h", "key_algo", "key_size", "rotation_policy"}
        if set(kv.keys()) != req_k:
            return u.inv(tid, "bad_input")
        ik = kv["issuer_kind"]
        srv = kv["acme_server"]
        dh = u.csv_int(kv["duration_h"], 24, 20000)
        rh = u.csv_int(kv["renew_before_h"], 1, 10000)
        ka = kv["key_algo"]
        ks = u.csv_int(kv["key_size"], 128, 8192)
        rp = kv["rotation_policy"]
        if ik not in ("Issuer", "ClusterIssuer") or ka not in ("RSA", "ECDSA") or rp not in ("Always", "Never"):
            return u.inv(tid, "bad_input")
        if not (srv.startswith("https://") or srv.startswith("http://")) or any(c.isspace() for c in srv):
            return u.inv(tid, "bad_input")
        if None in (dh, rh, ks):
            return u.inv(tid, "bad_input")
        fails = []
        if "staging" in srv.lower() or srv.startswith("http://"):
            fails.append("staging_issuer")
        if rh >= dh or rh < 24:
            fails.append("bad_renew_window")
        if (ka == "RSA" and ks < 2048) or (ka == "ECDSA" and ks < 256):
            fails.append("weak_key")
        if rp != "Always":
            fails.append("no_key_rotation")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "renew_lead_h": dh - rh,
            "failed_checks": fails,
            "cert_ok": len(fails) == 0,
        }

    def fn_render_cht(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gd = u.int_in(d["gb_day"], 1, 100000)
        hd = u.int_in(d["hot_d"], 1, 365)
        cd = u.int_in(d["cold_d"], 1, 3650)
        ng = u.int_in(d["nvme_gb"], 100, 10000000)
        if None in (gd, hd, cd, ng):
            return u.inv(tid, "bad_input")
        hot = gd * hd
        cold = gd * cd
        ov = max(0, hot - ng)
        return {
            "task_id": tid,
            "status": "valid",
            "hot_gb": hot,
            "cold_gb": cold,
            "nvme_ok": ov == 0,
        }

    def fn_render_egr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        xt = u.int_in(d["xaz_tb"], 0, 100000)
        nt = u.int_in(d["nat_tb"], 0, 100000)
        it = u.int_in(d["inet_tb"], 0, 100000)
        bu = u.int_in(d["bud_usd"], 100, 10000000)
        if None in (xt, nt, it, bu):
            return u.inv(tid, "bad_input")
        usd = xt * 20 + nt * 45 + it * 90
        rem = bu - usd
        return {
            "task_id": tid,
            "status": "valid",
            "egr_usd": usd,
            "bud_rem": rem,
            "in_bud": rem >= 0,
        }

    def fn_render_cfr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rules_n"], 1, 500)
        so = u.int_in(d["syn_ok"], 0, 500)
        lp = u.int_in(d["loops_n"], 0, 100)
        pd = u.int_in(d["prio_dup"], 0, 100)
        if None in (rn, so, lp, pd) or so > rn:
            return u.inv(tid, "bad_input")
        bad = rn - so
        sb = u.div_he(so * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "syn_err": bad,
            "syn_bps": sb,
            "rules_ok": bad == 0 and lp == 0 and pd == 0,
        }

    RENDER_FNS = {
        "sec-cdn-origin-shield-math": fn_render_shd,
        "sec-certmanager-issuer-lint": fn_render_cmi,
        "sec-clickhouse-ttl-storage": fn_render_cht,
        "sec-cloud-egress-cost-model": fn_render_egr,
        "sec-cloudflare-page-rules": fn_render_cfr,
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
