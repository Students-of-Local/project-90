#!/usr/bin/env python3
"""Clean-room independent verifier for med-lab-clia-pt-sdi-80pct-eval."""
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
  "med-lab-clia-pt-sdi-80pct-eval": "med-lab-clia-pt-sdi-80pct-eval",
  "med-lab-coag-inr-isi-mnpt-calc": "med-lab-coag-inr-isi-mnpt-calc",
  "med-lab-reagent-lot-verification": "med-lab-reagent-lot-verification",
  "med-lab-reflex-rule-table-validator": "med-lab-reflex-rule-table-validator",
  "med-lab-specimen-stability-reject": "med-lab-specimen-stability-reject",
  "med-lab-water-purity-clrw-monitor": "med-lab-water-purity-clrw-monitor",
  "med-lab-westgard-multirule-qc": "med-lab-westgard-multirule-qc",
  "med-lims-accession-barcode-manifest": "med-lims-accession-barcode-manifest",
  "med-maf-somatic-mutation-format": "med-maf-somatic-mutation-format",
  "med-meddra-8digit-soc-pt-rollup": "med-meddra-8digit-soc-pt-rollup",
  "med-mesh-descriptor-tree-parser": "med-mesh-descriptor-tree-parser",
  "med-micro-ast-clsi-m100-breakpoint": "med-micro-ast-clsi-m100-breakpoint",
  "med-multiqc-ngs-acceptance-gate": "med-multiqc-ngs-acceptance-gate",
  "med-mzml-mgf-proteomics-meta-lint": "med-mzml-mgf-proteomics-meta-lint",
  "med-naaccr-fixed-width-record-lint": "med-naaccr-fixed-width-record-lint",
  "med-ncbi-biosample-sra-meta-lint": "med-ncbi-biosample-sra-meta-lint",
  "med-ncpdp-d0-claim-segment-parse": "med-ncpdp-d0-claim-segment-parse",
  "med-nemsis-v35-ems-xml-validator": "med-nemsis-v35-ems-xml-validator",
  "med-newick-nexus-tree-taxa-lint": "med-newick-nexus-tree-taxa-lint",
  "med-ngs-library-pooling-equimolar": "med-ngs-library-pooling-equimolar"
}
REQ_FIELDS = {
  "med-lab-clia-pt-sdi-80pct-eval": [
    "lab_v",
    "peer_v",
    "peer_sd",
    "pass_cnt",
    "tot_cnt"
  ],
  "med-lab-coag-inr-isi-mnpt-calc": [
    "pt_x10",
    "mnpt_x10",
    "isi_x100"
  ],
  "med-lab-reagent-lot-verification": [
    "lots",
    "coa_ok",
    "temp_ok",
    "qc_ok"
  ],
  "med-lab-reflex-rule-table-validator": [
    "rules",
    "valid_ln",
    "dup_rules"
  ],
  "med-lab-specimen-stability-reject": [
    "age_min",
    "max_min",
    "temp_c",
    "max_c"
  ],
  "med-lab-water-purity-clrw-monitor": [
    "res_x10",
    "cfu_ml",
    "toc_ppb"
  ],
  "med-lab-westgard-multirule-qc": [
    "z1_x10",
    "z2_x10"
  ],
  "med-lims-accession-barcode-manifest": [
    "manifest"
  ],
  "med-maf-somatic-mutation-format": [
    "maf_rows",
    "min_vaf_bps"
  ],
  "med-meddra-8digit-soc-pt-rollup": [
    "ae_cnt",
    "mapped_pt",
    "unmapped"
  ],
  "med-mesh-descriptor-tree-parser": [
    "mesh_xml"
  ],
  "med-micro-ast-clsi-m100-breakpoint": [
    "ast_rows"
  ],
  "med-multiqc-ngs-acceptance-gate": [
    "cov_x",
    "min_cov",
    "dup_bps",
    "max_dup"
  ],
  "med-mzml-mgf-proteomics-meta-lint": [
    "mgf_text"
  ],
  "med-naaccr-fixed-width-record-lint": [
    "naaccr_xml"
  ],
  "med-ncbi-biosample-sra-meta-lint": [
    "meta_rows"
  ],
  "med-ncpdp-d0-claim-segment-parse": [
    "claim_segments"
  ],
  "med-nemsis-v35-ems-xml-validator": [
    "nemsis_xml"
  ],
  "med-newick-nexus-tree-taxa-lint": [
    "tree_text",
    "taxa"
  ],
  "med-ngs-library-pooling-equimolar": [
    "lib_nm",
    "tgt_fmol",
    "max_ul"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-lab-clia-pt-sdi-80pct-eval": [
    "lab_v",
    "pass_cnt",
    "peer_sd",
    "peer_v",
    "tot_cnt"
  ],
  "med-lab-coag-inr-isi-mnpt-calc": [
    "isi_x100",
    "mnpt_x10",
    "pt_x10"
  ],
  "med-lab-reagent-lot-verification": [
    "coa_ok",
    "lots",
    "qc_ok",
    "temp_ok"
  ],
  "med-lab-reflex-rule-table-validator": [
    "dup_rules",
    "rules",
    "valid_ln"
  ],
  "med-lab-specimen-stability-reject": [
    "age_min",
    "max_c",
    "max_min",
    "temp_c"
  ],
  "med-lab-water-purity-clrw-monitor": [
    "cfu_ml",
    "res_x10",
    "toc_ppb"
  ],
  "med-lab-westgard-multirule-qc": [
    "z1_x10",
    "z2_x10"
  ],
  "med-lims-accession-barcode-manifest": [
    "manifest"
  ],
  "med-maf-somatic-mutation-format": [
    "maf_rows",
    "min_vaf_bps"
  ],
  "med-meddra-8digit-soc-pt-rollup": [
    "ae_cnt",
    "mapped_pt",
    "unmapped"
  ],
  "med-mesh-descriptor-tree-parser": [
    "mesh_xml"
  ],
  "med-micro-ast-clsi-m100-breakpoint": [
    "ast_rows"
  ],
  "med-multiqc-ngs-acceptance-gate": [
    "cov_x",
    "dup_bps",
    "max_dup",
    "min_cov"
  ],
  "med-mzml-mgf-proteomics-meta-lint": [
    "mgf_text"
  ],
  "med-naaccr-fixed-width-record-lint": [
    "naaccr_xml"
  ],
  "med-ncbi-biosample-sra-meta-lint": [
    "meta_rows"
  ],
  "med-ncpdp-d0-claim-segment-parse": [
    "claim_segments"
  ],
  "med-nemsis-v35-ems-xml-validator": [
    "nemsis_xml"
  ],
  "med-newick-nexus-tree-taxa-lint": [
    "tree_text",
    "taxa"
  ],
  "med-ngs-library-pooling-equimolar": [
    "lib_nm",
    "max_ul",
    "tgt_fmol"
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
        "clia_pt": "med-lab-clia-pt-sdi-80pct-eval",
        "coag_pt": "med-lab-coag-inr-isi-mnpt-calc",
        "rgt_lot": "med-lab-reagent-lot-verification",
        "rflx_tb": "med-lab-reflex-rule-table-validator",
        "spc_stb": "med-lab-specimen-stability-reject",
    }

    def fn_check_clia_pt(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lab_v"], 1, 10**6)
        p = u.int_in(d["peer_v"], 1, 10**6)
        s = u.int_in(d["peer_sd"], 1, 10**5)
        k = u.int_in(d["pass_cnt"], 0, 100)
        n = u.int_in(d["tot_cnt"], 1, 100)
        if any(x is None for x in (l, p, s, k, n)) or k > n:
            return u.inv(tid, "bad_input")
        idx = rhe(100 * (l - p), s)
        sc = rhe(10000 * k, n)
        mag = idx if idx >= 0 else -idx
        ok = not (sc < 8000 or mag > 200)
        return {
            "task_id": tid,
            "status": "valid",
            "sdi_x100": idx,
            "score_bps": sc,
            "clia_pass": ok,
        }

    def fn_check_coag_pt(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pt_x10"], 50, 1500)
        m = u.int_in(d["mnpt_x10"], 80, 200)
        i = u.int_in(d["isi_x100"], 80, 250)
        if any(v is None for v in (p, m, i)):
            return u.inv(tid, "bad_input")
        from decimal import Decimal, ROUND_HALF_EVEN
        r = rhe(100 * p, m)
        inr_d = (Decimal(p) / Decimal(m)) ** (Decimal(i) / Decimal(100))
        val = int((inr_d * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
        return {
            "task_id": tid,
            "status": "valid",
            "ratio_x100": r,
            "inr_est_x100": val,
            "crit_high": not (val < 500),
        }

    def fn_check_rgt_lot(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["lots"], 1, 10**4)
        c = u.int_in(d["coa_ok"], 0, 10**4)
        t = u.int_in(d["temp_ok"], 0, 10**4)
        q = u.int_in(d["qc_ok"], 0, 10**4)
        if any(x is None for x in (n, c, t, q)) or max(c, t, q) > n:
            return u.inv(tid, "bad_input")
        low = sorted((c, t, q))[0]
        rate = he(10000 * low, n)
        return {
            "task_id": tid,
            "status": "valid",
            "rel_lots": low,
            "rel_bps": rate,
            "all_verified": n - low == 0,
        }

    def fn_check_rflx_tb(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rules"], 1, 10**5)
        v = u.int_in(d["valid_ln"], 0, 10**5)
        p = u.int_in(d["dup_rules"], 0, 10**5)
        if any(x is None for x in (r, v, p)) or v > r or p > r:
            return u.inv(tid, "bad_input")
        bad = r - v
        rate = rhe(10000 * v, r)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_loinc": bad,
            "valid_bps": rate,
            "table_ok": (bad + p) == 0,
        }

    def fn_check_spc_stb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["age_min"], 0, 10**5)
        m = u.int_in(d["max_min"], 1, 10**5)
        t = u.int_in(d["temp_c"], -80, 60)
        c = u.int_in(d["max_c"], -80, 60)
        if any(x is None for x in (a, m, t, c)):
            return u.inv(tid, "bad_input")
        dm = a - m if a > m else 0
        dc = t - c if t > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "over_min": dm,
            "over_c": dc,
            "reject": (dm + dc) > 0,
        }

    CHECK_FNS = {
        "med-lab-clia-pt-sdi-80pct-eval": fn_check_clia_pt,
        "med-lab-coag-inr-isi-mnpt-calc": fn_check_coag_pt,
        "med-lab-reagent-lot-verification": fn_check_rgt_lot,
        "med-lab-reflex-rule-table-validator": fn_check_rflx_tb,
        "med-lab-specimen-stability-reject": fn_check_spc_stb,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "h2o_clrw": "med-lab-water-purity-clrw-monitor",
        "wst_qc": "med-lab-westgard-multirule-qc",
        "lms_plt": "med-lims-accession-barcode-manifest",
        "maf_vaf": "med-maf-somatic-mutation-format",
        "mdr_soc": "med-meddra-8digit-soc-pt-rollup",
    }

    def fn_check_h2o_clrw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["res_x10"], 1, 250)
        c = u.int_in(d["cfu_ml"], 0, 10**5)
        t = u.int_in(d["toc_ppb"], 0, 10**5)
        if any(x is None for x in (r, c, t)):
            return u.inv(tid, "bad_input")
        a = not (r < 100)
        b = not (c > 10)
        p = a and b and (not (t > 500))
        return {
            "task_id": tid,
            "status": "valid",
            "res_ok": a,
            "cfu_ok": b,
            "clrw_pass": p,
        }

    def fn_check_wst_qc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["z1_x10"], -100, 100)
        b = u.int_in(d["z2_x10"], -100, 100)
        if any(v is None for v in (a, b)):
            return u.inv(tid, "bad_input")
        m1 = a if a >= 0 else -a
        m2 = b if b >= 0 else -b
        df = a - b if a >= b else b - a
        f13 = (m1 >= 30) or (m2 >= 30)
        f22 = (a >= 20 and b >= 20) or (a <= -20 and b <= -20)
        f4s = df >= 40
        return {
            "task_id": tid,
            "status": "valid",
            "rule_13s": f13,
            "rule_22s": f22,
            "rule_r4s": f4s,
            "reject_run": not (not f13 and not f22 and not f4s),
        }

    def fn_check_lms_plt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["manifest"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        if len(txt) > 4000:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if not body:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in body.split(";") if ln.strip()]
        if len(lines) < 2 or len(lines) > 201:
            return u.inv(tid, "bad_input")
        cols0 = [c.strip() for c in lines[0].split("|")]
        if cols0 != ["barcode", "specimen", "control"]:
            return u.inv(tid, "bad_manifest")
        valid_spec = ("WB", "SER", "PLA", "URI", "TIS", "CSF", "STL", "BAL")
        used = set()
        ns = nc = 0
        for ln in lines[1:]:
            f = [c.strip() for c in ln.split("|")]
            if len(f) != 3:
                return u.inv(tid, "bad_manifest")
            bc = f[0]
            if len(bc) < 4 or len(bc) > 24 or bc.startswith("-") or bc.endswith("-"):
                return u.inv(tid, "bad_manifest")
            ok_chars = True
            for ch in bc:
                if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "-" or ch == "_"):
                    ok_chars = False
                    break
            if not ok_chars or bc in used:
                return u.inv(tid, "bad_manifest")
            used.add(bc)
            if f[1] not in valid_spec or f[2] not in ("Y", "N"):
                return u.inv(tid, "bad_manifest")
            if f[2] == "Y":
                nc += 1
            else:
                ns += 1
        if ns == 0 or ns + nc > 384:
            return u.inv(tid, "bad_manifest")
        tot = ns + nc
        plates = (tot + 95) // 96
        return {
            "task_id": tid,
            "status": "valid",
            "samples_n": ns,
            "controls_n": nc,
            "plates_req": plates,
            "empty_wells": plates * 96 - tot,
            "layout_ok": nc <= 2 * plates,
        }

    def fn_check_maf_vaf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["maf_rows"]
        mv = u.int_in(d["min_vaf_bps"], 1, 10000)
        if mv is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in txt.strip().split(";") if ln.strip()]
        if len(lines) < 2 or len(lines) > 30:
            return u.inv(tid, "bad_input")
        header = [c.strip() for c in lines[0].split("|")]
        needed = {"Hugo_Symbol", "Chromosome", "Start_Position", "Variant_Classification", "t_depth", "t_alt_count"}
        if not needed.issubset(header) or len(set(header)) != len(header):
            return u.inv(tid, "bad_maf")
        pos_map = {h: k for k, h in enumerate(header)}
        vafs = []
        for ln in lines[1:]:
            vals = [c.strip() for c in ln.split("|")]
            if len(vals) != len(header):
                return u.inv(tid, "bad_maf")
            g = vals[pos_map["Hugo_Symbol"]]
            c = vals[pos_map["Chromosome"]]
            p = vals[pos_map["Start_Position"]]
            vc = vals[pos_map["Variant_Classification"]]
            dp = vals[pos_map["t_depth"]]
            al = vals[pos_map["t_alt_count"]]
            if not g or not c.startswith("chr") or not vc or not (u.digits(p) and u.digits(dp) and u.digits(al)):
                return u.inv(tid, "bad_maf")
            pv, dv, av = int(p), int(dp), int(al)
            if pv <= 0 or dv <= 0 or av > dv:
                return u.inv(tid, "bad_maf")
            vafs.append(rhe(10000 * av, dv))
        ok_n = sum(1 for v in vafs if v >= mv)
        bad_n = len(vafs) - ok_n
        out = {
            "task_id": tid,
            "status": "valid",
            "variants_n": len(vafs),
            "pass_vaf_n": ok_n,
            "fail_vaf_n": bad_n,
            "min_vaf_bps": min(vafs),
            "all_pass": bad_n == 0,
        }
        return out

    def fn_check_mdr_soc(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["ae_cnt"], 1, 10**6)
        m = u.int_in(d["mapped_pt"], 0, 10**6)
        k = u.int_in(d["unmapped"], 0, 10**6)
        if any(x is None for x in (n, m, k)) or n - m != k:
            return u.inv(tid, "bad_input")
        rate = he(10000 * m, n)
        return {
            "task_id": tid,
            "status": "valid",
            "map_bps": rate,
            "unmapped": k,
            "complete": k <= 0,
        }

    CHECK_FNS = {
        "med-lab-water-purity-clrw-monitor": fn_check_h2o_clrw,
        "med-lab-westgard-multirule-qc": fn_check_wst_qc,
        "med-lims-accession-barcode-manifest": fn_check_lms_plt,
        "med-maf-somatic-mutation-format": fn_check_maf_vaf,
        "med-meddra-8digit-soc-pt-rollup": fn_check_mdr_soc,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "msh_tr": "med-mesh-descriptor-tree-parser",
        "ast_m100": "med-micro-ast-clsi-m100-breakpoint",
        "mqc_ngs": "med-multiqc-ngs-acceptance-gate",
        "mzm_prt": "med-mzml-mgf-proteomics-meta-lint",
        "naa_v24": "med-naaccr-fixed-width-record-lint",
    }

    def fn_check_msh_tr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["mesh_xml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        w = txt.strip()
        if not w.startswith("<MeshList>") or not w.endswith("</MeshList>"):
            return u.inv(tid, "bad_xml")
        body = w[10:-11].strip()
        if not body:
            return u.inv(tid, "bad_xml")
        rc = 0
        vui = 0
        tcnt = 0
        tbad = 0
        md = 0
        i = 0
        while i < len(body):
            while i < len(body) and body[i] == " ":
                i += 1
            if i >= len(body):
                break
            if body[i:i + 6] != "<Desc>":
                return u.inv(tid, "bad_xml")
            j = body.find("</Desc>", i + 6)
            if j == -1:
                return u.inv(tid, "bad_xml")
            seg = body[i + 6:j]
            rc += 1
            p1 = seg.find("<UI>")
            p2 = seg.find("</UI>", p1 + 4) if p1 != -1 else -1
            if p1 != -1 and p2 != -1:
                code = seg[p1 + 4:p2].strip()
                if len(code) == 7 and code[0] == "D" and u.digits(code[1:]):
                    vui += 1
            k = 0
            while True:
                a = seg.find("<TN>", k)
                if a == -1:
                    break
                b = seg.find("</TN>", a + 4)
                if b == -1:
                    return u.inv(tid, "bad_xml")
                val = seg[a + 4:b].strip()
                tcnt += 1
                parts = val.split(".")
                valid = (
                    len(parts) >= 1
                    and len(parts[0]) == 3
                    and parts[0][0].isupper()
                    and u.digits(parts[0][1:])
                    and all(len(x) == 3 and u.digits(x) for x in parts[1:])
                )
                if valid:
                    md = max(md, len(parts))
                else:
                    tbad += 1
                k = b + 5
            i = j + 7
        out = {
            "task_id": tid,
            "status": "valid",
            "records_n": rc,
            "valid_ui_n": vui,
            "trees_n": tcnt,
            "bad_tree_n": tbad,
            "max_depth": md,
            "tree_ok": (vui == rc) and (tcnt >= rc) and (tbad == 0) and (md <= 12),
        }
        return out

    def fn_check_ast_m100(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["ast_rows"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        if len(txt) > 6000:
            return u.inv(tid, "bad_input")
        raw = txt.strip()
        if not raw:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split(";") if r.strip()]
        if len(rows) < 2 or len(rows) > 31:
            return u.inv(tid, "bad_input")
        head = [c.strip() for c in rows[0].split("|")]
        expected = ["isolate", "organism", "drug", "method", "value", "s_break", "sdd_break", "r_break"]
        if head != expected:
            return u.inv(tid, "bad_ast")
        keys = set()
        counts = {"S": 0, "I": 0, "SDD": 0, "R": 0}
        for row in rows[1:]:
            vals = [c.strip() for c in row.split("|")]
            if len(vals) != 8:
                return u.inv(tid, "bad_ast")
            iso, org, drug, method, v0, sb0, sdd0, rb0 = vals
            if len(iso) < 2 or len(iso) > 24:
                return u.inv(tid, "bad_ast")
            for ch in iso:
                if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_" or ch == "-"):
                    return u.inv(tid, "bad_ast")
            for lab in (org, drug):
                if len(lab) < 1 or len(lab) > 40:
                    return u.inv(tid, "bad_ast")
                for ch in lab:
                    if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_" or ch == "-" or ch == "."):
                        return u.inv(tid, "bad_ast")
            if method != "disk" and method != "mic":
                return u.inv(tid, "bad_ast")
            if not (u.digits(v0) and len(v0) <= 6) or not (u.digits(sb0) and len(sb0) <= 6) or not (u.digits(rb0) and len(rb0) <= 6):
                return u.inv(tid, "bad_ast")
            val = int(v0)
            sbreak = int(sb0)
            rbreak = int(rb0)
            sdd = None
            if sdd0 != "-":
                if not (u.digits(sdd0) and len(sdd0) <= 6):
                    return u.inv(tid, "bad_ast")
                sdd = int(sdd0)
            k = iso + "|" + org + "|" + drug
            if k in keys:
                return u.inv(tid, "bad_ast")
            keys.add(k)
            if method == "disk":
                if sdd is not None or val < 6 or val > 60 or sbreak < 10 or sbreak > 50 or rbreak < 6 or rbreak > 45 or rbreak >= sbreak:
                    return u.inv(tid, "bad_ast")
                if val >= sbreak:
                    counts["S"] += 1
                elif val <= rbreak:
                    counts["R"] += 1
                else:
                    counts["I"] += 1
            else:
                if val < 1 or val > 100000 or sbreak < 1 or sbreak > 100000 or rbreak < 1 or rbreak > 100000 or rbreak <= sbreak:
                    return u.inv(tid, "bad_ast")
                if sdd is not None and not (sbreak < sdd < rbreak):
                    return u.inv(tid, "bad_ast")
                if val <= sbreak:
                    counts["S"] += 1
                elif sdd is not None and val <= sdd:
                    counts["SDD"] += 1
                elif val >= rbreak:
                    counts["R"] += 1
                else:
                    counts["I"] += 1
        n = len(rows) - 1
        return {
            "task_id": tid,
            "status": "valid",
            "rows_n": n,
            "s_n": counts["S"],
            "i_n": counts["I"],
            "sdd_n": counts["SDD"],
            "r_n": counts["R"],
            "all_susceptible": counts["S"] == n,
        }

    def fn_check_mqc_ngs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cov_x"], 1, 10000)
        m = u.int_in(d["min_cov"], 1, 5000)
        p = u.int_in(d["dup_bps"], 0, 10000)
        k = u.int_in(d["max_dup"], 0, 10000)
        if any(x is None for x in (c, m, p, k)):
            return u.inv(tid, "bad_input")
        cm = c - m
        ov = p - k if p > k else 0
        return {
            "task_id": tid,
            "status": "valid",
            "cov_margin": cm,
            "dup_over": ov,
            "gate_pass": (cm >= 0) and (ov == 0),
        }

    def fn_check_mzm_prt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["mgf_text"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) > 126:
                return u.inv(tid, "bad_input")
        norm_txt = txt.replace("\r\n", "\n")
        if len(norm_txt) < 10 or len(norm_txt) > 60000:
            return u.inv(tid, "bad_input")
        for ch in norm_txt:
            if ch != "\n" and ch != "\r" and (ord(ch) < 32 or ord(ch) == 127):
                return u.inv(tid, "bad_input")
        if "\r" in norm_txt:
            return u.inv(tid, "bad_input")

        def parse_dec(token):
            t = token.strip()
            if len(t) == 0 or len(t) > 24:
                return None
            dot = t.find(".")
            if dot >= 0:
                if t.find(".", dot + 1) >= 0:
                    return None
                left = t[:dot]
                right = t[dot + 1:]
                if not u.digits(left) or not u.digits(right) or len(left) > 8 or len(right) > 6:
                    return None
            else:
                left, right = t, ""
                if not u.digits(left) or len(left) > 8:
                    return None
            is_zero = int(left) == 0 and (right == "" or int(right) == 0)
            return (int(left), is_zero)

        spectra = []
        cur = None
        seen = None
        for raw_line in norm_txt.split("\n"):
            line = raw_line.strip()
            if not line:
                continue
            if cur is None:
                if line == "BEGIN IONS":
                    if len(spectra) == 100:
                        return u.inv(tid, "bad_mgf")
                    cur = {}
                    seen = set()
                continue
            if line == "END IONS":
                spectra.append(cur)
                cur = None
                seen = None
            elif line == "BEGIN IONS":
                return u.inv(tid, "bad_mgf")
            elif "=" in line:
                lhs, rhs = line.split("=", 1)
                tag = lhs.strip().upper()
                if tag in ("PEPMASS", "CHARGE", "RTINSECONDS"):
                    if tag in seen:
                        return u.inv(tid, "bad_mgf")
                    seen.add(tag)
                    cur[tag] = rhs.strip()
        if cur is not None or not spectra:
            return u.inv(tid, "bad_mgf")
        n_sp = len(spectra)
        ok_mz = 0
        bad_ch = 0
        bad_rt = 0
        zero_rt = 0
        for sp in spectra:
            pm = sp.get("PEPMASS", "").split()
            if len(pm) >= 1:
                parsed = parse_dec(pm[0])
                if parsed is not None and not parsed[1] and parsed[0] <= 100000:
                    ok_mz += 1
            ch_s = sp.get("CHARGE", "")
            if len(ch_s) == 2 and ch_s[0] in "123456789" and (ch_s[1] == "+" or ch_s[1] == "-"):
                pass
            else:
                bad_ch += 1
            rt_s = sp.get("RTINSECONDS")
            if rt_s is None:
                bad_rt += 1
            else:
                parsed = parse_dec(rt_s)
                if parsed is None or parsed[0] > 1000000:
                    bad_rt += 1
                elif parsed[1]:
                    zero_rt += 1
        return {
            "task_id": tid,
            "status": "valid",
            "spectra_n": n_sp,
            "valid_mz_n": ok_mz,
            "bad_charge_n": bad_ch,
            "bad_rt_n": bad_rt,
            "zero_rt_n": zero_rt,
            "valid_bps": u.div_he(ok_mz * 10000, n_sp),
            "meta_ok": ok_mz == n_sp and bad_ch == 0 and bad_rt == 0 and zero_rt == 0,
        }

    def fn_check_naa_v24(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["naaccr_xml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        w = txt.strip()
        if not w.startswith("<NaaccrData") or not w.endswith("</NaaccrData>"):
            return u.inv(tid, "bad_xml")
        g = w.find(">")
        if g == -1:
            return u.inv(tid, "bad_xml")
        v_str = ""
        head = w[:g + 1]
        for pat, q in (("ver='", "'"), ('ver="', '"')):
            a = head.find(pat)
            if a != -1:
                b = head.find(q, a + len(pat))
                if b != -1:
                    v_str = head[a + len(pat):b]
        body = w[g + 1:-13].strip()
        if not body:
            return u.inv(tid, "bad_xml")
        pc = 0
        ic = 0
        errs = 0
        i = 0
        while i < len(body):
            while i < len(body) and body[i] == " ":
                i += 1
            if i >= len(body):
                break
            if body[i:i + 9] != "<Patient>":
                return u.inv(tid, "bad_xml")
            j = body.find("</Patient>", i + 9)
            if j == -1:
                return u.inv(tid, "bad_xml")
            pblk = body[i + 9:j]
            pc += 1
            kv = {}
            k = 0
            while True:
                a = pblk.find("<Item", k)
                if a == -1:
                    break
                e = pblk.find(">", a)
                c = pblk.find("</Item>", e + 1) if e != -1 else -1
                if e == -1 or c == -1:
                    return u.inv(tid, "bad_xml")
                ih = pblk[a:e]
                nm = ""
                for pat, q in (("id='", "'"), ('id="', '"')):
                    p1 = ih.find(pat)
                    if p1 != -1:
                        p2 = ih.find(q, p1 + len(pat))
                        if p2 != -1:
                            nm = ih[p1 + len(pat):p2]
                if not nm:
                    return u.inv(tid, "bad_xml")
                kv[nm] = pblk[e + 1:c].strip()
                ic += 1
                k = c + 7
            if kv.get("sex", "") not in {"1", "2", "3", "4", "5", "6", "9"}:
                errs += 1
            age = kv.get("ageAtDiagnosis", "")
            if len(age) != 3 or not u.digits(age) or (int(age) > 120 and age != "999"):
                errs += 1
            dt = kv.get("dateOfDiagnosis", "")
            if len(dt) != 8 or not u.digits(dt) or u.parse_date(dt[:4] + "-" + dt[4:6] + "-" + dt[6:8]) is None:
                errs += 1
            site = kv.get("primarySite", "")
            if len(site) != 4 or site[0] != "C" or not u.digits(site[1:]) or int(site[1:]) > 809:
                errs += 1
            i = j + 10
        v_ok = v_str == "240"
        out = {
            "task_id": tid,
            "status": "valid",
            "version_ok": v_ok,
            "patients_n": pc,
            "items_n": ic,
            "rng_err": errs,
            "naaccr_ok": v_ok and (errs == 0),
        }
        return out

    CHECK_FNS = {
        "med-mesh-descriptor-tree-parser": fn_check_msh_tr,
        "med-micro-ast-clsi-m100-breakpoint": fn_check_ast_m100,
        "med-multiqc-ngs-acceptance-gate": fn_check_mqc_ngs,
        "med-mzml-mgf-proteomics-meta-lint": fn_check_mzm_prt,
        "med-naaccr-fixed-width-record-lint": fn_check_naa_v24,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sra_sub": "med-ncbi-biosample-sra-meta-lint",
        "rx_d0": "med-ncpdp-d0-claim-segment-parse",
        "ems_v35": "med-nemsis-v35-ems-xml-validator",
        "nwk_tr": "med-newick-nexus-tree-taxa-lint",
        "ngs_pl": "med-ngs-library-pooling-equimolar",
    }

    def fn_check_sra_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["meta_rows"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in txt.strip().split(";") if ln.strip()]
        if len(lines) < 2 or len(lines) > 30:
            return u.inv(tid, "bad_input")
        hdr = [c.strip() for c in lines[0].split("|")]
        need = {"sample_name", "organism", "collection_date", "geo_loc_name"}
        if not need.issubset(hdr) or len(set(hdr)) != len(hdr):
            return u.inv(tid, "bad_meta")
        imap = {h: i for i, h in enumerate(hdr)}
        def is_phi(s):
            if "@" in s:
                return True
            su = s.upper()
            if any(tag in su for tag in ("MRN=", "SSN=", "DOB=")):
                return True
            for w in s.replace(",", " ").split():
                segs = w.split("-")
                if len(segs) == 3 and all(u.digits(x) for x in segs):
                    lens = (len(segs[0]), len(segs[1]), len(segs[2]))
                    if lens in ((3, 2, 4), (3, 3, 4)):
                        return True
            return False
        sok = 0
        ph = 0
        for ln in lines[1:]:
            cs = [c.strip() for c in ln.split("|")]
            if len(cs) != len(hdr):
                return u.inv(tid, "bad_meta")
            if cs[imap["sample_name"]] and cs[imap["organism"]] and cs[imap["geo_loc_name"]] and u.parse_date(cs[imap["collection_date"]]) is not None:
                sok += 1
            ph += sum(1 for c in cs if is_phi(c))
        n = len(lines) - 1
        out = {
            "task_id": tid,
            "status": "valid",
            "samples_n": n,
            "schema_ok_n": sok,
            "phi_hits": ph,
            "submit_ok": (sok == n) and (ph == 0),
        }
        return out

    def fn_check_rx_d0(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["claim_segments"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) > 126:
                return u.inv(tid, "bad_input")
        if len(txt) > 2000:
            return u.inv(tid, "bad_input")
        raw = txt.strip()
        if not raw:
            return u.inv(tid, "bad_input")
        segments = [x.strip() for x in raw.split(";") if x.strip()]
        if len(segments) < 2 or len(segments) > 12:
            return u.inv(tid, "bad_input")
        seg_map = {}
        for seg in segments:
            pieces = [p.strip() for p in seg.split("|")]
            if len(pieces) < 2:
                return u.inv(tid, "bad_segment")
            sid = pieces[0]
            if len(sid) != 2 or not ("A" <= sid[0] <= "Z") or not (("A" <= sid[1] <= "Z") or ("0" <= sid[1] <= "9")):
                return u.inv(tid, "bad_segment")
            if sid in seg_map:
                return u.inv(tid, "bad_segment")
            kv = {}
            for piece in pieces[1:]:
                if len(piece) < 4 or piece[2] != "=":
                    return u.inv(tid, "bad_segment")
                fno = piece[:2]
                val = piece[3:]
                if not u.digits(fno) or val == "" or len(val) > 24:
                    return u.inv(tid, "bad_segment")
                for ch in val:
                    if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "-" or ch == "." or ch == "_"):
                        return u.inv(tid, "bad_segment")
                if fno in kv:
                    return u.inv(tid, "bad_segment")
                kv[fno] = val
            seg_map[sid] = kv
        if "AM" not in seg_map or "GE" not in seg_map:
            return u.inv(tid, "bad_segment")
        am = seg_map["AM"]
        ge = seg_map["GE"]
        for code in ("02", "03", "04", "12", "13", "15"):
            if code not in am:
                return u.inv(tid, "bad_segment")
        for code in ("05", "06", "09"):
            if code not in ge:
                return u.inv(tid, "bad_segment")

        def read_money(s, ceiling):
            if not u.digits(s) or len(s) > 9:
                return None
            n = int(s)
            if n < 0 or n > ceiling:
                return None
            return n

        ingred = read_money(ge["05"], 100000000)
        disp = read_money(ge["06"], 10000000)
        copay = read_money(ge["09"], 100000000)
        if ingred is None or disp is None or copay is None:
            return u.inv(tid, "bad_segment")
        ok = am["02"] == "D0"
        if am["03"] not in ("B1", "B2", "B3"):
            ok = False
        if len(am["04"]) != 6 or not u.digits(am["04"]):
            ok = False
        q = am["12"]
        if not (u.digits(q) and len(q) <= 4 and 1 <= int(q) <= 9999):
            ok = False
        dy = am["13"]
        if not (u.digits(dy) and len(dy) <= 3 and 1 <= int(dy) <= 365):
            ok = False
        un = am["15"]
        if len(un) != 2 or not ("A" <= un[0] <= "Z") or not ("A" <= un[1] <= "Z"):
            ok = False
        gross = ingred + disp
        plan = gross - copay
        if plan < 0:
            plan = 0
        return {
            "task_id": tid,
            "status": "valid",
            "segments_n": len(segments),
            "claim_ok": ok,
            "gross_due": gross,
            "plan_pay": plan,
            "covered": plan > 0,
        }

    def fn_check_ems_v35(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["nemsis_xml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        w = txt.strip()
        if not w.startswith("<EMSDataSet") or not w.endswith("</EMSDataSet>"):
            return u.inv(tid, "bad_xml")
        g = w.find(">")
        if g == -1:
            return u.inv(tid, "bad_xml")
        hd = w[:g + 1]
        ver = ""
        for pat, q in (("ver='", "'"), ('ver="', '"')):
            a = hd.find(pat)
            if a != -1:
                b = hd.find(q, a + len(pat))
                if b != -1:
                    ver = hd[a + len(pat):b]
        body = w[g + 1:-13].strip()
        if not body:
            return u.inv(tid, "bad_xml")
        def ts_min(t):
            if len(t) != 16 or t[10] != "T" or t[13] != ":":
                return None
            d0 = u.parse_date(t[:10])
            h, m = t[11:13], t[14:16]
            if d0 is None or not (u.digits(h) and u.digits(m)):
                return None
            hi, mi = int(h), int(m)
            if hi > 23 or mi > 59:
                return None
            return d0.toordinal() * 1440 + hi * 60 + mi
        rc = 0
        mok = 0
        terr = 0
        mresp = 0
        i = 0
        while i < len(body):
            while i < len(body) and body[i] == " ":
                i += 1
            if i >= len(body):
                break
            if body[i:i + 5] != "<PCR>":
                return u.inv(tid, "bad_xml")
            j = body.find("</PCR>", i + 5)
            if j == -1:
                return u.inv(tid, "bad_xml")
            seg = body[i + 5:j]
            rc += 1
            def val_of(nm):
                o, c = "<" + nm + ">", "</" + nm + ">"
                p1 = seg.find(o)
                if p1 == -1:
                    return ""
                p2 = seg.find(c, p1 + len(o))
                return "" if p2 == -1 else seg[p1 + len(o):p2].strip()
            m3 = ts_min(val_of("eTimes.03"))
            m6 = ts_min(val_of("eTimes.06"))
            m7 = ts_min(val_of("eTimes.07"))
            dp = val_of("eDisp")
            if m3 is not None and m6 is not None and m7 is not None and len(dp) == 7 and u.digits(dp):
                mok += 1
                if m3 <= m6 <= m7:
                    mresp = max(mresp, m6 - m3)
                else:
                    terr += 1
            i = j + 6
        v_ok = ver == "3.5"
        out = {
            "task_id": tid,
            "status": "valid",
            "version_ok": v_ok,
            "runs_n": rc,
            "mand_ok_n": mok,
            "time_err_n": terr,
            "max_resp_min": mresp,
            "valid_xml": v_ok and (mok == rc) and (terr == 0),
        }
        return out

    def fn_check_nwk_tr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tree_raw = d["tree_text"]
        taxa_raw = d["taxa"]
        if type(tree_raw) is not str or type(taxa_raw) is not str:
            return u.inv(tid, "bad_input")
        for ch in tree_raw:
            if ord(ch) > 126:
                return u.inv(tid, "bad_input")
        for ch in taxa_raw:
            if ord(ch) > 126:
                return u.inv(tid, "bad_input")
        norm = tree_raw.replace("\r\n", "\n")
        if len(norm) > 10000 or "\r" in norm or not norm.strip():
            return u.inv(tid, "bad_input")
        for ch in norm:
            if ch != "\n" and (ord(ch) < 32 or ord(ch) == 127):
                return u.inv(tid, "bad_input")
        if len(taxa_raw) > 2000 or "\n" in taxa_raw or "\r" in taxa_raw:
            return u.inv(tid, "bad_input")
        for ch in taxa_raw:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        taxa = [x.strip() for x in taxa_raw.strip().split("|")]
        if len(taxa) < 2 or len(taxa) > 100:
            return u.inv(tid, "bad_taxa")
        for name in taxa:
            if not name or len(name) > 32:
                return u.inv(tid, "bad_taxa")
            for ch in name:
                if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_" or ch == "-" or ch == "."):
                    return u.inv(tid, "bad_taxa")
        if len(set(taxa)) != len(taxa):
            return u.inv(tid, "bad_taxa")

        def drop_comments(t):
            res = []
            k = 0
            while k < len(t):
                if t[k] == "[":
                    end = t.find("]", k + 1)
                    if end < 0:
                        return None
                    k = end + 1
                else:
                    res.append(t[k])
                    k += 1
            return "".join(res)

        stripped = norm.strip()
        fmt = "newick"
        if stripped[:6].upper() == "#NEXUS":
            fmt = "nexus"
            cleaned = drop_comments(stripped[6:])
            if cleaned is None:
                return u.inv(tid, "bad_tree")
            parts = [x.strip() for x in cleaned.split(";") if x.strip()]
            trees = []
            for part in parts:
                if part.upper().startswith("TREE ") and "=" in part:
                    trees.append(part.split("=", 1)[1].strip())
            if len(trees) != 1:
                return u.inv(tid, "bad_tree")
            core = trees[0]
        else:
            if not stripped.endswith(";"):
                return u.inv(tid, "bad_tree")
            cleaned = drop_comments(stripped[:-1])
            if cleaned is None:
                return u.inv(tid, "bad_tree")
            core = cleaned

        idx = 0
        m = len(core)
        failed = False
        leaf_names = []

        def skip():
            nonlocal idx
            while idx < m and core[idx] in " \t\n":
                idx += 1

        def take_lab():
            nonlocal idx
            st = idx
            while idx < m:
                c = core[idx]
                if ("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c == "_" or c == "-" or c == ".":
                    idx += 1
                else:
                    break
            w = core[st:idx]
            if len(w) == 0 or len(w) > 40:
                return None
            return w

        def take_bl():
            nonlocal idx
            if idx < m and core[idx] == ":":
                idx += 1
                st = idx
                while idx < m and core[idx] in "0123456789.+-eE":
                    idx += 1
                w = core[st:idx]
                for c in w:
                    if "0" <= c <= "9":
                        return True
                return False
            return True

        def node(depth):
            nonlocal idx, failed
            skip()
            if failed or idx >= m:
                failed = True
                return
            if core[idx] == "(":
                if depth >= 80:
                    failed = True
                    return
                idx += 1
                kids = 0
                while True:
                    node(depth + 1)
                    if failed:
                        return
                    kids += 1
                    skip()
                    if idx < m and core[idx] == ",":
                        idx += 1
                        continue
                    break
                skip()
                if idx >= m or core[idx] != ")" or kids < 2:
                    failed = True
                    return
                idx += 1
                skip()
                if idx < m and core[idx] not in ",):;":
                    if take_lab() is None:
                        failed = True
                        return
                if not take_bl():
                    failed = True
                    return
            else:
                if core[idx] in "(),:;":
                    failed = True
                    return
                lab = take_lab()
                if lab is None:
                    failed = True
                    return
                leaf_names.append(lab)
                if not take_bl():
                    failed = True
                    return

        node(0)
        skip()
        if failed or idx != m or len(leaf_names) == 0:
            return u.inv(tid, "bad_tree")
        op = core.count("(")
        cp = core.count(")")
        if op < 1 or op != cp:
            return u.inv(tid, "bad_tree")
        nleaf = len(leaf_names)
        ntax = len(taxa)
        bij = len(set(leaf_names)) == nleaf and set(leaf_names) == set(taxa)
        return {
            "task_id": tid,
            "status": "valid",
            "tree_format": fmt,
            "paren_bal": True,
            "leaves_n": nleaf,
            "taxa_n": ntax,
            "taxon_bij": bij,
            "tree_valid": bij,
        }

    def fn_check_ngs_pl(tid, d, u):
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
        c = u.int_in(d["lib_nm"], 1, 10000)
        f = u.int_in(d["tgt_fmol"], 1, 10**6)
        m = u.int_in(d["max_ul"], 1, 1000)
        if any(x is None for x in (c, f, m)):
            return u.inv(tid, "bad_input")
        ul = rhe(10 * f, c)
        return {
            "task_id": tid,
            "status": "valid",
            "vol_ul_x10": ul,
            "fits_ul": not (ul > 10 * m),
            "dil_req": ul - 10 < 0,
        }

    CHECK_FNS = {
        "med-ncbi-biosample-sra-meta-lint": fn_check_sra_sub,
        "med-ncpdp-d0-claim-segment-parse": fn_check_rx_d0,
        "med-nemsis-v35-ems-xml-validator": fn_check_ems_v35,
        "med-newick-nexus-tree-taxa-lint": fn_check_nwk_tr,
        "med-ngs-library-pooling-equimolar": fn_check_ngs_pl,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "CAP/CLIA Proficiency Testing peer summary to SDI & 80% challenge score": "med-lab-clia-pt-sdi-80pct-eval",
  "Coagulation PT seconds + lot ISI + MNPT geometric mean to exact INR calc": "med-lab-coag-inr-isi-mnpt-calc",
  "CLIA reagent/media receipt QC log (sterility, growth, temp, CoA) check": "med-lab-reagent-lot-verification",
  "LIS automated reflex-testing rules (order/result LOINC + threshold) lint": "med-lab-reflex-rule-table-validator",
  "Specimen collection-to-receipt timestamps & temp vs stability limit audit": "med-lab-specimen-stability-reject",
  "CLSI Clinical Laboratory Reagent Water (CLRW) resistivity & CFU/mL log": "med-lab-water-purity-clrw-monitor",
  "Levey-Jennings daily analyzer QC series to Westgard 1_2s/1_3s/2_2s/R_4s/10_x": "med-lab-westgard-multirule-qc",
  "Multi-plate clinical lab LIMS specimen barcode manifest to 96-well layout": "med-lims-accession-barcode-manifest",
  "TCGA/GDC Mutation Annotation Format (MAF) TSV columns & allele VAF audit": "med-maf-somatic-mutation-format",
  "Pharmacovigilance AE MedDRA LLT/PT/HLT/HLGT/SOC 8-digit hierarchy rollup": "med-meddra-8digit-soc-pt-rollup",
  "PubMed XML / NLM MeSH DescriptorUI (Dxxxxxx) & tree-number extractor": "med-mesh-descriptor-tree-parser",
  "Organism MIC / disk-diffusion mm values + CLSI M100 table to S/I/SDD/R": "med-micro-ast-clsi-m100-breakpoint",
  "FastQC/Picard/Samtools MultiQC JSON stats vs clinical NGS pipeline gate": "med-multiqc-ngs-acceptance-gate",
  "Proteomics MGF / mzML spectrum file precursor m/z, charge & RT audit": "med-mzml-mgf-proteomics-meta-lint",
  "NAACCR v24 XML/flat-file cancer registry data-item & range edit check": "med-naaccr-fixed-width-record-lint",
  "NCBI BioSample / SRA / GEO submission TSV to schema & zero-PHI check": "med-ncbi-biosample-sra-meta-lint",
  "NCPDP Telecommunication D.0 pharmacy claim segments to structured JSON": "med-ncpdp-d0-claim-segment-parse",
  "EMS ambulance run-sheet NEMSIS v3.5 XML mandatory element & eTimes lint": "med-nemsis-v35-ems-xml-validator",
  "Newick / NEXUS phylogenetic tree string balanced parens & taxon bijection": "med-newick-nexus-tree-taxa-lint",
  "Indexed NGS library nM concentrations to equimolar pool uL & final nM": "med-ngs-library-pooling-equimolar"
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
