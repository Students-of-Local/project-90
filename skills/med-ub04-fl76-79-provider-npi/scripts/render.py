#!/usr/bin/env python3
"""Deterministic renderer for med-ub04-fl76-79-provider-npi."""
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

    def fn_render_ub04_npi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["clm_tot"], 1, 20000)
        f6 = u.int_in(d["fl76_ok"], 0, 20000)
        f7 = u.int_in(d["fl77_ok"], 0, 20000)
        lo = u.int_in(d["luhn_ok"], 0, 20000)
        if None in (ct, f6, f7, lo) or f6 > ct or f7 > ct or lo > ct:
            return u.inv(tid, "bad_input")
        gp = (ct - f6) + (ct - f7) + (ct - lo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "npi_pass": gp == 0,
        }

    def fn_render_ub04_837i(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lin_tot"], 1, 999)
        ro = u.int_in(d["rev_ok"], 0, 999)
        cc = u.int_in(d["chg_cents"], 0, 10**9)
        sc = u.int_in(d["sum_cents"], 0, 10**9)
        if None in (lt, ro, cc, sc) or ro > lt:
            return u.inv(tid, "bad_input")
        diff = cc - sc
        return {
            "task_id": tid,
            "status": "valid",
            "rev_gaps": lt - ro,
            "chg_var_cents": diff,
            "map_ready": ro == lt and diff == 0,
        }

    def fn_render_era_susp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pm = u.int_in(d["pmt_cents"], 0, 10**9)
        ps = u.int_in(d["post_cents"], 0, 10**9)
        aj = u.int_in(d["adj_cents"], -10**8, 10**8)
        ag = u.int_in(d["age_days"], 0, 3650)
        if None in (pm, ps, aj, ag):
            return u.inv(tid, "bad_input")
        rem = pm - ps - aj
        return {
            "task_id": tid,
            "status": "valid",
            "suspense_cents": rem,
            "escalate_sla": rem != 0 and ag > 14,
            "reconciled": rem == 0,
        }

    def fn_render_usp_mfr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["api_mg"], 1, 10**8)
        ex = u.int_in(d["exc_mg"], 0, 10**8)
        yd = u.int_in(d["yield_mg"], 0, 2 * 10**8)
        ll = u.int_in(d["loss_lim"], 1, 2000)
        if None in (ap, ex, yd, ll):
            return u.inv(tid, "bad_input")
        theo = ap + ex
        loss = theo - yd
        lbps = u.div_he(abs(loss) * 10000, theo)
        return {
            "task_id": tid,
            "status": "valid",
            "theo_mg": theo,
            "loss_bps": lbps,
            "batch_pass": yd <= theo and lbps <= ll,
        }

    def fn_render_usp_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cat_num"], 1, 3)
        sc = u.int_in(d["stor_code"], 1, 3)
        so = u.int_in(d["ster_ok"], 0, 1)
        rd = u.int_in(d["req_days"], 1, 365)
        if None in (cn, sc, so, rd):
            return u.inv(tid, "bad_input")
        if cn == 1:
            bud = 1 if sc == 1 else 1
        elif cn == 2:
            if so == 1:
                bud = 30 if sc == 1 else (45 if sc == 2 else 60)
            else:
                bud = 4 if sc == 1 else (10 if sc == 2 else 45)
        else:
            bud = 60 if sc == 1 else (90 if sc == 2 else 120)
        return {
            "task_id": tid,
            "status": "valid",
            "max_bud_days": bud,
            "bud_ok": rd <= bud,
        }

    RENDER_FNS = {
        "med-ub04-fl76-79-provider-npi": fn_render_ub04_npi,
        "med-ub04-to-x12-837i-map": fn_render_ub04_837i,
        "med-unreconciled-era-suspense-queue": fn_render_era_susp,
        "med-usp-795-797-mfr-batch-conserve": fn_render_usp_mfr,
        "med-usp-797-bud-category-lookup": fn_render_usp_bud,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "x271_cap": "med-x12-271-hsd-iii-visit-caps",
        "x275_pdf": "med-x12-275-attachment-pdf-lint",
        "x277_stc": "med-x12-277ca-stc-triage",
        "x278_hcr": "med-x12-278-hcr-response-parse",
        "x278_req": "med-x12-278-request-packet",
    }

    def fn_render_x271_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["x12_raw"], 220)
        if raw is None or "~" not in raw:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("~") if s.strip()]
        if not segs:
            return u.inv(tid, "bad_input")
        eb_n = 0
        hsd_n = 0
        msg_n = 0
        cap_sum = 0
        pos_set = set()
        auth_req = False
        for seg in segs:
            el = seg.split("*")
            tag = el[0]
            if tag == "EB":
                if len(el) < 2 or not el[1]:
                    return u.inv(tid, "bad_input")
                eb_n += 1
            elif tag == "HSD":
                if len(el) < 3 or not el[1] or not u.digits(el[2]):
                    return u.inv(tid, "bad_input")
                hsd_n += 1
                cap_sum += int(el[2])
            elif tag == "III":
                if len(el) < 3 or not el[1] or not el[2]:
                    return u.inv(tid, "bad_input")
                if el[1] == "ZZ":
                    pos_set.add(el[2])
            elif tag == "MSG":
                if len(el) < 2 or not el[1]:
                    return u.inv(tid, "bad_input")
                msg_n += 1
                up = el[1].upper()
                if "AUTH" in up or "PRIOR" in up:
                    auth_req = True
            else:
                return u.inv(tid, "bad_input")
        if eb_n == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "eb_count": eb_n,
            "hsd_count": hsd_n,
            "total_cap_units": cap_sum,
            "pos_codes": sorted(pos_set),
            "auth_required": auth_req,
            "msg_count": msg_n,
            "cap_ok": hsd_n > 0 and cap_sum > 0,
        }

    def fn_render_x275_pdf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["x12_raw"], 220)
        cap = u.int_in(d["max_kb"], 100, 50000)
        if raw is None or cap is None or "~" not in raw:
            return u.inv(tid, "bad_input")
        trn_acn = ""
        pwk_acn = ""
        trans = ""
        byt_len = -1
        fmt = ""
        for seg in raw.split("~"):
            s = seg.strip()
            if not s:
                continue
            el = s.split("*")
            tag = el[0]
            if tag == "TRN":
                if len(el) < 3 or not el[2]:
                    return u.inv(tid, "bad_input")
                trn_acn = el[2]
            elif tag == "PWK":
                if len(el) < 7 or not el[2] or not el[6]:
                    return u.inv(tid, "bad_input")
                trans = el[2]
                pwk_acn = el[6]
            elif tag == "BIN":
                if len(el) < 3 or not u.digits(el[1]) or not el[2]:
                    return u.inv(tid, "bad_input")
                byt_len = int(el[1])
                fmt = el[2].upper()
            else:
                return u.inv(tid, "bad_input")
        if not trn_acn or not pwk_acn or byt_len <= 0:
            return u.inv(tid, "bad_input")
        b64_kb = u.div_he(byt_len * 4, 3000)
        acn_ok = trn_acn == pwk_acn
        finds = []
        if not acn_ok:
            finds.append("acn_mismatch")
        if trans not in ("EL", "FT", "BM"):
            finds.append("bad_transmission_code")
        if fmt not in ("PDF", "TIFF"):
            finds.append("unsupported_mime")
        if b64_kb > cap:
            finds.append("size_exceeds_cap")
        finds.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "acn_match": acn_ok,
            "mime_fmt": fmt,
            "b64_kb": b64_kb,
            "findings": finds,
            "attach_ok": len(finds) == 0,
        }

    def fn_render_x277_stc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["x12_raw"], 220)
        if raw is None or "~" not in raw:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("~") if s.strip()]
        if not segs:
            return u.inv(tid, "bad_input")
        acc = 0
        rej = 0
        inf = 0
        rej_amt = 0
        rcodes = set()
        for seg in segs:
            el = seg.split("*")
            if el[0] != "STC" or len(el) < 5 or ":" not in el[1] or not u.digits(el[4]):
                return u.inv(tid, "bad_input")
            cat = el[1].split(":", 1)[0]
            act = el[3]
            amt = int(el[4])
            if cat in ("A0", "A1", "A2") and act != "U":
                acc += 1
            elif cat in ("A3", "A6", "A7", "A8") or act == "U":
                rej += 1
                rej_amt += amt
                rcodes.add(el[1])
            elif cat in ("F0", "F1", "F2", "P0"):
                inf += 1
            else:
                return u.inv(tid, "bad_input")
        tot = acc + rej + inf
        abps = u.div_he(acc * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "claim_count": tot,
            "acc_count": acc,
            "rej_count": rej,
            "info_count": inf,
            "acc_bps": abps,
            "rej_amt": rej_amt,
            "rej_codes": sorted(rcodes),
            "clean_batch": rej == 0,
        }

    def fn_render_x278_hcr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["x12_raw"], 220)
        if raw is None or "~" not in raw:
            return u.inv(tid, "bad_input")
        labels = {"A1": "certified_total", "A2": "not_certified", "A3": "not_certified", "A4": "pended", "A6": "modified"}
        act = ""
        auth_num = ""
        vdays = 0
        units = 0
        for seg in raw.split("~"):
            s = seg.strip()
            if not s:
                continue
            el = s.split("*")
            tag = el[0]
            if tag == "HCR":
                if len(el) < 2 or el[1] not in labels:
                    return u.inv(tid, "bad_input")
                act = el[1]
                auth_num = el[2].strip() if len(el) > 2 else ""
            elif tag == "DTP":
                if len(el) < 4:
                    return u.inv(tid, "bad_input")
                fmt = el[2]
                val = el[3]
                if fmt == "RD8":
                    if "-" not in val:
                        return u.inv(tid, "bad_input")
                    p1, p2 = val.split("-", 1)
                    if len(p1) != 8 or len(p2) != 8 or not (u.digits(p1) and u.digits(p2)):
                        return u.inv(tid, "bad_input")
                    d1 = u.parse_date(f"{p1[:4]}-{p1[4:6]}-{p1[6:8]}")
                    d2 = u.parse_date(f"{p2[:4]}-{p2[4:6]}-{p2[6:8]}")
                    if d1 is None or d2 is None or d2 < d1:
                        return u.inv(tid, "bad_input")
                    vdays = (d2 - d1).days + 1
                elif fmt == "D8":
                    if len(val) != 8 or not u.digits(val):
                        return u.inv(tid, "bad_input")
                    d1 = u.parse_date(f"{val[:4]}-{val[4:6]}-{val[6:8]}")
                    if d1 is None:
                        return u.inv(tid, "bad_input")
                    vdays = 1
                else:
                    return u.inv(tid, "bad_input")
            elif tag == "SV1":
                if len(el) < 5 or not u.digits(el[4]):
                    return u.inv(tid, "bad_input")
                units += int(el[4])
            elif tag == "SV2":
                if len(el) < 6 or not u.digits(el[5]):
                    return u.inv(tid, "bad_input")
                units += int(el[5])
            else:
                return u.inv(tid, "bad_input")
        if not act:
            return u.inv(tid, "bad_input")
        has_auth = len(auth_num) > 0
        return {
            "task_id": tid,
            "status": "valid",
            "action_code": act,
            "action_label": labels[act],
            "has_auth_num": has_auth,
            "valid_days": vdays,
            "cert_units": units,
            "full_cert": act == "A1" and has_auth and vdays >= 1,
        }

    def fn_render_x278_req(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seg_tot"], 1, 500)
        po = u.int_in(d["pat_ok"], 0, 1)
        so = u.int_in(d["svc_ok"], 0, 1)
        do = u.int_in(d["diag_ok"], 0, 1)
        if None in (st, po, so, do):
            return u.inv(tid, "bad_input")
        ok_n = po + so + do
        return {
            "task_id": tid,
            "status": "valid",
            "blocks_ok": ok_n,
            "packet_ready": ok_n == 3 and st >= 8,
        }

    RENDER_FNS = {
        "med-x12-271-hsd-iii-visit-caps": fn_render_x271_cap,
        "med-x12-275-attachment-pdf-lint": fn_render_x275_pdf,
        "med-x12-277ca-stc-triage": fn_render_x277_stc,
        "med-x12-278-hcr-response-parse": fn_render_x278_hcr,
        "med-x12-278-request-packet": fn_render_x278_req,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "x999_ik": "med-x12-999-ik3-ik4-decoder",
        "x12_env": "med-x12-envelope-count-tie",
        "x12_isa": "med-x12-isa-delimiter-extract",
        "alg_ther": "onet-17073-assess-risks-benefits-therapies-allergic",
        "pt_hx78": "onet-17078-record-patients-health-histories",
    }

    def fn_render_x999_ik(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["x12_raw"], 220)
        if raw is None or "~" not in raw:
            return u.inv(tid, "bad_input")
        ik3_n = 0
        ik4_n = 0
        fack = ""
        tx_inc = -1
        tx_acc = -1
        locs = []
        for seg in raw.split("~"):
            s = seg.strip()
            if not s:
                continue
            el = s.split("*")
            tag = el[0]
            if tag == "AK2":
                if len(el) < 3 or not el[1] or not el[2]:
                    return u.inv(tid, "bad_input")
            elif tag == "IK3":
                if len(el) < 5 or not el[1] or not u.digits(el[2]):
                    return u.inv(tid, "bad_input")
                ik3_n += 1
                lp = el[3] if el[3] else "0"
                locs.append(f"L{lp}/{el[1]}@{el[2]}")
            elif tag == "IK4":
                if len(el) < 4 or not u.digits(el[1]):
                    return u.inv(tid, "bad_input")
                ik4_n += 1
            elif tag == "IK5":
                if len(el) < 2 or el[1] not in ("A", "E", "R"):
                    return u.inv(tid, "bad_input")
            elif tag == "AK9":
                if len(el) < 5 or el[1] not in ("A", "E", "P", "R") or not (u.digits(el[2]) and u.digits(el[4])):
                    return u.inv(tid, "bad_input")
                fack = el[1]
                tx_inc = int(el[2])
                tx_acc = int(el[4])
                if tx_acc > tx_inc:
                    return u.inv(tid, "bad_input")
            else:
                return u.inv(tid, "bad_input")
        if not fack:
            return u.inv(tid, "bad_input")
        locs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "ik3_count": ik3_n,
            "ik4_count": ik4_n,
            "func_ack": fack,
            "tx_rejected": tx_inc - tx_acc,
            "error_locs": locs,
            "ack_clean": fack == "A" and ik3_n == 0 and ik4_n == 0,
        }

    def fn_render_x12_env(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["x12_raw"], 220)
        if raw is None or "~" not in raw:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("~") if s.strip()]
        if len(segs) < 6:
            return u.inv(tid, "bad_input")
        isa_ctrl = ""
        iea_seen = False
        gs_ctrl = ""
        gs_cnt = 0
        st_in_gs = 0
        st_tot = 0
        st_ctrl = ""
        st_segs = 0
        finds = set()
        for seg in segs:
            el = seg.split("*")
            tag = el[0]
            if tag == "ISA":
                if isa_ctrl or iea_seen:
                    return u.inv(tid, "bad_input")
                if len(el) == 17:
                    isa_ctrl = el[13]
                elif len(el) == 4:
                    isa_ctrl = el[3]
                else:
                    return u.inv(tid, "bad_input")
                if not isa_ctrl.strip():
                    return u.inv(tid, "bad_input")
            elif tag == "IEA":
                if not isa_ctrl or iea_seen or gs_ctrl or st_ctrl or len(el) < 3 or not u.digits(el[1]) or not el[2].strip():
                    return u.inv(tid, "bad_input")
                iea_seen = True
                if int(el[1]) != gs_cnt:
                    finds.add("iea_count_mismatch")
                if el[2] != isa_ctrl:
                    finds.add("isa_ctrl_mismatch")
            elif tag == "GS":
                if not isa_ctrl or iea_seen or gs_ctrl or st_ctrl or len(el) < 7 or not el[6].strip():
                    return u.inv(tid, "bad_input")
                gs_cnt += 1
                gs_ctrl = el[6]
                st_in_gs = 0
            elif tag == "GE":
                if not gs_ctrl or iea_seen or st_ctrl or len(el) < 3 or not u.digits(el[1]) or not el[2].strip():
                    return u.inv(tid, "bad_input")
                if int(el[1]) != st_in_gs:
                    finds.add("ge_count_mismatch")
                if el[2] != gs_ctrl:
                    finds.add("gs_ctrl_mismatch")
                gs_ctrl = ""
            elif tag == "ST":
                if not gs_ctrl or iea_seen or st_ctrl or len(el) < 3 or not el[2].strip():
                    return u.inv(tid, "bad_input")
                st_tot += 1
                st_in_gs += 1
                st_ctrl = el[2]
                st_segs = 1
            elif tag == "SE":
                if not st_ctrl or iea_seen or len(el) < 3 or not u.digits(el[1]) or not el[2].strip():
                    return u.inv(tid, "bad_input")
                st_segs += 1
                if int(el[1]) != st_segs:
                    finds.add("se_count_mismatch")
                if el[2] != st_ctrl:
                    finds.add("st_ctrl_mismatch")
                st_ctrl = ""
            else:
                if iea_seen or not st_ctrl:
                    return u.inv(tid, "bad_input")
                st_segs += 1
        if not isa_ctrl or not iea_seen or gs_ctrl or st_ctrl or gs_cnt == 0 or st_tot == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "gs_count": gs_cnt,
            "st_count": st_tot,
            "seg_count": len(segs),
            "findings": flist,
            "env_tied": len(flist) == 0,
        }

    def fn_render_x12_isa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["isa_raw"], 220)
        if raw is None or not raw.startswith("ISA") or len(raw) < 10:
            return u.inv(tid, "bad_input")
        esep = raw[3]
        sterm = raw[-1]
        finds = set()
        if len(raw) != 106:
            finds.add("bad_isa_length")
        parts = raw[:-1].split(esep)
        widths = (2, 10, 2, 10, 2, 15, 2, 15, 6, 4, 1, 5, 9, 1, 1, 1)
        ctrl = ""
        usage = ""
        sub = ""
        rep = ""
        if len(parts) != 17:
            finds.add("bad_elem_count")
        else:
            elems = parts[1:]
            for idx, w in enumerate(widths):
                if len(elems[idx]) != w:
                    finds.add("bad_field_width")
                    break
            rep = elems[10]
            ctrl = elems[12]
            usage = elems[14]
            sub = elems[15]
            if len(ctrl) != 9 or not u.digits(ctrl):
                finds.add("bad_ctrl_num")
            if usage not in ("P", "T", "I"):
                finds.add("bad_usage_ind")
            if len({esep, rep, sub, sterm}) < 4:
                finds.add("delimiter_collision")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "isa_len": len(raw),
            "elem_sep": esep,
            "sub_sep": sub,
            "seg_term": sterm,
            "ctrl_num": ctrl,
            "usage_ind": usage,
            "findings": flist,
            "isa_valid": len(flist) == 0,
        }

    def fn_render_alg_ther(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bp = u.int_in(d["ben_pts"], 0, 100)
        rp = u.int_in(d["rsk_pts"], 0, 100)
        ah = u.int_in(d["anaph_hx"], 0, 1)
        er = u.int_in(d["epi_rdy"], 0, 1)
        if None in (bp, rp, ah, er):
            return u.inv(tid, "bad_input")
        net = bp - rp - (20 if ah == 1 else 0)
        safe = (ah == 0) or (er == 1)
        return {
            "task_id": tid,
            "status": "valid",
            "net_score": net,
            "safety_ok": safe,
            "proceed_ok": net > 0 and safe,
        }

    def fn_render_pt_hx78(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sec_tot"], 1, 50)
        mo = u.int_in(d["med_ok"], 0, 50)
        ao = u.int_in(d["alg_ok"], 0, 50)
        fo = u.int_in(d["fam_ok"], 0, 50)
        if None in (st, mo, ao, fo) or mo > st or ao > st or fo > st:
            return u.inv(tid, "bad_input")
        gp = (st - mo) + (st - ao) + (st - fo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "hx_complete": gp == 0,
        }

    RENDER_FNS = {
        "med-x12-999-ik3-ik4-decoder": fn_render_x999_ik,
        "med-x12-envelope-count-tie": fn_render_x12_env,
        "med-x12-isa-delimiter-extract": fn_render_x12_isa,
        "onet-17073-assess-risks-benefits-therapies-allergic": fn_render_alg_ther,
        "onet-17078-record-patients-health-histories": fn_render_pt_hx78,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "lipo_elg": "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio",
        "dc_sum": "onet-17099-write-patient-discharge-summaries-send",
        "pt_hx67": "onet-17167-document-evaluate-patients-medical-histories",
        "pt_hx12": "onet-17212-document-review-comprehensive-patients-histories",
        "prev_rpt": "onet-17213-prepare-preventive-health-reports-problem",
    }

    def fn_render_lipo_elg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bm = u.int_in(d["bmi_x10"], 150, 600)
        ac = u.int_in(d["asa_cls"], 1, 5)
        no = u.int_in(d["nic_off"], 0, 1)
        co = u.int_in(d["clr_ok"], 0, 1)
        if None in (bm, ac, no, co):
            return u.inv(tid, "bad_input")
        bmi_ok = 185 <= bm <= 350
        asa_ok = ac <= 2
        return {
            "task_id": tid,
            "status": "valid",
            "bmi_in_rng": bmi_ok,
            "eligible": bmi_ok and asa_ok and no == 1 and co == 1,
        }

    def fn_render_dc_sum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sum_tot"], 1, 5000)
        mr = u.int_in(d["med_rec"], 0, 5000)
        fo = u.int_in(d["fu_ok"], 0, 5000)
        sh = u.int_in(d["sent_hr"], 0, 720)
        if None in (st, mr, fo, sh) or mr > st or fo > st:
            return u.inv(tid, "bad_input")
        gp = (st - mr) + (st - fo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_cnt": gp,
            "timely_24h": sh <= 24,
            "dc_pass": gp == 0 and sh <= 24,
        }

    def fn_render_pt_hx67(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cht_tot"], 1, 5000)
        ho = u.int_in(d["hx_ok"], 0, 5000)
        eo = u.int_in(d["eval_ok"], 0, 5000)
        so = u.int_in(d["sign_ok"], 0, 5000)
        if None in (ct, ho, eo, so) or ho > ct or eo > ct or so > ct:
            return u.inv(tid, "bad_input")
        gp = (ct - ho) + (ct - eo) + (ct - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "eval_pass": gp == 0,
        }

    def fn_render_pt_hx12(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["dom_tot"], 1, 100)
        do = u.int_in(d["doc_ok"], 0, 100)
        ro = u.int_in(d["rev_ok"], 0, 100)
        fc = u.int_in(d["flag_cnt"], 0, 100)
        if None in (dt, do, ro, fc) or do > dt or ro > dt or fc > dt:
            return u.inv(tid, "bad_input")
        gp = (dt - do) + (dt - ro)
        return {
            "task_id": tid,
            "status": "valid",
            "domain_gaps": gp,
            "needs_followup": fc > 0,
            "comp_pass": gp == 0,
        }

    def fn_render_prev_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["scr_tot"], 1, 10000)
        dc = u.int_in(d["due_cnt"], 1, 10000)
        dn = u.int_in(d["done_cnt"], 0, 10000)
        ec = u.int_in(d["esc_cnt"], 0, 10000)
        if None in (st, dc, dn, ec) or dc > st or dn > dc or ec > dn:
            return u.inv(tid, "bad_input")
        gap = dc - dn
        cov = u.div_he(dn * 100, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "screen_gap": gap,
            "cov_pct": cov,
            "target_met": cov >= 80,
        }

    RENDER_FNS = {
        "onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio": fn_render_lipo_elg,
        "onet-17099-write-patient-discharge-summaries-send": fn_render_dc_sum,
        "onet-17167-document-evaluate-patients-medical-histories": fn_render_pt_hx67,
        "onet-17212-document-review-comprehensive-patients-histories": fn_render_pt_hx12,
        "onet-17213-prepare-preventive-health-reports-problem": fn_render_prev_rpt,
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
