#!/usr/bin/env python3
"""Deterministic renderer for leg-subpoena-request-matrix."""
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

    def fn_render_sbm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["reqs_n"], 1, 2000)
        pn = u.int_in(d["prod_n"], 0, 2000)
        on = u.int_in(d["obj_n"], 0, 2000)
        dr = u.int_in(d["days_rem"], 0, 180)
        if None in (rn, pn, on, dr) or pn + on > rn:
            return u.inv(tid, "bad_input")
        op = rn - pn - on
        cb = u.div_he((pn + on) * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "open_req": op,
            "resp_bps": cb,
            "resp_ok": op == 0,
        }

    def fn_render_scp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ak = u.int_in(d["acv_k"], 1, 1000000)
        gm = u.int_in(d["gen_mult"], 1, 10)
        sm = u.int_in(d["sup_mult"], 1, 20)
        cn = u.int_in(d["crv_n"], 0, 50)
        if None in (ak, gm, sm, cn):
            return u.inv(tid, "bad_input")
        gcap = ak * gm
        scap = ak * sm
        spr = scap - gcap
        return {
            "task_id": tid,
            "status": "valid",
            "gen_k": gcap,
            "sup_k": scap,
            "spread_k": spr,
            "has_sup": sm > gm,
        }

    def fn_render_tar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["samp_n"], 10, 50000)
        rh = u.int_in(d["rel_hits"], 0, 50000)
        mb = u.int_in(d["max_bps"], 50, 2000)
        np = u.int_in(d["null_pop"], 100, 10000000)
        if None in (sn, rh, mb, np) or rh > sn:
            return u.inv(tid, "bad_input")
        eb = u.div_he(rh * 10000, sn)
        est = u.div_he(np * eb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "elu_bps": eb,
            "est_miss": est,
            "tar_pass": eb <= mb,
        }

    def fn_render_txg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nu = u.int_in(d["net_usd"], 100, 10000000)
        wb = u.int_in(d["wht_bps"], 0, 4000)
        vb = u.int_in(d["vat_bps"], 0, 3000)
        wo = u.int_in(d["w8_ok"], 0, 100)
        if None in (nu, wb, vb, wo):
            return u.inv(tid, "bad_input")
        gr = u.div_he(nu * 10000, 10000 - wb)
        vat = u.div_he(gr * vb, 10000)
        tot = gr + vat
        return {
            "task_id": tid,
            "status": "valid",
            "gross_usd": gr,
            "vat_usd": vat,
            "inv_usd": tot,
            "treaty_ok": wo >= 1,
        }

    def fn_render_tia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        so = u.int_in(d["steps_ok"], 0, 6)
        sp = u.int_in(d["supp_n"], 0, 50)
        gr = u.int_in(d["gov_req"], 0, 500)
        rp = u.int_in(d["risk_pt"], 1, 100)
        if None in (so, sp, gr, rp):
            return u.inv(tid, "bad_input")
        ms = 6 - so
        return {
            "task_id": tid,
            "status": "valid",
            "miss_stp": ms,
            "low_risk": rp <= 40,
            "tia_ok": ms == 0 and sp >= 2 and rp <= 40,
        }

    RENDER_FNS = {
        "leg-subpoena-request-matrix": fn_render_sbm,
        "leg-supercap-carveout-extract": fn_render_scp,
        "leg-tar-elusion-binomial-calc": fn_render_tar,
        "leg-tax-withholding-grossup": fn_render_txg,
        "leg-tia-country-risk-checklist": fn_render_tia,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_tcx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ca = u.int_in(d["cls_a"], 1, 45)
        cb = u.int_in(d["cls_b"], 1, 45)
        ov = u.int_in(d["ovlp_n"], 0, 45)
        tn = u.int_in(d["terr_n"], 1, 250)
        if None in (ca, cb, ov, tn) or ov > ca or ov > cb:
            return u.inv(tid, "bad_input")
        un = ca + cb - ov
        ob = u.div_he(ov * 10000, un)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_cls": un,
            "ovlp_bps": ob,
            "clean_sep": ov == 0,
        }

    def fn_render_spd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["files_n"], 1, 100000)
        so = u.int_in(d["spdx_ok"], 0, 100000)
        un = u.int_in(d["unk_n"], 0, 10000)
        ex = u.int_in(d["excl_n"], 0, 10000)
        if None in (fn, so, un, ex) or so > fn:
            return u.inv(tid, "bad_input")
        ms = fn - so
        cb = u.div_he(so * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_hdr": ms,
            "cov_bps": cb,
            "spdx_pass": ms == 0 and un == 0,
        }

    def fn_render_nda(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ty = u.int_in(d["term_yr"], 1, 25)
        sy = u.int_in(d["surv_yr"], 1, 25)
        cv = u.int_in(d["carves"], 0, 20)
        rd = u.int_in(d["ret_d"], 1, 180)
        if None in (ty, sy, cv, rd):
            return u.inv(tid, "bad_input")
        tot = ty + sy
        return {
            "task_id": tid,
            "status": "valid",
            "tot_yr": tot,
            "std_carve": cv >= 4,
            "nda_ok": tot <= 10 and cv >= 4 and rd <= 30,
        }

    def fn_render_cld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["docs_req"], 1, 50)
        dv = u.int_in(d["docs_ver"], 0, 50)
        ds = u.int_in(d["disc_n"], 0, 50)
        ad = u.int_in(d["age_d"], 0, 365)
        if None in (dr, dv, ds, ad) or dv > dr:
            return u.inv(tid, "bad_input")
        ms = dr - dv
        vb = u.div_he(dv * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_doc": ms,
            "ver_bps": vb,
            "clm_ok": ms == 0 and ds == 0,
        }

    def fn_render_afd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        an = u.int_in(d["aff_n"], 1, 2000)
        nn = u.int_in(d["notar_n"], 0, 2000)
        ec = u.int_in(d["exh_cnt"], 0, 5000)
        er = u.int_in(d["err_cnt"], 0, 1000)
        if None in (an, nn, ec, er) or nn > an:
            return u.inv(tid, "bad_input")
        un = an - nn
        nb = u.div_he(nn * 10000, an)
        return {
            "task_id": tid,
            "status": "valid",
            "unnotar": un,
            "notar_bps": nb,
            "aff_ok": un == 0 and er == 0,
        }

    RENDER_FNS = {
        "leg-trademark-coexistence-map": fn_render_tcx,
        "license-header-check": fn_render_spd,
        "nda-key-terms": fn_render_nda,
        "onet-13003-evaluate-documents-claim-applications-birth": fn_render_cld,
        "onet-18491-prepare-affidavits-documents-legal-correspondence": fn_render_afd,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_jop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cites_n"], 1, 5000)
        co = u.int_in(d["cites_ok"], 0, 5000)
        tp = u.int_in(d["typos"], 0, 1000)
        pg = u.int_in(d["pages"], 1, 500)
        if None in (cn, co, tp, pg) or co > cn:
            return u.inv(tid, "bad_input")
        bc = cn - co
        cb = u.div_he(co * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_cite": bc,
            "cite_bps": cb,
            "opn_ready": bc == 0 and tp == 0,
        }

    def fn_render_bfm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wn = u.int_in(d["words_n"], 100, 100000)
        lw = u.int_in(d["lim_w"], 500, 100000)
        is0 = u.int_in(d["issues"], 1, 100)
        cn = u.int_in(d["cites_n"], 1, 2000)
        if None in (wn, lw, is0, cn):
            return u.inv(tid, "bad_input")
        ov = max(0, wn - lw)
        ub = u.div_he(wn * 10000, lw)
        return {
            "task_id": tid,
            "status": "valid",
            "over_w": ov,
            "lim_bps": ub,
            "brief_ok": ov == 0,
        }

    def fn_render_lrs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cases_n"], 1, 5000)
        gl = u.int_in(d["good_law"], 0, 5000)
        ov = u.int_in(d["overrul"], 0, 5000)
        sn = u.int_in(d["stat_n"], 0, 1000)
        if None in (cn, gl, ov, sn) or gl + ov > cn:
            return u.inv(tid, "bad_input")
        gb = u.div_he(gl * 10000, cn)
        chk = cn - gl - ov
        return {
            "task_id": tid,
            "status": "valid",
            "good_bps": gb,
            "unver_n": chk,
            "auth_ok": ov == 0 and chk == 0,
        }

    def fn_render_fvr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rf = u.int_in(d["req_fil"], 1, 2000)
        pn = u.int_in(d["pres_n"], 0, 2000)
        oo = u.int_in(d["ord_ok"], 0, 2000)
        sl = u.int_in(d["sealed"], 0, 500)
        if None in (rf, pn, oo, sl) or pn > rf or oo > pn:
            return u.inv(tid, "bad_input")
        ms = rf - pn
        pb = u.div_he(pn * 10000, rf)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_fil": ms,
            "pres_bps": pb,
            "dkt_ready": ms == 0 and oo == pn,
        }

    def fn_render_ccl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["evts_n"], 1, 5000)
        eo = u.int_in(d["ent_ok"], 0, 5000)
        cf = u.int_in(d["conf_n"], 0, 500)
        rm = u.int_in(d["rooms"], 1, 200)
        if None in (en, eo, cf, rm) or eo > en:
            return u.inv(tid, "bad_input")
        ms = en - eo
        eb = u.div_he(eo * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_ev": ms,
            "ent_bps": eb,
            "cal_clean": ms == 0 and cf == 0,
        }

    RENDER_FNS = {
        "onet-19047-draft-proofread-judicial-opinions-decisions": fn_render_jop,
        "onet-19050-prepare-briefs-legal-memoranda-statements": fn_render_bfm,
        "onet-19051-research-laws-court-decisions-documents": fn_render_lrs,
        "onet-19054-verify-files-complaints-papers-available": fn_render_fvr,
        "onet-19057-enter-computerized-court-calendar-filing": fn_render_ccl,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_llb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["vols_n"], 1, 50000)
        un = u.int_in(d["upd_n"], 0, 50000)
        ms = u.int_in(d["miss_sup"], 0, 5000)
        cn = u.int_in(d["chamb_n"], 1, 200)
        if None in (vn, un, ms, cn) or un > vn:
            return u.inv(tid, "bad_input")
        st = vn - un
        ub = u.div_he(un * 10000, vn)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_vol": st,
            "upd_bps": ub,
            "lib_ok": st == 0 and ms == 0,
        }

    def fn_render_prt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["filed_n"], 1, 50000)
        dn = u.int_in(d["disp_n"], 0, 50000)
        pn = u.int_in(d["pend_n"], 0, 50000)
        jn = u.int_in(d["jry_n"], 0, 5000)
        if None in (fn, dn, pn, jn):
            return u.inv(tid, "bad_input")
        cl_bps = u.div_he(dn * 10000, fn)
        net = fn - dn
        return {
            "task_id": tid,
            "status": "valid",
            "clear_bps": cl_bps,
            "net_add": net,
            "cleared": dn >= fn,
        }

    def fn_render_hev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hn = u.int_in(d["hrgs_n"], 1, 5000)
        dn = u.int_in(d["dec_n"], 0, 5000)
        ea = u.int_in(d["exh_ad"], 0, 50000)
        ad = u.int_in(d["avg_d"], 1, 365)
        if None in (hn, dn, ea, ad) or dn > hn:
            return u.inv(tid, "bad_input")
        op = hn - dn
        db = u.div_he(dn * 10000, hn)
        return {
            "task_id": tid,
            "status": "valid",
            "open_hrg": op,
            "dec_bps": db,
            "timely": op == 0 and ad <= 30,
        }

    def fn_render_dfr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["docs_n"], 1, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        rn = u.int_in(d["red_n"], 0, 5000)
        th = u.int_in(d["turn_h"], 1, 500)
        if None in (dn, ro, rn, th) or ro > dn:
            return u.inv(tid, "bad_input")
        op = dn - ro
        rb = u.div_he(ro * 10000, dn)
        return {
            "task_id": tid,
            "status": "valid",
            "unrev_n": op,
            "rev_bps": rb,
            "sla_ok": op == 0 and th <= 48,
        }

    def fn_render_edl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cl_cnt"], 1, 5000)
        eo = u.int_in(d["ed_ok"], 0, 5000)
        df = u.int_in(d["def_n"], 0, 1000)
        rc = u.int_in(d["rev_cnt"], 1, 50)
        if None in (cc, eo, df, rc) or eo > cc:
            return u.inv(tid, "bad_input")
        rm = cc - eo
        eb = u.div_he(eo * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cl": rm,
            "ed_bps": eb,
            "clean_ed": rm == 0 and df == 0,
        }

    RENDER_FNS = {
        "onet-19058-maintain-judges-law-libraries-assembling": fn_render_llb,
        "onet-19060-prepare-periodic-reports-court-proceedings": fn_render_prt,
        "onet-20239-conduct-hearings-obtain-evidence-relative": fn_render_hev,
        "onet-20877-prepare-draft-review-legal-documents": fn_render_dfr,
        "onet-23994-prepare-edit-review-legal-documents": fn_render_edl,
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
