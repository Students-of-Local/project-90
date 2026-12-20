#!/usr/bin/env python3
"""Clean-room independent verifier for leg-subpoena-request-matrix."""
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
  "leg-subpoena-request-matrix": "leg-subpoena-request-matrix",
  "leg-supercap-carveout-extract": "leg-supercap-carveout-extract",
  "leg-tar-elusion-binomial-calc": "leg-tar-elusion-binomial-calc",
  "leg-tax-withholding-grossup": "leg-tax-withholding-grossup",
  "leg-tia-country-risk-checklist": "leg-tia-country-risk-checklist",
  "leg-trademark-coexistence-map": "leg-trademark-coexistence-map",
  "license-header-check": "license-header-check",
  "nda-key-terms": "nda-key-terms",
  "onet-13003-evaluate-documents-claim-applications-birth": "onet-13003-evaluate-documents-claim-applications-birth",
  "onet-18491-prepare-affidavits-documents-legal-correspondence": "onet-18491-prepare-affidavits-documents-legal-correspondence",
  "onet-19047-draft-proofread-judicial-opinions-decisions": "onet-19047-draft-proofread-judicial-opinions-decisions",
  "onet-19050-prepare-briefs-legal-memoranda-statements": "onet-19050-prepare-briefs-legal-memoranda-statements",
  "onet-19051-research-laws-court-decisions-documents": "onet-19051-research-laws-court-decisions-documents",
  "onet-19054-verify-files-complaints-papers-available": "onet-19054-verify-files-complaints-papers-available",
  "onet-19057-enter-computerized-court-calendar-filing": "onet-19057-enter-computerized-court-calendar-filing",
  "onet-19058-maintain-judges-law-libraries-assembling": "onet-19058-maintain-judges-law-libraries-assembling",
  "onet-19060-prepare-periodic-reports-court-proceedings": "onet-19060-prepare-periodic-reports-court-proceedings",
  "onet-20239-conduct-hearings-obtain-evidence-relative": "onet-20239-conduct-hearings-obtain-evidence-relative",
  "onet-20877-prepare-draft-review-legal-documents": "onet-20877-prepare-draft-review-legal-documents",
  "onet-23994-prepare-edit-review-legal-documents": "onet-23994-prepare-edit-review-legal-documents"
}
REQ_FIELDS = {
  "leg-subpoena-request-matrix": [
    "reqs_n",
    "prod_n",
    "obj_n",
    "days_rem"
  ],
  "leg-supercap-carveout-extract": [
    "acv_k",
    "gen_mult",
    "sup_mult",
    "crv_n"
  ],
  "leg-tar-elusion-binomial-calc": [
    "samp_n",
    "rel_hits",
    "max_bps",
    "null_pop"
  ],
  "leg-tax-withholding-grossup": [
    "net_usd",
    "wht_bps",
    "vat_bps",
    "w8_ok"
  ],
  "leg-tia-country-risk-checklist": [
    "steps_ok",
    "supp_n",
    "gov_req",
    "risk_pt"
  ],
  "leg-trademark-coexistence-map": [
    "cls_a",
    "cls_b",
    "ovlp_n",
    "terr_n"
  ],
  "license-header-check": [
    "files_n",
    "spdx_ok",
    "unk_n",
    "excl_n"
  ],
  "nda-key-terms": [
    "term_yr",
    "surv_yr",
    "carves",
    "ret_d"
  ],
  "onet-13003-evaluate-documents-claim-applications-birth": [
    "docs_req",
    "docs_ver",
    "disc_n",
    "age_d"
  ],
  "onet-18491-prepare-affidavits-documents-legal-correspondence": [
    "aff_n",
    "notar_n",
    "exh_cnt",
    "err_cnt"
  ],
  "onet-19047-draft-proofread-judicial-opinions-decisions": [
    "cites_n",
    "cites_ok",
    "typos",
    "pages"
  ],
  "onet-19050-prepare-briefs-legal-memoranda-statements": [
    "words_n",
    "lim_w",
    "issues",
    "cites_n"
  ],
  "onet-19051-research-laws-court-decisions-documents": [
    "cases_n",
    "good_law",
    "overrul",
    "stat_n"
  ],
  "onet-19054-verify-files-complaints-papers-available": [
    "req_fil",
    "pres_n",
    "ord_ok",
    "sealed"
  ],
  "onet-19057-enter-computerized-court-calendar-filing": [
    "evts_n",
    "ent_ok",
    "conf_n",
    "rooms"
  ],
  "onet-19058-maintain-judges-law-libraries-assembling": [
    "vols_n",
    "upd_n",
    "miss_sup",
    "chamb_n"
  ],
  "onet-19060-prepare-periodic-reports-court-proceedings": [
    "filed_n",
    "disp_n",
    "pend_n",
    "jry_n"
  ],
  "onet-20239-conduct-hearings-obtain-evidence-relative": [
    "hrgs_n",
    "dec_n",
    "exh_ad",
    "avg_d"
  ],
  "onet-20877-prepare-draft-review-legal-documents": [
    "docs_n",
    "rev_ok",
    "red_n",
    "turn_h"
  ],
  "onet-23994-prepare-edit-review-legal-documents": [
    "cl_cnt",
    "ed_ok",
    "def_n",
    "rev_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-subpoena-request-matrix": [
    "days_rem",
    "obj_n",
    "prod_n",
    "reqs_n"
  ],
  "leg-supercap-carveout-extract": [
    "acv_k",
    "crv_n",
    "gen_mult",
    "sup_mult"
  ],
  "leg-tar-elusion-binomial-calc": [
    "max_bps",
    "null_pop",
    "rel_hits",
    "samp_n"
  ],
  "leg-tax-withholding-grossup": [
    "net_usd",
    "vat_bps",
    "w8_ok",
    "wht_bps"
  ],
  "leg-tia-country-risk-checklist": [
    "gov_req",
    "risk_pt",
    "steps_ok",
    "supp_n"
  ],
  "leg-trademark-coexistence-map": [
    "cls_a",
    "cls_b",
    "ovlp_n",
    "terr_n"
  ],
  "license-header-check": [
    "excl_n",
    "files_n",
    "spdx_ok",
    "unk_n"
  ],
  "nda-key-terms": [
    "carves",
    "ret_d",
    "surv_yr",
    "term_yr"
  ],
  "onet-13003-evaluate-documents-claim-applications-birth": [
    "age_d",
    "disc_n",
    "docs_req",
    "docs_ver"
  ],
  "onet-18491-prepare-affidavits-documents-legal-correspondence": [
    "aff_n",
    "err_cnt",
    "exh_cnt",
    "notar_n"
  ],
  "onet-19047-draft-proofread-judicial-opinions-decisions": [
    "cites_n",
    "cites_ok",
    "pages",
    "typos"
  ],
  "onet-19050-prepare-briefs-legal-memoranda-statements": [
    "cites_n",
    "issues",
    "lim_w",
    "words_n"
  ],
  "onet-19051-research-laws-court-decisions-documents": [
    "cases_n",
    "good_law",
    "overrul",
    "stat_n"
  ],
  "onet-19054-verify-files-complaints-papers-available": [
    "ord_ok",
    "pres_n",
    "req_fil",
    "sealed"
  ],
  "onet-19057-enter-computerized-court-calendar-filing": [
    "conf_n",
    "ent_ok",
    "evts_n",
    "rooms"
  ],
  "onet-19058-maintain-judges-law-libraries-assembling": [
    "chamb_n",
    "miss_sup",
    "upd_n",
    "vols_n"
  ],
  "onet-19060-prepare-periodic-reports-court-proceedings": [
    "disp_n",
    "filed_n",
    "jry_n",
    "pend_n"
  ],
  "onet-20239-conduct-hearings-obtain-evidence-relative": [
    "avg_d",
    "dec_n",
    "exh_ad",
    "hrgs_n"
  ],
  "onet-20877-prepare-draft-review-legal-documents": [
    "docs_n",
    "red_n",
    "rev_ok",
    "turn_h"
  ],
  "onet-23994-prepare-edit-review-legal-documents": [
    "cl_cnt",
    "def_n",
    "ed_ok",
    "rev_cnt"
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

    def fn_check_sbm(tid, d, u):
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
        r = u.int_in(d["reqs_n"], 1, 2000)
        p = u.int_in(d["prod_n"], 0, 2000)
        o = u.int_in(d["obj_n"], 0, 2000)
        d0 = u.int_in(d["days_rem"], 0, 180)
        if any(v is None for v in (r, p, o, d0)) or p + o > r:
            return u.inv(tid, "bad_input")
        rem = r - (o + p)
        rate = rhe(10000 * (p + o), r)
        res = {"task_id": tid, "status": "valid"}
        res["open_req"] = rem
        res["resp_bps"] = rate
        res["resp_ok"] = not (rem > 0)
        return res

    def fn_check_scp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["acv_k"], 1, 1000000)
        g = u.int_in(d["gen_mult"], 1, 10)
        s = u.int_in(d["sup_mult"], 1, 20)
        c = u.int_in(d["crv_n"], 0, 50)
        if any(v is None for v in (a, g, s, c)):
            return u.inv(tid, "bad_input")
        base = g * a
        hi = s * a
        diff = hi - base
        out = {"task_id": tid, "status": "valid"}
        out["gen_k"] = base
        out["sup_k"] = hi
        out["spread_k"] = diff
        out["has_sup"] = hi > base
        return out

    def fn_check_tar(tid, d, u):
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
        s = u.int_in(d["samp_n"], 10, 50000)
        r = u.int_in(d["rel_hits"], 0, 50000)
        m = u.int_in(d["max_bps"], 50, 2000)
        p = u.int_in(d["null_pop"], 100, 10000000)
        if any(v is None for v in (s, r, m, p)) or r > s:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * r, s)
        proj = rhe(rate * p, 10000)
        res = {"task_id": tid, "status": "valid"}
        res["elu_bps"] = rate
        res["est_miss"] = proj
        res["tar_pass"] = not (rate > m)
        return res

    def fn_check_txg(tid, d, u):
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
        n = u.int_in(d["net_usd"], 100, 10000000)
        w = u.int_in(d["wht_bps"], 0, 4000)
        v = u.int_in(d["vat_bps"], 0, 3000)
        k = u.int_in(d["w8_ok"], 0, 100)
        if any(v is None for v in (n, w, v, k)):
            return u.inv(tid, "bad_input")
        pre = rhe(10000 * n, 10000 - w)
        tax = rhe(v * pre, 10000)
        bill = tax + pre
        out = {"task_id": tid, "status": "valid"}
        out["gross_usd"] = pre
        out["vat_usd"] = tax
        out["inv_usd"] = bill
        out["treaty_ok"] = k > 0
        return out

    def fn_check_tia(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["steps_ok"], 0, 6)
        p = u.int_in(d["supp_n"], 0, 50)
        g = u.int_in(d["gov_req"], 0, 500)
        r = u.int_in(d["risk_pt"], 1, 100)
        if any(v is None for v in (s, p, g, r)):
            return u.inv(tid, "bad_input")
        lack = 6 - s
        res = {"task_id": tid, "status": "valid"}
        res["miss_stp"] = lack
        res["low_risk"] = not (r > 40)
        res["tia_ok"] = (s == 6) and (p >= 2) and (r <= 40)
        return res

    CHECK_FNS = {
        "leg-subpoena-request-matrix": fn_check_sbm,
        "leg-supercap-carveout-extract": fn_check_scp,
        "leg-tar-elusion-binomial-calc": fn_check_tar,
        "leg-tax-withholding-grossup": fn_check_txg,
        "leg-tia-country-risk-checklist": fn_check_tia,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_tcx(tid, d, u):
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
        a = u.int_in(d["cls_a"], 1, 45)
        b = u.int_in(d["cls_b"], 1, 45)
        o = u.int_in(d["ovlp_n"], 0, 45)
        t = u.int_in(d["terr_n"], 1, 250)
        if any(v is None for v in (a, b, o, t)) or o > a or o > b:
            return u.inv(tid, "bad_input")
        tot = (a + b) - o
        rate = rhe(10000 * o, tot)
        res = {"task_id": tid, "status": "valid"}
        res["uniq_cls"] = tot
        res["ovlp_bps"] = rate
        res["clean_sep"] = not (o > 0)
        return res

    def fn_check_spd(tid, d, u):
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
        f = u.int_in(d["files_n"], 1, 100000)
        s = u.int_in(d["spdx_ok"], 0, 100000)
        u0 = u.int_in(d["unk_n"], 0, 10000)
        e = u.int_in(d["excl_n"], 0, 10000)
        if any(v is None for v in (f, s, u0, e)) or s > f:
            return u.inv(tid, "bad_input")
        gap = f - s
        rate = rhe(10000 * s, f)
        out = {"task_id": tid, "status": "valid"}
        out["miss_hdr"] = gap
        out["cov_bps"] = rate
        out["spdx_pass"] = (s == f) and (u0 == 0)
        return out

    def fn_check_nda(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["term_yr"], 1, 25)
        s = u.int_in(d["surv_yr"], 1, 25)
        c = u.int_in(d["carves"], 0, 20)
        r = u.int_in(d["ret_d"], 1, 180)
        if any(v is None for v in (t, s, c, r)):
            return u.inv(tid, "bad_input")
        span = s + t
        res = {"task_id": tid, "status": "valid"}
        res["tot_yr"] = span
        res["std_carve"] = not (c < 4)
        res["nda_ok"] = (span <= 10) and (c >= 4) and (r <= 30)
        return res

    def fn_check_cld(tid, d, u):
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
        r = u.int_in(d["docs_req"], 1, 50)
        v = u.int_in(d["docs_ver"], 0, 50)
        d0 = u.int_in(d["disc_n"], 0, 50)
        a = u.int_in(d["age_d"], 0, 365)
        if any(v is None for v in (r, v, d0, a)) or v > r:
            return u.inv(tid, "bad_input")
        gap = r - v
        rate = rhe(10000 * v, r)
        out = {"task_id": tid, "status": "valid"}
        out["miss_doc"] = gap
        out["ver_bps"] = rate
        out["clm_ok"] = (v == r) and (d0 == 0)
        return out

    def fn_check_afd(tid, d, u):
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
        a = u.int_in(d["aff_n"], 1, 2000)
        n = u.int_in(d["notar_n"], 0, 2000)
        e = u.int_in(d["exh_cnt"], 0, 5000)
        r = u.int_in(d["err_cnt"], 0, 1000)
        if any(v is None for v in (a, n, e, r)) or n > a:
            return u.inv(tid, "bad_input")
        rem = a - n
        rate = rhe(10000 * n, a)
        res = {"task_id": tid, "status": "valid"}
        res["unnotar"] = rem
        res["notar_bps"] = rate
        res["aff_ok"] = (n == a) and (r == 0)
        return res

    CHECK_FNS = {
        "leg-trademark-coexistence-map": fn_check_tcx,
        "license-header-check": fn_check_spd,
        "nda-key-terms": fn_check_nda,
        "onet-13003-evaluate-documents-claim-applications-birth": fn_check_cld,
        "onet-18491-prepare-affidavits-documents-legal-correspondence": fn_check_afd,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_jop(tid, d, u):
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
        c = u.int_in(d["cites_n"], 1, 5000)
        o = u.int_in(d["cites_ok"], 0, 5000)
        t = u.int_in(d["typos"], 0, 1000)
        p = u.int_in(d["pages"], 1, 500)
        if any(v is None for v in (c, o, t, p)) or o > c:
            return u.inv(tid, "bad_input")
        err = c - o
        rate = rhe(10000 * o, c)
        res = {"task_id": tid, "status": "valid"}
        res["bad_cite"] = err
        res["cite_bps"] = rate
        res["opn_ready"] = (o == c) and (t == 0)
        return res

    def fn_check_bfm(tid, d, u):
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
        w = u.int_in(d["words_n"], 100, 100000)
        l = u.int_in(d["lim_w"], 500, 100000)
        i = u.int_in(d["issues"], 1, 100)
        c = u.int_in(d["cites_n"], 1, 2000)
        if any(v is None for v in (w, l, i, c)):
            return u.inv(tid, "bad_input")
        ex = w - l if w > l else 0
        rate = rhe(10000 * w, l)
        out = {"task_id": tid, "status": "valid"}
        out["over_w"] = ex
        out["lim_bps"] = rate
        out["brief_ok"] = w <= l
        return out

    def fn_check_lrs(tid, d, u):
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
        c = u.int_in(d["cases_n"], 1, 5000)
        g = u.int_in(d["good_law"], 0, 5000)
        o = u.int_in(d["overrul"], 0, 5000)
        s = u.int_in(d["stat_n"], 0, 1000)
        if any(v is None for v in (c, g, o, s)) or g + o > c:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * g, c)
        rem = c - (o + g)
        res = {"task_id": tid, "status": "valid"}
        res["good_bps"] = rate
        res["unver_n"] = rem
        res["auth_ok"] = (o == 0) and (rem == 0)
        return res

    def fn_check_fvr(tid, d, u):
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
        r = u.int_in(d["req_fil"], 1, 2000)
        p = u.int_in(d["pres_n"], 0, 2000)
        o = u.int_in(d["ord_ok"], 0, 2000)
        s = u.int_in(d["sealed"], 0, 500)
        if any(v is None for v in (r, p, o, s)) or p > r or o > p:
            return u.inv(tid, "bad_input")
        lack = r - p
        rate = rhe(10000 * p, r)
        out = {"task_id": tid, "status": "valid"}
        out["miss_fil"] = lack
        out["pres_bps"] = rate
        out["dkt_ready"] = (p == r) and (o == p)
        return out

    def fn_check_ccl(tid, d, u):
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
        e = u.int_in(d["evts_n"], 1, 5000)
        o = u.int_in(d["ent_ok"], 0, 5000)
        c = u.int_in(d["conf_n"], 0, 500)
        r = u.int_in(d["rooms"], 1, 200)
        if any(v is None for v in (e, o, c, r)) or o > e:
            return u.inv(tid, "bad_input")
        rem = e - o
        rate = rhe(10000 * o, e)
        res = {"task_id": tid, "status": "valid"}
        res["pend_ev"] = rem
        res["ent_bps"] = rate
        res["cal_clean"] = (o == e) and (c == 0)
        return res

    CHECK_FNS = {
        "onet-19047-draft-proofread-judicial-opinions-decisions": fn_check_jop,
        "onet-19050-prepare-briefs-legal-memoranda-statements": fn_check_bfm,
        "onet-19051-research-laws-court-decisions-documents": fn_check_lrs,
        "onet-19054-verify-files-complaints-papers-available": fn_check_fvr,
        "onet-19057-enter-computerized-court-calendar-filing": fn_check_ccl,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_llb(tid, d, u):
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
        v = u.int_in(d["vols_n"], 1, 50000)
        u0 = u.int_in(d["upd_n"], 0, 50000)
        m = u.int_in(d["miss_sup"], 0, 5000)
        c = u.int_in(d["chamb_n"], 1, 200)
        if any(v is None for v in (v, u0, m, c)) or u0 > v:
            return u.inv(tid, "bad_input")
        old = v - u0
        rate = rhe(10000 * u0, v)
        res = {"task_id": tid, "status": "valid"}
        res["stale_vol"] = old
        res["upd_bps"] = rate
        res["lib_ok"] = (u0 == v) and (m == 0)
        return res

    def fn_check_prt(tid, d, u):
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
        f = u.int_in(d["filed_n"], 1, 50000)
        d0 = u.int_in(d["disp_n"], 0, 50000)
        p = u.int_in(d["pend_n"], 0, 50000)
        j = u.int_in(d["jry_n"], 0, 5000)
        if any(v is None for v in (f, d0, p, j)):
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * d0, f)
        diff = f - d0
        out = {"task_id": tid, "status": "valid"}
        out["clear_bps"] = rate
        out["net_add"] = diff
        out["cleared"] = not (d0 < f)
        return out

    def fn_check_hev(tid, d, u):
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
        h = u.int_in(d["hrgs_n"], 1, 5000)
        d0 = u.int_in(d["dec_n"], 0, 5000)
        e = u.int_in(d["exh_ad"], 0, 50000)
        a = u.int_in(d["avg_d"], 1, 365)
        if any(v is None for v in (h, d0, e, a)) or d0 > h:
            return u.inv(tid, "bad_input")
        rem = h - d0
        rate = rhe(10000 * d0, h)
        res = {"task_id": tid, "status": "valid"}
        res["open_hrg"] = rem
        res["dec_bps"] = rate
        res["timely"] = (d0 == h) and (a <= 30)
        return res

    def fn_check_dfr(tid, d, u):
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
        d0 = u.int_in(d["docs_n"], 1, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        k = u.int_in(d["red_n"], 0, 5000)
        t = u.int_in(d["turn_h"], 1, 500)
        if any(v is None for v in (d0, r, k, t)) or r > d0:
            return u.inv(tid, "bad_input")
        left = d0 - r
        rate = rhe(10000 * r, d0)
        out = {"task_id": tid, "status": "valid"}
        out["unrev_n"] = left
        out["rev_bps"] = rate
        out["sla_ok"] = (r == d0) and (t <= 48)
        return out

    def fn_check_edl(tid, d, u):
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
        c = u.int_in(d["cl_cnt"], 1, 5000)
        e = u.int_in(d["ed_ok"], 0, 5000)
        d0 = u.int_in(d["def_n"], 0, 1000)
        r = u.int_in(d["rev_cnt"], 1, 50)
        if any(v is None for v in (c, e, d0, r)) or e > c:
            return u.inv(tid, "bad_input")
        gap = c - e
        rate = rhe(10000 * e, c)
        res = {"task_id": tid, "status": "valid"}
        res["rem_cl"] = gap
        res["ed_bps"] = rate
        res["clean_ed"] = (e == c) and (d0 == 0)
        return res

    CHECK_FNS = {
        "onet-19058-maintain-judges-law-libraries-assembling": fn_check_llb,
        "onet-19060-prepare-periodic-reports-court-proceedings": fn_check_prt,
        "onet-20239-conduct-hearings-obtain-evidence-relative": fn_check_hev,
        "onet-20877-prepare-draft-review-legal-documents": fn_check_dfr,
        "onet-23994-prepare-edit-review-legal-documents": fn_check_edl,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Subpoena Duces Tecum numbered requests + production log to response map": "leg-subpoena-request-matrix",
  "Limitation of liability text to general cap, super-cap & carve-outs JSON": "leg-supercap-carveout-extract",
  "TAR/CAL null-set validation sample counts to exact binomial elusion bound": "leg-tar-elusion-binomial-calc",
  "International SaaS tax clause text to gross-up, W-8BEN & VAT rules JSON": "leg-tax-withholding-grossup",
  "Transfer Impact Assessment draft text to Schrems II 6-step audit JSON": "leg-tia-country-risk-checklist",
  "Trademark consent & coexistence agreement text to boundary matrix JSON": "leg-trademark-coexistence-map",
  "Repo files to SPDX license audit JSON": "license-header-check",
  "Standard NDA text to key-terms summary JSON": "nda-key-terms",
  "Evaluate information from documents": "onet-13003-evaluate-documents-claim-applications-birth",
  "Prepare affidavits or other documents": "onet-18491-prepare-affidavits-documents-legal-correspondence",
  "Draft or proofread judicial opinions, decisions, or citations": "onet-19047-draft-proofread-judicial-opinions-decisions",
  "Prepare briefs, legal memoranda, or statements of issues involved in cases": "onet-19050-prepare-briefs-legal-memoranda-statements",
  "Research laws, court decisions, documents, opinions, briefs, or other information related to cases before the court": "onet-19051-research-laws-court-decisions-documents",
  "Verify that all files, complaints, or other papers are available and in the proper order": "onet-19054-verify-files-complaints-papers-available",
  "Enter information into computerized court calendar, filing, or case management systems": "onet-19057-enter-computerized-court-calendar-filing",
  "Maintain judges' law libraries by assembling or updating appropriate documents": "onet-19058-maintain-judges-law-libraries-assembling",
  "Prepare periodic reports on court proceedings, as required": "onet-19060-prepare-periodic-reports-court-proceedings",
  "Conduct hearings to obtain information or evidence relative to disposition of claims": "onet-20239-conduct-hearings-obtain-evidence-relative",
  "Prepare, draft, and review legal documents": "onet-20877-prepare-draft-review-legal-documents",
  "Prepare, edit, or review legal documents": "onet-23994-prepare-edit-review-legal-documents"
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
