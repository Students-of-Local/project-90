#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-wire-harness-cut-crimp-bom."""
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

    def fn_check_hrn(tid, d, u):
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
        w = u.int_in(d["wires"], 1, 10000)
        l = u.int_in(d["len_mm"], 10, 50000)
        p = u.int_in(d["pull_n"], 1, 5000)
        m = u.int_in(d["min_n"], 1, 5000)
        if any(v is None for v in (w, l, p, m)):
            return u.inv(tid, "bad_input")
        mtrs = rhe(l * w, 1000)
        diff = p - m
        res = {"task_id": tid, "status": "valid"}
        res["total_m"] = mtrs
        res["pull_margin"] = diff
        res["crimp_pass"] = p >= m
        return res

    def fn_check_wcc(tid, d, u):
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
        l = u.int_in(d["load_min"], 1, 10**6)
        c = u.int_in(d["cap_min"], 1, 10**6)
        o = u.int_in(d["ops_n"], 1, 5000)
        s = u.int_in(d["setup_m"], 0, 500000)
        if any(v is None for v in (l, c, o, s)):
            return u.inv(tid, "bad_input")
        sm = l + s
        rate = rhe(sm * 10000, c)
        ex = sm - c if sm > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["total_min"] = sm
        out["util_bps"] = rate
        out["over_min"] = ex
        out["overload"] = sm > c
        return out

    def fn_check_z14(tid, d, u):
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
        ok = u.int_in(d["lots_ok"], 0, 50000)
        r = u.int_in(d["rej_cnt"], 0, 50000)
        st = u.int_in(d["streak_ok"], 0, 50000)
        n = u.int_in(d["sample_n"], 1, 5000)
        if any(v is None for v in (ok, r, st, n)) or st > ok or ok + r == 0:
            return u.inv(tid, "bad_input")
        sm = ok + r
        rate = rhe(ok * 10000, sm)
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rate
        res["tighten"] = r >= 2
        res["reduce_ok"] = (st >= 10) and (r == 0)
        return res

    def fn_check_pdt(tid, d, u):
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
        b = u.int_in(d["batches"], 1, 5000)
        w = u.int_in(d["wt_kg"], 1, 10**7)
        g = u.int_in(d["good_kg"], 0, 10**7)
        s = u.int_in(d["scrap_kg"], 0, 10**7)
        if any(v is None for v in (b, w, g, s)) or g + s != w:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, w)
        per = rhe(w, b)
        out = {"task_id": tid, "status": "valid"}
        out["yield_bps"] = rate
        out["avg_batch_kg"] = per
        out["yield_ok"] = rate >= 9500
        return out

    def fn_check_bak(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["trays"], 1, 5000)
        p = u.int_in(d["pcs_tray"], 1, 500)
        r = u.int_in(d["req_pcs"], 1, 1000000)
        m = u.int_in(d["oven_min"], 1, 1440)
        if any(v is None for v in (t, p, r, m)):
            return u.inv(tid, "bad_input")
        tot = p * t
        gap = r - tot if r > tot else 0
        res = {"task_id": tid, "status": "valid"}
        res["batch_pcs"] = tot
        res["short_pcs"] = gap
        res["order_met"] = tot >= r
        return res

    CHECK_FNS = {
        "mfg-wire-harness-cut-crimp-bom": fn_check_hrn,
        "mfg-workcenter-routing-cap-sum": fn_check_wcc,
        "mfg-z14-switching-rule-fsm": fn_check_z14,
        "onet-10063-record-production-data-weight-amount": fn_check_pdt,
        "onet-10065-read-orders-quantities-types-products": fn_check_bak,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_min(tid, d, u):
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
        p = u.int_in(d["parts"], 1, 100000)
        i = u.int_in(d["in_tol"], 0, 100000)
        n = u.int_in(d["nom_um"], 100, 10**6)
        m = u.int_in(d["meas_um"], 100, 10**6)
        if any(v is None for v in (p, i, n, m)) or i > p:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, p)
        df = m - n if m >= n else n - m
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rate
        res["dev_um"] = df
        res["lot_pass"] = (i == p) and (df <= 50)
        return res

    def fn_check_bpt(tid, d, u):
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
        o = u.int_in(d["ops_n"], 1, 500)
        t = u.int_in(d["tol_um"], 1, 50000)
        c = u.int_in(d["cap_um"], 1, 50000)
        s = u.int_in(d["setup_ok"], 0, 500)
        if any(v is None for v in (o, t, c, s)) or s > o:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, o)
        rt = rhe(t * 100, c)
        out = {"task_id": tid, "status": "valid"}
        out["setup_bps"] = rs
        out["tol_cap_x100"] = rt
        out["capable"] = (s == o) and (c <= t)
        return out

    def fn_check_lrx(tid, d, u):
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
        o = u.int_in(d["orders"], 1, 50000)
        r = u.int_in(d["rx_ok"], 0, 50000)
        e = u.int_in(d["err_md"], 0, 5000)
        t = u.int_in(d["tol_md"], 1, 5000)
        if any(v is None for v in (o, r, e, t)) or r > o:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, o)
        ex = e - t if e > t else 0
        res = {"task_id": tid, "status": "valid"}
        res["rx_bps"] = rate
        res["md_excess"] = ex
        res["lens_pass"] = (r == o) and (e <= t)
        return res

    def fn_check_pfl(tid, d, u):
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
        f = u.int_in(d["films"], 1, 5000)
        r = u.int_in(d["reg_ok"], 0, 5000)
        l = u.int_in(d["layers_n"], 1, 64)
        e = u.int_in(d["err_cnt"], 0, 5000)
        if any(v is None for v in (f, r, l, e)) or r > f:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, f)
        gap = f - r
        out = {"task_id": tid, "status": "valid"}
        out["reg_bps"] = rate
        out["bad_films"] = gap
        out["film_pass"] = (gap == 0) and (e == 0)
        return out

    def fn_check_enc(tid, d, u):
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
        b = u.int_in(d["blocks"], 1, 100000)
        m = u.int_in(d["match_b"], 0, 100000)
        c = u.int_in(d["crc_err"], 0, 100000)
        l = u.int_in(d["lines_n"], 1, 10**6)
        if any(v is None for v in (b, m, c, l)) or m > b:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, b)
        gap = b - m
        res = {"task_id": tid, "status": "valid"}
        res["match_bps"] = rate
        res["diff_blocks"] = gap
        res["tape_valid"] = (gap == 0) and (c == 0)
        return res

    CHECK_FNS = {
        "onet-10078-measure-inspect-machined-parts-conformance": fn_check_min,
        "onet-10079-read-orders-blueprints-specified-tolerances": fn_check_bpt,
        "onet-10535-examine-prescriptions-orders-broken-used": fn_check_lrx,
        "onet-11961-analyze-job-orders-drawings-blueprints": fn_check_pfl,
        "onet-11964-compare-encoded-tapes-computer-printouts": fn_check_enc,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_hol(tid, d, u):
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
        h = u.int_in(d["holes"], 1, 50000)
        p = u.int_in(d["prog_h"], 0, 50000)
        x = u.int_in(d["dup_h"], 0, 50000)
        e = u.int_in(d["err_um"], 0, 5000)
        if any(v is None for v in (h, p, x, e)) or p > h or x > h:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, h)
        gap = h - p
        res = {"task_id": tid, "status": "valid"}
        res["prog_bps"] = rate
        res["miss_holes"] = gap
        res["coords_ok"] = (gap == 0) and (x == 0) and (e <= 25)
        return res

    def fn_check_cnc(tid, d, u):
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
        o = u.int_in(d["ops_n"], 1, 5000)
        s = u.int_in(d["sim_ok"], 0, 5000)
        w = u.int_in(d["warns_n"], 0, 5000)
        c = u.int_in(d["cycle_s"], 1, 86400)
        if any(v is None for v in (o, s, w, c)) or s > o:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, o)
        thru = rhe(3600, c)
        out = {"task_id": tid, "status": "valid"}
        out["sim_bps"] = rate
        out["parts_hr"] = thru
        out["prog_ready"] = (s == o) and (w == 0)
        return out

    def fn_check_prt(tid, d, u):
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
        c = u.int_in(d["cmds"], 1, 100000)
        k = u.int_in(d["ok_cmds"], 0, 100000)
        r = u.int_in(d["rev_num"], 1, 10000)
        e = u.int_in(d["err_cnt"], 0, 100000)
        if any(v is None for v in (c, k, r, e)) or k + e != c:
            return u.inv(tid, "bad_input")
        rate = rhe(k * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["ok_bps"] = rate
        res["failed_cmds"] = e
        res["store_ok"] = e == 0
        return res

    def fn_check_geo(tid, d, u):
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
        s = u.int_in(d["shapes"], 1, 50000)
        f = u.int_in(d["fit_ok"], 0, 50000)
        a = u.int_in(d["area_cm2"], 1, 10**7)
        sh = u.int_in(d["sheet_cm2"], 1, 10**7)
        if any(v is None for v in (s, f, a, sh)) or f > s or a > sh:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, sh)
        rem = sh - a
        out = {"task_id": tid, "status": "valid"}
        out["nest_bps"] = rate
        out["waste_cm2"] = rem
        out["layout_ok"] = (f == s) and (rate >= 7500)
        return out

    def fn_check_cut(tid, d, u):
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
        t = u.int_in(d["tools"], 1, 5000)
        l = u.int_in(d["life_ok"], 0, 5000)
        s = u.int_in(d["sheets_n"], 1, 5000)
        m = u.int_in(d["miss_t"], 0, 5000)
        if any(v is None for v in (t, l, s, m)) or l > t or m > t:
            return u.inv(tid, "bad_input")
        rate = rhe(l * 10000, t)
        bad = t - l
        res = {"task_id": tid, "status": "valid"}
        res["life_bps"] = rate
        res["worn_tools"] = bad
        res["list_ready"] = (bad == 0) and (m == 0)
        return res

    CHECK_FNS = {
        "onet-11965-enter-coordinates-hole-locations-program": fn_check_hol,
        "onet-11966-write-programs-language-machine-controller": fn_check_cnc,
        "onet-11968-enter-computer-commands-store-retrieve": fn_check_prt,
        "onet-11969-prepare-geometric-layouts-graphic-displays": fn_check_geo,
        "onet-11970-write-instruction-sheets-cutter-lists": fn_check_cut,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_ogp(tid, d, u):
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
        o = u.int_in(d["orders"], 1, 50000)
        g = u.int_in(d["grouped"], 0, 50000)
        m = u.int_in(d["mat_bps"], 0, 10000)
        s = u.int_in(d["setup_m"], 0, 100000)
        if any(v is None for v in (o, g, m, s)) or g > o:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, o)
        rem = o - g
        res = {"task_id": tid, "status": "valid"}
        res["group_bps"] = rate
        res["ungrouped"] = rem
        res["batch_opt"] = (rem == 0) and (m >= 8500)
        return res

    def fn_check_fsp(tid, d, u):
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
        o = u.int_in(d["ops"], 1, 50000)
        r = u.int_in(d["rec_ok"], 0, 50000)
        s = u.int_in(d["sign_ok"], 0, 50000)
        dv = u.int_in(d["dev_cnt"], 0, 50000)
        if any(v is None for v in (o, r, s, dv)) or r > o or s > r:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, o)
        rs = rhe(s * 10000, o)
        out = {"task_id": tid, "status": "valid"}
        out["rec_bps"] = rr
        out["sign_bps"] = rs
        out["lot_released"] = (s == o) and (dv == 0)
        return out

    def fn_check_psz(tid, d, u):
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
        s = u.int_in(d["sizes"], 1, 100)
        g = u.int_in(d["graded"], 0, 100)
        m = u.int_in(d["seam_mm"], 1, 100)
        t = u.int_in(d["tol_mm"], 1, 50)
        if any(v is None for v in (s, g, m, t)) or g > s:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, s)
        gap = s - g
        res = {"task_id": tid, "status": "valid"}
        res["grade_bps"] = rate
        res["missing_sz"] = gap
        res["pattern_ok"] = (gap == 0) and (m >= t)
        return res

    def fn_check_ska(tid, d, u):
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
        s = u.int_in(d["samples"], 1, 5000)
        m = u.int_in(d["match_s"], 0, 5000)
        q = u.int_in(d["qty_est"], 1, 100000)
        a = u.int_in(d["mat_m2"], 1, 1000)
        if any(v is None for v in (s, m, q, a)) or m > s:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, s)
        area = a * q
        out = {"task_id": tid, "status": "valid"}
        out["match_bps"] = rate
        out["total_m2"] = area
        out["sample_ok"] = m == s
        return out

    def fn_check_iso(tid, d, u):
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
        s = u.int_in(d["steps"], 1, 500)
        v = u.int_in(d["ver_s"], 0, 500)
        l = u.int_in(d["lock_ok"], 0, 500)
        o = u.int_in(d["outage_n"], 0, 500)
        if any(x is None for x in (s, v, l, o)) or v > s or l > s:
            return u.inv(tid, "bad_input")
        rv = rhe(v * 10000, s)
        rl = rhe(l * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rv
        res["lock_bps"] = rl
        res["iso_safe"] = (v == s) and (l == s) and (o == 0)
        return res

    CHECK_FNS = {
        "onet-11971-sort-shop-orders-groups-maximize": fn_check_ogp,
        "onet-12029-record-specifications-production-operations-final": fn_check_fsp,
        "onet-12200-create-master-pattern-each-size": fn_check_psz,
        "onet-12207-examine-sketches-sample-articles-design": fn_check_ska,
        "onet-12300-prepare-switching-orders-isolate-areas": fn_check_iso,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Harness From-To wire table + crimp specs to cut-length & pull-force audit": "mfg-wire-harness-cut-crimp-bom",
  "Production schedule + routing op times to workcenter capacity overload JSON": "mfg-workcenter-routing-cap-sum",
  "Sequential lot inspection pass/fail stream to ANSI/ASQ Z1.4 switching state": "mfg-z14-switching-rule-fsm",
  "Record production data, such as weight and amount of product processed, type of product": "onet-10063-record-production-data-weight-amount",
  "Read work orders to determine quantities and types of products to be baked, dried, or roasted": "onet-10065-read-orders-quantities-types-products",
  "Measure and inspect machined parts to ensure conformance to product specifications": "onet-10078-measure-inspect-machined-parts-conformance",
  "Read work orders or blueprints to determine specified tolerances and sequences of operations for machine setup": "onet-10079-read-orders-blueprints-specified-tolerances",
  "Examine prescriptions, work orders, or broken or used eyeglasses to determine specifications for lenses": "onet-10535-examine-prescriptions-orders-broken-used",
  "Analyze job orders, drawings, blueprints, specifications, printed circuit board pattern films": "onet-11961-analyze-job-orders-drawings-blueprints",
  "Compare encoded tapes or computer printouts with original part specifications and blueprints": "onet-11964-compare-encoded-tapes-computer-printouts",
  "Enter coordinates of hole locations into program memories by depressing pedals or buttons of programmers": "onet-11965-enter-coordinates-hole-locations-program",
  "Write programs in the language of a machine's controller and store programs on media": "onet-11966-write-programs-language-machine-controller",
  "Enter computer commands to store or retrieve parts patterns, graphic displays": "onet-11968-enter-computer-commands-store-retrieve",
  "Prepare geometric layouts from graphic displays": "onet-11969-prepare-geometric-layouts-graphic-displays",
  "Write instruction sheets and cutter lists for a machine's controller": "onet-11970-write-instruction-sheets-cutter-lists",
  "Sort shop orders into groups to maximize materials utilization and minimize machine setup time": "onet-11971-sort-shop-orders-groups-maximize",
  "Record specifications, production operations": "onet-12029-record-specifications-production-operations-final",
  "Create a master pattern for each size within a range of garment sizes": "onet-12200-create-master-pattern-each-size",
  "Examine sketches, sample articles, and design specifications to determine quantities, shapes": "onet-12207-examine-sketches-sample-articles-design",
  "Prepare switching orders that will isolate work areas without causing power outages": "onet-12300-prepare-switching-orders-isolate-areas"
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
