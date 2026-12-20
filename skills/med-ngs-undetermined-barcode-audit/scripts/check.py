#!/usr/bin/env python3
"""Clean-room independent verifier for med-ngs-undetermined-barcode-audit."""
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
  "med-ngs-undetermined-barcode-audit": "med-ngs-undetermined-barcode-audit",
  "med-nursing-nanda-nic-noc-careplan-lint": "med-nursing-nanda-nic-noc-careplan-lint",
  "med-oligo-primer-probe-qc-lint": "med-oligo-primer-probe-qc-lint",
  "med-omop-source-to-concept-map-lint": "med-omop-source-to-concept-map-lint",
  "med-oms-omaha-system-code-audit": "med-oms-omaha-system-code-audit",
  "med-open-mhealth-ieee11073-norm": "med-open-mhealth-ieee11073-norm",
  "med-orcid-researcher-mod11-2-check": "med-orcid-researcher-mod11-2-check",
  "med-patient-merge-audit-trail-check": "med-patient-merge-audit-trail-check",
  "med-patient-portal-minor-proxy-rules": "med-patient-portal-minor-proxy-rules",
  "med-pdb-mmcif-coord-header-lint": "med-pdb-mmcif-coord-header-lint",
  "med-pprl-bloom-filter-hash-lint": "med-pprl-bloom-filter-hash-lint",
  "med-sam-bitwise-flag-metrics-audit": "med-sam-bitwise-flag-metrics-audit",
  "med-sam-cigar-seq-length-parity": "med-sam-cigar-seq-length-parity",
  "med-sdoh-gravity-loinc-zcode-map": "med-sdoh-gravity-loinc-zcode-map",
  "med-singlecell-10x-mtx-barcodes-lint": "med-singlecell-10x-mtx-barcodes-lint",
  "med-trial-site-milestone-invoice-tie": "med-trial-site-milestone-invoice-tie",
  "med-trial-subject-stipend-600-1099": "med-trial-subject-stipend-600-1099",
  "med-ucum-expression-dim-convert": "med-ucum-expression-dim-convert",
  "med-udi-gs1-hibcc-isbt-parser": "med-udi-gs1-hibcc-isbt-parser",
  "med-umls-rrf-mrconso-mrsty-extract": "med-umls-rrf-mrconso-mrsty-extract"
}
REQ_FIELDS = {
  "med-ngs-undetermined-barcode-audit": [
    "tot_reads",
    "undet_r",
    "max_bps"
  ],
  "med-nursing-nanda-nic-noc-careplan-lint": [
    "plans",
    "valid_n",
    "unlinked"
  ],
  "med-oligo-primer-probe-qc-lint": [
    "at_cnt",
    "gc_cnt",
    "max_run"
  ],
  "med-omop-source-to-concept-map-lint": [
    "src_codes",
    "mapped_c",
    "invalid_t"
  ],
  "med-oms-omaha-system-code-audit": [
    "entries",
    "valid_dom",
    "bad_code"
  ],
  "med-open-mhealth-ieee11073-norm": [
    "pkts",
    "schema_ok",
    "bad_ucum"
  ],
  "med-orcid-researcher-mod11-2-check": [
    "orc_base",
    "chk_val"
  ],
  "med-patient-merge-audit-trail-check": [
    "merges",
    "ticket_ok",
    "unmerge_c"
  ],
  "med-patient-portal-minor-proxy-rules": [
    "pat_age",
    "min_age",
    "cons_cnt"
  ],
  "med-pdb-mmcif-coord-header-lint": [
    "atoms",
    "low_occ",
    "high_bfac"
  ],
  "med-pprl-bloom-filter-hash-lint": [
    "bits_tot",
    "bits_set",
    "k_hash"
  ],
  "med-sam-bitwise-flag-metrics-audit": [
    "flag_val",
    "mapq"
  ],
  "med-sam-cigar-seq-length-parity": [
    "seq_len",
    "m_ops",
    "i_ops",
    "s_ops"
  ],
  "med-sdoh-gravity-loinc-zcode-map": [
    "screens",
    "pos_scr",
    "z_coded"
  ],
  "med-singlecell-10x-mtx-barcodes-lint": [
    "mtx_spec",
    "barcodes_tsv",
    "features_tsv"
  ],
  "med-trial-site-milestone-invoice-tie": [
    "visits_ok",
    "rate_v",
    "invoiced_c"
  ],
  "med-trial-subject-stipend-600-1099": [
    "prior_c",
    "curr_c",
    "w9_on_file"
  ],
  "med-ucum-expression-dim-convert": [
    "val_x100",
    "num_fac",
    "den_fac"
  ],
  "med-udi-gs1-hibcc-isbt-parser": [
    "devices",
    "di_ok",
    "pi_ok"
  ],
  "med-umls-rrf-mrconso-mrsty-extract": [
    "cuis",
    "atoms_c",
    "sty_miss"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-ngs-undetermined-barcode-audit": [
    "max_bps",
    "tot_reads",
    "undet_r"
  ],
  "med-nursing-nanda-nic-noc-careplan-lint": [
    "plans",
    "unlinked",
    "valid_n"
  ],
  "med-oligo-primer-probe-qc-lint": [
    "at_cnt",
    "gc_cnt",
    "max_run"
  ],
  "med-omop-source-to-concept-map-lint": [
    "invalid_t",
    "mapped_c",
    "src_codes"
  ],
  "med-oms-omaha-system-code-audit": [
    "bad_code",
    "entries",
    "valid_dom"
  ],
  "med-open-mhealth-ieee11073-norm": [
    "bad_ucum",
    "pkts",
    "schema_ok"
  ],
  "med-orcid-researcher-mod11-2-check": [
    "chk_val",
    "orc_base"
  ],
  "med-patient-merge-audit-trail-check": [
    "merges",
    "ticket_ok",
    "unmerge_c"
  ],
  "med-patient-portal-minor-proxy-rules": [
    "cons_cnt",
    "min_age",
    "pat_age"
  ],
  "med-pdb-mmcif-coord-header-lint": [
    "atoms",
    "high_bfac",
    "low_occ"
  ],
  "med-pprl-bloom-filter-hash-lint": [
    "bits_set",
    "bits_tot",
    "k_hash"
  ],
  "med-sam-bitwise-flag-metrics-audit": [
    "flag_val",
    "mapq"
  ],
  "med-sam-cigar-seq-length-parity": [
    "i_ops",
    "m_ops",
    "s_ops",
    "seq_len"
  ],
  "med-sdoh-gravity-loinc-zcode-map": [
    "pos_scr",
    "screens",
    "z_coded"
  ],
  "med-singlecell-10x-mtx-barcodes-lint": [
    "barcodes_tsv",
    "features_tsv",
    "mtx_spec"
  ],
  "med-trial-site-milestone-invoice-tie": [
    "invoiced_c",
    "rate_v",
    "visits_ok"
  ],
  "med-trial-subject-stipend-600-1099": [
    "curr_c",
    "prior_c",
    "w9_on_file"
  ],
  "med-ucum-expression-dim-convert": [
    "den_fac",
    "num_fac",
    "val_x100"
  ],
  "med-udi-gs1-hibcc-isbt-parser": [
    "devices",
    "di_ok",
    "pi_ok"
  ],
  "med-umls-rrf-mrconso-mrsty-extract": [
    "atoms_c",
    "cuis",
    "sty_miss"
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
        "ngs_und": "med-ngs-undetermined-barcode-audit",
        "nrs_nnn": "med-nursing-nanda-nic-noc-careplan-lint",
        "olg_qc": "med-oligo-primer-probe-qc-lint",
        "omp_map": "med-omop-source-to-concept-map-lint",
        "oms_cod": "med-oms-omaha-system-code-audit",
    }

    def fn_check_ngs_und(tid, d, u):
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
        t = u.int_in(d["tot_reads"], 1, 10**10)
        r = u.int_in(d["undet_r"], 0, 10**10)
        m = u.int_in(d["max_bps"], 1, 5000)
        if any(x is None for x in (t, r, m)) or r > t:
            return u.inv(tid, "bad_input")
        ok_r = t - r
        rate = rhe(10000 * r, t)
        return {
            "task_id": tid,
            "status": "valid",
            "demux_reads": ok_r,
            "undet_bps": rate,
            "demux_ok": not (rate > m),
        }

    def fn_check_nrs_nnn(tid, d, u):
        def he(n, q):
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
        p = u.int_in(d["plans"], 1, 10**5)
        v = u.int_in(d["valid_n"], 0, 10**5)
        k = u.int_in(d["unlinked"], 0, 10**5)
        if any(x is None for x in (p, v, k)) or v > p or k > v:
            return u.inv(tid, "bad_input")
        good = v - k
        rate = he(10000 * good, p)
        return {
            "task_id": tid,
            "status": "valid",
            "linked_p": good,
            "link_bps": rate,
            "plan_clean": p - good == 0,
        }

    def fn_check_olg_qc(tid, d, u):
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
        a = u.int_in(d["at_cnt"], 1, 100)
        g = u.int_in(d["gc_cnt"], 1, 100)
        r = u.int_in(d["max_run"], 1, 20)
        if any(x is None for x in (a, g, r)):
            return u.inv(tid, "bad_input")
        tot = g + a
        melt = 4 * g + 2 * a
        pct = rhe(10000 * g, tot)
        ok = (not (pct < 4000 or pct > 6000)) and (not (r > 4))
        return {
            "task_id": tid,
            "status": "valid",
            "tm_c": melt,
            "gc_bps": pct,
            "primer_ok": ok,
        }

    def fn_check_omp_map(tid, d, u):
        def he(n, q):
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
        s = u.int_in(d["src_codes"], 1, 10**6)
        m = u.int_in(d["mapped_c"], 0, 10**6)
        i = u.int_in(d["invalid_t"], 0, 10**6)
        if any(v is None for v in (s, m, i)) or m > s or i > m:
            return u.inv(tid, "bad_input")
        good = m - i
        rate = he(10000 * good, s)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_map": good,
            "cov_bps": rate,
            "etl_ok": s - good == 0,
        }

    def fn_check_oms_cod(tid, d, u):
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
        n = u.int_in(d["entries"], 1, 10**5)
        v = u.int_in(d["valid_dom"], 0, 10**5)
        b = u.int_in(d["bad_code"], 0, 10**5)
        if any(x is None for x in (n, v, b)) or v > n or b > n:
            return u.inv(tid, "bad_input")
        miss_d = n - v
        rate = rhe(10000 * v, n)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_dom": miss_d,
            "dom_bps": rate,
            "omaha_ok": (miss_d + b) == 0,
        }

    CHECK_FNS = {
        "med-ngs-undetermined-barcode-audit": fn_check_ngs_und,
        "med-nursing-nanda-nic-noc-careplan-lint": fn_check_nrs_nnn,
        "med-oligo-primer-probe-qc-lint": fn_check_olg_qc,
        "med-omop-source-to-concept-map-lint": fn_check_omp_map,
        "med-oms-omaha-system-code-audit": fn_check_oms_cod,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "omh_dev": "med-open-mhealth-ieee11073-norm",
        "orc_chk": "med-orcid-researcher-mod11-2-check",
        "mrn_mrg": "med-patient-merge-audit-trail-check",
        "prx_age": "med-patient-portal-minor-proxy-rules",
        "pdb_crd": "med-pdb-mmcif-coord-header-lint",
    }

    def fn_check_omh_dev(tid, d, u):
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
        n = u.int_in(d["pkts"], 1, 10**7)
        s = u.int_in(d["schema_ok"], 0, 10**7)
        b = u.int_in(d["bad_ucum"], 0, 10**7)
        if any(x is None for x in (n, s, b)) or s > n or b > n:
            return u.inv(tid, "bad_input")
        err = n - s
        rate = rhe(10000 * s, n)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_schema": err,
            "schema_bps": rate,
            "norm_ok": (err + b) == 0,
        }

    def fn_check_orc_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["orc_base"], 10000, 999999999999999)
        c = u.int_in(d["chk_val"], 0, 10)
        if any(v is None for v in (b, c)):
            return u.inv(tid, "bad_input")
        digs = []
        n = b
        while n > 0:
            digs.append(n % 10)
            n //= 10
        acc = 0
        for dg in reversed(digs):
            acc = (acc + dg) * 2
        chk = (12 - (acc % 11)) % 11
        return {
            "task_id": tid,
            "status": "valid",
            "exp_chk": chk,
            "valid_orcid": c == chk,
        }

    def fn_check_mrn_mrg(tid, d, u):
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
        m = u.int_in(d["merges"], 1, 10**6)
        t = u.int_in(d["ticket_ok"], 0, 10**6)
        r = u.int_in(d["unmerge_c"], 0, 10**6)
        if any(x is None for x in (m, t, r)) or t > m or r > m:
            return u.inv(tid, "bad_input")
        miss_t = m - t
        rate = he(10000 * t, m)
        return {
            "task_id": tid,
            "status": "valid",
            "unticketed": miss_t,
            "ticket_bps": rate,
            "audit_ok": miss_t <= 0,
        }

    def fn_check_prx_age(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["pat_age"], 0, 120)
        m = u.int_in(d["min_age"], 12, 21)
        c = u.int_in(d["cons_cnt"], 0, 10)
        if any(v is None for v in (a, m, c)):
            return u.inv(tid, "bad_input")
        minor = a - m < 0
        teen = minor and (not (a < 13))
        ok = (not teen) or (c > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "is_minor": minor,
            "needs_cons": teen,
            "proxy_ok": ok,
        }

    def fn_check_pdb_crd(tid, d, u):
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
        n = u.int_in(d["atoms"], 1, 10**7)
        l = u.int_in(d["low_occ"], 0, 10**7)
        h = u.int_in(d["high_bfac"], 0, 10**7)
        if any(x is None for x in (n, l, h)) or l > n or h > n:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * l, n)
        return {
            "task_id": tid,
            "status": "valid",
            "low_occ_bps": rate,
            "high_bfac": h,
            "struct_ok": (l + h) == 0,
        }

    CHECK_FNS = {
        "med-open-mhealth-ieee11073-norm": fn_check_omh_dev,
        "med-orcid-researcher-mod11-2-check": fn_check_orc_chk,
        "med-patient-merge-audit-trail-check": fn_check_mrn_mrg,
        "med-patient-portal-minor-proxy-rules": fn_check_prx_age,
        "med-pdb-mmcif-coord-header-lint": fn_check_pdb_crd,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pprl_bf": "med-pprl-bloom-filter-hash-lint",
        "sam_flg": "med-sam-bitwise-flag-metrics-audit",
        "sam_cgr": "med-sam-cigar-seq-length-parity",
        "sdh_map": "med-sdoh-gravity-loinc-zcode-map",
        "sc_mtx": "med-singlecell-10x-mtx-barcodes-lint",
    }

    def fn_check_pprl_bf(tid, d, u):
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
        t = u.int_in(d["bits_tot"], 64, 65536)
        s = u.int_in(d["bits_set"], 0, 65536)
        k = u.int_in(d["k_hash"], 1, 64)
        if any(x is None for x in (t, s, k)) or s > t:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * s, t)
        clr = t - s
        ok = not (rate < 2000 or rate > 8000)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": rate,
            "zero_bits": clr,
            "balanced": ok,
        }

    def fn_check_sam_flg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flag_val"], 0, 4095)
        q = u.int_in(d["mapq"], 0, 255)
        if any(v is None for v in (f, q)):
            return u.inv(tid, "bad_input")
        u_bit = bool((f // 4) % 2)
        d_bit = bool((f // 1024) % 2)
        p_bit = bool((f // 2) % 2)
        good = (not u_bit) and (not d_bit) and p_bit and (not (q < 20))
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped": u_bit,
            "is_dup": d_bit,
            "primary_ok": good,
        }

    def fn_check_sam_cgr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["seq_len"], 1, 10**6)
        m = u.int_in(d["m_ops"], 0, 10**6)
        i = u.int_in(d["i_ops"], 0, 10**6)
        s = u.int_in(d["s_ops"], 0, 10**6)
        if any(x is None for x in (l, m, i, s)):
            return u.inv(tid, "bad_input")
        qlen = s + i + m
        gap = qlen - l
        return {
            "task_id": tid,
            "status": "valid",
            "cigar_qlen": qlen,
            "diff_len": gap,
            "parity_ok": gap == 0,
        }

    def fn_check_sdh_map(tid, d, u):
        def he(n, q):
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
        s = u.int_in(d["screens"], 1, 10**6)
        p = u.int_in(d["pos_scr"], 1, 10**6)
        z = u.int_in(d["z_coded"], 0, 10**6)
        if any(v is None for v in (s, p, z)) or p > s or z > p:
            return u.inv(tid, "bad_input")
        gap = p - z
        rate = he(10000 * z, p)
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded": gap,
            "z_bps": rate,
            "full_map": gap <= 0,
        }

    def fn_check_sc_mtx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        def _clean(val):
            if type(val) is not str or not val.isascii() or "\n" in val or "\r" in val:
                return None
            st = val.strip()
            if len(st) < 1 or len(st) > 2000:
                return None
            for ch in st:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return st
        m_txt = _clean(d["mtx_spec"])
        b_txt = _clean(d["barcodes_tsv"])
        f_txt = _clean(d["features_tsv"])
        if m_txt is None or b_txt is None or f_txt is None:
            return u.inv(tid, "bad_input")
        bc_list = []
        for raw_b in b_txt.split("|"):
            tok = raw_b.strip()
            if not tok:
                return u.inv(tid, "bad_input")
            if "-" in tok:
                idx = tok.find("-")
                dna, lane = tok[:idx], tok[idx + 1:]
                if not dna or not u.digits(lane):
                    return u.inv(tid, "bad_input")
            else:
                dna = tok
            if any(ch not in "ACGTN" for ch in dna):
                return u.inv(tid, "bad_input")
            bc_list.append(tok)
        ft_ids = []
        for raw_f in f_txt.split("|"):
            rec = raw_f.strip()
            if not rec:
                return u.inv(tid, "bad_input")
            pair = rec.split(",")
            if len(pair) != 2:
                return u.inv(tid, "bad_input")
            gid, sym = pair[0].strip(), pair[1].strip()
            if not gid or not sym or any(c.isspace() for c in gid) or any(c.isspace() for c in sym):
                return u.inv(tid, "bad_input")
            ft_ids.append(gid)
        segs = [x.strip() for x in m_txt.split(";")]
        if len(segs) < 3 or segs[0] != "%%MatrixMarket matrix coordinate integer general":
            return u.inv(tid, "bad_input")
        hdr = segs[1].split()
        if len(hdr) != 3 or not (u.digits(hdr[0]) and u.digits(hdr[1]) and u.digits(hdr[2])):
            return u.inv(tid, "bad_input")
        df, db, dn = int(hdr[0]), int(hdr[1]), int(hdr[2])
        if df < 1 or df > 10**6 or db < 1 or db > 10**6 or dn < 1 or dn > 10**9:
            return u.inv(tid, "bad_input")
        umi_sum = 0
        bad_idx = 0
        cnt = 0
        for seg in segs[2:]:
            tri = seg.split()
            if len(tri) != 3 or not (u.digits(tri[0]) and u.digits(tri[1]) and u.digits(tri[2])):
                return u.inv(tid, "bad_input")
            rr, cc, vv = int(tri[0]), int(tri[1]), int(tri[2])
            if vv < 1 or vv > 10**9 or rr > 10**7 or cc > 10**7:
                return u.inv(tid, "bad_input")
            cnt += 1
            umi_sum += vv
            if rr < 1 or rr > len(ft_ids) or cc < 1 or cc > len(bc_list):
                bad_idx += 1
        dims_match = (df == len(ft_ids)) and (db == len(bc_list)) and (dn == cnt)
        uniq_ok = (len(set(bc_list)) == len(bc_list)) and (len(set(ft_ids)) == len(ft_ids))
        return {
            "task_id": tid,
            "status": "valid",
            "bc_cnt": len(bc_list),
            "feat_cnt": len(ft_ids),
            "nnz_obs": cnt,
            "total_umi": umi_sum,
            "oob_entries": bad_idx,
            "dim_ok": dims_match,
            "lint_ok": dims_match and uniq_ok and (bad_idx == 0),
        }

    CHECK_FNS = {
        "med-pprl-bloom-filter-hash-lint": fn_check_pprl_bf,
        "med-sam-bitwise-flag-metrics-audit": fn_check_sam_flg,
        "med-sam-cigar-seq-length-parity": fn_check_sam_cgr,
        "med-sdoh-gravity-loinc-zcode-map": fn_check_sdh_map,
        "med-singlecell-10x-mtx-barcodes-lint": fn_check_sc_mtx,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "cta_inv": "med-trial-site-milestone-invoice-tie",
        "stp_1099": "med-trial-subject-stipend-600-1099",
        "ucm_cnv": "med-ucum-expression-dim-convert",
        "udi_prs": "med-udi-gs1-hibcc-isbt-parser",
        "uml_rrf": "med-umls-rrf-mrconso-mrsty-extract",
    }

    def fn_check_cta_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["visits_ok"], 1, 10**5)
        r = u.int_in(d["rate_v"], 1, 10**9)
        i = u.int_in(d["invoiced_c"], 0, 10**12)
        if any(x is None for x in (v, r, i)):
            return u.inv(tid, "bad_input")
        calc = r * v
        gap = i - calc
        return {
            "task_id": tid,
            "status": "valid",
            "exp_pay": calc,
            "var_cents": gap,
            "tied": i == calc,
        }

    def fn_check_stp_1099(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prior_c"], 0, 10**8)
        c = u.int_in(d["curr_c"], 1, 10**8)
        w = u.int_in(d["w9_on_file"], 0, 1)
        if any(v is None for v in (p, c, w)):
            return u.inv(tid, "bad_input")
        tot = c + p
        hit = not (tot < 60000)
        blk = hit and (w == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "ytd_cents": tot,
            "req_1099": hit,
            "hold_pay": blk,
        }

    def fn_check_ucm_cnv(tid, d, u):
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
        v = u.int_in(d["val_x100"], 1, 10**9)
        n = u.int_in(d["num_fac"], 1, 10**6)
        q = u.int_in(d["den_fac"], 1, 10**6)
        if any(x is None for x in (v, n, q)):
            return u.inv(tid, "bad_input")
        res = rhe(n * v, q)
        return {
            "task_id": tid,
            "status": "valid",
            "conv_x100": res,
            "scaled_up": n - q > 0,
        }

    def fn_check_udi_prs(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["devices"], 1, 10**6)
        a = u.int_in(d["di_ok"], 0, 10**6)
        b = u.int_in(d["pi_ok"], 0, 10**6)
        if any(v is None for v in (n, a, b)) or a > n or b > n:
            return u.inv(tid, "bad_input")
        ok_d = a if a < b else b
        rate = he(10000 * ok_d, n)
        return {
            "task_id": tid,
            "status": "valid",
            "full_udi": ok_d,
            "udi_bps": rate,
            "all_valid": ok_d == n,
        }

    def fn_check_uml_rrf(tid, d, u):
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
        c = u.int_in(d["cuis"], 1, 10**7)
        a = u.int_in(d["atoms_c"], 1, 10**8)
        m = u.int_in(d["sty_miss"], 0, 10**7)
        if any(x is None for x in (c, a, m)) or m > c:
            return u.inv(tid, "bad_input")
        ok_c = c - m
        per = rhe(10 * a, c)
        return {
            "task_id": tid,
            "status": "valid",
            "typed_cuis": ok_c,
            "atoms_per_x10": per,
            "graph_ok": m <= 0,
        }

    CHECK_FNS = {
        "med-trial-site-milestone-invoice-tie": fn_check_cta_inv,
        "med-trial-subject-stipend-600-1099": fn_check_stp_1099,
        "med-ucum-expression-dim-convert": fn_check_ucm_cnv,
        "med-udi-gs1-hibcc-isbt-parser": fn_check_udi_prs,
        "med-umls-rrf-mrconso-mrsty-extract": fn_check_uml_rrf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Demultiplexing Undetermined_R1 index histogram vs expected SampleSheet": "med-ngs-undetermined-barcode-audit",
  "Coded nursing care-plan export to NANDA-I / NIC / NOC code syntax & link": "med-nursing-nanda-nic-noc-careplan-lint",
  "PCR primer/probe order sheet to GC%, Tm nearest-neighbor & homopolymer QA": "med-oligo-primer-probe-qc-lint",
  "OMOP SOURCE_TO_CONCEPT_MAP ETL table coverage & target validity check": "med-omop-source-to-concept-map-lint",
  "Home-health / community nursing Omaha System export to 4-domain code audit": "med-oms-omaha-system-code-audit",
  "Open mHealth / IEEE 11073 health device telemetry JSON to schema & UCUM": "med-open-mhealth-ieee11073-norm",
  "Clinical study author/PI 16-digit ORCID ID ISO 7064 Mod 11-2 check-digit": "med-orcid-researcher-mod11-2-check",
  "HIM duplicate-MRN merge/unmerge ticket log vs EHR master index audit": "med-patient-merge-audit-trail-check",
  "Patient portal proxy-access roster vs state minor-consent age cutoff matrix": "med-patient-portal-minor-proxy-rules",
  "PDB / mmCIF macromolecular coordinate file chain, occupancy & B-factor QA": "med-pdb-mmcif-coord-header-lint",
  "Privacy-Preserving Record Linkage (PPRL) salted Bloom-filter token audit": "med-pprl-bloom-filter-hash-lint",
  "SAM/flagstat alignment flags (0x1..0x800) to mapped, dup & pair breakdown": "med-sam-bitwise-flag-metrics-audit",
  "SAM alignment records & @HD/@SQ/@RG/@PG header to CIGAR length parity": "med-sam-cigar-seq-length-parity",
  "SDOH screening responses (PRAPARE/AHC-HRSN) to Gravity LOINC + Z55-Z65 map": "med-sdoh-gravity-loinc-zcode-map",
  "Single-cell 10x MatrixMarket (.mtx + barcodes.tsv + features.tsv) check": "med-singlecell-10x-mtx-barcodes-lint",
  "Clinical trial verified CRF visit log vs site CTA milestone payout invoice": "med-trial-site-milestone-invoice-tie",
  "Research participant reimbursement log to calendar-year $600 W-9 alert": "med-trial-subject-stipend-600-1099",
  "UCUM unit expression parser, SI dimensional check & exact scalar convert": "med-ucum-expression-dim-convert",
  "Medical device UDI barcode (GS1 GTIN-14 / HIBCC / ISBT-128) DI+PI parser": "med-udi-gs1-hibcc-isbt-parser",
  "UMLS pipe-delimited MRCONSO.RRF + MRSTY.RRF CUI/SAB/STY subgraph builder": "med-umls-rrf-mrconso-mrsty-extract"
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
