#!/usr/bin/env python3
"""Deterministic renderer for hr-soc-transit-fta-drug-pool-50."""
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
  "hr-soc-transit-fta-drug-pool-50": "hr-soc-transit-fta-drug-pool-50",
  "hr-soc-union-steward-release-time": "hr-soc-union-steward-release-time",
  "hr-soc-veteran-service-vso-cert": "hr-soc-veteran-service-vso-cert",
  "hr-soc-volunteer-gaap-value": "hr-soc-volunteer-gaap-value",
  "hr-tb-immunization-clinical": "hr-tb-immunization-clinical",
  "hr-timecard-wa-healthcare-breaks": "hr-timecard-wa-healthcare-breaks",
  "hr-wfm-bilingual-shift-coverage": "hr-wfm-bilingual-shift-coverage",
  "hr-wfm-campus-resident-duty-80h": "hr-wfm-campus-resident-duty-80h",
  "hr-wfm-evv-caregiver-gps-tie": "hr-wfm-evv-caregiver-gps-tie",
  "hr-wfm-nurse-skillmix-12h-grid": "hr-wfm-nurse-skillmix-12h-grid",
  "onet-12977-develop-direct-study-courses-religious": "onet-12977-develop-direct-study-courses-religious",
  "onet-12983-schedule-special-events-camps-conferences": "onet-12983-schedule-special-events-camps-conferences",
  "onet-1591-maintain-confidentiality-records-relating-clients": "onet-1591-maintain-confidentiality-records-relating-clients",
  "onet-1594-prepare-maintain-required-treatment-records": "onet-1594-prepare-maintain-required-treatment-records",
  "onet-1604-evaluate-effectiveness-counseling-programs-clients": "onet-1604-evaluate-effectiveness-counseling-programs-clients",
  "onet-1615-write-reports-describing-offenders-progress": "onet-1615-write-reports-describing-offenders-progress",
  "onet-1627-assess-suitability-penitentiary-inmates-release": "onet-1627-assess-suitability-penitentiary-inmates-release",
  "onet-1633-develop-prepare-packets-containing-about": "onet-1633-develop-prepare-packets-containing-about",
  "onet-19027-distribute-flyers-brochures-informational-educati": "onet-19027-distribute-flyers-brochures-informational-educati",
  "onet-19031-maintain-updated-client-records-plans": "onet-19031-maintain-updated-client-records-plans"
}
REQ_FIELDS = {
  "hr-soc-transit-fta-drug-pool-50": [
    "pool_n",
    "tested",
    "pos_n",
    "rate_pct"
  ],
  "hr-soc-union-steward-release-time": [
    "used_h",
    "bank_h",
    "stewards",
    "cap_each"
  ],
  "hr-soc-veteran-service-vso-cert": [
    "vsos",
    "accred",
    "ceu_ok",
    "lapsed"
  ],
  "hr-soc-volunteer-gaap-value": [
    "vol_hrs",
    "rate_c",
    "pro_hrs",
    "pro_c"
  ],
  "hr-tb-immunization-clinical": [
    "clin_n",
    "tb_ok",
    "vax_ok",
    "exempt"
  ],
  "hr-timecard-wa-healthcare-breaks": [
    "shifts",
    "meal_ok",
    "rest_ok",
    "missed"
  ],
  "hr-wfm-bilingual-shift-coverage": [
    "shifts",
    "cov_sh",
    "calls_n",
    "drop_n"
  ],
  "hr-wfm-campus-resident-duty-80h": [
    "wk1_h",
    "wk2_h",
    "wk3_h",
    "wk4_h"
  ],
  "hr-wfm-evv-caregiver-gps-tie": [
    "visits",
    "gps_ok",
    "man_fix",
    "max_m"
  ],
  "hr-wfm-nurse-skillmix-12h-grid": [
    "rn_n",
    "lpn_n",
    "cna_n",
    "min_rn"
  ],
  "onet-12977-develop-direct-study-courses-religious": [
    "lessons",
    "ready_l",
    "enrol",
    "cap_en"
  ],
  "onet-12983-schedule-special-events-camps-conferences": [
    "guests",
    "rooms",
    "per_rm",
    "days_n"
  ],
  "onet-1591-maintain-confidentiality-records-relating-clients": [
    "files",
    "locked",
    "breach",
    "audits"
  ],
  "onet-1594-prepare-maintain-required-treatment-records": [
    "charts",
    "signed",
    "late_n",
    "plans"
  ],
  "onet-1604-evaluate-effectiveness-counseling-programs-clients": [
    "clients",
    "impr_n",
    "drop_n",
    "sess_n"
  ],
  "onet-1615-write-reports-describing-offenders-progress": [
    "cases",
    "filed_r",
    "viol_n",
    "on_time"
  ],
  "onet-1627-assess-suitability-penitentiary-inmates-release": [
    "risk_pt",
    "max_rsk",
    "prog_ok",
    "req_prg"
  ],
  "onet-1633-develop-prepare-packets-containing-about": [
    "packets",
    "items_p",
    "checked",
    "errs"
  ],
  "onet-19027-distribute-flyers-brochures-informational-educati": [
    "printed",
    "dist_n",
    "sites",
    "left_n"
  ],
  "onet-19031-maintain-updated-client-records-plans": [
    "clients",
    "upd_n",
    "overdue",
    "revs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-soc-transit-fta-drug-pool-50": [
    "pool_n",
    "pos_n",
    "rate_pct",
    "tested"
  ],
  "hr-soc-union-steward-release-time": [
    "bank_h",
    "cap_each",
    "stewards",
    "used_h"
  ],
  "hr-soc-veteran-service-vso-cert": [
    "accred",
    "ceu_ok",
    "lapsed",
    "vsos"
  ],
  "hr-soc-volunteer-gaap-value": [
    "pro_c",
    "pro_hrs",
    "rate_c",
    "vol_hrs"
  ],
  "hr-tb-immunization-clinical": [
    "clin_n",
    "exempt",
    "tb_ok",
    "vax_ok"
  ],
  "hr-timecard-wa-healthcare-breaks": [
    "meal_ok",
    "missed",
    "rest_ok",
    "shifts"
  ],
  "hr-wfm-bilingual-shift-coverage": [
    "calls_n",
    "cov_sh",
    "drop_n",
    "shifts"
  ],
  "hr-wfm-campus-resident-duty-80h": [
    "wk1_h",
    "wk2_h",
    "wk3_h",
    "wk4_h"
  ],
  "hr-wfm-evv-caregiver-gps-tie": [
    "gps_ok",
    "man_fix",
    "max_m",
    "visits"
  ],
  "hr-wfm-nurse-skillmix-12h-grid": [
    "cna_n",
    "lpn_n",
    "min_rn",
    "rn_n"
  ],
  "onet-12977-develop-direct-study-courses-religious": [
    "cap_en",
    "enrol",
    "lessons",
    "ready_l"
  ],
  "onet-12983-schedule-special-events-camps-conferences": [
    "days_n",
    "guests",
    "per_rm",
    "rooms"
  ],
  "onet-1591-maintain-confidentiality-records-relating-clients": [
    "audits",
    "breach",
    "files",
    "locked"
  ],
  "onet-1594-prepare-maintain-required-treatment-records": [
    "charts",
    "late_n",
    "plans",
    "signed"
  ],
  "onet-1604-evaluate-effectiveness-counseling-programs-clients": [
    "clients",
    "drop_n",
    "impr_n",
    "sess_n"
  ],
  "onet-1615-write-reports-describing-offenders-progress": [
    "cases",
    "filed_r",
    "on_time",
    "viol_n"
  ],
  "onet-1627-assess-suitability-penitentiary-inmates-release": [
    "max_rsk",
    "prog_ok",
    "req_prg",
    "risk_pt"
  ],
  "onet-1633-develop-prepare-packets-containing-about": [
    "checked",
    "errs",
    "items_p",
    "packets"
  ],
  "onet-19027-distribute-flyers-brochures-informational-educati": [
    "dist_n",
    "left_n",
    "printed",
    "sites"
  ],
  "onet-19031-maintain-updated-client-records-plans": [
    "clients",
    "overdue",
    "revs",
    "upd_n"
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

    def fn_render_fta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["pool_n"], 1, 50000)
        ts = u.int_in(d["tested"], 0, 50000)
        ps = u.int_in(d["pos_n"], 0, 50000)
        rp = u.int_in(d["rate_pct"], 10, 100)
        if None in (pn, ts, ps, rp) or ps > ts:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(ts * 10000, pn)
        req_t = (pn * rp + 99) // 100
        return {
            "task_id": tid,
            "status": "valid",
            "test_bps": tbps,
            "req_tests": req_t,
            "fta_ok": ts >= req_t,
        }

    def fn_render_stw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uh = u.int_in(d["used_h"], 0, 50000)
        bh = u.int_in(d["bank_h"], 1, 50000)
        st = u.int_in(d["stewards"], 1, 500)
        ce = u.int_in(d["cap_each"], 1, 2000)
        if None in (uh, bh, st, ce):
            return u.inv(tid, "bad_input")
        rem = bh - uh
        avg = u.div_he(uh, st)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_hrs": rem,
            "avg_hrs": avg,
            "within_bank": rem >= 0 and avg <= ce,
        }

    def fn_render_vso(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["vsos"], 1, 5000)
        ac = u.int_in(d["accred"], 0, 5000)
        co = u.int_in(d["ceu_ok"], 0, 5000)
        lp = u.int_in(d["lapsed"], 0, 5000)
        if None in (vs, ac, co, lp) or ac + lp != vs or co > ac:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ac * 10000, vs)
        return {
            "task_id": tid,
            "status": "valid",
            "acc_bps": abps,
            "lapsed_n": lp,
            "vso_ok": lp == 0 and co == vs,
        }

    def fn_render_vol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vh = u.int_in(d["vol_hrs"], 0, 500000)
        rc = u.int_in(d["rate_c"], 500, 20000)
        ph = u.int_in(d["pro_hrs"], 0, 500000)
        pc = u.int_in(d["pro_c"], 1000, 100000)
        if None in (vh, rc, ph, pc):
            return u.inv(tid, "bad_input")
        gv = u.div_he(ph * pc, 100)
        nv = u.div_he(vh * rc, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "gaap_usd": gv,
            "note_usd": nv,
            "bookable": gv > 0,
        }

    def fn_render_tbi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["clin_n"], 1, 50000)
        to = u.int_in(d["tb_ok"], 0, 50000)
        vo = u.int_in(d["vax_ok"], 0, 50000)
        ex = u.int_in(d["exempt"], 0, 50000)
        if None in (cn, to, vo, ex) or to > cn or vo + ex > cn:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(to * 10000, cn)
        vbps = u.div_he((vo + ex) * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "tb_bps": tbps,
            "vax_bps": vbps,
            "clin_ok": to == cn and vo + ex == cn,
        }

    RENDER_FNS = {
        "hr-soc-transit-fta-drug-pool-50": fn_render_fta,
        "hr-soc-union-steward-release-time": fn_render_stw,
        "hr-soc-veteran-service-vso-cert": fn_render_vso,
        "hr-soc-volunteer-gaap-value": fn_render_vol,
        "hr-tb-immunization-clinical": fn_render_tbi,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_wab(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shifts"], 1, 50000)
        mo = u.int_in(d["meal_ok"], 0, 50000)
        ro = u.int_in(d["rest_ok"], 0, 50000)
        ms = u.int_in(d["missed"], 0, 50000)
        if None in (sh, mo, ro, ms) or mo > sh or ro > sh:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mo * 10000, sh)
        rbps = u.div_he(ro * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "meal_bps": mbps,
            "rest_bps": rbps,
            "wa_ok": mbps >= 8000 and rbps >= 8000 and ms == 0,
        }

    def fn_render_bil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shifts"], 1, 5000)
        cs = u.int_in(d["cov_sh"], 0, 5000)
        cn = u.int_in(d["calls_n"], 1, 50000)
        dn = u.int_in(d["drop_n"], 0, 50000)
        if None in (sh, cs, cn, dn) or cs > sh or dn > cn:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cs * 10000, sh)
        dbps = u.div_he(dn * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cbps,
            "drop_bps": dbps,
            "cov_ok": cs == sh and dbps <= 200,
        }

    def fn_render_r80(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        w1 = u.int_in(d["wk1_h"], 0, 140)
        w2 = u.int_in(d["wk2_h"], 0, 140)
        w3 = u.int_in(d["wk3_h"], 0, 140)
        w4 = u.int_in(d["wk4_h"], 0, 140)
        if None in (w1, w2, w3, w4):
            return u.inv(tid, "bad_input")
        tot = w1 + w2 + w3 + w4
        avg = u.div_he(tot, 4)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_4wk": tot,
            "avg_wk": avg,
            "acgme_ok": tot <= 320,
        }

    def fn_render_evv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["visits"], 1, 50000)
        go = u.int_in(d["gps_ok"], 0, 50000)
        mf = u.int_in(d["man_fix"], 0, 50000)
        mm = u.int_in(d["max_m"], 10, 5000)
        if None in (vs, go, mf, mm) or go + mf > vs:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(go * 10000, vs)
        return {
            "task_id": tid,
            "status": "valid",
            "gps_bps": gbps,
            "unver_v": vs - go - mf,
            "evv_ok": gbps >= 8500 and go + mf == vs,
        }

    def fn_render_n12(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rn_n"], 0, 500)
        lp = u.int_in(d["lpn_n"], 0, 500)
        cn = u.int_in(d["cna_n"], 0, 500)
        mr = u.int_in(d["min_rn"], 1, 100)
        if None in (rn, lp, cn, mr) or rn + lp + cn == 0:
            return u.inv(tid, "bad_input")
        tot = rn + lp + cn
        rbps = u.div_he(rn * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_staff": tot,
            "rn_bps": rbps,
            "mix_ok": rbps >= mr * 100,
        }

    RENDER_FNS = {
        "hr-timecard-wa-healthcare-breaks": fn_render_wab,
        "hr-wfm-bilingual-shift-coverage": fn_render_bil,
        "hr-wfm-campus-resident-duty-80h": fn_render_r80,
        "hr-wfm-evv-caregiver-gps-tie": fn_render_evv,
        "hr-wfm-nurse-skillmix-12h-grid": fn_render_n12,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_rel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ls = u.int_in(d["lessons"], 1, 500)
        rl = u.int_in(d["ready_l"], 0, 500)
        en = u.int_in(d["enrol"], 0, 5000)
        ce = u.int_in(d["cap_en"], 1, 5000)
        if None in (ls, rl, en, ce) or rl > ls:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rl * 10000, ls)
        return {
            "task_id": tid,
            "status": "valid",
            "ready_bps": rbps,
            "seats_left": ce - en,
            "course_ok": rl == ls and en <= ce,
        }

    def fn_render_evt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gs = u.int_in(d["guests"], 1, 50000)
        rm = u.int_in(d["rooms"], 1, 5000)
        pr = u.int_in(d["per_rm"], 1, 500)
        dn = u.int_in(d["days_n"], 1, 60)
        if None in (gs, rm, pr, dn):
            return u.inv(tid, "bad_input")
        cp = rm * pr
        sp = cp - gs
        return {
            "task_id": tid,
            "status": "valid",
            "cap_guests": cp,
            "spare_beds": sp,
            "fits_venue": sp >= 0,
        }

    def fn_render_cnf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 50000)
        lk = u.int_in(d["locked"], 0, 50000)
        br = u.int_in(d["breach"], 0, 5000)
        au = u.int_in(d["audits"], 1, 5000)
        if None in (fl, lk, br, au) or lk > fl:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lk * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "lock_bps": lbps,
            "unlocked": fl - lk,
            "priv_ok": lk == fl and br == 0,
        }

    def fn_render_trt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["charts"], 1, 50000)
        sg = u.int_in(d["signed"], 0, 50000)
        ln = u.int_in(d["late_n"], 0, 50000)
        pl = u.int_in(d["plans"], 0, 50000)
        if None in (ch, sg, ln, pl) or sg > ch:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sg * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "sign_bps": sbps,
            "unsigned": ch - sg,
            "chart_ok": sg == ch and ln == 0,
        }

    def fn_render_cns(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clients"], 1, 50000)
        im = u.int_in(d["impr_n"], 0, 50000)
        dr = u.int_in(d["drop_n"], 0, 50000)
        sn = u.int_in(d["sess_n"], 1, 500000)
        if None in (cl, im, dr, sn) or im + dr > cl:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(im * 10000, cl)
        sp = u.div_he(sn, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "impr_bps": ibps,
            "sess_per": sp,
            "prog_ok": ibps >= 7000,
        }

    RENDER_FNS = {
        "onet-12977-develop-direct-study-courses-religious": fn_render_rel,
        "onet-12983-schedule-special-events-camps-conferences": fn_render_evt,
        "onet-1591-maintain-confidentiality-records-relating-clients": fn_render_cnf,
        "onet-1594-prepare-maintain-required-treatment-records": fn_render_trt,
        "onet-1604-evaluate-effectiveness-counseling-programs-clients": fn_render_cns,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_off(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 5000)
        fr = u.int_in(d["filed_r"], 0, 5000)
        vl = u.int_in(d["viol_n"], 0, 5000)
        ot = u.int_in(d["on_time"], 0, 5000)
        if None in (cs, fr, vl, ot) or fr > cs or ot > fr:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fr * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "filed_bps": fbps,
            "pending_r": cs - fr,
            "rep_ok": fr == cs and ot == cs,
        }

    def fn_render_inm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["risk_pt"], 0, 100)
        mr = u.int_in(d["max_rsk"], 1, 100)
        po = u.int_in(d["prog_ok"], 0, 50)
        rq = u.int_in(d["req_prg"], 1, 50)
        if None in (rp, mr, po, rq):
            return u.inv(tid, "bad_input")
        rm = mr - rp
        pm = po - rq
        return {
            "task_id": tid,
            "status": "valid",
            "risk_margin": rm,
            "prog_margin": pm,
            "elig_rel": rm >= 0 and pm >= 0,
        }

    def fn_render_pkt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["packets"], 1, 50000)
        ip = u.int_in(d["items_p"], 1, 100)
        ck = u.int_in(d["checked"], 0, 50000)
        er = u.int_in(d["errs"], 0, 50000)
        if None in (pk, ip, ck, er) or ck > pk:
            return u.inv(tid, "bad_input")
        tot = pk * ip
        cbps = u.div_he(ck * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_items": tot,
            "chk_bps": cbps,
            "pkt_ok": ck == pk and er == 0,
        }

    def fn_render_fly(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["printed"], 1, 500000)
        dn = u.int_in(d["dist_n"], 0, 500000)
        st = u.int_in(d["sites"], 1, 5000)
        ln = u.int_in(d["left_n"], 0, 500000)
        if None in (pr, dn, st, ln) or dn + ln != pr:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dn * 10000, pr)
        ps = u.div_he(dn, st)
        return {
            "task_id": tid,
            "status": "valid",
            "dist_bps": dbps,
            "per_site": ps,
            "goal_met": dbps >= 9000,
        }

    def fn_render_cpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clients"], 1, 50000)
        un = u.int_in(d["upd_n"], 0, 50000)
        ov = u.int_in(d["overdue"], 0, 50000)
        rv = u.int_in(d["revs"], 0, 100000)
        if None in (cl, un, ov, rv) or un + ov != cl:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(un * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "upd_bps": ubps,
            "overdue_n": ov,
            "plans_ok": ov == 0,
        }

    RENDER_FNS = {
        "onet-1615-write-reports-describing-offenders-progress": fn_render_off,
        "onet-1627-assess-suitability-penitentiary-inmates-release": fn_render_inm,
        "onet-1633-develop-prepare-packets-containing-about": fn_render_pkt,
        "onet-19027-distribute-flyers-brochures-informational-educati": fn_render_fly,
        "onet-19031-maintain-updated-client-records-plans": fn_render_cpl,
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
