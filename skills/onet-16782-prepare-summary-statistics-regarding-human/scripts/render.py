#!/usr/bin/env python3
"""Deterministic renderer for onet-16782-prepare-summary-statistics-regarding-human."""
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
  "onet-16782-prepare-summary-statistics-regarding-human": "onet-16782-prepare-summary-statistics-regarding-human",
  "onet-16786-develop-new-software-applications-customize": "onet-16786-develop-new-software-applications-customize",
  "onet-16787-develop-data-models-databases": "onet-16787-develop-data-models-databases",
  "onet-16791-compile-data-use-gene-expression": "onet-16791-compile-data-use-gene-expression",
  "onet-16807-maintain-accurate-laboratory-records-data": "onet-16807-maintain-accurate-laboratory-records-data",
  "onet-16812-design-databases-mutagenesis-libraries": "onet-16812-design-databases-mutagenesis-libraries",
  "onet-16814-compile-analyze-molecular-cellular-experimental": "onet-16814-compile-analyze-molecular-cellular-experimental",
  "onet-16824-design-maintain-genetics-computer-databases": "onet-16824-design-maintain-genetics-computer-databases",
  "onet-16943-prepare-reports-recommendations-transportation-pl": "onet-16943-prepare-reports-recommendations-transportation-pl",
  "onet-16944-produce-environmental-documents-environmental-ass": "onet-16944-produce-environmental-documents-environmental-ass",
  "onet-16964-write-technical-reports-documentation-deviation": "onet-16964-write-technical-reports-documentation-deviation",
  "onet-16969-prepare-review-required-method-transfer": "onet-16969-prepare-review-required-method-transfer",
  "onet-16972-monitor-testing-tests-performed-according": "onet-16972-monitor-testing-tests-performed-according",
  "onet-16974-interpret-test-results-compare-them": "onet-16974-interpret-test-results-compare-them",
  "onet-16977-complete-documentation-support-testing-data": "onet-16977-complete-documentation-support-testing-data",
  "onet-16982-maintain-records-survey-data": "onet-16982-maintain-records-survey-data",
  "onet-16983-document-methods-used-write-technical": "onet-16983-document-methods-used-write-technical",
  "onet-16992-evaluate-remote-sensing-project-requirements": "onet-16992-evaluate-remote-sensing-project-requirements",
  "onet-22115-calculate-latitudes-longitudes-angles-areas": "onet-22115-calculate-latitudes-longitudes-angles-areas",
  "onet-22127-prepare-cost-estimates-mapping-projects": "onet-22127-prepare-cost-estimates-mapping-projects"
}
REQ_FIELDS = {
  "onet-16782-prepare-summary-statistics-regarding-human": [
    "reads_k",
    "mapped_k",
    "min_bps"
  ],
  "onet-16786-develop-new-software-applications-customize": [
    "reqs",
    "done_reqs",
    "bugs_open"
  ],
  "onet-16787-develop-data-models-databases": [
    "tables",
    "indexed",
    "orphan_fk"
  ],
  "onet-16791-compile-data-use-gene-expression": [
    "counts",
    "min_expr"
  ],
  "onet-16807-maintain-accurate-laboratory-records-data": [
    "samples",
    "signed",
    "temp_ok"
  ],
  "onet-16812-design-databases-mutagenesis-libraries": [
    "sites",
    "aa_opts",
    "screen_cov"
  ],
  "onet-16814-compile-analyze-molecular-cellular-experimental": [
    "ctrl_val",
    "treat_val",
    "min_fold_x10"
  ],
  "onet-16824-design-maintain-genetics-computer-databases": [
    "variants",
    "annotated",
    "dup_vars"
  ],
  "onet-16943-prepare-reports-recommendations-transportation-pl": [
    "vol_vph",
    "cap_vph"
  ],
  "onet-16944-produce-environmental-documents-environmental-ass": [
    "sections",
    "complete",
    "pub_comments"
  ],
  "onet-16964-write-technical-reports-documentation-deviation": [
    "batches",
    "deviations",
    "crit_dev"
  ],
  "onet-16969-prepare-review-required-method-transfer": [
    "send_val",
    "recv_val",
    "max_diff"
  ],
  "onet-16972-monitor-testing-tests-performed-according": [
    "tests",
    "on_spec",
    "min_bps"
  ],
  "onet-16974-interpret-test-results-compare-them": [
    "reading",
    "lcl",
    "ucl"
  ],
  "onet-16977-complete-documentation-support-testing-data": [
    "packets",
    "signed",
    "qc_ok"
  ],
  "onet-16982-maintain-records-survey-data": [
    "points",
    "verified",
    "err_pts"
  ],
  "onet-16983-document-methods-used-write-technical": [
    "methods",
    "peer_rev",
    "citations"
  ],
  "onet-16992-evaluate-remote-sensing-project-requirements": [
    "area_km2",
    "swath_km",
    "pass_km",
    "days_cap"
  ],
  "onet-22115-calculate-latitudes-longitudes-angles-areas": [
    "width_m",
    "height_m",
    "scale_den"
  ],
  "onet-22127-prepare-cost-estimates-mapping-projects": [
    "km2",
    "cents_km2",
    "mob_cents",
    "bud_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16782-prepare-summary-statistics-regarding-human": [
    "mapped_k",
    "min_bps",
    "reads_k"
  ],
  "onet-16786-develop-new-software-applications-customize": [
    "bugs_open",
    "done_reqs",
    "reqs"
  ],
  "onet-16787-develop-data-models-databases": [
    "indexed",
    "orphan_fk",
    "tables"
  ],
  "onet-16791-compile-data-use-gene-expression": [
    "counts",
    "min_expr"
  ],
  "onet-16807-maintain-accurate-laboratory-records-data": [
    "samples",
    "signed",
    "temp_ok"
  ],
  "onet-16812-design-databases-mutagenesis-libraries": [
    "aa_opts",
    "screen_cov",
    "sites"
  ],
  "onet-16814-compile-analyze-molecular-cellular-experimental": [
    "ctrl_val",
    "min_fold_x10",
    "treat_val"
  ],
  "onet-16824-design-maintain-genetics-computer-databases": [
    "annotated",
    "dup_vars",
    "variants"
  ],
  "onet-16943-prepare-reports-recommendations-transportation-pl": [
    "cap_vph",
    "vol_vph"
  ],
  "onet-16944-produce-environmental-documents-environmental-ass": [
    "complete",
    "pub_comments",
    "sections"
  ],
  "onet-16964-write-technical-reports-documentation-deviation": [
    "batches",
    "crit_dev",
    "deviations"
  ],
  "onet-16969-prepare-review-required-method-transfer": [
    "max_diff",
    "recv_val",
    "send_val"
  ],
  "onet-16972-monitor-testing-tests-performed-according": [
    "min_bps",
    "on_spec",
    "tests"
  ],
  "onet-16974-interpret-test-results-compare-them": [
    "lcl",
    "reading",
    "ucl"
  ],
  "onet-16977-complete-documentation-support-testing-data": [
    "packets",
    "qc_ok",
    "signed"
  ],
  "onet-16982-maintain-records-survey-data": [
    "err_pts",
    "points",
    "verified"
  ],
  "onet-16983-document-methods-used-write-technical": [
    "citations",
    "methods",
    "peer_rev"
  ],
  "onet-16992-evaluate-remote-sensing-project-requirements": [
    "area_km2",
    "days_cap",
    "pass_km",
    "swath_km"
  ],
  "onet-22115-calculate-latitudes-longitudes-angles-areas": [
    "height_m",
    "scale_den",
    "width_m"
  ],
  "onet-22127-prepare-cost-estimates-mapping-projects": [
    "bud_cents",
    "cents_km2",
    "km2",
    "mob_cents"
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

    def fn_render_gsta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["reads_k"], 1, 10**8)
        mp = u.int_in(d["mapped_k"], 0, 10**8)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (rd, mp, mb) or mp > rd:
            return u.inv(tid, "bad_input")
        rate = u.div_he(mp * 10000, rd)
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped_k": rd - mp,
            "map_bps": rate,
            "qc_pass": rate >= mb,
        }

    def fn_render_sapp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 10000)
        dn = u.int_in(d["done_reqs"], 0, 10000)
        bg = u.int_in(d["bugs_open"], 0, 10000)
        if None in (rq, dn, bg) or dn > rq:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rem_reqs": rq - dn,
            "done_bps": u.div_he(dn * 10000, rq),
            "ship_ready": dn == rq and bg == 0,
        }

    def fn_render_dmod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tables"], 1, 10000)
        ix = u.int_in(d["indexed"], 0, 10000)
        fk = u.int_in(d["orphan_fk"], 0, 10000)
        if None in (tb, ix, fk) or ix > tb:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed": tb - ix,
            "idx_bps": u.div_he(ix * 10000, tb),
            "schema_ok": ix == tb and fk == 0,
        }

    def fn_render_gex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = d["counts"]
        me = u.int_in(d["min_expr"], 1, 10**6)
        if me is None or not isinstance(cs, list) or not (1 <= len(cs) <= 200):
            return u.inv(tid, "bad_input")
        vals = []
        for x in cs:
            xi = u.int_in(x, 0, 10**7)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
        expressed = sum(1 for v in vals if v >= me)
        return {
            "task_id": tid,
            "status": "valid",
            "gene_cnt": len(vals),
            "expressed_cnt": expressed,
            "total_reads": sum(vals),
        }

    def fn_render_lrec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 10000)
        sg = u.int_in(d["signed"], 0, 10000)
        tk = d["temp_ok"]
        if sm is None or sg is None or sg > sm or not isinstance(tk, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": sm - sg,
            "glp_valid": sg == sm and tk,
        }

    RENDER_FNS = {
        "onet-16782-prepare-summary-statistics-regarding-human": fn_render_gsta,
        "onet-16786-develop-new-software-applications-customize": fn_render_sapp,
        "onet-16787-develop-data-models-databases": fn_render_dmod,
        "onet-16791-compile-data-use-gene-expression": fn_render_gex,
        "onet-16807-maintain-accurate-laboratory-records-data": fn_render_lrec,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_mdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 6)
        ao = u.int_in(d["aa_opts"], 2, 20)
        sc = u.int_in(d["screen_cov"], 1, 10)
        if None in (st, ao, sc):
            return u.inv(tid, "bad_input")
        lib_sz = ao ** st
        return {
            "task_id": tid,
            "status": "valid",
            "lib_size": lib_sz,
            "colonies_req": lib_sz * sc,
        }

    def fn_render_mexp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cv = u.int_in(d["ctrl_val"], 1, 10**7)
        tv = u.int_in(d["treat_val"], 0, 10**7)
        mf = u.int_in(d["min_fold_x10"], 10, 1000)
        if None in (cv, tv, mf):
            return u.inv(tid, "bad_input")
        fold = u.div_he(tv * 10, cv)
        return {
            "task_id": tid,
            "status": "valid",
            "delta": tv - cv,
            "fold_x10": fold,
            "hit": fold >= mf,
        }

    def fn_render_gdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vr = u.int_in(d["variants"], 1, 10**7)
        an = u.int_in(d["annotated"], 0, 10**7)
        dp = u.int_in(d["dup_vars"], 0, 10**7)
        if None in (vr, an, dp) or an > vr or dp > vr:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unique_vars": vr - dp,
            "ann_bps": u.div_he(an * 10000, vr),
            "clean_db": an == vr and dp == 0,
        }

    def fn_render_tpln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["vol_vph"], 0, 100000)
        cp = u.int_in(d["cap_vph"], 1, 100000)
        if None in (vl, cp):
            return u.inv(tid, "bad_input")
        vc = u.div_he(vl * 100, cp)
        los = "F" if vc >= 100 else ("D" if vc >= 80 else ("C" if vc >= 60 else "A"))
        return {
            "task_id": tid,
            "status": "valid",
            "vc_pct": vc,
            "los": los,
            "congested": vc >= 85,
        }

    def fn_render_edoc2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sections"], 1, 1000)
        cm = u.int_in(d["complete"], 0, 1000)
        pc = u.int_in(d["pub_comments"], 0, 100000)
        if None in (sc, cm, pc) or cm > sc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "remaining": sc - cm,
            "pct_done": u.div_he(cm * 100, sc),
            "ready_publish": cm == sc and pc == 0,
        }

    RENDER_FNS = {
        "onet-16812-design-databases-mutagenesis-libraries": fn_render_mdb,
        "onet-16814-compile-analyze-molecular-cellular-experimental": fn_render_mexp,
        "onet-16824-design-maintain-genetics-computer-databases": fn_render_gdb,
        "onet-16943-prepare-reports-recommendations-transportation-pl": fn_render_tpln,
        "onet-16944-produce-environmental-documents-environmental-ass": fn_render_edoc2,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_drpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["batches"], 1, 10000)
        dv = u.int_in(d["deviations"], 0, 10000)
        cd = u.int_in(d["crit_dev"], 0, 10000)
        if None in (bt, dv, cd) or dv > bt or cd > dv:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dv * 10000, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "dev_bps": dbps,
            "capa_req": cd > 0 or dbps > 500,
        }

    def fn_render_mtrn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["send_val"], 0, 10**8)
        rv = u.int_in(d["recv_val"], 0, 10**8)
        md = u.int_in(d["max_diff"], 0, 10**7)
        if None in (sv, rv, md):
            return u.inv(tid, "bad_input")
        gap = abs(sv - rv)
        return {
            "task_id": tid,
            "status": "valid",
            "abs_diff": gap,
            "transfer_pass": gap <= md,
        }

    def fn_render_tmon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tests"], 1, 100000)
        os = u.int_in(d["on_spec"], 0, 100000)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (ts, os, mb) or os > ts:
            return u.inv(tid, "bad_input")
        rate = u.div_he(os * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "off_spec": ts - os,
            "spec_bps": rate,
            "compliant": rate >= mb,
        }

    def fn_render_clim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["reading"], -10**6, 10**6)
        lc = u.int_in(d["lcl"], -10**6, 10**6)
        uc = u.int_in(d["ucl"], -10**6, 10**6)
        if None in (rd, lc, uc) or lc > uc:
            return u.inv(tid, "bad_input")
        in_ctrl = lc <= rd <= uc
        zone = "in" if in_ctrl else ("low" if rd < lc else "high")
        return {
            "task_id": tid,
            "status": "valid",
            "zone": zone,
            "in_control": in_ctrl,
        }

    def fn_render_tdoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["packets"], 1, 10000)
        sg = u.int_in(d["signed"], 0, 10000)
        qk = u.int_in(d["qc_ok"], 0, 10000)
        if None in (pk, sg, qk) or sg > pk or qk > sg:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_sign": pk - sg,
            "pending_qc": sg - qk,
            "closed": qk == pk,
        }

    RENDER_FNS = {
        "onet-16964-write-technical-reports-documentation-deviation": fn_render_drpt,
        "onet-16969-prepare-review-required-method-transfer": fn_render_mtrn,
        "onet-16972-monitor-testing-tests-performed-according": fn_render_tmon,
        "onet-16974-interpret-test-results-compare-them": fn_render_clim,
        "onet-16977-complete-documentation-support-testing-data": fn_render_tdoc,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_srec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["points"], 1, 10**6)
        vr = u.int_in(d["verified"], 0, 10**6)
        ep = u.int_in(d["err_pts"], 0, 10**6)
        if None in (pt, vr, ep) or vr > pt or ep > pt:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": pt - vr,
            "ver_bps": u.div_he(vr * 10000, pt),
            "clean_survey": vr == pt and ep == 0,
        }

    def fn_render_mdoc2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["methods"], 1, 1000)
        pr = u.int_in(d["peer_rev"], 0, 1000)
        ct = u.int_in(d["citations"], 0, 10000)
        if None in (mt, pr, ct) or pr > mt:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed": mt - pr,
            "cites_per_m": u.div_he(ct, mt),
            "pub_ready": pr == mt and ct >= mt,
        }

    def fn_render_rsev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["area_km2"], 1, 10**7)
        sw = u.int_in(d["swath_km"], 1, 500)
        ps = u.int_in(d["pass_km"], 1, 5000)
        dc = u.int_in(d["days_cap"], 1, 365)
        if None in (ar, sw, ps, dc):
            return u.inv(tid, "bad_input")
        per_day = sw * ps
        days = (ar + per_day - 1) // per_day
        return {
            "task_id": tid,
            "status": "valid",
            "km2_per_day": per_day,
            "days_req": days,
            "feasible": days <= dc,
        }

    def fn_render_mcal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wm = u.int_in(d["width_m"], 1, 10**6)
        hm = u.int_in(d["height_m"], 1, 10**6)
        sd = u.int_in(d["scale_den"], 100, 10**7)
        if None in (wm, hm, sd):
            return u.inv(tid, "bad_input")
        area_ha = u.div_he(wm * hm, 10000)
        map_w_mm = u.div_he(wm * 1000, sd)
        map_h_mm = u.div_he(hm * 1000, sd)
        return {
            "task_id": tid,
            "status": "valid",
            "area_ha": area_ha,
            "map_w_mm": map_w_mm,
            "map_h_mm": map_h_mm,
        }

    def fn_render_mest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        km = u.int_in(d["km2"], 1, 10**6)
        ck = u.int_in(d["cents_km2"], 1, 10**8)
        mb = u.int_in(d["mob_cents"], 0, 10**10)
        bd = u.int_in(d["bud_cents"], 1, 10**12)
        if None in (km, ck, mb, bd):
            return u.inv(tid, "bad_input")
        tot = km * ck + mb
        return {
            "task_id": tid,
            "status": "valid",
            "total_cents": tot,
            "slack_cents": bd - tot,
            "in_budget": tot <= bd,
        }

    RENDER_FNS = {
        "onet-16982-maintain-records-survey-data": fn_render_srec,
        "onet-16983-document-methods-used-write-technical": fn_render_mdoc2,
        "onet-16992-evaluate-remote-sensing-project-requirements": fn_render_rsev,
        "onet-22115-calculate-latitudes-longitudes-angles-areas": fn_render_mcal,
        "onet-22127-prepare-cost-estimates-mapping-projects": fn_render_mest,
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
