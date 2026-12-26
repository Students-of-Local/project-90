#!/usr/bin/env python3
"""Clean-room independent verifier for med-ub04-fl76-79-provider-npi."""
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
  "med-ub04-fl76-79-provider-npi": "med-ub04-fl76-79-provider-npi",
  "med-ub04-to-x12-837i-map": "med-ub04-to-x12-837i-map",
  "med-unreconciled-era-suspense-queue": "med-unreconciled-era-suspense-queue",
  "med-usp-795-797-mfr-batch-conserve": "med-usp-795-797-mfr-batch-conserve",
  "med-usp-797-bud-category-lookup": "med-usp-797-bud-category-lookup",
  "med-x12-271-hsd-iii-visit-caps": "med-x12-271-hsd-iii-visit-caps",
  "med-x12-275-attachment-pdf-lint": "med-x12-275-attachment-pdf-lint",
  "med-x12-277ca-stc-triage": "med-x12-277ca-stc-triage",
  "med-x12-278-hcr-response-parse": "med-x12-278-hcr-response-parse",
  "med-x12-278-request-packet": "med-x12-278-request-packet",
  "med-x12-999-ik3-ik4-decoder": "med-x12-999-ik3-ik4-decoder",
  "med-x12-envelope-count-tie": "med-x12-envelope-count-tie",
  "med-x12-isa-delimiter-extract": "med-x12-isa-delimiter-extract",
  "onet-17073-assess-risks-benefits-therapies-allergic": "onet-17073-assess-risks-benefits-therapies-allergic",
  "onet-17078-record-patients-health-histories": "onet-17078-record-patients-health-histories",
  "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio": "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio",
  "onet-17099-write-patient-discharge-summaries-send": "onet-17099-write-patient-discharge-summaries-send",
  "onet-17167-document-evaluate-patients-medical-histories": "onet-17167-document-evaluate-patients-medical-histories",
  "onet-17212-document-review-comprehensive-patients-histories": "onet-17212-document-review-comprehensive-patients-histories",
  "onet-17213-prepare-preventive-health-reports-problem": "onet-17213-prepare-preventive-health-reports-problem"
}
REQ_FIELDS = {
  "med-ub04-fl76-79-provider-npi": [
    "clm_tot",
    "fl76_ok",
    "fl77_ok",
    "luhn_ok"
  ],
  "med-ub04-to-x12-837i-map": [
    "lin_tot",
    "rev_ok",
    "chg_cents",
    "sum_cents"
  ],
  "med-unreconciled-era-suspense-queue": [
    "pmt_cents",
    "post_cents",
    "adj_cents",
    "age_days"
  ],
  "med-usp-795-797-mfr-batch-conserve": [
    "api_mg",
    "exc_mg",
    "yield_mg",
    "loss_lim"
  ],
  "med-usp-797-bud-category-lookup": [
    "cat_num",
    "stor_code",
    "ster_ok",
    "req_days"
  ],
  "med-x12-271-hsd-iii-visit-caps": [
    "x12_raw"
  ],
  "med-x12-275-attachment-pdf-lint": [
    "x12_raw",
    "max_kb"
  ],
  "med-x12-277ca-stc-triage": [
    "x12_raw"
  ],
  "med-x12-278-hcr-response-parse": [
    "x12_raw"
  ],
  "med-x12-278-request-packet": [
    "seg_tot",
    "pat_ok",
    "svc_ok",
    "diag_ok"
  ],
  "med-x12-999-ik3-ik4-decoder": [
    "x12_raw"
  ],
  "med-x12-envelope-count-tie": [
    "x12_raw"
  ],
  "med-x12-isa-delimiter-extract": [
    "isa_raw"
  ],
  "onet-17073-assess-risks-benefits-therapies-allergic": [
    "ben_pts",
    "rsk_pts",
    "anaph_hx",
    "epi_rdy"
  ],
  "onet-17078-record-patients-health-histories": [
    "sec_tot",
    "med_ok",
    "alg_ok",
    "fam_ok"
  ],
  "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio": [
    "bmi_x10",
    "asa_cls",
    "nic_off",
    "clr_ok"
  ],
  "onet-17099-write-patient-discharge-summaries-send": [
    "sum_tot",
    "med_rec",
    "fu_ok",
    "sent_hr"
  ],
  "onet-17167-document-evaluate-patients-medical-histories": [
    "cht_tot",
    "hx_ok",
    "eval_ok",
    "sign_ok"
  ],
  "onet-17212-document-review-comprehensive-patients-histories": [
    "dom_tot",
    "doc_ok",
    "rev_ok",
    "flag_cnt"
  ],
  "onet-17213-prepare-preventive-health-reports-problem": [
    "scr_tot",
    "due_cnt",
    "done_cnt",
    "esc_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-ub04-fl76-79-provider-npi": [
    "clm_tot",
    "fl76_ok",
    "fl77_ok",
    "luhn_ok"
  ],
  "med-ub04-to-x12-837i-map": [
    "chg_cents",
    "lin_tot",
    "rev_ok",
    "sum_cents"
  ],
  "med-unreconciled-era-suspense-queue": [
    "adj_cents",
    "age_days",
    "pmt_cents",
    "post_cents"
  ],
  "med-usp-795-797-mfr-batch-conserve": [
    "api_mg",
    "exc_mg",
    "loss_lim",
    "yield_mg"
  ],
  "med-usp-797-bud-category-lookup": [
    "cat_num",
    "req_days",
    "ster_ok",
    "stor_code"
  ],
  "med-x12-271-hsd-iii-visit-caps": [
    "x12_raw"
  ],
  "med-x12-275-attachment-pdf-lint": [
    "max_kb",
    "x12_raw"
  ],
  "med-x12-277ca-stc-triage": [
    "x12_raw"
  ],
  "med-x12-278-hcr-response-parse": [
    "x12_raw"
  ],
  "med-x12-278-request-packet": [
    "diag_ok",
    "pat_ok",
    "seg_tot",
    "svc_ok"
  ],
  "med-x12-999-ik3-ik4-decoder": [
    "x12_raw"
  ],
  "med-x12-envelope-count-tie": [
    "x12_raw"
  ],
  "med-x12-isa-delimiter-extract": [
    "isa_raw"
  ],
  "onet-17073-assess-risks-benefits-therapies-allergic": [
    "anaph_hx",
    "ben_pts",
    "epi_rdy",
    "rsk_pts"
  ],
  "onet-17078-record-patients-health-histories": [
    "alg_ok",
    "fam_ok",
    "med_ok",
    "sec_tot"
  ],
  "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio": [
    "asa_cls",
    "bmi_x10",
    "clr_ok",
    "nic_off"
  ],
  "onet-17099-write-patient-discharge-summaries-send": [
    "fu_ok",
    "med_rec",
    "sent_hr",
    "sum_tot"
  ],
  "onet-17167-document-evaluate-patients-medical-histories": [
    "cht_tot",
    "eval_ok",
    "hx_ok",
    "sign_ok"
  ],
  "onet-17212-document-review-comprehensive-patients-histories": [
    "doc_ok",
    "dom_tot",
    "flag_cnt",
    "rev_ok"
  ],
  "onet-17213-prepare-preventive-health-reports-problem": [
    "done_cnt",
    "due_cnt",
    "esc_cnt",
    "scr_tot"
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
        "ub04_npi": "med-ub04-fl76-79-provider-npi",
        "ub04_837i": "med-ub04-to-x12-837i-map",
        "era_susp": "med-unreconciled-era-suspense-queue",
        "usp_mfr": "med-usp-795-797-mfr-batch-conserve",
        "usp_bud": "med-usp-797-bud-category-lookup",
    }

    def fn_check_ub04_npi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clm_tot"], 1, 20000)
        a = u.int_in(d["fl76_ok"], 0, 20000)
        b = u.int_in(d["fl77_ok"], 0, 20000)
        l = u.int_in(d["luhn_ok"], 0, 20000)
        if any(x is None for x in (c, a, b, l)) or a > c or b > c or l > c:
            return u.inv(tid, "bad_input")
        tot = 3 * c - (a + b + l)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "npi_pass": not (tot >= 1),
        }

    def fn_check_ub04_837i(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["lin_tot"], 1, 999)
        r = u.int_in(d["rev_ok"], 0, 999)
        c = u.int_in(d["chg_cents"], 0, 10**9)
        s = u.int_in(d["sum_cents"], 0, 10**9)
        if any(x is None for x in (n, r, c, s)) or r > n:
            return u.inv(tid, "bad_input")
        rg = n - r
        v = c - s
        return {
            "task_id": tid,
            "status": "valid",
            "rev_gaps": rg,
            "chg_var_cents": v,
            "map_ready": not (rg >= 1) and not (v != 0),
        }

    def fn_check_era_susp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pmt_cents"], 0, 10**9)
        q = u.int_in(d["post_cents"], 0, 10**9)
        a = u.int_in(d["adj_cents"], -10**8, 10**8)
        g = u.int_in(d["age_days"], 0, 3650)
        if any(x is None for x in (p, q, a, g)):
            return u.inv(tid, "bad_input")
        bal = p - (q + a)
        zero = bal == 0
        return {
            "task_id": tid,
            "status": "valid",
            "suspense_cents": bal,
            "escalate_sla": (not zero) and (g >= 15),
            "reconciled": zero,
        }

    def fn_check_usp_mfr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["api_mg"], 1, 10**8)
        e = u.int_in(d["exc_mg"], 0, 10**8)
        y = u.int_in(d["yield_mg"], 0, 2 * 10**8)
        l = u.int_in(d["loss_lim"], 1, 2000)
        if any(x is None for x in (a, e, y, l)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        tot = a + e
        delta = tot - y if tot >= y else y - tot
        bps = rhe(delta * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "theo_mg": tot,
            "loss_bps": bps,
            "batch_pass": not (y > tot) and not (bps > l),
        }

    def fn_check_usp_bud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cat_num"], 1, 3)
        s = u.int_in(d["stor_code"], 1, 3)
        t = u.int_in(d["ster_ok"], 0, 1)
        r = u.int_in(d["req_days"], 1, 365)
        if any(x is None for x in (c, s, t, r)):
            return u.inv(tid, "bad_input")
        tbl = {
            (1, 1, 0): 1, (1, 2, 0): 1, (1, 3, 0): 1,
            (1, 1, 1): 1, (1, 2, 1): 1, (1, 3, 1): 1,
            (2, 1, 0): 4, (2, 2, 0): 10, (2, 3, 0): 45,
            (2, 1, 1): 30, (2, 2, 1): 45, (2, 3, 1): 60,
            (3, 1, 0): 60, (3, 2, 0): 90, (3, 3, 0): 120,
            (3, 1, 1): 60, (3, 2, 1): 90, (3, 3, 1): 120,
        }
        lim = tbl[(c, s, t)]
        return {
            "task_id": tid,
            "status": "valid",
            "max_bud_days": lim,
            "bud_ok": not (r > lim),
        }

    CHECK_FNS = {
        "med-ub04-fl76-79-provider-npi": fn_check_ub04_npi,
        "med-ub04-to-x12-837i-map": fn_check_ub04_837i,
        "med-unreconciled-era-suspense-queue": fn_check_era_susp,
        "med-usp-795-797-mfr-batch-conserve": fn_check_usp_mfr,
        "med-usp-797-bud-category-lookup": fn_check_usp_bud,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "x271_cap": "med-x12-271-hsd-iii-visit-caps",
        "x275_pdf": "med-x12-275-attachment-pdf-lint",
        "x277_stc": "med-x12-277ca-stc-triage",
        "x278_hcr": "med-x12-278-hcr-response-parse",
        "x278_req": "med-x12-278-request-packet",
    }

    def fn_check_x271_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["x12_raw"], 220)
        if txt is None or "~" not in txt:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("~") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        neb = 0
        nhsd = 0
        nmsg = 0
        units = 0
        pcode = set()
        need_a = False
        for r in rows:
            f = r.split("*")
            hd = f[0]
            if hd == "EB":
                if len(f) < 2 or not f[1]:
                    return u.inv(tid, "bad_input")
                neb += 1
            elif hd == "HSD":
                if len(f) < 3 or not f[1] or not u.digits(f[2]):
                    return u.inv(tid, "bad_input")
                nhsd += 1
                units += int(f[2])
            elif hd == "III":
                if len(f) < 3 or not f[1] or not f[2]:
                    return u.inv(tid, "bad_input")
                if f[1] == "ZZ":
                    pcode.add(f[2])
            elif hd == "MSG":
                if len(f) < 2 or not f[1]:
                    return u.inv(tid, "bad_input")
                nmsg += 1
                t = f[1].upper()
                if "AUTH" in t or "PRIOR" in t:
                    need_a = True
            else:
                return u.inv(tid, "bad_input")
        if neb == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "eb_count": neb,
            "hsd_count": nhsd,
            "total_cap_units": units,
            "pos_codes": sorted(pcode),
            "auth_required": need_a,
            "msg_count": nmsg,
            "cap_ok": (nhsd >= 1) and (units >= 1),
        }

    def fn_check_x275_pdf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["x12_raw"], 220)
        lim = u.int_in(d["max_kb"], 100, 50000)
        if txt is None or lim is None or "~" not in txt:
            return u.inv(tid, "bad_input")
        t_id = ""
        p_id = ""
        tc = ""
        blen = 0
        mfmt = ""
        for chunk in txt.split("~"):
            s = chunk.strip()
            if not s:
                continue
            f = s.split("*")
            hd = f[0]
            if hd == "TRN":
                if len(f) < 3 or not f[2]:
                    return u.inv(tid, "bad_input")
                t_id = f[2]
            elif hd == "PWK":
                if len(f) < 7 or not f[2] or not f[6]:
                    return u.inv(tid, "bad_input")
                tc = f[2]
                p_id = f[6]
            elif hd == "BIN":
                if len(f) < 3 or not u.digits(f[1]) or not f[2]:
                    return u.inv(tid, "bad_input")
                blen = int(f[1])
                mfmt = f[2].upper()
            else:
                return u.inv(tid, "bad_input")
        if not t_id or not p_id or blen <= 0:
            return u.inv(tid, "bad_input")
        q, rem = divmod(4 * blen, 3000)
        if 2 * rem > 3000 or (2 * rem == 3000 and (q & 1)):
            q += 1
        same = t_id == p_id
        issues = []
        if not same:
            issues.append("acn_mismatch")
        if tc not in ("EL", "FT", "BM"):
            issues.append("bad_transmission_code")
        if mfmt not in ("PDF", "TIFF"):
            issues.append("unsupported_mime")
        if q > lim:
            issues.append("size_exceeds_cap")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "acn_match": same,
            "mime_fmt": mfmt,
            "b64_kb": q,
            "findings": issues,
            "attach_ok": not issues,
        }

    def fn_check_x277_stc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["x12_raw"], 220)
        if txt is None or "~" not in txt:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("~") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        na = 0
        nr = 0
        ni = 0
        ramt = 0
        rset = set()
        for r in rows:
            f = r.split("*")
            if f[0] != "STC" or len(f) < 5 or ":" not in f[1] or not u.digits(f[4]):
                return u.inv(tid, "bad_input")
            c = f[1][:f[1].find(":")]
            ac = f[3]
            dl = int(f[4])
            if c in ("A0", "A1", "A2") and ac != "U":
                na += 1
            elif c in ("A3", "A6", "A7", "A8") or ac == "U":
                nr += 1
                ramt += dl
                rset.add(f[1])
            elif c in ("F0", "F1", "F2", "P0"):
                ni += 1
            else:
                return u.inv(tid, "bad_input")
        n = na + nr + ni
        k, rem = divmod(na * 10000, n)
        if 2 * rem > n or (2 * rem == n and (k & 1)):
            k += 1
        return {
            "task_id": tid,
            "status": "valid",
            "claim_count": n,
            "acc_count": na,
            "rej_count": nr,
            "info_count": ni,
            "acc_bps": k,
            "rej_amt": ramt,
            "rej_codes": sorted(rset),
            "clean_batch": nr == 0,
        }

    def fn_check_x278_hcr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["x12_raw"], 220)
        if txt is None or "~" not in txt:
            return u.inv(tid, "bad_input")
        lmap = {"A1": "certified_total", "A2": "not_certified", "A3": "not_certified", "A4": "pended", "A6": "modified"}
        ac = ""
        an = ""
        ndays = 0
        nunits = 0
        for chunk in txt.split("~"):
            s = chunk.strip()
            if not s:
                continue
            f = s.split("*")
            hd = f[0]
            if hd == "HCR":
                if len(f) < 2 or f[1] not in lmap:
                    return u.inv(tid, "bad_input")
                ac = f[1]
                an = f[2].strip() if len(f) >= 3 else ""
            elif hd == "DTP":
                if len(f) < 4:
                    return u.inv(tid, "bad_input")
                if f[2] == "RD8":
                    parts = f[3].split("-")
                    if len(parts) != 2 or len(parts[0]) != 8 or len(parts[1]) != 8:
                        return u.inv(tid, "bad_input")
                    a, b = parts[0], parts[1]
                    dt1 = u.parse_date(a[0:4] + "-" + a[4:6] + "-" + a[6:8])
                    dt2 = u.parse_date(b[0:4] + "-" + b[4:6] + "-" + b[6:8])
                    if dt1 is None or dt2 is None or dt2 < dt1:
                        return u.inv(tid, "bad_input")
                    ndays = (dt2 - dt1).days + 1
                elif f[2] == "D8":
                    v = f[3]
                    if len(v) != 8 or u.parse_date(v[0:4] + "-" + v[4:6] + "-" + v[6:8]) is None:
                        return u.inv(tid, "bad_input")
                    ndays = 1
                else:
                    return u.inv(tid, "bad_input")
            elif hd == "SV1":
                if len(f) < 5 or not u.digits(f[4]):
                    return u.inv(tid, "bad_input")
                nunits += int(f[4])
            elif hd == "SV2":
                if len(f) < 6 or not u.digits(f[5]):
                    return u.inv(tid, "bad_input")
                nunits += int(f[5])
            else:
                return u.inv(tid, "bad_input")
        if not ac:
            return u.inv(tid, "bad_input")
        ok_auth = bool(an)
        return {
            "task_id": tid,
            "status": "valid",
            "action_code": ac,
            "action_label": lmap[ac],
            "has_auth_num": ok_auth,
            "valid_days": ndays,
            "cert_units": nunits,
            "full_cert": (ac == "A1") and ok_auth and (ndays > 0),
        }

    def fn_check_x278_req(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["seg_tot"], 1, 500)
        p = u.int_in(d["pat_ok"], 0, 1)
        v = u.int_in(d["svc_ok"], 0, 1)
        g = u.int_in(d["diag_ok"], 0, 1)
        if any(x is None for x in (s, p, v, g)):
            return u.inv(tid, "bad_input")
        tot = p + v + g
        return {
            "task_id": tid,
            "status": "valid",
            "blocks_ok": tot,
            "packet_ready": (tot == 3) and not (s < 8),
        }

    CHECK_FNS = {
        "med-x12-271-hsd-iii-visit-caps": fn_check_x271_cap,
        "med-x12-275-attachment-pdf-lint": fn_check_x275_pdf,
        "med-x12-277ca-stc-triage": fn_check_x277_stc,
        "med-x12-278-hcr-response-parse": fn_check_x278_hcr,
        "med-x12-278-request-packet": fn_check_x278_req,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "x999_ik": "med-x12-999-ik3-ik4-decoder",
        "x12_env": "med-x12-envelope-count-tie",
        "x12_isa": "med-x12-isa-delimiter-extract",
        "alg_ther": "onet-17073-assess-risks-benefits-therapies-allergic",
        "pt_hx78": "onet-17078-record-patients-health-histories",
    }

    def fn_check_x999_ik(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["x12_raw"], 220)
        if txt is None or "~" not in txt:
            return u.inv(tid, "bad_input")
        k3 = 0
        k4 = 0
        fa = ""
        n_inc = -1
        n_acc = -1
        ptrs = []
        for chunk in txt.split("~"):
            s = chunk.strip()
            if not s:
                continue
            f = s.split("*")
            hd = f[0]
            if hd == "AK2":
                if len(f) < 3 or not f[1] or not f[2]:
                    return u.inv(tid, "bad_input")
            elif hd == "IK3":
                if len(f) < 5 or not f[1] or not u.digits(f[2]):
                    return u.inv(tid, "bad_input")
                k3 += 1
                ptrs.append("L" + (f[3] or "0") + "/" + f[1] + "@" + f[2])
            elif hd == "IK4":
                if len(f) < 4 or not u.digits(f[1]):
                    return u.inv(tid, "bad_input")
                k4 += 1
            elif hd == "IK5":
                if len(f) < 2 or f[1] not in ("A", "E", "R"):
                    return u.inv(tid, "bad_input")
            elif hd == "AK9":
                if len(f) < 5 or f[1] not in ("A", "E", "P", "R") or not u.digits(f[2]) or not u.digits(f[4]):
                    return u.inv(tid, "bad_input")
                fa = f[1]
                n_inc = int(f[2])
                n_acc = int(f[4])
                if n_acc > n_inc:
                    return u.inv(tid, "bad_input")
            else:
                return u.inv(tid, "bad_input")
        if not fa:
            return u.inv(tid, "bad_input")
        ptrs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "ik3_count": k3,
            "ik4_count": k4,
            "func_ack": fa,
            "tx_rejected": n_inc - n_acc,
            "error_locs": ptrs,
            "ack_clean": (fa == "A") and (k3 + k4 == 0),
        }

    def fn_check_x12_env(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["x12_raw"], 220)
        if txt is None or "~" not in txt:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("~") if x.strip()]
        if len(rows) < 6:
            return u.inv(tid, "bad_input")
        ic = ""
        closed_iea = False
        gc = ""
        ng = 0
        ns_g = 0
        ns_all = 0
        sc = ""
        scnt = 0
        issues = set()
        for r in rows:
            f = r.split("*")
            hd = f[0]
            if hd == "ISA":
                if ic or closed_iea:
                    return u.inv(tid, "bad_input")
                if len(f) == 17:
                    ic = f[13]
                elif len(f) == 4:
                    ic = f[3]
                else:
                    return u.inv(tid, "bad_input")
                if not ic.strip():
                    return u.inv(tid, "bad_input")
            elif hd == "IEA":
                if not ic or closed_iea or gc or sc or len(f) < 3 or not u.digits(f[1]) or not f[2].strip():
                    return u.inv(tid, "bad_input")
                closed_iea = True
                if int(f[1]) != ng:
                    issues.add("iea_count_mismatch")
                if f[2] != ic:
                    issues.add("isa_ctrl_mismatch")
            elif hd == "GS":
                if not ic or closed_iea or gc or sc or len(f) < 7 or not f[6].strip():
                    return u.inv(tid, "bad_input")
                ng += 1
                gc = f[6]
                ns_g = 0
            elif hd == "GE":
                if not gc or closed_iea or sc or len(f) < 3 or not u.digits(f[1]) or not f[2].strip():
                    return u.inv(tid, "bad_input")
                if int(f[1]) != ns_g:
                    issues.add("ge_count_mismatch")
                if f[2] != gc:
                    issues.add("gs_ctrl_mismatch")
                gc = ""
            elif hd == "ST":
                if not gc or closed_iea or sc or len(f) < 3 or not f[2].strip():
                    return u.inv(tid, "bad_input")
                ns_all += 1
                ns_g += 1
                sc = f[2]
                scnt = 1
            elif hd == "SE":
                if not sc or closed_iea or len(f) < 3 or not u.digits(f[1]) or not f[2].strip():
                    return u.inv(tid, "bad_input")
                scnt += 1
                if int(f[1]) != scnt:
                    issues.add("se_count_mismatch")
                if f[2] != sc:
                    issues.add("st_ctrl_mismatch")
                sc = ""
            else:
                if closed_iea or not sc:
                    return u.inv(tid, "bad_input")
                scnt += 1
        if not ic or not closed_iea or gc or sc or ng == 0 or ns_all == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "gs_count": ng,
            "st_count": ns_all,
            "seg_count": len(rows),
            "findings": out_f,
            "env_tied": not out_f,
        }

    def fn_check_x12_isa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["isa_raw"], 220)
        if txt is None or not txt.startswith("ISA") or len(txt) < 10:
            return u.inv(tid, "bad_input")
        sep = txt[3]
        trm = txt[-1]
        issues = set()
        if len(txt) != 106:
            issues.add("bad_isa_length")
        toks = txt[:-1].split(sep)
        lens = [2, 10, 2, 10, 2, 15, 2, 15, 6, 4, 1, 5, 9, 1, 1, 1]
        cn = ""
        ui = ""
        ss = ""
        if len(toks) != 17:
            issues.add("bad_elem_count")
        else:
            f = toks[1:]
            if any(len(f[i]) != lens[i] for i in range(16)):
                issues.add("bad_field_width")
            rp = f[10]
            cn = f[12]
            ui = f[14]
            ss = f[15]
            if not (len(cn) == 9 and u.digits(cn)):
                issues.add("bad_ctrl_num")
            if ui not in ("P", "T", "I"):
                issues.add("bad_usage_ind")
            if len({sep, rp, ss, trm}) != 4:
                issues.add("delimiter_collision")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "isa_len": len(txt),
            "elem_sep": sep,
            "sub_sep": ss,
            "seg_term": trm,
            "ctrl_num": cn,
            "usage_ind": ui,
            "findings": out_f,
            "isa_valid": not out_f,
        }

    def fn_check_alg_ther(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["ben_pts"], 0, 100)
        r = u.int_in(d["rsk_pts"], 0, 100)
        a = u.int_in(d["anaph_hx"], 0, 1)
        e = u.int_in(d["epi_rdy"], 0, 1)
        if any(x is None for x in (b, r, a, e)):
            return u.inv(tid, "bad_input")
        pen = 20 * a
        sc = b - r - pen
        ready = not (a == 1 and e == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "net_score": sc,
            "safety_ok": ready,
            "proceed_ok": (sc >= 1) and ready,
        }

    def fn_check_pt_hx78(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sec_tot"], 1, 50)
        m = u.int_in(d["med_ok"], 0, 50)
        a = u.int_in(d["alg_ok"], 0, 50)
        f = u.int_in(d["fam_ok"], 0, 50)
        if any(x is None for x in (s, m, a, f)) or m > s or a > s or f > s:
            return u.inv(tid, "bad_input")
        tot = 3 * s - (m + a + f)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "hx_complete": not (tot >= 1),
        }

    CHECK_FNS = {
        "med-x12-999-ik3-ik4-decoder": fn_check_x999_ik,
        "med-x12-envelope-count-tie": fn_check_x12_env,
        "med-x12-isa-delimiter-extract": fn_check_x12_isa,
        "onet-17073-assess-risks-benefits-therapies-allergic": fn_check_alg_ther,
        "onet-17078-record-patients-health-histories": fn_check_pt_hx78,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "lipo_elg": "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio",
        "dc_sum": "onet-17099-write-patient-discharge-summaries-send",
        "pt_hx67": "onet-17167-document-evaluate-patients-medical-histories",
        "pt_hx12": "onet-17212-document-review-comprehensive-patients-histories",
        "prev_rpt": "onet-17213-prepare-preventive-health-reports-problem",
    }

    def fn_check_lipo_elg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bmi_x10"], 150, 600)
        a = u.int_in(d["asa_cls"], 1, 5)
        n = u.int_in(d["nic_off"], 0, 1)
        c = u.int_in(d["clr_ok"], 0, 1)
        if any(x is None for x in (b, a, n, c)):
            return u.inv(tid, "bad_input")
        in_b = (b >= 185) and not (b > 350)
        low_a = not (a >= 3)
        return {
            "task_id": tid,
            "status": "valid",
            "bmi_in_rng": in_b,
            "eligible": in_b and low_a and (n > 0) and (c > 0),
        }

    def fn_check_dc_sum(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sum_tot"], 1, 5000)
        m = u.int_in(d["med_rec"], 0, 5000)
        f = u.int_in(d["fu_ok"], 0, 5000)
        h = u.int_in(d["sent_hr"], 0, 720)
        if any(x is None for x in (s, m, f, h)) or m > s or f > s:
            return u.inv(tid, "bad_input")
        miss_n = 2 * s - (m + f)
        fast = not (h > 24)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_cnt": miss_n,
            "timely_24h": fast,
            "dc_pass": fast and not (miss_n >= 1),
        }

    def fn_check_pt_hx67(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cht_tot"], 1, 5000)
        h = u.int_in(d["hx_ok"], 0, 5000)
        e = u.int_in(d["eval_ok"], 0, 5000)
        s = u.int_in(d["sign_ok"], 0, 5000)
        if any(x is None for x in (c, h, e, s)) or h > c or e > c or s > c:
            return u.inv(tid, "bad_input")
        tot = 3 * c - (h + e + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "eval_pass": not (tot >= 1),
        }

    def fn_check_pt_hx12(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["dom_tot"], 1, 100)
        o = u.int_in(d["doc_ok"], 0, 100)
        r = u.int_in(d["rev_ok"], 0, 100)
        f = u.int_in(d["flag_cnt"], 0, 100)
        if any(x is None for x in (t, o, r, f)) or o > t or r > t or f > t:
            return u.inv(tid, "bad_input")
        bad = 2 * t - (o + r)
        return {
            "task_id": tid,
            "status": "valid",
            "domain_gaps": bad,
            "needs_followup": not (f <= 0),
            "comp_pass": not (bad >= 1),
        }

    def fn_check_prev_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["scr_tot"], 1, 10000)
        du = u.int_in(d["due_cnt"], 1, 10000)
        dn = u.int_in(d["done_cnt"], 0, 10000)
        e = u.int_in(d["esc_cnt"], 0, 10000)
        if any(x is None for x in (s, du, dn, e)) or du > s or dn > du or e > dn:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        open_s = du - dn
        pct = rhe(dn * 100, du)
        return {
            "task_id": tid,
            "status": "valid",
            "screen_gap": open_s,
            "cov_pct": pct,
            "target_met": not (pct < 80),
        }

    CHECK_FNS = {
        "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio": fn_check_lipo_elg,
        "onet-17099-write-patient-discharge-summaries-send": fn_check_dc_sum,
        "onet-17167-document-evaluate-patients-medical-histories": fn_check_pt_hx67,
        "onet-17212-document-review-comprehensive-patients-histories": fn_check_pt_hx12,
        "onet-17213-prepare-preventive-health-reports-problem": fn_check_prev_rpt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "UB-04 FL 76-79 attending/operating/other provider NPI & role align": "med-ub04-fl76-79-provider-npi",
  "UB-04 structured JSON to X12 837I loop/segment crosswalk verifier": "med-ub04-to-x12-837i-map",
  "Unmatched 835 ERA payment lines (suspense/unidentified) to claim match queue": "med-unreconciled-era-suspense-queue",
  "USP <795>/<797> Master Formulation & Compounding Record mass/vol tie": "med-usp-795-797-mfr-batch-conserve",
  "USP <797> compounded sterile prep Category 1/2/3 & temp to exact BUD": "med-usp-797-bud-category-lookup",
  "X12 271 HSD/III*ZZ/MSG benefit-limit & annual visit-cap extractor": "med-x12-271-hsd-iii-visit-caps",
  "X12 275 / HL7 attachment packet control-number match & PDF/TIFF spec check": "med-x12-275-attachment-pdf-lint",
  "X12 277CA claim acknowledgment STC status-code batch triage table": "med-x12-277ca-stc-triage",
  "X12 278 HCR certification action, auth-number & validity-window parser": "med-x12-278-hcr-response-parse",
  "Scheduled order metadata + provider NPI to valid X12 278 request": "med-x12-278-request-packet",
  "X12 999 acknowledgment IK3/IK4/IK5 error pointer to 837 line locator": "med-x12-999-ik3-ik4-decoder",
  "X12 ISA/IEA, GS/GE & ST/SE control-number & segment-count proof": "med-x12-envelope-count-tie",
  "X12 EDI 106-byte ISA fixed header delimiter & control-number audit": "med-x12-isa-delimiter-extract",
  "Assess the risks and benefits of therapies for allergic and immunologic disorders": "onet-17073-assess-risks-benefits-therapies-allergic",
  "Record patients' health histories": "onet-17078-record-patients-health-histories",
  "Evaluate patients to determine eligibility for cosmetic procedures such as liposuction, laser resurfacing": "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio",
  "Write patient discharge summaries and send them to primary care physicians": "onet-17099-write-patient-discharge-summaries-send",
  "Document or evaluate patients' medical histories": "onet-17167-document-evaluate-patients-medical-histories",
  "Document or review comprehensive patients' histories with an emphasis on occupation or environmental risks": "onet-17212-document-review-comprehensive-patients-histories",
  "Prepare preventive health reports": "onet-17213-prepare-preventive-health-reports-problem"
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
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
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
