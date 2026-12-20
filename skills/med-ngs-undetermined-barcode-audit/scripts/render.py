#!/usr/bin/env python3
"""Deterministic renderer for med-ngs-undetermined-barcode-audit."""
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

    def fn_render_ngs_und(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["tot_reads"], 1, 10**10)
        ur = u.int_in(d["undet_r"], 0, 10**10)
        mb = u.int_in(d["max_bps"], 1, 5000)
        if None in (tr, ur, mb) or ur > tr:
            return u.inv(tid, "bad_input")
        ub = u.div_he(ur * 10000, tr)
        return {
            "task_id": tid,
            "status": "valid",
            "demux_reads": tr - ur,
            "undet_bps": ub,
            "demux_ok": ub <= mb,
        }

    def fn_render_nrs_nnn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["plans"], 1, 10**5)
        vn = u.int_in(d["valid_n"], 0, 10**5)
        ul = u.int_in(d["unlinked"], 0, 10**5)
        if None in (pl, vn, ul) or vn > pl or ul > vn:
            return u.inv(tid, "bad_input")
        ok_p = vn - ul
        return {
            "task_id": tid,
            "status": "valid",
            "linked_p": ok_p,
            "link_bps": u.div_he(ok_p * 10000, pl),
            "plan_clean": ok_p == pl,
        }

    def fn_render_olg_qc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["at_cnt"], 1, 100)
        gc = u.int_in(d["gc_cnt"], 1, 100)
        mr = u.int_in(d["max_run"], 1, 20)
        if None in (at, gc, mr):
            return u.inv(tid, "bad_input")
        ln = at + gc
        tm = 2 * at + 4 * gc
        gb = u.div_he(gc * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "tm_c": tm,
            "gc_bps": gb,
            "primer_ok": 4000 <= gb <= 6000 and mr <= 4,
        }

    def fn_render_omp_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["src_codes"], 1, 10**6)
        mc = u.int_in(d["mapped_c"], 0, 10**6)
        it = u.int_in(d["invalid_t"], 0, 10**6)
        if None in (sc, mc, it) or mc > sc or it > mc:
            return u.inv(tid, "bad_input")
        ok_m = mc - it
        return {
            "task_id": tid,
            "status": "valid",
            "valid_map": ok_m,
            "cov_bps": u.div_he(ok_m * 10000, sc),
            "etl_ok": it == 0 and mc == sc,
        }

    def fn_render_oms_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 10**5)
        vd = u.int_in(d["valid_dom"], 0, 10**5)
        bc = u.int_in(d["bad_code"], 0, 10**5)
        if None in (en, vd, bc) or vd > en or bc > en:
            return u.inv(tid, "bad_input")
        vb = u.div_he(vd * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_dom": en - vd,
            "dom_bps": vb,
            "omaha_ok": vd == en and bc == 0,
        }

    RENDER_FNS = {
        "med-ngs-undetermined-barcode-audit": fn_render_ngs_und,
        "med-nursing-nanda-nic-noc-careplan-lint": fn_render_nrs_nnn,
        "med-oligo-primer-probe-qc-lint": fn_render_olg_qc,
        "med-omop-source-to-concept-map-lint": fn_render_omp_map,
        "med-oms-omaha-system-code-audit": fn_render_oms_cod,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "omh_dev": "med-open-mhealth-ieee11073-norm",
        "orc_chk": "med-orcid-researcher-mod11-2-check",
        "mrn_mrg": "med-patient-merge-audit-trail-check",
        "prx_age": "med-patient-portal-minor-proxy-rules",
        "pdb_crd": "med-pdb-mmcif-coord-header-lint",
    }

    def fn_render_omh_dev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkts"], 1, 10**7)
        so = u.int_in(d["schema_ok"], 0, 10**7)
        bu = u.int_in(d["bad_ucum"], 0, 10**7)
        if None in (pk, so, bu) or so > pk or bu > pk:
            return u.inv(tid, "bad_input")
        sb = u.div_he(so * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_schema": pk - so,
            "schema_bps": sb,
            "norm_ok": so == pk and bu == 0,
        }

    def fn_render_orc_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ob = u.int_in(d["orc_base"], 10000, 999999999999999)
        cv = u.int_in(d["chk_val"], 0, 10)
        if None in (ob, cv):
            return u.inv(tid, "bad_input")
        tot = 0
        for ch in str(ob):
            tot = (tot + int(ch)) * 2
        rem = tot % 11
        exp = (12 - rem) % 11
        return {
            "task_id": tid,
            "status": "valid",
            "exp_chk": exp,
            "valid_orcid": exp == cv,
        }

    def fn_render_mrn_mrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mg = u.int_in(d["merges"], 1, 10**6)
        tk = u.int_in(d["ticket_ok"], 0, 10**6)
        um = u.int_in(d["unmerge_c"], 0, 10**6)
        if None in (mg, tk, um) or tk > mg or um > mg:
            return u.inv(tid, "bad_input")
        tb = u.div_he(tk * 10000, mg)
        return {
            "task_id": tid,
            "status": "valid",
            "unticketed": mg - tk,
            "ticket_bps": tb,
            "audit_ok": tk == mg,
        }

    def fn_render_prx_age(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pa = u.int_in(d["pat_age"], 0, 120)
        ma = u.int_in(d["min_age"], 12, 21)
        cc = u.int_in(d["cons_cnt"], 0, 10)
        if None in (pa, ma, cc):
            return u.inv(tid, "bad_input")
        mn = pa < ma
        nc = 13 <= pa < ma
        return {
            "task_id": tid,
            "status": "valid",
            "is_minor": mn,
            "needs_cons": nc,
            "proxy_ok": not nc or cc >= 1,
        }

    def fn_render_pdb_crd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["atoms"], 1, 10**7)
        lo = u.int_in(d["low_occ"], 0, 10**7)
        hb = u.int_in(d["high_bfac"], 0, 10**7)
        if None in (at, lo, hb) or lo > at or hb > at:
            return u.inv(tid, "bad_input")
        lb = u.div_he(lo * 10000, at)
        return {
            "task_id": tid,
            "status": "valid",
            "low_occ_bps": lb,
            "high_bfac": hb,
            "struct_ok": lo == 0 and hb == 0,
        }

    RENDER_FNS = {
        "med-open-mhealth-ieee11073-norm": fn_render_omh_dev,
        "med-orcid-researcher-mod11-2-check": fn_render_orc_chk,
        "med-patient-merge-audit-trail-check": fn_render_mrn_mrg,
        "med-patient-portal-minor-proxy-rules": fn_render_prx_age,
        "med-pdb-mmcif-coord-header-lint": fn_render_pdb_crd,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pprl_bf": "med-pprl-bloom-filter-hash-lint",
        "sam_flg": "med-sam-bitwise-flag-metrics-audit",
        "sam_cgr": "med-sam-cigar-seq-length-parity",
        "sdh_map": "med-sdoh-gravity-loinc-zcode-map",
        "sc_mtx": "med-singlecell-10x-mtx-barcodes-lint",
    }

    def fn_render_pprl_bf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["bits_tot"], 64, 65536)
        bs = u.int_in(d["bits_set"], 0, 65536)
        kh = u.int_in(d["k_hash"], 1, 64)
        if None in (bt, bs, kh) or bs > bt:
            return u.inv(tid, "bad_input")
        fb = u.div_he(bs * 10000, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": fb,
            "zero_bits": bt - bs,
            "balanced": 2000 <= fb <= 8000,
        }

    def fn_render_sam_flg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["flag_val"], 0, 4095)
        mq = u.int_in(d["mapq"], 0, 255)
        if None in (fl, mq):
            return u.inv(tid, "bad_input")
        un = (fl & 4) != 0
        dp = (fl & 1024) != 0
        pr = (fl & 2) != 0
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped": un,
            "is_dup": dp,
            "primary_ok": not un and not dp and mq >= 20 and pr,
        }

    def fn_render_sam_cgr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["seq_len"], 1, 10**6)
        mo = u.int_in(d["m_ops"], 0, 10**6)
        io = u.int_in(d["i_ops"], 0, 10**6)
        so = u.int_in(d["s_ops"], 0, 10**6)
        if None in (sl, mo, io, so):
            return u.inv(tid, "bad_input")
        cg = mo + io + so
        return {
            "task_id": tid,
            "status": "valid",
            "cigar_qlen": cg,
            "diff_len": cg - sl,
            "parity_ok": cg == sl,
        }

    def fn_render_sdh_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["screens"], 1, 10**6)
        ps = u.int_in(d["pos_scr"], 1, 10**6)
        zc = u.int_in(d["z_coded"], 0, 10**6)
        if None in (sc, ps, zc) or ps > sc or zc > ps:
            return u.inv(tid, "bad_input")
        zb = u.div_he(zc * 10000, ps)
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded": ps - zc,
            "z_bps": zb,
            "full_map": zc == ps,
        }

    def fn_render_sc_mtx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        def _ok_line(v):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return None
            s = v.strip()
            if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return None
            return s
        ms = _ok_line(d["mtx_spec"])
        bs = _ok_line(d["barcodes_tsv"])
        fs = _ok_line(d["features_tsv"])
        if None in (ms, bs, fs):
            return u.inv(tid, "bad_input")
        bcs = [x.strip() for x in bs.split("|")]
        if not bcs or any(not x for x in bcs):
            return u.inv(tid, "bad_input")
        for bc in bcs:
            seq, sep, suf = bc.partition("-")
            if not seq or any(c not in "ACGTN" for c in seq):
                return u.inv(tid, "bad_input")
            if sep and not u.digits(suf):
                return u.inv(tid, "bad_input")
        fts = [x.strip() for x in fs.split("|")]
        f_ids = []
        if not fts or any(not x for x in fts):
            return u.inv(tid, "bad_input")
        for ft in fts:
            cols = ft.split(",")
            if len(cols) != 2 or not cols[0].strip() or not cols[1].strip():
                return u.inv(tid, "bad_input")
            if any(c.isspace() for c in cols[0].strip()) or any(c.isspace() for c in cols[1].strip()):
                return u.inv(tid, "bad_input")
            f_ids.append(cols[0].strip())
        parts = [p.strip() for p in ms.split(";")]
        if len(parts) < 3 or parts[0] != "%%MatrixMarket matrix coordinate integer general":
            return u.inv(tid, "bad_input")
        dims = parts[1].split()
        if len(dims) != 3 or not all(u.digits(x) for x in dims):
            return u.inv(tid, "bad_input")
        n_feat, n_bc, dec_nnz = int(dims[0]), int(dims[1]), int(dims[2])
        if not (1 <= n_feat <= 10**6 and 1 <= n_bc <= 10**6 and 1 <= dec_nnz <= 10**9):
            return u.inv(tid, "bad_input")
        trips = []
        tot_umi = 0
        oob = 0
        for row_s in parts[2:]:
            toks = row_s.split()
            if len(toks) != 3 or not all(u.digits(x) for x in toks):
                return u.inv(tid, "bad_input")
            r_i, c_i, val = int(toks[0]), int(toks[1]), int(toks[2])
            if val < 1 or val > 10**9 or r_i > 10**7 or c_i > 10**7:
                return u.inv(tid, "bad_input")
            trips.append((r_i, c_i, val))
            tot_umi += val
            if r_i < 1 or r_i > len(f_ids) or c_i < 1 or c_i > len(bcs):
                oob += 1
        dup_bc = len(bcs) - len(set(bcs))
        dup_ft = len(f_ids) - len(set(f_ids))
        dim_ok = (n_feat == len(f_ids)) and (n_bc == len(bcs)) and (dec_nnz == len(trips))
        return {
            "task_id": tid,
            "status": "valid",
            "bc_cnt": len(bcs),
            "feat_cnt": len(f_ids),
            "nnz_obs": len(trips),
            "total_umi": tot_umi,
            "oob_entries": oob,
            "dim_ok": dim_ok,
            "lint_ok": dim_ok and oob == 0 and dup_bc == 0 and dup_ft == 0,
        }

    RENDER_FNS = {
        "med-pprl-bloom-filter-hash-lint": fn_render_pprl_bf,
        "med-sam-bitwise-flag-metrics-audit": fn_render_sam_flg,
        "med-sam-cigar-seq-length-parity": fn_render_sam_cgr,
        "med-sdoh-gravity-loinc-zcode-map": fn_render_sdh_map,
        "med-singlecell-10x-mtx-barcodes-lint": fn_render_sc_mtx,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "cta_inv": "med-trial-site-milestone-invoice-tie",
        "stp_1099": "med-trial-subject-stipend-600-1099",
        "ucm_cnv": "med-ucum-expression-dim-convert",
        "udi_prs": "med-udi-gs1-hibcc-isbt-parser",
        "uml_rrf": "med-umls-rrf-mrconso-mrsty-extract",
    }

    def fn_render_cta_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vo = u.int_in(d["visits_ok"], 1, 10**5)
        rv = u.int_in(d["rate_v"], 1, 10**9)
        ic = u.int_in(d["invoiced_c"], 0, 10**12)
        if None in (vo, rv, ic):
            return u.inv(tid, "bad_input")
        exp = vo * rv
        df = ic - exp
        return {
            "task_id": tid,
            "status": "valid",
            "exp_pay": exp,
            "var_cents": df,
            "tied": df == 0,
        }

    def fn_render_stp_1099(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prior_c"], 0, 10**8)
        cr = u.int_in(d["curr_c"], 1, 10**8)
        w9 = u.int_in(d["w9_on_file"], 0, 1)
        if None in (pr, cr, w9):
            return u.inv(tid, "bad_input")
        ytd = pr + cr
        need_w9 = ytd >= 60000
        return {
            "task_id": tid,
            "status": "valid",
            "ytd_cents": ytd,
            "req_1099": need_w9,
            "hold_pay": need_w9 and w9 == 0,
        }

    def fn_render_ucm_cnv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["val_x100"], 1, 10**9)
        nf = u.int_in(d["num_fac"], 1, 10**6)
        df = u.int_in(d["den_fac"], 1, 10**6)
        if None in (vl, nf, df):
            return u.inv(tid, "bad_input")
        out = u.div_he(vl * nf, df)
        return {
            "task_id": tid,
            "status": "valid",
            "conv_x100": out,
            "scaled_up": nf > df,
        }

    def fn_render_udi_prs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dv = u.int_in(d["devices"], 1, 10**6)
        di = u.int_in(d["di_ok"], 0, 10**6)
        pi = u.int_in(d["pi_ok"], 0, 10**6)
        if None in (dv, di, pi) or di > dv or pi > dv:
            return u.inv(tid, "bad_input")
        full = min(di, pi)
        return {
            "task_id": tid,
            "status": "valid",
            "full_udi": full,
            "udi_bps": u.div_he(full * 10000, dv),
            "all_valid": di == dv and pi == dv,
        }

    def fn_render_uml_rrf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cu = u.int_in(d["cuis"], 1, 10**7)
        at = u.int_in(d["atoms_c"], 1, 10**8)
        sm = u.int_in(d["sty_miss"], 0, 10**7)
        if None in (cu, at, sm) or sm > cu:
            return u.inv(tid, "bad_input")
        ap = u.div_he(at * 10, cu)
        return {
            "task_id": tid,
            "status": "valid",
            "typed_cuis": cu - sm,
            "atoms_per_x10": ap,
            "graph_ok": sm == 0,
        }

    RENDER_FNS = {
        "med-trial-site-milestone-invoice-tie": fn_render_cta_inv,
        "med-trial-subject-stipend-600-1099": fn_render_stp_1099,
        "med-ucum-expression-dim-convert": fn_render_ucm_cnv,
        "med-udi-gs1-hibcc-isbt-parser": fn_render_udi_prs,
        "med-umls-rrf-mrconso-mrsty-extract": fn_render_uml_rrf,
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
