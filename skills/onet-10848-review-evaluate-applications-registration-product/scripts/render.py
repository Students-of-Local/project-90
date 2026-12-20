#!/usr/bin/env python3
"""Deterministic renderer for onet-10848-review-evaluate-applications-registration-product."""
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
  "onet-10848-review-evaluate-applications-registration-product": "onet-10848-review-evaluate-applications-registration-product",
  "onet-1210-monitor-event-compliance-applicable-regulations": "onet-1210-monitor-event-compliance-applicable-regulations",
  "onet-1298-develop-standards-guidelines-use-acquisition": "onet-1298-develop-standards-guidelines-use-acquisition",
  "onet-15407-review-statistical-studies-technological-advances": "onet-15407-review-statistical-studies-technological-advances",
  "onet-15414-review-quality-documentation-regulatory-submissio": "onet-15414-review-quality-documentation-regulatory-submissio",
  "onet-15437-prepare-environmental-permit-applications-complia": "onet-15437-prepare-environmental-permit-applications-complia",
  "onet-15471-review-biomass-operations-performance-specificati": "onet-15471-review-biomass-operations-performance-specificati",
  "onet-15518-check-hydroelectric-operations-compliance-prescri": "onet-15518-check-hydroelectric-operations-compliance-prescri",
  "onet-18037-review-regulatory-agency-submission-timeliness": "onet-18037-review-regulatory-agency-submission-timeliness",
  "onet-18038-review-marketing-literature-user-manuals": "onet-18038-review-marketing-literature-user-manuals",
  "onet-18043-establish-publishing-document-submissions-hardcop": "onet-18043-establish-publishing-document-submissions-hardcop",
  "onet-18051-review-product-promotional-labeling-batch": "onet-18051-review-product-promotional-labeling-batch",
  "onet-18053-compile-maintain-regulatory-documentation-databas": "onet-18053-compile-maintain-regulatory-documentation-databas",
  "onet-18068-develop-track-quality-metrics": "onet-18068-develop-track-quality-metrics",
  "onet-18070-review-adverse-drug-reactions-file": "onet-18070-review-adverse-drug-reactions-file",
  "onet-18893-review-employer-practices-employee-data": "onet-18893-review-employer-practices-employee-data",
  "onet-18971-develop-recommend-network-security-measures": "onet-18971-develop-recommend-network-security-measures",
  "onet-19003-analyze-report-computer-network-security": "onet-19003-analyze-report-computer-network-security",
  "onet-21353-monitor-product-import-export-compliance": "onet-21353-monitor-product-import-export-compliance",
  "onet-21447-evaluate-applications-records-documents-gather": "onet-21447-evaluate-applications-records-documents-gather"
}
REQ_FIELDS = {
  "onet-10848-review-evaluate-applications-registration-product": [
    "apps_cnt",
    "sds_ok",
    "lab_ok",
    "ban_hits"
  ],
  "onet-1210-monitor-event-compliance-applicable-regulations": [
    "chk_tot",
    "chk_ok",
    "sat_bps",
    "viol_cnt"
  ],
  "onet-1298-develop-standards-guidelines-use-acquisition": [
    "reqs_tot",
    "reqs_cov",
    "rev_mo",
    "vuln_gap"
  ],
  "onet-15407-review-statistical-studies-technological-advances": [
    "stud_cnt",
    "peer_ok",
    "rep_ok",
    "min_n"
  ],
  "onet-15414-review-quality-documentation-regulatory-submissio": [
    "docs_req",
    "docs_ok",
    "sign_ok",
    "cap_open"
  ],
  "onet-15437-prepare-environmental-permit-applications-complia": [
    "em_ppm",
    "cap_ppm",
    "samp_cnt",
    "days_rem"
  ],
  "onet-15471-review-biomass-operations-performance-specificati": [
    "eff_bps",
    "min_bps",
    "nox_ppm",
    "nox_cap"
  ],
  "onet-15518-check-hydroelectric-operations-compliance-prescri": [
    "flow_cfs",
    "min_cfs",
    "max_cfs",
    "head_ft"
  ],
  "onet-18037-review-regulatory-agency-submission-timeliness": [
    "sub_cnt",
    "on_time",
    "acc_ok",
    "comp_ok"
  ],
  "onet-18038-review-marketing-literature-user-manuals": [
    "pcs_cnt",
    "clm_ok",
    "warn_ok",
    "err_cnt"
  ],
  "onet-18043-establish-publishing-document-submissions-hardcop": [
    "files_tot",
    "ectd_ok",
    "pdf_ok",
    "toc_err"
  ],
  "onet-18051-review-product-promotional-labeling-batch": [
    "lots_cnt",
    "lbl_ok",
    "spec_ok",
    "dev_cnt"
  ],
  "onet-18053-compile-maintain-regulatory-documentation-databas": [
    "rec_tot",
    "idx_ok",
    "exp_rec",
    "dup_rec"
  ],
  "onet-18068-develop-track-quality-metrics": [
    "lots_tot",
    "pass_lots",
    "def_cnt",
    "target_bps"
  ],
  "onet-18070-review-adverse-drug-reactions-file": [
    "ser_cnt",
    "filed_15d",
    "non_ser",
    "late_cnt"
  ],
  "onet-18893-review-employer-practices-employee-data": [
    "emp_cnt",
    "wage_ok",
    "ot_err",
    "miss_brk"
  ],
  "onet-18971-develop-recommend-network-security-measures": [
    "seg_cnt",
    "fw_ok",
    "ids_ok",
    "open_hi"
  ],
  "onet-19003-analyze-report-computer-network-security": [
    "alrt_cnt",
    "conf_brc",
    "cont_cnt",
    "rpt_hrs"
  ],
  "onet-21353-monitor-product-import-export-compliance": [
    "shp_cnt",
    "hts_ok",
    "lic_ok",
    "hold_cnt"
  ],
  "onet-21447-evaluate-applications-records-documents-gather": [
    "crit_req",
    "crit_met",
    "liab_flg",
    "doc_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-10848-review-evaluate-applications-registration-product": [
    "apps_cnt",
    "ban_hits",
    "lab_ok",
    "sds_ok"
  ],
  "onet-1210-monitor-event-compliance-applicable-regulations": [
    "chk_ok",
    "chk_tot",
    "sat_bps",
    "viol_cnt"
  ],
  "onet-1298-develop-standards-guidelines-use-acquisition": [
    "reqs_cov",
    "reqs_tot",
    "rev_mo",
    "vuln_gap"
  ],
  "onet-15407-review-statistical-studies-technological-advances": [
    "min_n",
    "peer_ok",
    "rep_ok",
    "stud_cnt"
  ],
  "onet-15414-review-quality-documentation-regulatory-submissio": [
    "cap_open",
    "docs_ok",
    "docs_req",
    "sign_ok"
  ],
  "onet-15437-prepare-environmental-permit-applications-complia": [
    "cap_ppm",
    "days_rem",
    "em_ppm",
    "samp_cnt"
  ],
  "onet-15471-review-biomass-operations-performance-specificati": [
    "eff_bps",
    "min_bps",
    "nox_cap",
    "nox_ppm"
  ],
  "onet-15518-check-hydroelectric-operations-compliance-prescri": [
    "flow_cfs",
    "head_ft",
    "max_cfs",
    "min_cfs"
  ],
  "onet-18037-review-regulatory-agency-submission-timeliness": [
    "acc_ok",
    "comp_ok",
    "on_time",
    "sub_cnt"
  ],
  "onet-18038-review-marketing-literature-user-manuals": [
    "clm_ok",
    "err_cnt",
    "pcs_cnt",
    "warn_ok"
  ],
  "onet-18043-establish-publishing-document-submissions-hardcop": [
    "ectd_ok",
    "files_tot",
    "pdf_ok",
    "toc_err"
  ],
  "onet-18051-review-product-promotional-labeling-batch": [
    "dev_cnt",
    "lbl_ok",
    "lots_cnt",
    "spec_ok"
  ],
  "onet-18053-compile-maintain-regulatory-documentation-databas": [
    "dup_rec",
    "exp_rec",
    "idx_ok",
    "rec_tot"
  ],
  "onet-18068-develop-track-quality-metrics": [
    "def_cnt",
    "lots_tot",
    "pass_lots",
    "target_bps"
  ],
  "onet-18070-review-adverse-drug-reactions-file": [
    "filed_15d",
    "late_cnt",
    "non_ser",
    "ser_cnt"
  ],
  "onet-18893-review-employer-practices-employee-data": [
    "emp_cnt",
    "miss_brk",
    "ot_err",
    "wage_ok"
  ],
  "onet-18971-develop-recommend-network-security-measures": [
    "fw_ok",
    "ids_ok",
    "open_hi",
    "seg_cnt"
  ],
  "onet-19003-analyze-report-computer-network-security": [
    "alrt_cnt",
    "conf_brc",
    "cont_cnt",
    "rpt_hrs"
  ],
  "onet-21353-monitor-product-import-export-compliance": [
    "hold_cnt",
    "hts_ok",
    "lic_ok",
    "shp_cnt"
  ],
  "onet-21447-evaluate-applications-records-documents-gather": [
    "crit_met",
    "crit_req",
    "doc_cnt",
    "liab_flg"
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

    def fn_render_haz_reg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["apps_cnt"], 1, 5000)
        so = u.int_in(d["sds_ok"], 0, 5000)
        lo = u.int_in(d["lab_ok"], 0, 5000)
        bh = u.int_in(d["ban_hits"], 0, 5000)
        if None in (ac, so, lo, bh) or so > ac or lo > ac:
            return u.inv(tid, "bad_input")
        ms = ac - so
        ml = ac - lo
        return {
            "task_id": tid,
            "status": "valid",
            "miss_sds": ms,
            "miss_lab": ml,
            "reg_pass": ms == 0 and ml == 0 and bh == 0,
        }

    def fn_render_evt_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["chk_tot"], 1, 500)
        co = u.int_in(d["chk_ok"], 0, 500)
        sb = u.int_in(d["sat_bps"], 0, 10000)
        vc = u.int_in(d["viol_cnt"], 0, 500)
        if None in (ct, co, sb, vc) or co > ct:
            return u.inv(tid, "bad_input")
        cg = ct - co
        bps = u.div_he(co * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_gap": cg,
            "chk_bps": bps,
            "evt_pass": cg == 0 and vc == 0 and sb >= 8000,
        }

    def fn_render_sw_std(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["reqs_tot"], 1, 500)
        rc = u.int_in(d["reqs_cov"], 0, 500)
        rm = u.int_in(d["rev_mo"], 1, 60)
        vg = u.int_in(d["vuln_gap"], 0, 500)
        if None in (rt, rc, rm, vg) or rc > rt:
            return u.inv(tid, "bad_input")
        mr = rt - rc
        bps = u.div_he(rc * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_req": mr,
            "cov_bps": bps,
            "std_pass": mr == 0 and rm <= 12 and vg == 0,
        }

    def fn_render_stat_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["stud_cnt"], 1, 1000)
        po = u.int_in(d["peer_ok"], 0, 1000)
        ro = u.int_in(d["rep_ok"], 0, 1000)
        mn = u.int_in(d["min_n"], 1, 10**6)
        if None in (sc, po, ro, mn) or po > sc or ro > sc:
            return u.inv(tid, "bad_input")
        up = sc - po
        bps = u.div_he(po * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "unpeer": up,
            "peer_bps": bps,
            "rev_pass": up == 0 and ro == sc and mn >= 30,
        }

    def fn_render_qa_subm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["docs_req"], 1, 1000)
        do = u.int_in(d["docs_ok"], 0, 1000)
        so = u.int_in(d["sign_ok"], 0, 1000)
        co = u.int_in(d["cap_open"], 0, 500)
        if None in (dr, do, so, co) or do > dr or so > do:
            return u.inv(tid, "bad_input")
        dg = dr - do
        us = do - so
        return {
            "task_id": tid,
            "status": "valid",
            "doc_gap": dg,
            "unsign": us,
            "subm_ok": dg == 0 and us == 0 and co == 0,
        }

    RENDER_FNS = {
        "onet-10848-review-evaluate-applications-registration-product": fn_render_haz_reg,
        "onet-1210-monitor-event-compliance-applicable-regulations": fn_render_evt_cmp,
        "onet-1298-develop-standards-guidelines-use-acquisition": fn_render_sw_std,
        "onet-15407-review-statistical-studies-technological-advances": fn_render_stat_rev,
        "onet-15414-review-quality-documentation-regulatory-submissio": fn_render_qa_subm,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_env_prm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        em = u.int_in(d["em_ppm"], 0, 100000)
        cp = u.int_in(d["cap_ppm"], 1, 100000)
        sc = u.int_in(d["samp_cnt"], 1, 5000)
        dr = u.int_in(d["days_rem"], 0, 3650)
        if None in (em, cp, sc, dr):
            return u.inv(tid, "bad_input")
        ov = max(0, em - cp)
        bps = u.div_he(em * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "over_ppm": ov,
            "ratio_bps": bps,
            "perm_ok": ov == 0 and dr >= 30,
        }

    def fn_render_bio_ops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eb = u.int_in(d["eff_bps"], 0, 10000)
        mb = u.int_in(d["min_bps"], 1000, 10000)
        np = u.int_in(d["nox_ppm"], 0, 10000)
        nc = u.int_in(d["nox_cap"], 1, 10000)
        if None in (eb, mb, np, nc):
            return u.inv(tid, "bad_input")
        eg = max(0, mb - eb)
        no = max(0, np - nc)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_gap": eg,
            "nox_over": no,
            "bio_pass": eg == 0 and no == 0,
        }

    def fn_render_hyd_ops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["flow_cfs"], 0, 10**6)
        mn = u.int_in(d["min_cfs"], 1, 10**5)
        mx = u.int_in(d["max_cfs"], 10, 10**6)
        hd = u.int_in(d["head_ft"], 1, 5000)
        if None in (fl, mn, mx, hd) or mn > mx:
            return u.inv(tid, "bad_input")
        un = max(0, mn - fl)
        ov = max(0, fl - mx)
        return {
            "task_id": tid,
            "status": "valid",
            "under_cfs": un,
            "over_cfs": ov,
            "hydro_ok": un == 0 and ov == 0,
        }

    def fn_render_reg_tim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sub_cnt"], 1, 2000)
        ot = u.int_in(d["on_time"], 0, 2000)
        ao = u.int_in(d["acc_ok"], 0, 2000)
        co = u.int_in(d["comp_ok"], 0, 2000)
        if None in (sc, ot, ao, co) or ot > sc or ao > sc or co > sc:
            return u.inv(tid, "bad_input")
        lc = sc - ot
        bps = u.div_he(ot * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "late_cnt": lc,
            "ot_bps": bps,
            "tim_pass": lc == 0 and ao == sc and co == sc,
        }

    def fn_render_mkt_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pcs_cnt"], 1, 2000)
        co = u.int_in(d["clm_ok"], 0, 2000)
        wo = u.int_in(d["warn_ok"], 0, 2000)
        ec = u.int_in(d["err_cnt"], 0, 2000)
        if None in (pc, co, wo, ec) or co > pc or wo > pc:
            return u.inv(tid, "bad_input")
        bc = pc - co
        mw = pc - wo
        return {
            "task_id": tid,
            "status": "valid",
            "bad_clm": bc,
            "miss_warn": mw,
            "mkt_pass": bc == 0 and mw == 0 and ec == 0,
        }

    RENDER_FNS = {
        "onet-15437-prepare-environmental-permit-applications-complia": fn_render_env_prm,
        "onet-15471-review-biomass-operations-performance-specificati": fn_render_bio_ops,
        "onet-15518-check-hydroelectric-operations-compliance-prescri": fn_render_hyd_ops,
        "onet-18037-review-regulatory-agency-submission-timeliness": fn_render_reg_tim,
        "onet-18038-review-marketing-literature-user-manuals": fn_render_mkt_rev,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_pub_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["files_tot"], 1, 5000)
        eo = u.int_in(d["ectd_ok"], 0, 5000)
        po = u.int_in(d["pdf_ok"], 0, 5000)
        te = u.int_in(d["toc_err"], 0, 5000)
        if None in (ft, eo, po, te) or eo > ft or po > ft:
            return u.inv(tid, "bad_input")
        be = ft - eo
        bp = ft - po
        return {
            "task_id": tid,
            "status": "valid",
            "bad_ectd": be,
            "bad_pdf": bp,
            "pub_pass": be == 0 and bp == 0 and te == 0,
        }

    def fn_render_lbl_bat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lots_cnt"], 1, 5000)
        lo = u.int_in(d["lbl_ok"], 0, 5000)
        so = u.int_in(d["spec_ok"], 0, 5000)
        dc = u.int_in(d["dev_cnt"], 0, 5000)
        if None in (lc, lo, so, dc) or lo > lc or so > lc:
            return u.inv(tid, "bad_input")
        bl = lc - lo
        bs = lc - so
        return {
            "task_id": tid,
            "status": "valid",
            "bad_lbl": bl,
            "bad_spec": bs,
            "lot_pass": bl == 0 and bs == 0 and dc == 0,
        }

    def fn_render_reg_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 50000)
        io = u.int_in(d["idx_ok"], 0, 50000)
        er = u.int_in(d["exp_rec"], 0, 50000)
        dr = u.int_in(d["dup_rec"], 0, 50000)
        if None in (rt, io, er, dr) or io > rt or er > rt:
            return u.inv(tid, "bad_input")
        ui = rt - io
        bps = u.div_he(io * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "unidx": ui,
            "idx_bps": bps,
            "db_pass": ui == 0 and er == 0 and dr == 0,
        }

    def fn_render_qa_met(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lots_tot"], 1, 50000)
        pl = u.int_in(d["pass_lots"], 0, 50000)
        dc = u.int_in(d["def_cnt"], 0, 50000)
        tb = u.int_in(d["target_bps"], 5000, 10000)
        if None in (lt, pl, dc, tb) or pl > lt:
            return u.inv(tid, "bad_input")
        fl = lt - pl
        bps = u.div_he(pl * 10000, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_lots": fl,
            "yield_bps": bps,
            "met_pass": bps >= tb and dc == 0,
        }

    def fn_render_adr_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["ser_cnt"], 0, 5000)
        f15 = u.int_in(d["filed_15d"], 0, 5000)
        ns = u.int_in(d["non_ser"], 0, 10000)
        lc = u.int_in(d["late_cnt"], 0, 5000)
        if None in (sc, f15, ns, lc) or f15 > sc:
            return u.inv(tid, "bad_input")
        m15 = sc - f15
        tot = sc + ns
        return {
            "task_id": tid,
            "status": "valid",
            "miss_15d": m15,
            "tot_adr": tot,
            "adr_pass": m15 == 0 and lc == 0,
        }

    RENDER_FNS = {
        "onet-18043-establish-publishing-document-submissions-hardcop": fn_render_pub_sub,
        "onet-18051-review-product-promotional-labeling-batch": fn_render_lbl_bat,
        "onet-18053-compile-maintain-regulatory-documentation-databas": fn_render_reg_db,
        "onet-18068-develop-track-quality-metrics": fn_render_qa_met,
        "onet-18070-review-adverse-drug-reactions-file": fn_render_adr_rpt,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_emp_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["emp_cnt"], 1, 50000)
        wo = u.int_in(d["wage_ok"], 0, 50000)
        oe = u.int_in(d["ot_err"], 0, 50000)
        mb = u.int_in(d["miss_brk"], 0, 50000)
        if None in (ec, wo, oe, mb) or wo > ec:
            return u.inv(tid, "bad_input")
        up = ec - wo
        bps = u.div_he(wo * 10000, ec)
        return {
            "task_id": tid,
            "status": "valid",
            "under_paid": up,
            "wage_bps": bps,
            "emp_pass": up == 0 and oe == 0 and mb == 0,
        }

    def fn_render_net_sec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["seg_cnt"], 1, 2000)
        fo = u.int_in(d["fw_ok"], 0, 2000)
        io = u.int_in(d["ids_ok"], 0, 2000)
        oh = u.int_in(d["open_hi"], 0, 2000)
        if None in (sc, fo, io, oh) or fo > sc or io > sc:
            return u.inv(tid, "bad_input")
        nf = sc - fo
        ni = sc - io
        return {
            "task_id": tid,
            "status": "valid",
            "no_fw": nf,
            "no_ids": ni,
            "net_pass": nf == 0 and ni == 0 and oh == 0,
        }

    def fn_render_net_brc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["alrt_cnt"], 1, 100000)
        cb = u.int_in(d["conf_brc"], 0, 10000)
        cc = u.int_in(d["cont_cnt"], 0, 10000)
        rh = u.int_in(d["rpt_hrs"], 1, 720)
        if None in (ac, cb, cc, rh) or cb > ac or cc > cb:
            return u.inv(tid, "bad_input")
        uc = cb - cc
        bps = u.div_he(cb * 10000, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "uncont": uc,
            "brc_bps": bps,
            "resp_ok": uc == 0 and rh <= 24,
        }

    def fn_render_imp_exp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["shp_cnt"], 1, 20000)
        ho = u.int_in(d["hts_ok"], 0, 20000)
        lo = u.int_in(d["lic_ok"], 0, 20000)
        hc = u.int_in(d["hold_cnt"], 0, 20000)
        if None in (sc, ho, lo, hc) or ho > sc or lo > sc or hc > sc:
            return u.inv(tid, "bad_input")
        bh = sc - ho
        bl = sc - lo
        return {
            "task_id": tid,
            "status": "valid",
            "bad_hts": bh,
            "bad_lic": bl,
            "trade_ok": bh == 0 and bl == 0 and hc == 0,
        }

    def fn_render_elig_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["crit_req"], 1, 200)
        cm = u.int_in(d["crit_met"], 0, 200)
        lf = u.int_in(d["liab_flg"], 0, 100)
        dc = u.int_in(d["doc_cnt"], 1, 500)
        if None in (cr, cm, lf, dc) or cm > cr:
            return u.inv(tid, "bad_input")
        cg = cr - cm
        bps = u.div_he(cm * 10000, cr)
        return {
            "task_id": tid,
            "status": "valid",
            "crit_gap": cg,
            "met_bps": bps,
            "elig_ok": cg == 0 and lf == 0,
        }

    RENDER_FNS = {
        "onet-18893-review-employer-practices-employee-data": fn_render_emp_cmp,
        "onet-18971-develop-recommend-network-security-measures": fn_render_net_sec,
        "onet-19003-analyze-report-computer-network-security": fn_render_net_brc,
        "onet-21353-monitor-product-import-export-compliance": fn_render_imp_exp,
        "onet-21447-evaluate-applications-records-documents-gather": fn_render_elig_ev,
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
