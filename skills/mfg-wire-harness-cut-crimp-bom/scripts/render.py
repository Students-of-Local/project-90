#!/usr/bin/env python3
"""Deterministic renderer for mfg-wire-harness-cut-crimp-bom."""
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
  "mfg-wire-harness-cut-crimp-bom": "mfg-wire-harness-cut-crimp-bom",
  "mfg-workcenter-routing-cap-sum": "mfg-workcenter-routing-cap-sum",
  "mfg-z14-switching-rule-fsm": "mfg-z14-switching-rule-fsm",
  "onet-10063-record-production-data-weight-amount": "onet-10063-record-production-data-weight-amount",
  "onet-10065-read-orders-quantities-types-products": "onet-10065-read-orders-quantities-types-products",
  "onet-10078-measure-inspect-machined-parts-conformance": "onet-10078-measure-inspect-machined-parts-conformance",
  "onet-10079-read-orders-blueprints-specified-tolerances": "onet-10079-read-orders-blueprints-specified-tolerances",
  "onet-10535-examine-prescriptions-orders-broken-used": "onet-10535-examine-prescriptions-orders-broken-used",
  "onet-11961-analyze-job-orders-drawings-blueprints": "onet-11961-analyze-job-orders-drawings-blueprints",
  "onet-11964-compare-encoded-tapes-computer-printouts": "onet-11964-compare-encoded-tapes-computer-printouts",
  "onet-11965-enter-coordinates-hole-locations-program": "onet-11965-enter-coordinates-hole-locations-program",
  "onet-11966-write-programs-language-machine-controller": "onet-11966-write-programs-language-machine-controller",
  "onet-11968-enter-computer-commands-store-retrieve": "onet-11968-enter-computer-commands-store-retrieve",
  "onet-11969-prepare-geometric-layouts-graphic-displays": "onet-11969-prepare-geometric-layouts-graphic-displays",
  "onet-11970-write-instruction-sheets-cutter-lists": "onet-11970-write-instruction-sheets-cutter-lists",
  "onet-11971-sort-shop-orders-groups-maximize": "onet-11971-sort-shop-orders-groups-maximize",
  "onet-12029-record-specifications-production-operations-final": "onet-12029-record-specifications-production-operations-final",
  "onet-12200-create-master-pattern-each-size": "onet-12200-create-master-pattern-each-size",
  "onet-12207-examine-sketches-sample-articles-design": "onet-12207-examine-sketches-sample-articles-design",
  "onet-12300-prepare-switching-orders-isolate-areas": "onet-12300-prepare-switching-orders-isolate-areas"
}
REQ_FIELDS = {
  "mfg-wire-harness-cut-crimp-bom": [
    "wires",
    "len_mm",
    "pull_n",
    "min_n"
  ],
  "mfg-workcenter-routing-cap-sum": [
    "load_min",
    "cap_min",
    "ops_n",
    "setup_m"
  ],
  "mfg-z14-switching-rule-fsm": [
    "lots_ok",
    "rej_cnt",
    "streak_ok",
    "sample_n"
  ],
  "onet-10063-record-production-data-weight-amount": [
    "batches",
    "wt_kg",
    "good_kg",
    "scrap_kg"
  ],
  "onet-10065-read-orders-quantities-types-products": [
    "trays",
    "pcs_tray",
    "req_pcs",
    "oven_min"
  ],
  "onet-10078-measure-inspect-machined-parts-conformance": [
    "parts",
    "in_tol",
    "nom_um",
    "meas_um"
  ],
  "onet-10079-read-orders-blueprints-specified-tolerances": [
    "ops_n",
    "tol_um",
    "cap_um",
    "setup_ok"
  ],
  "onet-10535-examine-prescriptions-orders-broken-used": [
    "orders",
    "rx_ok",
    "err_md",
    "tol_md"
  ],
  "onet-11961-analyze-job-orders-drawings-blueprints": [
    "films",
    "reg_ok",
    "layers_n",
    "err_cnt"
  ],
  "onet-11964-compare-encoded-tapes-computer-printouts": [
    "blocks",
    "match_b",
    "crc_err",
    "lines_n"
  ],
  "onet-11965-enter-coordinates-hole-locations-program": [
    "holes",
    "prog_h",
    "dup_h",
    "err_um"
  ],
  "onet-11966-write-programs-language-machine-controller": [
    "ops_n",
    "sim_ok",
    "warns_n",
    "cycle_s"
  ],
  "onet-11968-enter-computer-commands-store-retrieve": [
    "cmds",
    "ok_cmds",
    "rev_num",
    "err_cnt"
  ],
  "onet-11969-prepare-geometric-layouts-graphic-displays": [
    "shapes",
    "fit_ok",
    "area_cm2",
    "sheet_cm2"
  ],
  "onet-11970-write-instruction-sheets-cutter-lists": [
    "tools",
    "life_ok",
    "sheets_n",
    "miss_t"
  ],
  "onet-11971-sort-shop-orders-groups-maximize": [
    "orders",
    "grouped",
    "mat_bps",
    "setup_m"
  ],
  "onet-12029-record-specifications-production-operations-final": [
    "ops",
    "rec_ok",
    "sign_ok",
    "dev_cnt"
  ],
  "onet-12200-create-master-pattern-each-size": [
    "sizes",
    "graded",
    "seam_mm",
    "tol_mm"
  ],
  "onet-12207-examine-sketches-sample-articles-design": [
    "samples",
    "match_s",
    "qty_est",
    "mat_m2"
  ],
  "onet-12300-prepare-switching-orders-isolate-areas": [
    "steps",
    "ver_s",
    "lock_ok",
    "outage_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-wire-harness-cut-crimp-bom": [
    "len_mm",
    "min_n",
    "pull_n",
    "wires"
  ],
  "mfg-workcenter-routing-cap-sum": [
    "cap_min",
    "load_min",
    "ops_n",
    "setup_m"
  ],
  "mfg-z14-switching-rule-fsm": [
    "lots_ok",
    "rej_cnt",
    "sample_n",
    "streak_ok"
  ],
  "onet-10063-record-production-data-weight-amount": [
    "batches",
    "good_kg",
    "scrap_kg",
    "wt_kg"
  ],
  "onet-10065-read-orders-quantities-types-products": [
    "oven_min",
    "pcs_tray",
    "req_pcs",
    "trays"
  ],
  "onet-10078-measure-inspect-machined-parts-conformance": [
    "in_tol",
    "meas_um",
    "nom_um",
    "parts"
  ],
  "onet-10079-read-orders-blueprints-specified-tolerances": [
    "cap_um",
    "ops_n",
    "setup_ok",
    "tol_um"
  ],
  "onet-10535-examine-prescriptions-orders-broken-used": [
    "err_md",
    "orders",
    "rx_ok",
    "tol_md"
  ],
  "onet-11961-analyze-job-orders-drawings-blueprints": [
    "err_cnt",
    "films",
    "layers_n",
    "reg_ok"
  ],
  "onet-11964-compare-encoded-tapes-computer-printouts": [
    "blocks",
    "crc_err",
    "lines_n",
    "match_b"
  ],
  "onet-11965-enter-coordinates-hole-locations-program": [
    "dup_h",
    "err_um",
    "holes",
    "prog_h"
  ],
  "onet-11966-write-programs-language-machine-controller": [
    "cycle_s",
    "ops_n",
    "sim_ok",
    "warns_n"
  ],
  "onet-11968-enter-computer-commands-store-retrieve": [
    "cmds",
    "err_cnt",
    "ok_cmds",
    "rev_num"
  ],
  "onet-11969-prepare-geometric-layouts-graphic-displays": [
    "area_cm2",
    "fit_ok",
    "shapes",
    "sheet_cm2"
  ],
  "onet-11970-write-instruction-sheets-cutter-lists": [
    "life_ok",
    "miss_t",
    "sheets_n",
    "tools"
  ],
  "onet-11971-sort-shop-orders-groups-maximize": [
    "grouped",
    "mat_bps",
    "orders",
    "setup_m"
  ],
  "onet-12029-record-specifications-production-operations-final": [
    "dev_cnt",
    "ops",
    "rec_ok",
    "sign_ok"
  ],
  "onet-12200-create-master-pattern-each-size": [
    "graded",
    "seam_mm",
    "sizes",
    "tol_mm"
  ],
  "onet-12207-examine-sketches-sample-articles-design": [
    "mat_m2",
    "match_s",
    "qty_est",
    "samples"
  ],
  "onet-12300-prepare-switching-orders-isolate-areas": [
    "lock_ok",
    "outage_n",
    "steps",
    "ver_s"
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

    def fn_render_hrn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wr = u.int_in(d["wires"], 1, 10000)
        lm = u.int_in(d["len_mm"], 10, 50000)
        pn = u.int_in(d["pull_n"], 1, 5000)
        mn = u.int_in(d["min_n"], 1, 5000)
        if None in (wr, lm, pn, mn):
            return u.inv(tid, "bad_input")
        tot_m = u.div_he(wr * lm, 1000)
        margin = pn - mn
        return {
            "task_id": tid,
            "status": "valid",
            "total_m": tot_m,
            "pull_margin": margin,
            "crimp_pass": margin >= 0,
        }

    def fn_render_wcc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lm = u.int_in(d["load_min"], 1, 10**6)
        cm = u.int_in(d["cap_min"], 1, 10**6)
        op = u.int_in(d["ops_n"], 1, 5000)
        sm = u.int_in(d["setup_m"], 0, 500000)
        if None in (lm, cm, op, sm):
            return u.inv(tid, "bad_input")
        tot = lm + sm
        ubps = u.div_he(tot * 10000, cm)
        ov = max(0, tot - cm)
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": tot,
            "util_bps": ubps,
            "over_min": ov,
            "overload": ov > 0,
        }

    def fn_render_z14(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lo = u.int_in(d["lots_ok"], 0, 50000)
        rc = u.int_in(d["rej_cnt"], 0, 50000)
        so = u.int_in(d["streak_ok"], 0, 50000)
        sn = u.int_in(d["sample_n"], 1, 5000)
        if None in (lo, rc, so, sn) or so > lo or lo + rc == 0:
            return u.inv(tid, "bad_input")
        tot = lo + rc
        pbps = u.div_he(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "tighten": rc >= 2,
            "reduce_ok": so >= 10 and rc == 0,
        }

    def fn_render_pdt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["batches"], 1, 5000)
        wk = u.int_in(d["wt_kg"], 1, 10**7)
        gk = u.int_in(d["good_kg"], 0, 10**7)
        sk = u.int_in(d["scrap_kg"], 0, 10**7)
        if None in (bt, wk, gk, sk) or gk + sk != wk:
            return u.inv(tid, "bad_input")
        ybps = u.div_he(gk * 10000, wk)
        avg = u.div_he(wk, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "yield_bps": ybps,
            "avg_batch_kg": avg,
            "yield_ok": ybps >= 9500,
        }

    def fn_render_bak(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trays"], 1, 5000)
        pt = u.int_in(d["pcs_tray"], 1, 500)
        rp = u.int_in(d["req_pcs"], 1, 1000000)
        om = u.int_in(d["oven_min"], 1, 1440)
        if None in (tr, pt, rp, om):
            return u.inv(tid, "bad_input")
        made = tr * pt
        short = max(0, rp - made)
        return {
            "task_id": tid,
            "status": "valid",
            "batch_pcs": made,
            "short_pcs": short,
            "order_met": short == 0,
        }

    RENDER_FNS = {
        "mfg-wire-harness-cut-crimp-bom": fn_render_hrn,
        "mfg-workcenter-routing-cap-sum": fn_render_wcc,
        "mfg-z14-switching-rule-fsm": fn_render_z14,
        "onet-10063-record-production-data-weight-amount": fn_render_pdt,
        "onet-10065-read-orders-quantities-types-products": fn_render_bak,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_min(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts"], 1, 100000)
        it = u.int_in(d["in_tol"], 0, 100000)
        nm = u.int_in(d["nom_um"], 100, 10**6)
        ms = u.int_in(d["meas_um"], 100, 10**6)
        if None in (pt, it, nm, ms) or it > pt:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(it * 10000, pt)
        dev = abs(ms - nm)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": ibps,
            "dev_um": dev,
            "lot_pass": it == pt and dev <= 50,
        }

    def fn_render_bpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["ops_n"], 1, 500)
        tu = u.int_in(d["tol_um"], 1, 50000)
        cu = u.int_in(d["cap_um"], 1, 50000)
        so = u.int_in(d["setup_ok"], 0, 500)
        if None in (op, tu, cu, so) or so > op:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, op)
        ratio = u.div_he(tu * 100, cu)
        return {
            "task_id": tid,
            "status": "valid",
            "setup_bps": sbps,
            "tol_cap_x100": ratio,
            "capable": so == op and cu <= tu,
        }

    def fn_render_lrx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 50000)
        ro = u.int_in(d["rx_ok"], 0, 50000)
        em = u.int_in(d["err_md"], 0, 5000)
        tm = u.int_in(d["tol_md"], 1, 5000)
        if None in (od, ro, em, tm) or ro > od:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, od)
        ov = max(0, em - tm)
        return {
            "task_id": tid,
            "status": "valid",
            "rx_bps": rbps,
            "md_excess": ov,
            "lens_pass": ro == od and ov == 0,
        }

    def fn_render_pfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["films"], 1, 5000)
        ro = u.int_in(d["reg_ok"], 0, 5000)
        ln = u.int_in(d["layers_n"], 1, 64)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        if None in (fl, ro, ln, ec) or ro > fl:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "reg_bps": rbps,
            "bad_films": fl - ro,
            "film_pass": ro == fl and ec == 0,
        }

    def fn_render_enc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["blocks"], 1, 100000)
        mb = u.int_in(d["match_b"], 0, 100000)
        ce = u.int_in(d["crc_err"], 0, 100000)
        ln = u.int_in(d["lines_n"], 1, 10**6)
        if None in (bl, mb, ce, ln) or mb > bl:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mb * 10000, bl)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "diff_blocks": bl - mb,
            "tape_valid": mb == bl and ce == 0,
        }

    RENDER_FNS = {
        "onet-10078-measure-inspect-machined-parts-conformance": fn_render_min,
        "onet-10079-read-orders-blueprints-specified-tolerances": fn_render_bpt,
        "onet-10535-examine-prescriptions-orders-broken-used": fn_render_lrx,
        "onet-11961-analyze-job-orders-drawings-blueprints": fn_render_pfl,
        "onet-11964-compare-encoded-tapes-computer-printouts": fn_render_enc,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_hol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hl = u.int_in(d["holes"], 1, 50000)
        ph = u.int_in(d["prog_h"], 0, 50000)
        dh = u.int_in(d["dup_h"], 0, 50000)
        eu = u.int_in(d["err_um"], 0, 5000)
        if None in (hl, ph, dh, eu) or ph > hl or dh > hl:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ph * 10000, hl)
        return {
            "task_id": tid,
            "status": "valid",
            "prog_bps": pbps,
            "miss_holes": hl - ph,
            "coords_ok": ph == hl and dh == 0 and eu <= 25,
        }

    def fn_render_cnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["ops_n"], 1, 5000)
        so = u.int_in(d["sim_ok"], 0, 5000)
        wn = u.int_in(d["warns_n"], 0, 5000)
        cs = u.int_in(d["cycle_s"], 1, 86400)
        if None in (op, so, wn, cs) or so > op:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, op)
        pph = u.div_he(3600, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "sim_bps": sbps,
            "parts_hr": pph,
            "prog_ready": so == op and wn == 0,
        }

    def fn_render_prt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["cmds"], 1, 100000)
        ok = u.int_in(d["ok_cmds"], 0, 100000)
        rn = u.int_in(d["rev_num"], 1, 10000)
        ec = u.int_in(d["err_cnt"], 0, 100000)
        if None in (cm, ok, rn, ec) or ok + ec != cm:
            return u.inv(tid, "bad_input")
        obps = u.div_he(ok * 10000, cm)
        return {
            "task_id": tid,
            "status": "valid",
            "ok_bps": obps,
            "failed_cmds": ec,
            "store_ok": ec == 0,
        }

    def fn_render_geo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shapes"], 1, 50000)
        fo = u.int_in(d["fit_ok"], 0, 50000)
        ac = u.int_in(d["area_cm2"], 1, 10**7)
        sc = u.int_in(d["sheet_cm2"], 1, 10**7)
        if None in (sh, fo, ac, sc) or fo > sh or ac > sc:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(ac * 10000, sc)
        waste = sc - ac
        return {
            "task_id": tid,
            "status": "valid",
            "nest_bps": ubps,
            "waste_cm2": waste,
            "layout_ok": fo == sh and ubps >= 7500,
        }

    def fn_render_cut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tl = u.int_in(d["tools"], 1, 5000)
        lo = u.int_in(d["life_ok"], 0, 5000)
        sn = u.int_in(d["sheets_n"], 1, 5000)
        mt = u.int_in(d["miss_t"], 0, 5000)
        if None in (tl, lo, sn, mt) or lo > tl or mt > tl:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lo * 10000, tl)
        return {
            "task_id": tid,
            "status": "valid",
            "life_bps": lbps,
            "worn_tools": tl - lo,
            "list_ready": lo == tl and mt == 0,
        }

    RENDER_FNS = {
        "onet-11965-enter-coordinates-hole-locations-program": fn_render_hol,
        "onet-11966-write-programs-language-machine-controller": fn_render_cnc,
        "onet-11968-enter-computer-commands-store-retrieve": fn_render_prt,
        "onet-11969-prepare-geometric-layouts-graphic-displays": fn_render_geo,
        "onet-11970-write-instruction-sheets-cutter-lists": fn_render_cut,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_ogp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 50000)
        gr = u.int_in(d["grouped"], 0, 50000)
        mb = u.int_in(d["mat_bps"], 0, 10000)
        sm = u.int_in(d["setup_m"], 0, 100000)
        if None in (od, gr, mb, sm) or gr > od:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(gr * 10000, od)
        return {
            "task_id": tid,
            "status": "valid",
            "group_bps": gbps,
            "ungrouped": od - gr,
            "batch_opt": gr == od and mb >= 8500,
        }

    def fn_render_fsp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["ops"], 1, 50000)
        ro = u.int_in(d["rec_ok"], 0, 50000)
        so = u.int_in(d["sign_ok"], 0, 50000)
        dc = u.int_in(d["dev_cnt"], 0, 50000)
        if None in (op, ro, so, dc) or ro > op or so > ro:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, op)
        sbps = u.div_he(so * 10000, op)
        return {
            "task_id": tid,
            "status": "valid",
            "rec_bps": rbps,
            "sign_bps": sbps,
            "lot_released": so == op and dc == 0,
        }

    def fn_render_psz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sz = u.int_in(d["sizes"], 1, 100)
        gr = u.int_in(d["graded"], 0, 100)
        sm = u.int_in(d["seam_mm"], 1, 100)
        tm = u.int_in(d["tol_mm"], 1, 50)
        if None in (sz, gr, sm, tm) or gr > sz:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(gr * 10000, sz)
        return {
            "task_id": tid,
            "status": "valid",
            "grade_bps": gbps,
            "missing_sz": sz - gr,
            "pattern_ok": gr == sz and sm >= tm,
        }

    def fn_render_ska(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 5000)
        ms = u.int_in(d["match_s"], 0, 5000)
        qe = u.int_in(d["qty_est"], 1, 100000)
        mm = u.int_in(d["mat_m2"], 1, 1000)
        if None in (sm, ms, qe, mm) or ms > sm:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(ms * 10000, sm)
        tot_m2 = qe * mm
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "total_m2": tot_m2,
            "sample_ok": ms == sm,
        }

    def fn_render_iso(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 500)
        vs = u.int_in(d["ver_s"], 0, 500)
        lo = u.int_in(d["lock_ok"], 0, 500)
        on = u.int_in(d["outage_n"], 0, 500)
        if None in (st, vs, lo, on) or vs > st or lo > st:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vs * 10000, st)
        lbps = u.div_he(lo * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "lock_bps": lbps,
            "iso_safe": vs == st and lo == st and on == 0,
        }

    RENDER_FNS = {
        "onet-11971-sort-shop-orders-groups-maximize": fn_render_ogp,
        "onet-12029-record-specifications-production-operations-final": fn_render_fsp,
        "onet-12200-create-master-pattern-each-size": fn_render_psz,
        "onet-12207-examine-sketches-sample-articles-design": fn_render_ska,
        "onet-12300-prepare-switching-orders-isolate-areas": fn_render_iso,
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
