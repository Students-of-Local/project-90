#!/usr/bin/env python3
"""Deterministic renderer for med-uscdi-v4-data-class-compliance."""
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
  "med-uscdi-v4-data-class-compliance": "med-uscdi-v4-data-class-compliance",
  "med-vcf-multiallelic-left-norm": "med-vcf-multiallelic-left-norm",
  "med-vcf-trio-mendelian-violation": "med-vcf-trio-mendelian-violation",
  "med-vcf-v43-header-column-lint": "med-vcf-v43-header-column-lint",
  "med-vitals-flowsheet-unit-scrubber": "med-vitals-flowsheet-unit-scrubber",
  "med-who-atc-7char-hierarchy-ddd": "med-who-atc-7char-hierarchy-ddd",
  "med-whodrug-c3-b3-medication-join": "med-whodrug-c3-b3-medication-join",
  "med-x12-276-277-claim-status-pair": "med-x12-276-277-claim-status-pair",
  "med-x12-820-premium-remit-tieout": "med-x12-820-premium-remit-tieout",
  "onet-12929-prepare-reports-recommendations-upon-research": "onet-12929-prepare-reports-recommendations-upon-research",
  "onet-1511-write-technical-papers-reports-prepare": "onet-1511-write-technical-papers-reports-prepare",
  "onet-15232-establish-monitor-quality-assurance-programs": "onet-15232-establish-monitor-quality-assurance-programs",
  "onet-1561-maintain-files-hazardous-waste-databases": "onet-1561-maintain-files-hazardous-waste-databases",
  "onet-16795-analyze-large-molecular-datasets-raw": "onet-16795-analyze-large-molecular-datasets-raw",
  "onet-16832-maintain-laboratory-notebooks-record-research": "onet-16832-maintain-laboratory-notebooks-record-research",
  "onet-16968-review-data-contract-laboratories-accuracy": "onet-16968-review-data-contract-laboratories-accuracy",
  "onet-16979-compile-laboratory-test-data-perform": "onet-16979-compile-laboratory-test-data-perform",
  "onet-17178-review-cases-analyzing-autopsies-laboratory": "onet-17178-review-cases-analyzing-autopsies-laboratory",
  "onet-17190-write-pathology-reports-summarizing-analyses": "onet-17190-write-pathology-reports-summarizing-analyses",
  "onet-17218-design-use-surveillance-tools-screening": "onet-17218-design-use-surveillance-tools-screening"
}
REQ_FIELDS = {
  "med-uscdi-v4-data-class-compliance": [
    "classes",
    "present_c",
    "bad_vocab"
  ],
  "med-vcf-multiallelic-left-norm": [
    "sites",
    "multi_cnt",
    "split_rec"
  ],
  "med-vcf-trio-mendelian-violation": [
    "variants",
    "mend_err",
    "max_bps"
  ],
  "med-vcf-v43-header-column-lint": [
    "sites",
    "called_gt",
    "bad_ref"
  ],
  "med-vitals-flowsheet-unit-scrubber": [
    "temp_f_x10",
    "wt_lb_x10",
    "ht_in_x10"
  ],
  "med-who-atc-7char-hierarchy-ddd": [
    "qty_mg",
    "ddd_mg",
    "pat_days"
  ],
  "med-whodrug-c3-b3-medication-join": [
    "cm_rows",
    "coded_c3",
    "unmapped"
  ],
  "med-x12-276-277-claim-status-pair": [
    "x12_pair"
  ],
  "med-x12-820-premium-remit-tieout": [
    "x12_820"
  ],
  "onet-12929-prepare-reports-recommendations-upon-research": [
    "studies",
    "sig_cnt",
    "rec_cnt"
  ],
  "onet-1511-write-technical-papers-reports-prepare": [
    "specs",
    "approved",
    "rev_cnt"
  ],
  "onet-15232-establish-monitor-quality-assurance-programs": [
    "runs",
    "pass_runs",
    "drift_cnt"
  ],
  "onet-1561-maintain-files-hazardous-waste-databases": [
    "drums",
    "manifested",
    "exp_limit",
    "max_exp"
  ],
  "onet-16795-analyze-large-molecular-datasets-raw": [
    "samples",
    "qc_pass",
    "feat_k"
  ],
  "onet-16832-maintain-laboratory-notebooks-record-research": [
    "entries",
    "witnessed",
    "dated"
  ],
  "onet-16968-review-data-contract-laboratories-accuracy": [
    "batches",
    "acc_ok",
    "reg_ok"
  ],
  "onet-16979-compile-laboratory-test-data-perform": [
    "samples",
    "low_cnt",
    "high_cnt"
  ],
  "onet-17178-review-cases-analyzing-autopsies-laboratory": [
    "cases",
    "closed",
    "tox_pend"
  ],
  "onet-17190-write-pathology-reports-summarizing-analyses": [
    "specs",
    "signed",
    "turn_days",
    "max_days"
  ],
  "onet-17218-design-use-surveillance-tools-screening": [
    "screened",
    "pos_cnt",
    "alert_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-uscdi-v4-data-class-compliance": [
    "bad_vocab",
    "classes",
    "present_c"
  ],
  "med-vcf-multiallelic-left-norm": [
    "multi_cnt",
    "sites",
    "split_rec"
  ],
  "med-vcf-trio-mendelian-violation": [
    "max_bps",
    "mend_err",
    "variants"
  ],
  "med-vcf-v43-header-column-lint": [
    "bad_ref",
    "called_gt",
    "sites"
  ],
  "med-vitals-flowsheet-unit-scrubber": [
    "ht_in_x10",
    "temp_f_x10",
    "wt_lb_x10"
  ],
  "med-who-atc-7char-hierarchy-ddd": [
    "ddd_mg",
    "pat_days",
    "qty_mg"
  ],
  "med-whodrug-c3-b3-medication-join": [
    "cm_rows",
    "coded_c3",
    "unmapped"
  ],
  "med-x12-276-277-claim-status-pair": [
    "x12_pair"
  ],
  "med-x12-820-premium-remit-tieout": [
    "x12_820"
  ],
  "onet-12929-prepare-reports-recommendations-upon-research": [
    "rec_cnt",
    "sig_cnt",
    "studies"
  ],
  "onet-1511-write-technical-papers-reports-prepare": [
    "approved",
    "rev_cnt",
    "specs"
  ],
  "onet-15232-establish-monitor-quality-assurance-programs": [
    "drift_cnt",
    "pass_runs",
    "runs"
  ],
  "onet-1561-maintain-files-hazardous-waste-databases": [
    "drums",
    "exp_limit",
    "manifested",
    "max_exp"
  ],
  "onet-16795-analyze-large-molecular-datasets-raw": [
    "feat_k",
    "qc_pass",
    "samples"
  ],
  "onet-16832-maintain-laboratory-notebooks-record-research": [
    "dated",
    "entries",
    "witnessed"
  ],
  "onet-16968-review-data-contract-laboratories-accuracy": [
    "acc_ok",
    "batches",
    "reg_ok"
  ],
  "onet-16979-compile-laboratory-test-data-perform": [
    "high_cnt",
    "low_cnt",
    "samples"
  ],
  "onet-17178-review-cases-analyzing-autopsies-laboratory": [
    "cases",
    "closed",
    "tox_pend"
  ],
  "onet-17190-write-pathology-reports-summarizing-analyses": [
    "max_days",
    "signed",
    "specs",
    "turn_days"
  ],
  "onet-17218-design-use-surveillance-tools-screening": [
    "alert_bps",
    "pos_cnt",
    "screened"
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
        "usc_v4": "med-uscdi-v4-data-class-compliance",
        "vcf_nrm": "med-vcf-multiallelic-left-norm",
        "vcf_tri": "med-vcf-trio-mendelian-violation",
        "vcf_hdr": "med-vcf-v43-header-column-lint",
        "vit_scb": "med-vitals-flowsheet-unit-scrubber",
    }

    def fn_render_usc_v4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["classes"], 1, 100)
        pr = u.int_in(d["present_c"], 0, 100)
        bv = u.int_in(d["bad_vocab"], 0, 100)
        if None in (cl, pr, bv) or pr > cl or bv > pr:
            return u.inv(tid, "bad_input")
        ok_c = pr - bv
        return {
            "task_id": tid,
            "status": "valid",
            "miss_cls": cl - pr,
            "ok_bps": u.div_he(ok_c * 10000, cl),
            "uscdi_ok": ok_c == cl,
        }

    def fn_render_vcf_nrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 10**7)
        mc = u.int_in(d["multi_cnt"], 0, 10**7)
        sr = u.int_in(d["split_rec"], 0, 10**8)
        if None in (st, mc, sr) or mc > st or sr < mc:
            return u.inv(tid, "bad_input")
        out = (st - mc) + sr
        return {
            "task_id": tid,
            "status": "valid",
            "out_records": out,
            "added_rec": sr - mc,
            "multi_bps": u.div_he(mc * 10000, st),
        }

    def fn_render_vcf_tri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vr = u.int_in(d["variants"], 1, 10**8)
        me = u.int_in(d["mend_err"], 0, 10**8)
        mb = u.int_in(d["max_bps"], 1, 2000)
        if None in (vr, me, mb) or me > vr:
            return u.inv(tid, "bad_input")
        eb = u.div_he(me * 10000, vr)
        return {
            "task_id": tid,
            "status": "valid",
            "err_bps": eb,
            "clean_var": vr - me,
            "trio_pass": eb <= mb,
        }

    def fn_render_vcf_hdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 10**8)
        cg = u.int_in(d["called_gt"], 0, 10**8)
        br = u.int_in(d["bad_ref"], 0, 10**8)
        if None in (st, cg, br) or cg > st or br > st:
            return u.inv(tid, "bad_input")
        cb = u.div_he(cg * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "call_bps": cb,
            "bad_ref": br,
            "vcf_pass": cb >= 9500 and br == 0,
        }

    def fn_render_vit_scb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tf = u.int_in(d["temp_f_x10"], 850, 1150)
        wl = u.int_in(d["wt_lb_x10"], 10, 10000)
        hi = u.int_in(d["ht_in_x10"], 100, 1000)
        if None in (tf, wl, hi):
            return u.inv(tid, "bad_input")
        tc = u.div_he((tf - 320) * 5, 9)
        wk = u.div_he(wl * 4536, 10000)
        hc = u.div_he(hi * 254, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "temp_c_x10": tc,
            "wt_kg_x10": wk,
            "ht_cm_x10": hc,
            "fever": tc >= 380,
        }

    RENDER_FNS = {
        "med-uscdi-v4-data-class-compliance": fn_render_usc_v4,
        "med-vcf-multiallelic-left-norm": fn_render_vcf_nrm,
        "med-vcf-trio-mendelian-violation": fn_render_vcf_tri,
        "med-vcf-v43-header-column-lint": fn_render_vcf_hdr,
        "med-vitals-flowsheet-unit-scrubber": fn_render_vit_scb,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "who_ddd": "med-who-atc-7char-hierarchy-ddd",
        "who_drg": "med-whodrug-c3-b3-medication-join",
        "x12_276": "med-x12-276-277-claim-status-pair",
        "x12_820": "med-x12-820-premium-remit-tieout",
        "res_rec": "onet-12929-prepare-reports-recommendations-upon-research",
    }

    def fn_render_who_ddd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qm = u.int_in(d["qty_mg"], 1, 10**9)
        dm = u.int_in(d["ddd_mg"], 1, 10**6)
        pd = u.int_in(d["pat_days"], 1, 10**6)
        if None in (qm, dm, pd):
            return u.inv(tid, "bad_input")
        dt = u.div_he(qm * 10, dm)
        d100 = u.div_he(qm * 1000, dm * pd)
        return {
            "task_id": tid,
            "status": "valid",
            "ddd_x10": dt,
            "ddd_100bd_x10": d100,
        }

    def fn_render_who_drg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["cm_rows"], 1, 10**6)
        c3 = u.int_in(d["coded_c3"], 0, 10**6)
        un = u.int_in(d["unmapped"], 0, 10**6)
        if None in (cm, c3, un) or c3 + un != cm:
            return u.inv(tid, "bad_input")
        cb = u.div_he(c3 * 10000, cm)
        return {
            "task_id": tid,
            "status": "valid",
            "coded_bps": cb,
            "unmapped": un,
            "tied": un == 0,
        }

    def fn_render_x12_276(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["x12_pair"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"inq", "rsp"}:
            return u.inv(tid, "bad_input")
        inq_segs = [x.strip() for x in kv["inq"].rstrip("~").split("~")]
        if not (1 <= len(inq_segs) <= 30):
            return u.inv(tid, "bad_input")
        inq_ids = []
        inq_set = set()
        for sg in inq_segs:
            el = sg.split("*")
            if len(el) != 3 or el[0] != "TRN" or el[1] != "1":
                return u.inv(tid, "bad_input")
            cid = el[2]
            if not (1 <= len(cid) <= 24) or cid in inq_set or any(not (c.isalnum() or c in "_-") for c in cid):
                return u.inv(tid, "bad_input")
            inq_set.add(cid)
            inq_ids.append(cid)
        rsp_map = {}
        if kv["rsp"] != "none":
            rsp_segs = [x.strip() for x in kv["rsp"].rstrip("~").split("~")]
            if len(rsp_segs) < 2 or len(rsp_segs) % 2 != 0 or len(rsp_segs) > 60:
                return u.inv(tid, "bad_input")
            for i in range(0, len(rsp_segs), 2):
                e1 = rsp_segs[i].split("*")
                e2 = rsp_segs[i + 1].split("*")
                if len(e1) != 3 or e1[0] != "TRN" or e1[1] != "2":
                    return u.inv(tid, "bad_input")
                cid = e1[2]
                if not (1 <= len(cid) <= 24) or cid in rsp_map or any(not (c.isalnum() or c in "_-") for c in cid):
                    return u.inv(tid, "bad_input")
                if len(e2) != 2 or e2[0] != "STC" or e2[1].count(":") != 1:
                    return u.inv(tid, "bad_input")
                cat, code = e2[1].split(":", 1)
                if len(cat) != 2 or not cat.isalnum() or not (1 <= len(code) <= 4) or not u.digits(code):
                    return u.inv(tid, "bad_input")
                rsp_map[cid] = e2[1]
        corr = [f"{cid}={rsp_map[cid]}" for cid in sorted(inq_ids) if cid in rsp_map]
        missing_ids = sorted(cid for cid in inq_ids if cid not in rsp_map)
        orphans = sum(1 for cid in rsp_map if cid not in inq_set)
        return {
            "task_id": tid,
            "status": "valid",
            "matched_count": len(corr),
            "orphan_rsp_count": orphans,
            "missing_ids": missing_ids,
            "corr_rows": corr,
            "all_paired": len(missing_ids) == 0 and orphans == 0,
        }

    def fn_render_x12_820(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["x12_820"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip().rstrip("~")
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in s.split("~")]
        if len(segs) < 3:
            return u.inv(tid, "bad_input")
        bpr = segs[0].split("*")
        if len(bpr) != 2 or bpr[0] != "BPR":
            return u.inv(tid, "bad_input")
        bpr_tot = u.csv_int(bpr[1], 0, 10**11)
        if bpr_tot is None:
            return u.inv(tid, "bad_input")
        i = 1
        seen = set()
        sum_paid = 0
        oob = []
        while i < len(segs):
            ent = segs[i].split("*")
            if len(ent) != 2 or ent[0] != "ENT":
                return u.inv(tid, "bad_input")
            mid = ent[1]
            if not (1 <= len(mid) <= 20) or mid in seen or any(not (c.isalnum() or c in "_-") for c in mid):
                return u.inv(tid, "bad_input")
            if i + 1 >= len(segs):
                return u.inv(tid, "bad_input")
            rmr = segs[i + 1].split("*")
            if len(rmr) != 3 or rmr[0] != "RMR":
                return u.inv(tid, "bad_input")
            billed = u.csv_int(rmr[1], 1, 10**10)
            paid = u.csv_int(rmr[2], 0, 10**10)
            if billed is None or paid is None:
                return u.inv(tid, "bad_input")
            adj = 0
            i += 2
            if i < len(segs) and segs[i].startswith("ADX*"):
                adx = segs[i].split("*")
                if len(adx) != 2 or adx[0] != "ADX":
                    return u.inv(tid, "bad_input")
                adj = u.csv_int(adx[1], -10**9, 10**9)
                if adj is None:
                    return u.inv(tid, "bad_input")
                i += 1
            seen.add(mid)
            if len(seen) > 20:
                return u.inv(tid, "bad_input")
            sum_paid += paid
            if paid != billed + adj:
                oob.append(mid)
        if not seen:
            return u.inv(tid, "bad_input")
        oob.sort()
        bpr_var = bpr_tot - sum_paid
        return {
            "task_id": tid,
            "status": "valid",
            "member_count": len(seen),
            "sum_paid_cents": sum_paid,
            "bpr_var_cents": bpr_var,
            "out_of_balance": oob,
            "tied": bpr_var == 0 and len(oob) == 0,
        }

    def fn_render_res_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["studies"], 1, 10000)
        sg = u.int_in(d["sig_cnt"], 0, 10000)
        rc = u.int_in(d["rec_cnt"], 0, 10000)
        if None in (st, sg, rc) or sg > st:
            return u.inv(tid, "bad_input")
        sb = u.div_he(sg * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "sig_bps": sb,
            "rec_cnt": rc,
            "strong_ev": sb >= 5000 and rc >= 1,
        }

    RENDER_FNS = {
        "med-who-atc-7char-hierarchy-ddd": fn_render_who_ddd,
        "med-whodrug-c3-b3-medication-join": fn_render_who_drg,
        "med-x12-276-277-claim-status-pair": fn_render_x12_276,
        "med-x12-820-premium-remit-tieout": fn_render_x12_820,
        "onet-12929-prepare-reports-recommendations-upon-research": fn_render_res_rec,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "tec_pap": "onet-1511-write-technical-papers-reports-prepare",
        "lab_qa": "onet-15232-establish-monitor-quality-assurance-programs",
        "haz_db": "onet-1561-maintain-files-hazardous-waste-databases",
        "mol_dat": "onet-16795-analyze-large-molecular-datasets-raw",
        "eln_nb": "onet-16832-maintain-laboratory-notebooks-record-research",
    }

    def fn_render_tec_pap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs"], 1, 10000)
        ap = u.int_in(d["approved"], 0, 10000)
        rv = u.int_in(d["rev_cnt"], 0, 10**5)
        if None in (sp, ap, rv) or ap > sp:
            return u.inv(tid, "bad_input")
        ab = u.div_he(ap * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "draft_cnt": sp - ap,
            "app_bps": ab,
            "avg_rev_x10": u.div_he(rv * 10, sp),
        }

    def fn_render_lab_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs"], 1, 10**6)
        pr = u.int_in(d["pass_runs"], 0, 10**6)
        dr = u.int_in(d["drift_cnt"], 0, 10**6)
        if None in (rn, pr, dr) or pr > rn or dr > rn:
            return u.inv(tid, "bad_input")
        pb = u.div_he(pr * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_runs": rn - pr,
            "pass_bps": pb,
            "qa_green": pb >= 9500 and dr == 0,
        }

    def fn_render_haz_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["drums"], 1, 10**5)
        mn = u.int_in(d["manifested"], 0, 10**5)
        el = u.int_in(d["exp_limit"], 1, 10**5)
        me = u.int_in(d["max_exp"], 0, 10**5)
        if None in (dr, mn, el, me) or mn > dr:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unmanifest": dr - mn,
            "exp_bps": u.div_he(me * 10000, el),
            "safe_ehs": mn == dr and me <= el,
        }

    def fn_render_mol_dat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 10**6)
        qp = u.int_in(d["qc_pass"], 0, 10**6)
        fk = u.int_in(d["feat_k"], 1, 10**5)
        if None in (sm, qp, fk) or qp > sm:
            return u.inv(tid, "bad_input")
        qb = u.div_he(qp * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "qc_bps": qb,
            "cells_k": qp * fk,
            "cohort_ok": qb >= 8500,
        }

    def fn_render_eln_nb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 10**5)
        wt = u.int_in(d["witnessed"], 0, 10**5)
        dt = u.int_in(d["dated"], 0, 10**5)
        if None in (en, wt, dt) or wt > en or dt > en:
            return u.inv(tid, "bad_input")
        wb = u.div_he(wt * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "unwitnessed": en - wt,
            "wit_bps": wb,
            "glp_ready": wt == en and dt == en,
        }

    RENDER_FNS = {
        "onet-1511-write-technical-papers-reports-prepare": fn_render_tec_pap,
        "onet-15232-establish-monitor-quality-assurance-programs": fn_render_lab_qa,
        "onet-1561-maintain-files-hazardous-waste-databases": fn_render_haz_db,
        "onet-16795-analyze-large-molecular-datasets-raw": fn_render_mol_dat,
        "onet-16832-maintain-laboratory-notebooks-record-research": fn_render_eln_nb,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "cro_rev": "onet-16968-review-data-contract-laboratories-accuracy",
        "lab_cmp": "onet-16979-compile-laboratory-test-data-perform",
        "aut_rev": "onet-17178-review-cases-analyzing-autopsies-laboratory",
        "pth_rpt": "onet-17190-write-pathology-reports-summarizing-analyses",
        "sur_tol": "onet-17218-design-use-surveillance-tools-screening",
    }

    def fn_render_cro_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["batches"], 1, 10**5)
        ao = u.int_in(d["acc_ok"], 0, 10**5)
        ro = u.int_in(d["reg_ok"], 0, 10**5)
        if None in (bt, ao, ro) or ao > bt or ro > bt:
            return u.inv(tid, "bad_input")
        pass_b = min(ao, ro)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_batches": pass_b,
            "pass_bps": u.div_he(pass_b * 10000, bt),
            "cro_clear": ao == bt and ro == bt,
        }

    def fn_render_lab_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 10**6)
        lw = u.int_in(d["low_cnt"], 0, 10**6)
        hi = u.int_in(d["high_cnt"], 0, 10**6)
        if None in (sm, lw, hi) or lw + hi > sm:
            return u.inv(tid, "bad_input")
        nr = sm - lw - hi
        return {
            "task_id": tid,
            "status": "valid",
            "normal_cnt": nr,
            "abn_bps": u.div_he((lw + hi) * 10000, sm),
            "all_normal": lw + hi == 0,
        }

    def fn_render_aut_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 10**5)
        cl = u.int_in(d["closed"], 0, 10**5)
        tx = u.int_in(d["tox_pend"], 0, 10**5)
        if None in (cs, cl, tx) or cl > cs or tx > cs - cl:
            return u.inv(tid, "bad_input")
        op = cs - cl
        return {
            "task_id": tid,
            "status": "valid",
            "open_cases": op,
            "close_bps": u.div_he(cl * 10000, cs),
            "tox_blocked": tx > 0,
        }

    def fn_render_pth_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs"], 1, 10**5)
        sg = u.int_in(d["signed"], 0, 10**5)
        td = u.int_in(d["turn_days"], 1, 100)
        md = u.int_in(d["max_days"], 1, 100)
        if None in (sp, sg, td, md) or sg > sp:
            return u.inv(tid, "bad_input")
        sb = u.div_he(sg * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": sp - sg,
            "sign_bps": sb,
            "sla_met": td <= md and sg == sp,
        }

    def fn_render_sur_tol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["screened"], 1, 10**7)
        ps = u.int_in(d["pos_cnt"], 0, 10**7)
        ab = u.int_in(d["alert_bps"], 1, 5000)
        if None in (sc, ps, ab) or ps > sc:
            return u.inv(tid, "bad_input")
        pb = u.div_he(ps * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "pos_bps": pb,
            "neg_cnt": sc - ps,
            "outbreak_alert": pb >= ab,
        }

    RENDER_FNS = {
        "onet-16968-review-data-contract-laboratories-accuracy": fn_render_cro_rev,
        "onet-16979-compile-laboratory-test-data-perform": fn_render_lab_cmp,
        "onet-17178-review-cases-analyzing-autopsies-laboratory": fn_render_aut_rev,
        "onet-17190-write-pathology-reports-summarizing-analyses": fn_render_pth_rpt,
        "onet-17218-design-use-surveillance-tools-screening": fn_render_sur_tol,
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
