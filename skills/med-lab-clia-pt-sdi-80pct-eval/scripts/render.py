#!/usr/bin/env python3
"""Deterministic renderer for med-lab-clia-pt-sdi-80pct-eval."""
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

    def fn_render_clia_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lv = u.int_in(d["lab_v"], 1, 10**6)
        pv = u.int_in(d["peer_v"], 1, 10**6)
        sd = u.int_in(d["peer_sd"], 1, 10**5)
        pc = u.int_in(d["pass_cnt"], 0, 100)
        tc = u.int_in(d["tot_cnt"], 1, 100)
        if None in (lv, pv, sd, pc, tc) or pc > tc:
            return u.inv(tid, "bad_input")
        sdi = u.div_he((lv - pv) * 100, sd)
        pb = u.div_he(pc * 10000, tc)
        return {
            "task_id": tid,
            "status": "valid",
            "sdi_x100": sdi,
            "score_bps": pb,
            "clia_pass": pb >= 8000 and abs(sdi) <= 200,
        }

    def fn_render_coag_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pt_x10"], 50, 1500)
        mn = u.int_in(d["mnpt_x10"], 80, 200)
        is_ = u.int_in(d["isi_x100"], 80, 250)
        if None in (pt, mn, is_):
            return u.inv(tid, "bad_input")
        from decimal import Decimal, ROUND_HALF_EVEN
        rat = u.div_he(pt * 100, mn)
        inr_d = (Decimal(pt) / Decimal(mn)) ** (Decimal(is_) / Decimal(100))
        est = int((inr_d * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
        return {
            "task_id": tid,
            "status": "valid",
            "ratio_x100": rat,
            "inr_est_x100": est,
            "crit_high": est >= 500,
        }

    def fn_render_rgt_lot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lots"], 1, 10**4)
        co = u.int_in(d["coa_ok"], 0, 10**4)
        to = u.int_in(d["temp_ok"], 0, 10**4)
        qo = u.int_in(d["qc_ok"], 0, 10**4)
        if None in (lt, co, to, qo) or co > lt or to > lt or qo > lt:
            return u.inv(tid, "bad_input")
        rel = min(co, to, qo)
        return {
            "task_id": tid,
            "status": "valid",
            "rel_lots": rel,
            "rel_bps": u.div_he(rel * 10000, lt),
            "all_verified": rel == lt,
        }

    def fn_render_rflx_tb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rl = u.int_in(d["rules"], 1, 10**5)
        vl = u.int_in(d["valid_ln"], 0, 10**5)
        dp = u.int_in(d["dup_rules"], 0, 10**5)
        if None in (rl, vl, dp) or vl > rl or dp > rl:
            return u.inv(tid, "bad_input")
        vb = u.div_he(vl * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_loinc": rl - vl,
            "valid_bps": vb,
            "table_ok": vl == rl and dp == 0,
        }

    def fn_render_spc_stb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["age_min"], 0, 10**5)
        mm = u.int_in(d["max_min"], 1, 10**5)
        tc = u.int_in(d["temp_c"], -80, 60)
        mc = u.int_in(d["max_c"], -80, 60)
        if None in (am, mm, tc, mc):
            return u.inv(tid, "bad_input")
        ov_m = max(0, am - mm)
        ov_c = max(0, tc - mc)
        return {
            "task_id": tid,
            "status": "valid",
            "over_min": ov_m,
            "over_c": ov_c,
            "reject": ov_m > 0 or ov_c > 0,
        }

    RENDER_FNS = {
        "med-lab-clia-pt-sdi-80pct-eval": fn_render_clia_pt,
        "med-lab-coag-inr-isi-mnpt-calc": fn_render_coag_pt,
        "med-lab-reagent-lot-verification": fn_render_rgt_lot,
        "med-lab-reflex-rule-table-validator": fn_render_rflx_tb,
        "med-lab-specimen-stability-reject": fn_render_spc_stb,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "h2o_clrw": "med-lab-water-purity-clrw-monitor",
        "wst_qc": "med-lab-westgard-multirule-qc",
        "lms_plt": "med-lims-accession-barcode-manifest",
        "maf_vaf": "med-maf-somatic-mutation-format",
        "mdr_soc": "med-meddra-8digit-soc-pt-rollup",
    }

    def fn_render_h2o_clrw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["res_x10"], 1, 250)
        cf = u.int_in(d["cfu_ml"], 0, 10**5)
        tc = u.int_in(d["toc_ppb"], 0, 10**5)
        if None in (rs, cf, tc):
            return u.inv(tid, "bad_input")
        r_ok = rs >= 100
        c_ok = cf <= 10
        t_ok = tc <= 500
        return {
            "task_id": tid,
            "status": "valid",
            "res_ok": r_ok,
            "cfu_ok": c_ok,
            "clrw_pass": r_ok and c_ok and t_ok,
        }

    def fn_render_wst_qc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        z1 = u.int_in(d["z1_x10"], -100, 100)
        z2 = u.int_in(d["z2_x10"], -100, 100)
        if None in (z1, z2):
            return u.inv(tid, "bad_input")
        r13 = abs(z1) >= 30 or abs(z2) >= 30
        r22 = (z1 >= 20 and z2 >= 20) or (z1 <= -20 and z2 <= -20)
        r4s = abs(z1 - z2) >= 40
        return {
            "task_id": tid,
            "status": "valid",
            "rule_13s": r13,
            "rule_22s": r22,
            "rule_r4s": r4s,
            "reject_run": r13 or r22 or r4s,
        }

    def fn_render_lms_plt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["manifest"]
        if type(raw) is not str or not raw.isascii():
            return u.inv(tid, "bad_input")
        if len(raw) > 4000 or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in s.split(";") if x.strip()]
        if not (2 <= len(rows) <= 201):
            return u.inv(tid, "bad_input")
        hdr = [c.strip() for c in rows[0].split("|")]
        if tuple(hdr) != ("barcode", "specimen", "control"):
            return u.inv(tid, "bad_manifest")
        allowed_specs = {"WB", "SER", "PLA", "URI", "TIS", "CSF", "STL", "BAL"}
        seen = set()
        samples = 0
        controls = 0
        for r in rows[1:]:
            cols = [c.strip() for c in r.split("|")]
            if len(cols) != 3:
                return u.inv(tid, "bad_manifest")
            bc, spec, ctrl = cols
            if not (4 <= len(bc) <= 24) or bc[0] == "-" or bc[-1] == "-":
                return u.inv(tid, "bad_manifest")
            if not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "-_" for c in bc):
                return u.inv(tid, "bad_manifest")
            if bc in seen:
                return u.inv(tid, "bad_manifest")
            seen.add(bc)
            if spec not in allowed_specs:
                return u.inv(tid, "bad_manifest")
            if ctrl == "Y":
                controls += 1
            elif ctrl == "N":
                samples += 1
            else:
                return u.inv(tid, "bad_manifest")
        if samples < 1 or samples + controls > 384:
            return u.inv(tid, "bad_manifest")
        total = samples + controls
        plates = (total + 95) // 96
        empty = plates * 96 - total
        return {
            "task_id": tid,
            "status": "valid",
            "samples_n": samples,
            "controls_n": controls,
            "plates_req": plates,
            "empty_wells": empty,
            "layout_ok": controls <= 2 * plates,
        }

    def fn_render_maf_vaf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["maf_rows"]
        mv = u.int_in(d["min_vaf_bps"], 1, 10000)
        if mv is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (2 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        hdr = [c.strip() for c in rows[0].split("|")]
        req_cols = ("Hugo_Symbol", "Chromosome", "Start_Position", "Variant_Classification", "t_depth", "t_alt_count")
        if any(rc not in hdr for rc in req_cols) or len(set(hdr)) != len(hdr):
            return u.inv(tid, "bad_maf")
        idx = {name: i for i, name in enumerate(hdr)}
        pass_n = 0
        fail_n = 0
        min_vaf = None
        for r in rows[1:]:
            cols = [c.strip() for c in r.split("|")]
            if len(cols) != len(hdr):
                return u.inv(tid, "bad_maf")
            sym = cols[idx["Hugo_Symbol"]]
            ch = cols[idx["Chromosome"]]
            pos_s = cols[idx["Start_Position"]]
            vcls = cols[idx["Variant_Classification"]]
            dep_s = cols[idx["t_depth"]]
            alt_s = cols[idx["t_alt_count"]]
            if not sym or not ch.startswith("chr") or not vcls or not (u.digits(pos_s) and u.digits(dep_s) and u.digits(alt_s)):
                return u.inv(tid, "bad_maf")
            pos_v, dep, alt = int(pos_s), int(dep_s), int(alt_s)
            if pos_v < 1 or dep < 1 or alt > dep:
                return u.inv(tid, "bad_maf")
            vaf = u.div_he(alt * 10000, dep)
            min_vaf = vaf if min_vaf is None or vaf < min_vaf else min_vaf
            if vaf >= mv:
                pass_n += 1
            else:
                fail_n += 1
        res = {
            "task_id": tid,
            "status": "valid",
            "variants_n": len(rows) - 1,
            "pass_vaf_n": pass_n,
            "fail_vaf_n": fail_n,
            "min_vaf_bps": min_vaf,
            "all_pass": fail_n == 0,
        }
        return res

    def fn_render_mdr_soc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ae = u.int_in(d["ae_cnt"], 1, 10**6)
        mp = u.int_in(d["mapped_pt"], 0, 10**6)
        un = u.int_in(d["unmapped"], 0, 10**6)
        if None in (ae, mp, un) or mp + un != ae:
            return u.inv(tid, "bad_input")
        mb = u.div_he(mp * 10000, ae)
        return {
            "task_id": tid,
            "status": "valid",
            "map_bps": mb,
            "unmapped": un,
            "complete": un == 0,
        }

    RENDER_FNS = {
        "med-lab-water-purity-clrw-monitor": fn_render_h2o_clrw,
        "med-lab-westgard-multirule-qc": fn_render_wst_qc,
        "med-lims-accession-barcode-manifest": fn_render_lms_plt,
        "med-maf-somatic-mutation-format": fn_render_maf_vaf,
        "med-meddra-8digit-soc-pt-rollup": fn_render_mdr_soc,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "msh_tr": "med-mesh-descriptor-tree-parser",
        "ast_m100": "med-micro-ast-clsi-m100-breakpoint",
        "mqc_ngs": "med-multiqc-ngs-acceptance-gate",
        "mzm_prt": "med-mzml-mgf-proteomics-meta-lint",
        "naa_v24": "med-naaccr-fixed-width-record-lint",
    }

    def fn_render_msh_tr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["mesh_xml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (s.startswith("<MeshList>") and s.endswith("</MeshList>")):
            return u.inv(tid, "bad_xml")
        inner = s[10:-11].strip()
        if not inner:
            return u.inv(tid, "bad_xml")
        recs = 0
        valid_ui = 0
        trees_n = 0
        bad_tree = 0
        max_d = 0
        pos = 0
        while pos < len(inner):
            while pos < len(inner) and inner[pos] == " ":
                pos += 1
            if pos >= len(inner):
                break
            if not inner.startswith("<Desc>", pos):
                return u.inv(tid, "bad_xml")
            end = inner.find("</Desc>", pos + 6)
            if end == -1:
                return u.inv(tid, "bad_xml")
            blk = inner[pos + 6:end]
            recs += 1
            u1 = blk.find("<UI>")
            u2 = blk.find("</UI>", u1 + 4) if u1 != -1 else -1
            if u1 != -1 and u2 != -1:
                ui = blk[u1 + 4:u2].strip()
                if len(ui) == 7 and ui[0] == "D" and u.digits(ui[1:]):
                    valid_ui += 1
            tpos = 0
            while True:
                t1 = blk.find("<TN>", tpos)
                if t1 == -1:
                    break
                t2 = blk.find("</TN>", t1 + 4)
                if t2 == -1:
                    return u.inv(tid, "bad_xml")
                tn = blk[t1 + 4:t2].strip()
                trees_n += 1
                segs = tn.split(".")
                ok_tn = (
                    len(segs) >= 1
                    and len(segs[0]) == 3
                    and "A" <= segs[0][0] <= "Z"
                    and u.digits(segs[0][1:])
                    and all(len(sg) == 3 and u.digits(sg) for sg in segs[1:])
                )
                if ok_tn:
                    if len(segs) > max_d:
                        max_d = len(segs)
                else:
                    bad_tree += 1
                tpos = t2 + 5
            pos = end + 7
        res = {
            "task_id": tid,
            "status": "valid",
            "records_n": recs,
            "valid_ui_n": valid_ui,
            "trees_n": trees_n,
            "bad_tree_n": bad_tree,
            "max_depth": max_d,
            "tree_ok": valid_ui == recs and trees_n >= recs and bad_tree == 0 and max_d <= 12,
        }
        return res

    def fn_render_ast_m100(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["ast_rows"]
        if type(raw) is not str or not raw.isascii():
            return u.inv(tid, "bad_input")
        if len(raw) > 6000 or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in s.split(";") if x.strip()]
        if not (2 <= len(rows) <= 31):
            return u.inv(tid, "bad_input")
        hdr = [c.strip() for c in rows[0].split("|")]
        if tuple(hdr) != ("isolate", "organism", "drug", "method", "value", "s_break", "sdd_break", "r_break"):
            return u.inv(tid, "bad_ast")
        seen_keys = set()
        s_n = i_n = sdd_n = r_n = 0
        for r in rows[1:]:
            cols = [c.strip() for c in r.split("|")]
            if len(cols) != 8:
                return u.inv(tid, "bad_ast")
            iso, org, drug, method, v_s, sb_s, sdd_s, rb_s = cols
            if not (2 <= len(iso) <= 24) or any(not (("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-") for c in iso):
                return u.inv(tid, "bad_ast")
            for lab in (org, drug):
                if not (1 <= len(lab) <= 40) or any(not (("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-.") for c in lab):
                    return u.inv(tid, "bad_ast")
            if method not in ("disk", "mic"):
                return u.inv(tid, "bad_ast")
            if not (u.digits(v_s) and len(v_s) <= 6 and u.digits(sb_s) and len(sb_s) <= 6 and u.digits(rb_s) and len(rb_s) <= 6):
                return u.inv(tid, "bad_ast")
            val, sb, rb = int(v_s), int(sb_s), int(rb_s)
            sdd = None
            if sdd_s != "-":
                if not (u.digits(sdd_s) and len(sdd_s) <= 6):
                    return u.inv(tid, "bad_ast")
                sdd = int(sdd_s)
            key = iso + "|" + org + "|" + drug
            if key in seen_keys:
                return u.inv(tid, "bad_ast")
            seen_keys.add(key)
            if method == "disk":
                if sdd is not None or not (6 <= val <= 60) or not (10 <= sb <= 50) or not (6 <= rb <= 45) or rb >= sb:
                    return u.inv(tid, "bad_ast")
                if val >= sb:
                    s_n += 1
                elif val <= rb:
                    r_n += 1
                else:
                    i_n += 1
            else:
                if not (1 <= val <= 100000) or not (1 <= sb <= 100000) or not (1 <= rb <= 100000) or rb <= sb:
                    return u.inv(tid, "bad_ast")
                if sdd is not None and not (sb < sdd < rb):
                    return u.inv(tid, "bad_ast")
                if val <= sb:
                    s_n += 1
                elif sdd is not None and val <= sdd:
                    sdd_n += 1
                elif val >= rb:
                    r_n += 1
                else:
                    i_n += 1
        rows_n = len(rows) - 1
        return {
            "task_id": tid,
            "status": "valid",
            "rows_n": rows_n,
            "s_n": s_n,
            "i_n": i_n,
            "sdd_n": sdd_n,
            "r_n": r_n,
            "all_susceptible": s_n == rows_n,
        }

    def fn_render_mqc_ngs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cx = u.int_in(d["cov_x"], 1, 10000)
        mc = u.int_in(d["min_cov"], 1, 5000)
        db = u.int_in(d["dup_bps"], 0, 10000)
        md = u.int_in(d["max_dup"], 0, 10000)
        if None in (cx, mc, db, md):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "cov_margin": cx - mc,
            "dup_over": max(0, db - md),
            "gate_pass": cx >= mc and db <= md,
        }

    def fn_render_mzm_prt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["mgf_text"]
        if type(raw) is not str or not raw.isascii():
            return u.inv(tid, "bad_input")
        norm = raw.replace("\r\n", "\n")
        if len(norm) > 60000 or len(norm) < 10:
            return u.inv(tid, "bad_input")
        if "\r" in norm or any(ord(c) != 10 and (ord(c) < 32 or ord(c) == 127) for c in norm):
            return u.inv(tid, "bad_input")

        def dec_info(txt):
            t = txt.strip()
            if not t or len(t) > 24:
                return None
            if "." in t:
                parts = t.split(".")
                if len(parts) != 2:
                    return None
                a, b = parts
                if not (u.digits(a) and len(a) <= 8 and u.digits(b) and len(b) <= 6):
                    return None
            else:
                a, b = t, ""
                if not (u.digits(a) and len(a) <= 8):
                    return None
            zero = int(a) == 0 and (not b or int(b) == 0)
            return int(a), zero

        blocks = []
        cur = None
        tags = None
        for line in norm.split("\n"):
            ln = line.strip()
            if not ln:
                continue
            if cur is None:
                if ln == "BEGIN IONS":
                    if len(blocks) >= 100:
                        return u.inv(tid, "bad_mgf")
                    cur = {}
                    tags = set()
                continue
            if ln == "END IONS":
                blocks.append(cur)
                cur = None
                tags = None
                continue
            if ln == "BEGIN IONS":
                return u.inv(tid, "bad_mgf")
            if "=" in ln:
                k, v = ln.split("=", 1)
                ku = k.strip().upper()
                if ku in ("PEPMASS", "CHARGE", "RTINSECONDS"):
                    if ku in tags:
                        return u.inv(tid, "bad_mgf")
                    tags.add(ku)
                    cur[ku] = v.strip()
        if cur is not None or not blocks:
            return u.inv(tid, "bad_mgf")
        spectra_n = len(blocks)
        valid_mz = 0
        bad_charge = 0
        bad_rt = 0
        zero_rt = 0
        for blk in blocks:
            pm = blk.get("PEPMASS", "").split()
            if pm:
                di = dec_info(pm[0])
                if di is not None and not di[1] and di[0] <= 100000:
                    valid_mz += 1
            ch = blk.get("CHARGE", "")
            if len(ch) >= 2 and len(ch) <= 3 and ch[-1] in ("+", "-"):
                body = ch[:-1]
                if len(body) == 1 and u.digits(body) and 1 <= int(body) <= 9:
                    pass
                else:
                    bad_charge += 1
            else:
                bad_charge += 1
            rt_s = blk.get("RTINSECONDS")
            if rt_s is None:
                bad_rt += 1
            else:
                di = dec_info(rt_s)
                if di is None or di[0] > 1000000:
                    bad_rt += 1
                elif di[1]:
                    zero_rt += 1
        valid_bps = u.div_he(valid_mz * 10000, spectra_n)
        return {
            "task_id": tid,
            "status": "valid",
            "spectra_n": spectra_n,
            "valid_mz_n": valid_mz,
            "bad_charge_n": bad_charge,
            "bad_rt_n": bad_rt,
            "zero_rt_n": zero_rt,
            "valid_bps": valid_bps,
            "meta_ok": valid_mz == spectra_n and bad_charge == 0 and bad_rt == 0 and zero_rt == 0,
        }

    def fn_render_naa_v24(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["naaccr_xml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (s.startswith("<NaaccrData") and s.endswith("</NaaccrData>")):
            return u.inv(tid, "bad_xml")
        gt = s.find(">")
        if gt == -1:
            return u.inv(tid, "bad_xml")
        hdr = s[:gt + 1]
        ver = ""
        for pat, q in (("ver='", "'"), ('ver="', '"')):
            p = hdr.find(pat)
            if p != -1:
                e = hdr.find(q, p + len(pat))
                if e != -1:
                    ver = hdr[p + len(pat):e]
        inner = s[gt + 1:-13].strip()
        if not inner:
            return u.inv(tid, "bad_xml")
        pats = 0
        items_n = 0
        rng_err = 0
        pos = 0
        while pos < len(inner):
            while pos < len(inner) and inner[pos] == " ":
                pos += 1
            if pos >= len(inner):
                break
            if not inner.startswith("<Patient>", pos):
                return u.inv(tid, "bad_xml")
            end = inner.find("</Patient>", pos + 9)
            if end == -1:
                return u.inv(tid, "bad_xml")
            blk = inner[pos + 9:end]
            pats += 1
            ip = 0
            seen = {}
            while True:
                st = blk.find("<Item", ip)
                if st == -1:
                    break
                og = blk.find(">", st)
                cl = blk.find("</Item>", og + 1) if og != -1 else -1
                if og == -1 or cl == -1:
                    return u.inv(tid, "bad_xml")
                tag_h = blk[st:og]
                key = ""
                for pat, q in (("id='", "'"), ('id="', '"')):
                    kp = tag_h.find(pat)
                    if kp != -1:
                        ke = tag_h.find(q, kp + len(pat))
                        if ke != -1:
                            key = tag_h[kp + len(pat):ke]
                if not key:
                    return u.inv(tid, "bad_xml")
                seen[key] = blk[og + 1:cl].strip()
                items_n += 1
                ip = cl + 7
            sx = seen.get("sex", "")
            if sx not in ("1", "2", "3", "4", "5", "6", "9"):
                rng_err += 1
            ag = seen.get("ageAtDiagnosis", "")
            if not (len(ag) == 3 and u.digits(ag) and (int(ag) <= 120 or ag == "999")):
                rng_err += 1
            dd = seen.get("dateOfDiagnosis", "")
            if not (len(dd) == 8 and u.digits(dd) and u.parse_date(f"{dd[:4]}-{dd[4:6]}-{dd[6:8]}") is not None):
                rng_err += 1
            ps = seen.get("primarySite", "")
            if not (len(ps) == 4 and ps[0] == "C" and u.digits(ps[1:]) and int(ps[1:]) <= 809):
                rng_err += 1
            pos = end + 10
        res = {
            "task_id": tid,
            "status": "valid",
            "version_ok": ver == "240",
            "patients_n": pats,
            "items_n": items_n,
            "rng_err": rng_err,
            "naaccr_ok": ver == "240" and rng_err == 0,
        }
        return res

    RENDER_FNS = {
        "med-mesh-descriptor-tree-parser": fn_render_msh_tr,
        "med-micro-ast-clsi-m100-breakpoint": fn_render_ast_m100,
        "med-multiqc-ngs-acceptance-gate": fn_render_mqc_ngs,
        "med-mzml-mgf-proteomics-meta-lint": fn_render_mzm_prt,
        "med-naaccr-fixed-width-record-lint": fn_render_naa_v24,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sra_sub": "med-ncbi-biosample-sra-meta-lint",
        "rx_d0": "med-ncpdp-d0-claim-segment-parse",
        "ems_v35": "med-nemsis-v35-ems-xml-validator",
        "nwk_tr": "med-newick-nexus-tree-taxa-lint",
        "ngs_pl": "med-ngs-library-pooling-equimolar",
    }

    def fn_render_sra_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["meta_rows"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (2 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        hdr = [c.strip() for c in rows[0].split("|")]
        req_c = ("sample_name", "organism", "collection_date", "geo_loc_name")
        if any(rc not in hdr for rc in req_c) or len(set(hdr)) != len(hdr):
            return u.inv(tid, "bad_meta")
        idx = {h: i for i, h in enumerate(hdr)}
        def has_phi(cell):
            if "@" in cell:
                return True
            up = cell.upper()
            if "MRN=" in up or "SSN=" in up or "DOB=" in up:
                return True
            for tok in cell.replace(",", " ").split():
                ps = tok.split("-")
                if len(ps) == 3 and len(ps[0]) == 3 and len(ps[1]) == 2 and len(ps[2]) == 4 and all(u.digits(x) for x in ps):
                    return True
                if len(ps) == 3 and len(ps[0]) == 3 and len(ps[1]) == 3 and len(ps[2]) == 4 and all(u.digits(x) for x in ps):
                    return True
            return False
        schema_ok = 0
        phi_hits = 0
        for r in rows[1:]:
            cols = [c.strip() for c in r.split("|")]
            if len(cols) != len(hdr):
                return u.inv(tid, "bad_meta")
            sn = cols[idx["sample_name"]]
            org = cols[idx["organism"]]
            cd = cols[idx["collection_date"]]
            geo = cols[idx["geo_loc_name"]]
            if sn and org and geo and u.parse_date(cd) is not None:
                schema_ok += 1
            for c in cols:
                if has_phi(c):
                    phi_hits += 1
        sm = len(rows) - 1
        res = {
            "task_id": tid,
            "status": "valid",
            "samples_n": sm,
            "schema_ok_n": schema_ok,
            "phi_hits": phi_hits,
            "submit_ok": schema_ok == sm and phi_hits == 0,
        }
        return res

    def fn_render_rx_d0(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["claim_segments"]
        if type(raw) is not str or not raw.isascii():
            return u.inv(tid, "bad_input")
        if len(raw) > 2000 or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s:
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in s.split(";") if x.strip()]
        if not (2 <= len(segs) <= 12):
            return u.inv(tid, "bad_input")
        parsed = {}
        for seg in segs:
            parts = [p.strip() for p in seg.split("|")]
            if len(parts) < 2:
                return u.inv(tid, "bad_segment")
            sid = parts[0]
            if len(sid) != 2 or not ("A" <= sid[0] <= "Z") or not (("A" <= sid[1] <= "Z") or ("0" <= sid[1] <= "9")):
                return u.inv(tid, "bad_segment")
            if sid in parsed:
                return u.inv(tid, "bad_segment")
            fields = {}
            for item in parts[1:]:
                if len(item) < 4 or item[2] != "=":
                    return u.inv(tid, "bad_segment")
                code, val = item[:2], item[3:]
                if not u.digits(code) or not val or len(val) > 24:
                    return u.inv(tid, "bad_segment")
                if any(not (("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "-._") for c in val):
                    return u.inv(tid, "bad_segment")
                if code in fields:
                    return u.inv(tid, "bad_segment")
                fields[code] = val
            parsed[sid] = fields
        if "AM" not in parsed or "GE" not in parsed:
            return u.inv(tid, "bad_segment")
        am = parsed["AM"]
        ge = parsed["GE"]
        for req in ("02", "03", "04", "12", "13", "15"):
            if req not in am:
                return u.inv(tid, "bad_segment")
        for req in ("05", "06", "09"):
            if req not in ge:
                return u.inv(tid, "bad_segment")

        def amt(txt, hi):
            if not u.digits(txt) or len(txt) > 9:
                return None
            v = int(txt)
            return v if 0 <= v <= hi else None

        ig = amt(ge["05"], 100000000)
        df = amt(ge["06"], 10000000)
        cp = amt(ge["09"], 100000000)
        if ig is None or df is None or cp is None:
            return u.inv(tid, "bad_segment")
        version_ok = am["02"] == "D0"
        txn_ok = am["03"] in ("B1", "B2", "B3")
        bin_v = am["04"]
        bin_ok = len(bin_v) == 6 and u.digits(bin_v)
        qty_s = am["12"]
        qty_ok = u.digits(qty_s) and len(qty_s) <= 4 and 1 <= int(qty_s) <= 9999
        day_s = am["13"]
        day_ok = u.digits(day_s) and len(day_s) <= 3 and 1 <= int(day_s) <= 365
        unit = am["15"]
        unit_ok = len(unit) == 2 and all("A" <= c <= "Z" for c in unit)
        claim_ok = version_ok and txn_ok and bin_ok and qty_ok and day_ok and unit_ok
        gross = ig + df
        plan = max(0, gross - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "segments_n": len(segs),
            "claim_ok": claim_ok,
            "gross_due": gross,
            "plan_pay": plan,
            "covered": plan > 0,
        }

    def fn_render_ems_v35(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["nemsis_xml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (s.startswith("<EMSDataSet") and s.endswith("</EMSDataSet>")):
            return u.inv(tid, "bad_xml")
        gt = s.find(">")
        if gt == -1:
            return u.inv(tid, "bad_xml")
        hdr = s[:gt + 1]
        ver = ""
        for pat, q in (("ver='", "'"), ('ver="', '"')):
            p = hdr.find(pat)
            if p != -1:
                e = hdr.find(q, p + len(pat))
                if e != -1:
                    ver = hdr[p + len(pat):e]
        inner = s[gt + 1:-13].strip()
        if not inner:
            return u.inv(tid, "bad_xml")
        def parse_ts(ts):
            if len(ts) != 16 or ts[10] != "T" or ts[13] != ":":
                return None
            dt = u.parse_date(ts[:10])
            hh, mm = ts[11:13], ts[14:16]
            if dt is None or not (u.digits(hh) and u.digits(mm)):
                return None
            h, m = int(hh), int(mm)
            if not (0 <= h <= 23 and 0 <= m <= 59):
                return None
            return dt.toordinal() * 1440 + h * 60 + m
        runs = 0
        mand_ok = 0
        time_err = 0
        max_resp = 0
        pos = 0
        while pos < len(inner):
            while pos < len(inner) and inner[pos] == " ":
                pos += 1
            if pos >= len(inner):
                break
            if not inner.startswith("<PCR>", pos):
                return u.inv(tid, "bad_xml")
            end = inner.find("</PCR>", pos + 5)
            if end == -1:
                return u.inv(tid, "bad_xml")
            blk = inner[pos + 5:end]
            runs += 1
            def grab(tag):
                op, cl = f"<{tag}>", f"</{tag}>"
                a = blk.find(op)
                if a == -1:
                    return ""
                b = blk.find(cl, a + len(op))
                return "" if b == -1 else blk[a + len(op):b].strip()
            t03 = parse_ts(grab("eTimes.03"))
            t06 = parse_ts(grab("eTimes.06"))
            t07 = parse_ts(grab("eTimes.07"))
            disp = grab("eDisp")
            if None not in (t03, t06, t07) and len(disp) == 7 and u.digits(disp):
                mand_ok += 1
                if t03 <= t06 <= t07:
                    resp = t06 - t03
                    if resp > max_resp:
                        max_resp = resp
                else:
                    time_err += 1
            pos = end + 6
        res = {
            "task_id": tid,
            "status": "valid",
            "version_ok": ver == "3.5",
            "runs_n": runs,
            "mand_ok_n": mand_ok,
            "time_err_n": time_err,
            "max_resp_min": max_resp,
            "valid_xml": ver == "3.5" and mand_ok == runs and time_err == 0,
        }
        return res

    def fn_render_nwk_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["tree_text"]
        taxa_raw = d["taxa"]
        if type(raw) is not str or not raw.isascii() or type(taxa_raw) is not str or not taxa_raw.isascii():
            return u.inv(tid, "bad_input")
        norm = raw.replace("\r\n", "\n")
        if len(norm) > 10000 or "\r" in norm or not norm.strip():
            return u.inv(tid, "bad_input")
        if any(ord(c) != 10 and (ord(c) < 32 or ord(c) == 127) for c in norm):
            return u.inv(tid, "bad_input")
        if len(taxa_raw) > 2000 or "\n" in taxa_raw or "\r" in taxa_raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in taxa_raw):
            return u.inv(tid, "bad_input")
        taxa_tokens = [x.strip() for x in taxa_raw.strip().split("|")]
        if not (2 <= len(taxa_tokens) <= 100) or any(not t for t in taxa_tokens):
            return u.inv(tid, "bad_taxa")
        for tname in taxa_tokens:
            if len(tname) > 32 or any(not (("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-.") for c in tname):
                return u.inv(tid, "bad_taxa")
        if len(set(taxa_tokens)) != len(taxa_tokens):
            return u.inv(tid, "bad_taxa")

        def strip_comments(txt):
            out = []
            i = 0
            while i < len(txt):
                if txt[i] == "[":
                    j = txt.find("]", i + 1)
                    if j == -1:
                        return None
                    i = j + 1
                else:
                    out.append(txt[i])
                    i += 1
            return "".join(out)

        t0 = norm.strip()
        fmt = "newick"
        if t0[:6].upper() == "#NEXUS":
            fmt = "nexus"
            clean = strip_comments(t0[6:])
            if clean is None:
                return u.inv(tid, "bad_tree")
            stmts = [x.strip() for x in clean.split(";") if x.strip()]
            found = 0
            tree_core = None
            for st in stmts:
                if st.upper().startswith("TREE ") and "=" in st:
                    found += 1
                    if tree_core is None:
                        tree_core = st.split("=", 1)[1].strip()
            if found != 1 or tree_core is None:
                return u.inv(tid, "bad_tree")
            core = tree_core
        else:
            if not t0.endswith(";"):
                return u.inv(tid, "bad_tree")
            clean = strip_comments(t0[:-1])
            if clean is None:
                return u.inv(tid, "bad_tree")
            core = clean
        text = core
        n = len(text)
        pos = 0
        err = False
        leaves = []

        def skip_ws():
            nonlocal pos
            while pos < n and text[pos] in " \t\n":
                pos += 1

        def label_char(c):
            return ("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-."

        def parse_label():
            nonlocal pos
            start = pos
            while pos < n and label_char(text[pos]):
                pos += 1
            lab = text[start:pos]
            if not lab or len(lab) > 40:
                return None
            return lab

        def parse_len():
            nonlocal pos
            if pos < n and text[pos] == ":":
                pos += 1
                start = pos
                while pos < n and text[pos] in "0123456789.+-eE":
                    pos += 1
                seg = text[start:pos]
                if not seg or not any("0" <= c <= "9" for c in seg):
                    return False
            return True

        def parse_subtree(depth):
            nonlocal pos, err
            skip_ws()
            if err or pos >= n:
                err = True
                return
            if text[pos] == "(":
                if depth >= 80:
                    err = True
                    return
                pos += 1
                children = 0
                while True:
                    parse_subtree(depth + 1)
                    if err:
                        return
                    children += 1
                    skip_ws()
                    if pos < n and text[pos] == ",":
                        pos += 1
                        continue
                    break
                skip_ws()
                if pos >= n or text[pos] != ")" or children < 2:
                    err = True
                    return
                pos += 1
                skip_ws()
                if pos < n and text[pos] not in ",):;":
                    lab = parse_label()
                    if lab is None:
                        err = True
                        return
                if not parse_len():
                    err = True
                    return
            else:
                if text[pos] in "(),:;":
                    err = True
                    return
                lab = parse_label()
                if lab is None:
                    err = True
                    return
                leaves.append(lab)
                if not parse_len():
                    err = True
                    return

        parse_subtree(0)
        skip_ws()
        if err or pos != n or not leaves:
            return u.inv(tid, "bad_tree")
        op = core.count("(")
        cp = core.count(")")
        if op < 1 or op != cp:
            return u.inv(tid, "bad_tree")
        leaves_n = len(leaves)
        taxa_n = len(taxa_tokens)
        bij = len(set(leaves)) == leaves_n and set(leaves) == set(taxa_tokens)
        return {
            "task_id": tid,
            "status": "valid",
            "tree_format": fmt,
            "paren_bal": True,
            "leaves_n": leaves_n,
            "taxa_n": taxa_n,
            "taxon_bij": bij,
            "tree_valid": bij,
        }

    def fn_render_ngs_pl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lib_nm"], 1, 10000)
        tf = u.int_in(d["tgt_fmol"], 1, 10**6)
        mu = u.int_in(d["max_ul"], 1, 1000)
        if None in (ln, tf, mu):
            return u.inv(tid, "bad_input")
        vl = u.div_he(tf * 10, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "vol_ul_x10": vl,
            "fits_ul": vl <= mu * 10,
            "dil_req": vl < 10,
        }

    RENDER_FNS = {
        "med-ncbi-biosample-sra-meta-lint": fn_render_sra_sub,
        "med-ncpdp-d0-claim-segment-parse": fn_render_rx_d0,
        "med-nemsis-v35-ems-xml-validator": fn_render_ems_v35,
        "med-newick-nexus-tree-taxa-lint": fn_render_nwk_tr,
        "med-ngs-library-pooling-equimolar": fn_render_ngs_pl,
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
