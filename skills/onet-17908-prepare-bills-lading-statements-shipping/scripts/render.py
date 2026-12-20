#!/usr/bin/env python3
"""Deterministic renderer for onet-17908-prepare-bills-lading-statements-shipping."""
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
  "onet-17908-prepare-bills-lading-statements-shipping": "onet-17908-prepare-bills-lading-statements-shipping",
  "onet-19541-design-implement-oversee-product-take": "onet-19541-design-implement-oversee-product-take",
  "onet-19542-evaluate-select-technology-solutions-improve": "onet-19542-evaluate-select-technology-solutions-improve",
  "onet-19833-review-environmental-records-freight-carriers": "onet-19833-review-environmental-records-freight-carriers",
  "onet-19995-evaluate-use-inventory-tracking-technology": "onet-19995-evaluate-use-inventory-tracking-technology",
  "onet-19996-develop-logistic-metrics-internal-analysis": "onet-19996-develop-logistic-metrics-internal-analysis",
  "onet-19998-evaluate-use-technologies-global-positioning": "onet-19998-evaluate-use-technologies-global-positioning",
  "onet-20001-develop-document-reverse-logistics-management": "onet-20001-develop-document-reverse-logistics-management",
  "onet-20004-review-global-national-regional-transportation": "onet-20004-review-global-national-regional-transportation",
  "onet-20005-requirements-compliance-environmental-certificati": "onet-20005-requirements-compliance-environmental-certificati",
  "onet-20007-develop-document-minimize-mitigate-carbon": "onet-20007-develop-document-minimize-mitigate-carbon",
  "onet-20008-assess-environmental-impact-energy-efficiency": "onet-20008-assess-environmental-impact-energy-efficiency",
  "onet-20177-perform-administrative-functions-reviewing-writin": "onet-20177-perform-administrative-functions-reviewing-writin",
  "onet-20693-check-load-documentation-completeness-accuracy": "onet-20693-check-load-documentation-completeness-accuracy",
  "onet-20943-manage-strategic-tactical-purchasing-material": "onet-20943-manage-strategic-tactical-purchasing-material",
  "onet-21350-monitor-inventory-levels-products-warehouses": "onet-21350-monitor-inventory-levels-products-warehouses",
  "onet-22-analyze-internal-recommend-implement-procedural": "onet-22-analyze-internal-recommend-implement-procedural",
  "onet-2532-inventory-quantities-sufficient-needs-ordering": "onet-2532-inventory-quantities-sufficient-needs-ordering",
  "onet-2681-adjust-inventory-records-reflect-product": "onet-2681-adjust-inventory-records-reflect-product",
  "onet-2706-record-details-calls-dispatches-messages": "onet-2706-record-details-calls-dispatches-messages"
}
REQ_FIELDS = {
  "onet-17908-prepare-bills-lading-statements-shipping": [
    "loads",
    "bol_cnt",
    "stmt_ok",
    "err_cnt"
  ],
  "onet-19541-design-implement-oversee-product-take": [
    "sold_u",
    "ret_u",
    "recy_u",
    "tgt_bps"
  ],
  "onet-19542-evaluate-select-technology-solutions-improve": [
    "vendors",
    "scored_v",
    "top_pts",
    "min_pts"
  ],
  "onet-19833-review-environmental-records-freight-carriers": [
    "carriers",
    "cert_ok",
    "co2_g_km",
    "cap_g_km"
  ],
  "onet-19995-evaluate-use-inventory-tracking-technology": [
    "sites",
    "rfid_ok",
    "acc_bps",
    "min_bps"
  ],
  "onet-19996-develop-logistic-metrics-internal-analysis": [
    "units_b",
    "kpis_ok",
    "auto_ok",
    "stale_k"
  ],
  "onet-19998-evaluate-use-technologies-global-positioning": [
    "trucks",
    "gps_on",
    "ping_sec",
    "max_sec"
  ],
  "onet-20001-develop-document-reverse-logistics-management": [
    "procs",
    "doc_ok",
    "rec_bps",
    "min_bps"
  ],
  "onet-20004-review-global-national-regional-transportation": [
    "lanes",
    "rev_ok",
    "save_k",
    "tgt_k"
  ],
  "onet-20005-requirements-compliance-environmental-certificati": [
    "reqs",
    "met_r",
    "aud_open",
    "days_left"
  ],
  "onet-20007-develop-document-minimize-mitigate-carbon": [
    "base_t",
    "cur_t",
    "tgt_bps",
    "doc_ok"
  ],
  "onet-20008-assess-environmental-impact-energy-efficiency": [
    "kwh_use",
    "ton_km",
    "cap_x10",
    "clean_bps"
  ],
  "onet-20177-perform-administrative-functions-reviewing-writin": [
    "docs",
    "rev_ok",
    "appr_ok",
    "backlog"
  ],
  "onet-20693-check-load-documentation-completeness-accuracy": [
    "loads",
    "comp_l",
    "acc_l",
    "err_cnt"
  ],
  "onet-20943-manage-strategic-tactical-purchasing-material": [
    "skus",
    "mrp_ok",
    "short_s",
    "save_bps"
  ],
  "onet-21350-monitor-inventory-levels-products-warehouses": [
    "skus",
    "in_band",
    "stockout",
    "overstk"
  ],
  "onet-22-analyze-internal-recommend-implement-procedural": [
    "procs",
    "rec_cnt",
    "impl_cnt",
    "gain_bps"
  ],
  "onet-2532-inventory-quantities-sufficient-needs-ordering": [
    "on_hand",
    "need_u",
    "min_buf",
    "pack_sz"
  ],
  "onet-2681-adjust-inventory-records-reflect-product": [
    "begin_u",
    "recv_u",
    "ship_u",
    "end_u"
  ],
  "onet-2706-record-details-calls-dispatches-messages": [
    "calls",
    "logged_c",
    "disp_c",
    "miss_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-17908-prepare-bills-lading-statements-shipping": [
    "bol_cnt",
    "err_cnt",
    "loads",
    "stmt_ok"
  ],
  "onet-19541-design-implement-oversee-product-take": [
    "recy_u",
    "ret_u",
    "sold_u",
    "tgt_bps"
  ],
  "onet-19542-evaluate-select-technology-solutions-improve": [
    "min_pts",
    "scored_v",
    "top_pts",
    "vendors"
  ],
  "onet-19833-review-environmental-records-freight-carriers": [
    "cap_g_km",
    "carriers",
    "cert_ok",
    "co2_g_km"
  ],
  "onet-19995-evaluate-use-inventory-tracking-technology": [
    "acc_bps",
    "min_bps",
    "rfid_ok",
    "sites"
  ],
  "onet-19996-develop-logistic-metrics-internal-analysis": [
    "auto_ok",
    "kpis_ok",
    "stale_k",
    "units_b"
  ],
  "onet-19998-evaluate-use-technologies-global-positioning": [
    "gps_on",
    "max_sec",
    "ping_sec",
    "trucks"
  ],
  "onet-20001-develop-document-reverse-logistics-management": [
    "doc_ok",
    "min_bps",
    "procs",
    "rec_bps"
  ],
  "onet-20004-review-global-national-regional-transportation": [
    "lanes",
    "rev_ok",
    "save_k",
    "tgt_k"
  ],
  "onet-20005-requirements-compliance-environmental-certificati": [
    "aud_open",
    "days_left",
    "met_r",
    "reqs"
  ],
  "onet-20007-develop-document-minimize-mitigate-carbon": [
    "base_t",
    "cur_t",
    "doc_ok",
    "tgt_bps"
  ],
  "onet-20008-assess-environmental-impact-energy-efficiency": [
    "cap_x10",
    "clean_bps",
    "kwh_use",
    "ton_km"
  ],
  "onet-20177-perform-administrative-functions-reviewing-writin": [
    "appr_ok",
    "backlog",
    "docs",
    "rev_ok"
  ],
  "onet-20693-check-load-documentation-completeness-accuracy": [
    "acc_l",
    "comp_l",
    "err_cnt",
    "loads"
  ],
  "onet-20943-manage-strategic-tactical-purchasing-material": [
    "mrp_ok",
    "save_bps",
    "short_s",
    "skus"
  ],
  "onet-21350-monitor-inventory-levels-products-warehouses": [
    "in_band",
    "overstk",
    "skus",
    "stockout"
  ],
  "onet-22-analyze-internal-recommend-implement-procedural": [
    "gain_bps",
    "impl_cnt",
    "procs",
    "rec_cnt"
  ],
  "onet-2532-inventory-quantities-sufficient-needs-ordering": [
    "min_buf",
    "need_u",
    "on_hand",
    "pack_sz"
  ],
  "onet-2681-adjust-inventory-records-reflect-product": [
    "begin_u",
    "end_u",
    "recv_u",
    "ship_u"
  ],
  "onet-2706-record-details-calls-dispatches-messages": [
    "calls",
    "disp_c",
    "logged_c",
    "miss_c"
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

    def fn_render_bst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["loads"], 1, 50000)
        bc = u.int_in(d["bol_cnt"], 0, 50000)
        so = u.int_in(d["stmt_ok"], 0, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (ld, bc, so, ec) or bc > ld or so > ld:
            return u.inv(tid, "bad_input")
        bbps = u.div_he(bc * 10000, ld)
        sbps = u.div_he(so * 10000, ld)
        return {
            "task_id": tid,
            "status": "valid",
            "bol_bps": bbps,
            "stmt_bps": sbps,
            "docs_clean": bc == ld and so == ld and ec == 0,
        }

    def fn_render_rtb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        su = u.int_in(d["sold_u"], 1, 10**7)
        ru = u.int_in(d["ret_u"], 0, 10**7)
        rc = u.int_in(d["recy_u"], 0, 10**7)
        tb = u.int_in(d["tgt_bps"], 1, 10000)
        if None in (su, ru, rc, tb) or ru > su or rc > ru:
            return u.inv(tid, "bad_input")
        ret_bps = u.div_he(ru * 10000, su)
        rec_bps = u.div_he(rc * 10000, ru) if ru > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "ret_bps": ret_bps,
            "recy_bps": rec_bps,
            "goal_met": rec_bps >= tb and ru > 0,
        }

    def fn_render_sol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["vendors"], 1, 500)
        sv = u.int_in(d["scored_v"], 0, 500)
        tp = u.int_in(d["top_pts"], 0, 1000)
        mp = u.int_in(d["min_pts"], 1, 1000)
        if None in (vn, sv, tp, mp) or sv > vn:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sv * 10000, vn)
        margin = tp - mp
        return {
            "task_id": tid,
            "status": "valid",
            "scored_bps": sbps,
            "pt_margin": margin,
            "select_ok": sv == vn and margin >= 0,
        }

    def fn_render_cen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["carriers"], 1, 5000)
        co = u.int_in(d["cert_ok"], 0, 5000)
        cg = u.int_in(d["co2_g_km"], 1, 10000)
        cp = u.int_in(d["cap_g_km"], 1, 10000)
        if None in (cr, co, cg, cp) or co > cr:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(co * 10000, cr)
        ov = max(0, cg - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "cert_bps": cbps,
            "co2_excess": ov,
            "green_pass": co == cr and ov == 0,
        }

    def fn_render_trk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 5000)
        ro = u.int_in(d["rfid_ok"], 0, 5000)
        ab = u.int_in(d["acc_bps"], 0, 10000)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (st, ro, ab, mb) or ro > st:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, st)
        gap = max(0, mb - ab)
        return {
            "task_id": tid,
            "status": "valid",
            "rfid_bps": rbps,
            "acc_gap": gap,
            "track_ready": ro == st and gap == 0,
        }

    RENDER_FNS = {
        "onet-17908-prepare-bills-lading-statements-shipping": fn_render_bst,
        "onet-19541-design-implement-oversee-product-take": fn_render_rtb,
        "onet-19542-evaluate-select-technology-solutions-improve": fn_render_sol,
        "onet-19833-review-environmental-records-freight-carriers": fn_render_cen,
        "onet-19995-evaluate-use-inventory-tracking-technology": fn_render_trk,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_kdv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ub = u.int_in(d["units_b"], 1, 500)
        ko = u.int_in(d["kpis_ok"], 0, 500)
        ao = u.int_in(d["auto_ok"], 0, 500)
        sk = u.int_in(d["stale_k"], 0, 500)
        if None in (ub, ko, ao, sk) or ko > ub or ao > ko or sk > ko:
            return u.inv(tid, "bad_input")
        kbps = u.div_he(ko * 10000, ub)
        abps = u.div_he(ao * 10000, ub)
        return {
            "task_id": tid,
            "status": "valid",
            "kpi_bps": kbps,
            "auto_bps": abps,
            "bi_live": ko == ub and ao == ub and sk == 0,
        }

    def fn_render_gps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trucks"], 1, 50000)
        go = u.int_in(d["gps_on"], 0, 50000)
        ps = u.int_in(d["ping_sec"], 1, 3600)
        ms = u.int_in(d["max_sec"], 1, 3600)
        if None in (tr, go, ps, ms) or go > tr:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(go * 10000, tr)
        ov = max(0, ps - ms)
        return {
            "task_id": tid,
            "status": "valid",
            "gps_bps": gbps,
            "ping_excess": ov,
            "gps_ready": go == tr and ov == 0,
        }

    def fn_render_rdo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["procs"], 1, 5000)
        do = u.int_in(d["doc_ok"], 0, 5000)
        rb = u.int_in(d["rec_bps"], 0, 10000)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (pr, do, rb, mb) or do > pr:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(do * 10000, pr)
        gap = max(0, mb - rb)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_bps": dbps,
            "rec_gap": gap,
            "rev_ready": do == pr and gap == 0,
        }

    def fn_render_trp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lanes"], 1, 10000)
        ro = u.int_in(d["rev_ok"], 0, 10000)
        sk = u.int_in(d["save_k"], 0, 10**7)
        tk = u.int_in(d["tgt_k"], 1, 10**7)
        if None in (ln, ro, sk, tk) or ro > ln:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, ln)
        sbps = u.div_he(min(sk, tk) * 10000, tk)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "save_bps": sbps,
            "tgt_hit": ro == ln and sk >= tk,
        }

    def fn_render_ecr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 5000)
        mr = u.int_in(d["met_r"], 0, 5000)
        ao = u.int_in(d["aud_open"], 0, 5000)
        dl = u.int_in(d["days_left"], 0, 3650)
        if None in (rq, mr, ao, dl) or mr > rq:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mr * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "met_bps": mbps,
            "unmet_reqs": rq - mr,
            "cert_valid": mr == rq and ao == 0 and dl >= 30,
        }

    RENDER_FNS = {
        "onet-19996-develop-logistic-metrics-internal-analysis": fn_render_kdv,
        "onet-19998-evaluate-use-technologies-global-positioning": fn_render_gps,
        "onet-20001-develop-document-reverse-logistics-management": fn_render_rdo,
        "onet-20004-review-global-national-regional-transportation": fn_render_trp,
        "onet-20005-requirements-compliance-environmental-certificati": fn_render_ecr,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_co2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["base_t"], 1, 10**7)
        ct = u.int_in(d["cur_t"], 0, 10**7)
        tb = u.int_in(d["tgt_bps"], 1, 10000)
        do = u.int_in(d["doc_ok"], 0, 50)
        if None in (bt, ct, tb, do):
            return u.inv(tid, "bad_input")
        cut = bt - ct
        cbps = u.div_he(cut * 10000, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "cut_tons": cut,
            "cut_bps": cbps,
            "goal_met": cbps >= tb and do >= 3,
        }

    def fn_render_nrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kw = u.int_in(d["kwh_use"], 1, 10**8)
        tk = u.int_in(d["ton_km"], 1, 10**8)
        cx = u.int_in(d["cap_x10"], 1, 100000)
        cb = u.int_in(d["clean_bps"], 0, 10000)
        if None in (kw, tk, cx, cb):
            return u.inv(tid, "bad_input")
        int_x10 = u.div_he(kw * 10, tk)
        ov = max(0, int_x10 - cx)
        return {
            "task_id": tid,
            "status": "valid",
            "kwh_tkm_x10": int_x10,
            "cap_excess": ov,
            "eff_pass": ov == 0 and cb >= 5000,
        }

    def fn_render_adm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 50000)
        ro = u.int_in(d["rev_ok"], 0, 50000)
        ao = u.int_in(d["appr_ok"], 0, 50000)
        bl = u.int_in(d["backlog"], 0, 50000)
        if None in (dc, ro, ao, bl) or ro > dc or ao > ro:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ao * 10000, dc)
        pend = dc - ao
        return {
            "task_id": tid,
            "status": "valid",
            "appr_bps": abps,
            "pending_docs": pend,
            "queue_clear": pend == 0 and bl == 0,
        }

    def fn_render_lck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["loads"], 1, 50000)
        cl = u.int_in(d["comp_l"], 0, 50000)
        al = u.int_in(d["acc_l"], 0, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (ld, cl, al, ec) or cl > ld or al > ld:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cl * 10000, ld)
        abps = u.div_he(al * 10000, ld)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cbps,
            "acc_bps": abps,
            "load_ok": cl == ld and al == ld and ec == 0,
        }

    def fn_render_mrp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["skus"], 1, 100000)
        mo = u.int_in(d["mrp_ok"], 0, 100000)
        ss = u.int_in(d["short_s"], 0, 100000)
        sb = u.int_in(d["save_bps"], 0, 10000)
        if None in (sk, mo, ss, sb) or mo > sk or ss > sk:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mo * 10000, sk)
        return {
            "task_id": tid,
            "status": "valid",
            "mrp_bps": mbps,
            "unplanned": sk - mo,
            "mrp_clean": mo == sk and ss == 0 and sb >= 300,
        }

    RENDER_FNS = {
        "onet-20007-develop-document-minimize-mitigate-carbon": fn_render_co2,
        "onet-20008-assess-environmental-impact-energy-efficiency": fn_render_nrg,
        "onet-20177-perform-administrative-functions-reviewing-writin": fn_render_adm,
        "onet-20693-check-load-documentation-completeness-accuracy": fn_render_lck,
        "onet-20943-manage-strategic-tactical-purchasing-material": fn_render_mrp,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_whl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["skus"], 1, 200000)
        ib = u.int_in(d["in_band"], 0, 200000)
        so = u.int_in(d["stockout"], 0, 200000)
        os_c = u.int_in(d["overstk"], 0, 200000)
        if None in (sk, ib, so, os_c) or ib + so + os_c != sk:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(ib * 10000, sk)
        return {
            "task_id": tid,
            "status": "valid",
            "in_band_bps": ibps,
            "out_of_band": so + os_c,
            "wh_balanced": so == 0 and ibps >= 9000,
        }

    def fn_render_pch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["procs"], 1, 5000)
        rc = u.int_in(d["rec_cnt"], 0, 5000)
        ic = u.int_in(d["impl_cnt"], 0, 5000)
        gb = u.int_in(d["gain_bps"], 0, 10000)
        if None in (pr, rc, ic, gb) or rc > pr or ic > rc:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(ic * 10000, rc) if rc > 0 else 10000
        pend = rc - ic
        return {
            "task_id": tid,
            "status": "valid",
            "impl_bps": ibps,
            "pending_rec": pend,
            "impact_ok": pend == 0 and gb >= 500,
        }

    def fn_render_ior(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hand"], 0, 10**7)
        nd = u.int_in(d["need_u"], 1, 10**7)
        mb = u.int_in(d["min_buf"], 0, 10**7)
        ps = u.int_in(d["pack_sz"], 1, 10000)
        if None in (oh, nd, mb, ps):
            return u.inv(tid, "bad_input")
        target = nd + mb
        short = max(0, target - oh)
        packs = (short + ps - 1) // ps if short > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "short_u": short,
            "order_packs": packs,
            "order_qty": packs * ps,
        }

    def fn_render_iad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["begin_u"], 0, 10**7)
        rc = u.int_in(d["recv_u"], 0, 10**7)
        sh = u.int_in(d["ship_u"], 0, 10**7)
        en = u.int_in(d["end_u"], 0, 10**7)
        if None in (bg, rc, sh, en) or sh > bg + rc:
            return u.inv(tid, "bad_input")
        exp = bg + rc - sh
        adj = en - exp
        return {
            "task_id": tid,
            "status": "valid",
            "exp_end_u": exp,
            "adj_u": adj,
            "reconciled": adj == 0,
        }

    def fn_render_dlg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["calls"], 1, 100000)
        lc = u.int_in(d["logged_c"], 0, 100000)
        dc = u.int_in(d["disp_c"], 0, 100000)
        mc = u.int_in(d["miss_c"], 0, 100000)
        if None in (cl, lc, dc, mc) or lc > cl or dc > cl or mc > cl:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lc * 10000, cl)
        dbps = u.div_he(dc * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "log_bps": lbps,
            "disp_bps": dbps,
            "desk_clean": lc == cl and mc == 0,
        }

    RENDER_FNS = {
        "onet-21350-monitor-inventory-levels-products-warehouses": fn_render_whl,
        "onet-22-analyze-internal-recommend-implement-procedural": fn_render_pch,
        "onet-2532-inventory-quantities-sufficient-needs-ordering": fn_render_ior,
        "onet-2681-adjust-inventory-records-reflect-product": fn_render_iad,
        "onet-2706-record-details-calls-dispatches-messages": fn_render_dlg,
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
