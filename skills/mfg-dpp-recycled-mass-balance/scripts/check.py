#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-dpp-recycled-mass-balance."""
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
  "mfg-dpp-recycled-mass-balance": "mfg-dpp-recycled-mass-balance",
  "mfg-drill-peck-rigid-tap-calc": "mfg-drill-peck-rigid-tap-calc",
  "mfg-dxf-laser-contour-lint": "mfg-dxf-laser-contour-lint",
  "mfg-eco-ecn-bom-effectivity": "mfg-eco-ecn-bom-effectivity",
  "mfg-gas-cylinder-20ft-segregate": "mfg-gas-cylinder-20ft-segregate",
  "mfg-gdt-mmc-bonus-tolerance": "mfg-gdt-mmc-bonus-tolerance",
  "mfg-gerber-rs274x-layer-audit": "mfg-gerber-rs274x-layer-audit",
  "mfg-outside-processing-osp-tie": "mfg-outside-processing-osp-tie",
  "mfg-pcb-impedance-stackup-calc": "mfg-pcb-impedance-stackup-calc",
  "mfg-pcb-panel-vscore-fiducial": "mfg-pcb-panel-vscore-fiducial",
  "mfg-pcn-eol-affected-sku-map": "mfg-pcn-eol-affected-sku-map",
  "mfg-pkg-hierarchy-uom-audit": "mfg-pkg-hierarchy-uom-audit",
  "mfg-robot-tcp-dh-kinematics": "mfg-robot-tcp-dh-kinematics",
  "mfg-shaft-keyway-din6885-calc": "mfg-shaft-keyway-din6885-calc",
  "mfg-sheetmetal-dfm-feature-qa": "mfg-sheetmetal-dfm-feature-qa",
  "mfg-shop-dispatch-edd-spt-seq": "mfg-shop-dispatch-edd-spt-seq",
  "mfg-weibull-b10-life-fit": "mfg-weibull-b10-life-fit",
  "mfg-weld-heat-input-wps-audit": "mfg-weld-heat-input-wps-audit",
  "mfg-wip-yield-scrap-variance": "mfg-wip-yield-scrap-variance",
  "mfg-wire-edm-skim-offset-calc": "mfg-wire-edm-skim-offset-calc"
}
REQ_FIELDS = {
  "mfg-dpp-recycled-mass-balance": [
    "tot_g",
    "pcr_g",
    "pir_g",
    "min_bps"
  ],
  "mfg-drill-peck-rigid-tap-calc": [
    "depth_um",
    "dia_um",
    "pitch_um",
    "rpm_val"
  ],
  "mfg-dxf-laser-contour-lint": [
    "ents",
    "open_c",
    "zero_l",
    "dup_l"
  ],
  "mfg-eco-ecn-bom-effectivity": [
    "items",
    "eff_in",
    "rev_ok",
    "overlap"
  ],
  "mfg-gas-cylinder-20ft-segregate": [
    "pairs",
    "dist_ft",
    "min_ft",
    "wall_cnt"
  ],
  "mfg-gdt-mmc-bonus-tolerance": [
    "base_um",
    "act_um",
    "mmc_um",
    "pos_um"
  ],
  "mfg-gerber-rs274x-layer-audit": [
    "archive_spec",
    "layer_count"
  ],
  "mfg-outside-processing-osp-tie": [
    "sent_u",
    "good_u",
    "scrap_u",
    "rate_cts"
  ],
  "mfg-pcb-impedance-stackup-calc": [
    "tgt_ohm",
    "calc_ohm",
    "tol_bps",
    "layers_n"
  ],
  "mfg-pcb-panel-vscore-fiducial": [
    "cols_n",
    "rows_n",
    "fid_cnt",
    "rail_mm"
  ],
  "mfg-pcn-eol-affected-sku-map": [
    "pcn_alerts",
    "bom_where_used"
  ],
  "mfg-pkg-hierarchy-uom-audit": [
    "inner_u",
    "case_in",
    "pal_cs",
    "lbl_ok"
  ],
  "mfg-robot-tcp-dh-kinematics": [
    "reach_mm",
    "tgt_mm",
    "jnt_ok",
    "axes_n"
  ],
  "mfg-shaft-keyway-din6885-calc": [
    "trq_nm",
    "dia_mm",
    "key_len",
    "max_n_mm"
  ],
  "mfg-sheetmetal-dfm-feature-qa": [
    "thk_um",
    "bend_um",
    "hole_um",
    "flg_um"
  ],
  "mfg-shop-dispatch-edd-spt-seq": [
    "jobs",
    "late_j",
    "proc_h",
    "due_h"
  ],
  "mfg-weibull-b10-life-fit": [
    "units_t",
    "fail_n",
    "b10_hrs",
    "req_hrs"
  ],
  "mfg-weld-heat-input-wps-audit": [
    "amps",
    "volts",
    "ipm_x10",
    "max_kj"
  ],
  "mfg-wip-yield-scrap-variance": [
    "start_u",
    "good_u",
    "scrap_u",
    "std_cts"
  ],
  "mfg-wire-edm-skim-offset-calc": [
    "wire_um",
    "gap_um",
    "skims_n",
    "thk_mm"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-dpp-recycled-mass-balance": [
    "min_bps",
    "pcr_g",
    "pir_g",
    "tot_g"
  ],
  "mfg-drill-peck-rigid-tap-calc": [
    "depth_um",
    "dia_um",
    "pitch_um",
    "rpm_val"
  ],
  "mfg-dxf-laser-contour-lint": [
    "dup_l",
    "ents",
    "open_c",
    "zero_l"
  ],
  "mfg-eco-ecn-bom-effectivity": [
    "eff_in",
    "items",
    "overlap",
    "rev_ok"
  ],
  "mfg-gas-cylinder-20ft-segregate": [
    "dist_ft",
    "min_ft",
    "pairs",
    "wall_cnt"
  ],
  "mfg-gdt-mmc-bonus-tolerance": [
    "act_um",
    "base_um",
    "mmc_um",
    "pos_um"
  ],
  "mfg-gerber-rs274x-layer-audit": [
    "archive_spec",
    "layer_count"
  ],
  "mfg-outside-processing-osp-tie": [
    "good_u",
    "rate_cts",
    "scrap_u",
    "sent_u"
  ],
  "mfg-pcb-impedance-stackup-calc": [
    "calc_ohm",
    "layers_n",
    "tgt_ohm",
    "tol_bps"
  ],
  "mfg-pcb-panel-vscore-fiducial": [
    "cols_n",
    "fid_cnt",
    "rail_mm",
    "rows_n"
  ],
  "mfg-pcn-eol-affected-sku-map": [
    "bom_where_used",
    "pcn_alerts"
  ],
  "mfg-pkg-hierarchy-uom-audit": [
    "case_in",
    "inner_u",
    "lbl_ok",
    "pal_cs"
  ],
  "mfg-robot-tcp-dh-kinematics": [
    "axes_n",
    "jnt_ok",
    "reach_mm",
    "tgt_mm"
  ],
  "mfg-shaft-keyway-din6885-calc": [
    "dia_mm",
    "key_len",
    "max_n_mm",
    "trq_nm"
  ],
  "mfg-sheetmetal-dfm-feature-qa": [
    "bend_um",
    "flg_um",
    "hole_um",
    "thk_um"
  ],
  "mfg-shop-dispatch-edd-spt-seq": [
    "due_h",
    "jobs",
    "late_j",
    "proc_h"
  ],
  "mfg-weibull-b10-life-fit": [
    "b10_hrs",
    "fail_n",
    "req_hrs",
    "units_t"
  ],
  "mfg-weld-heat-input-wps-audit": [
    "amps",
    "ipm_x10",
    "max_kj",
    "volts"
  ],
  "mfg-wip-yield-scrap-variance": [
    "good_u",
    "scrap_u",
    "start_u",
    "std_cts"
  ],
  "mfg-wire-edm-skim-offset-calc": [
    "gap_um",
    "skims_n",
    "thk_mm",
    "wire_um"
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
        "dpp_rec": "mfg-dpp-recycled-mass-balance",
        "drl_tap": "mfg-drill-peck-rigid-tap-calc",
        "dxf_lnt": "mfg-dxf-laser-contour-lint",
        "eco_bom": "mfg-eco-ecn-bom-effectivity",
        "gas_seg": "mfg-gas-cylinder-20ft-segregate",
    }

    def fn_check_dpp(tid, d, u):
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
        t = u.int_in(d["tot_g"], 1, 10**8)
        c = u.int_in(d["pcr_g"], 0, 10**8)
        i = u.int_in(d["pir_g"], 0, 10**8)
        m = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (t, c, i, m)) or c + i > t:
            return u.inv(tid, "bad_input")
        sm = c + i
        rate = rhe(sm * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["recycled_g"] = sm
        res["rec_bps"] = rate
        res["dpp_pass"] = rate >= m
        return res

    def fn_check_drl(tid, d, u):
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
        z = u.int_in(d["depth_um"], 1000, 500000)
        dia = u.int_in(d["dia_um"], 500, 100000)
        p = u.int_in(d["pitch_um"], 200, 20000)
        r = u.int_in(d["rpm_val"], 50, 20000)
        if any(v is None for v in (z, dia, p, r)):
            return u.inv(tid, "bad_input")
        cone = rhe(300 * dia, 1000)
        thru = z + cone
        fd = rhe(p * r, 1000)
        out = {"task_id": tid, "status": "valid"}
        out["tip_um"] = cone
        out["total_z_um"] = thru
        out["feed_mm_min"] = fd
        return out

    def fn_check_dxf(tid, d, u):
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
        e = u.int_in(d["ents"], 1, 500000)
        o = u.int_in(d["open_c"], 0, 50000)
        z = u.int_in(d["zero_l"], 0, 50000)
        x = u.int_in(d["dup_l"], 0, 50000)
        if any(v is None for v in (e, o, z, x)) or o + z + x > e:
            return u.inv(tid, "bad_input")
        defects = o + z + x
        rate = rhe((e - defects) * 10000, e)
        res = {"task_id": tid, "status": "valid"}
        res["bad_ents"] = defects
        res["clean_bps"] = rate
        res["cut_ready"] = defects == 0
        return res

    def fn_check_eco(tid, d, u):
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
        n = u.int_in(d["items"], 1, 50000)
        e = u.int_in(d["eff_in"], 0, 50000)
        r = u.int_in(d["rev_ok"], 0, 50000)
        o = u.int_in(d["overlap"], 0, 50000)
        if any(v is None for v in (n, e, r, o)) or max(e, r, o) > n:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, n)
        re_ = rhe(e * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["rev_bps"] = rr
        out["eff_bps"] = re_
        out["bom_clean"] = (r == n) and (o == 0)
        return out

    def fn_check_gas(tid, d, u):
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
        p = u.int_in(d["pairs"], 1, 5000)
        dt = u.int_in(d["dist_ft"], 0, 1000)
        m = u.int_in(d["min_ft"], 1, 100)
        w = u.int_in(d["wall_cnt"], 0, 5000)
        if any(v is None for v in (p, dt, m, w)) or w > p:
            return u.inv(tid, "bad_input")
        gap = m - dt if m > dt else 0
        rate = rhe(w * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["ft_short"] = gap
        res["wall_bps"] = rate
        res["osha_pass"] = (dt >= m) or (w == p)
        return res

    CHECK_FNS = {
        "mfg-dpp-recycled-mass-balance": fn_check_dpp,
        "mfg-drill-peck-rigid-tap-calc": fn_check_drl,
        "mfg-dxf-laser-contour-lint": fn_check_dxf,
        "mfg-eco-ecn-bom-effectivity": fn_check_eco,
        "mfg-gas-cylinder-20ft-segregate": fn_check_gas,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "gdt_mmc": "mfg-gdt-mmc-bonus-tolerance",
        "grb_lay": "mfg-gerber-rs274x-layer-audit",
        "osp_tie": "mfg-outside-processing-osp-tie",
        "pcb_imp": "mfg-pcb-impedance-stackup-calc",
        "pcb_pnl": "mfg-pcb-panel-vscore-fiducial",
    }

    def fn_check_gdt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_um"], 1, 50000)
        a = u.int_in(d["act_um"], 100, 500000)
        m = u.int_in(d["mmc_um"], 100, 500000)
        p = u.int_in(d["pos_um"], 0, 50000)
        if any(v is None for v in (b, a, m, p)) or a < m:
            return u.inv(tid, "bad_input")
        bn = a - m
        lim = b + bn
        res = {"task_id": tid, "status": "valid"}
        res["bonus_um"] = bn
        res["allow_um"] = lim
        res["gdt_pass"] = p <= lim
        return res

    def fn_check_grb(tid, d, u):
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
        n_ly = u.int_in(d["layer_count"], 2, 16)
        txt = d["archive_spec"]
        if n_ly is None or n_ly % 2 != 0:
            return u.inv(tid, "bad_input")
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        allowed_tf = {"SM_Top", "SM_Bot", "SS_Top", "SS_Bot", "Paste_Top", "Paste_Bot", "Drill", "Edge"}
        for i in range(1, 17):
            allowed_tf.add("Cu_L" + str(i))
        chunks = body.split("|")
        if len(chunks) > 100:
            return u.inv(tid, "bad_input")
        seen_f = set()
        seen_tf = set()
        for ch in chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 2 or "file" not in mp or "tf" not in mp:
                return u.inv(tid, "bad_input")
            fname, tag = mp["file"], mp["tf"]
            if len(fname) > 48 or " " in fname or fname in seen_f or tag not in allowed_tf:
                return u.inv(tid, "bad_input")
            seen_f.add(fname)
            seen_tf.add(tag)
        need_cu = ["Cu_L" + str(i) for i in range(1, n_ly + 1)]
        have_cu = sum(1 for x in need_cu if x in seen_tf)
        need_all = set(need_cu) | {"SM_Top", "SM_Bot", "Drill", "Edge"}
        miss_l = sorted(x for x in need_all if x not in seen_tf)
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(seen_f),
            "copper_present": have_cu,
            "layer_bps": rhe(have_cu * 10000, n_ly),
            "missing_layers": miss_l,
            "fab_ready": len(miss_l) == 0,
        }

    def fn_check_osp(tid, d, u):
        def rhe(n, q):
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
        s = u.int_in(d["sent_u"], 1, 500000)
        g = u.int_in(d["good_u"], 0, 500000)
        sc = u.int_in(d["scrap_u"], 0, 500000)
        r = u.int_in(d["rate_cts"], 1, 100000)
        if any(v is None for v in (s, g, sc, r)) or g + sc > s:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, s)
        cost = r * g
        res = {"task_id": tid, "status": "valid"}
        res["yield_bps"] = rate
        res["bill_cts"] = cost
        res["lot_tied"] = (g + sc) == s
        return res

    def fn_check_imp(tid, d, u):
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
        t = u.int_in(d["tgt_ohm"], 10, 500)
        c = u.int_in(d["calc_ohm"], 10, 500)
        tol = u.int_in(d["tol_bps"], 100, 3000)
        l = u.int_in(d["layers_n"], 2, 64)
        if any(v is None for v in (t, c, tol, l)):
            return u.inv(tid, "bad_input")
        df = c - t if c >= t else t - c
        rate = rhe(df * 10000, t)
        out = {"task_id": tid, "status": "valid"}
        out["ohm_diff"] = df
        out["err_bps"] = rate
        out["z0_pass"] = rate <= tol
        return out

    def fn_check_pnl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cols_n"], 1, 100)
        r = u.int_in(d["rows_n"], 1, 100)
        f = u.int_in(d["fid_cnt"], 0, 20)
        m = u.int_in(d["rail_mm"], 0, 50)
        if any(v is None for v in (c, r, f, m)):
            return u.inv(tid, "bad_input")
        tot = r * c
        gap = 5 - m if m < 5 else 0
        res = {"task_id": tid, "status": "valid"}
        res["boards_up"] = tot
        res["rail_gap"] = gap
        res["smt_pass"] = (f >= 3) and (m >= 5)
        return res

    CHECK_FNS = {
        "mfg-gdt-mmc-bonus-tolerance": fn_check_gdt,
        "mfg-gerber-rs274x-layer-audit": fn_check_grb,
        "mfg-outside-processing-osp-tie": fn_check_osp,
        "mfg-pcb-impedance-stackup-calc": fn_check_imp,
        "mfg-pcb-panel-vscore-fiducial": fn_check_pnl,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pcn_sku": "mfg-pcn-eol-affected-sku-map",
        "pkg_uom": "mfg-pkg-hierarchy-uom-audit",
        "rob_tcp": "mfg-robot-tcp-dh-kinematics",
        "shf_key": "mfg-shaft-keyway-din6885-calc",
        "shm_dfm": "mfg-sheetmetal-dfm-feature-qa",
    }

    def fn_check_pcn(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        p_raw, b_raw = d["pcn_alerts"], d["bom_where_used"]
        for txt in (p_raw, b_raw):
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            st = txt.strip()
            if len(st) < 1 or len(st) > 2000:
                return u.inv(tid, "bad_input")
        al_map = {}
        p_chunks = p_raw.strip().split("|")
        if len(p_chunks) > 200:
            return u.inv(tid, "bad_input")
        for ch in p_chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 4 or not all(k in mp for k in ("mpn", "stat", "ltb", "alt")):
                return u.inv(tid, "bad_input")
            m_id, st_v, al_v = mp["mpn"], mp["stat"], mp["alt"]
            lt_d = u.csv_int(mp["ltb"], 0, 1800)
            if lt_d is None or st_v not in ("EOL", "NRND", "ACTIVE") or len(m_id) > 40 or len(al_v) > 40 or " " in m_id or " " in al_v or m_id in al_map:
                return u.inv(tid, "bad_input")
            al_map[m_id] = (st_v, lt_d, al_v)
        b_chunks = b_raw.strip().split("|")
        if len(b_chunks) > 200:
            return u.inv(tid, "bad_input")
        sku_set = set()
        imp_l = []
        exp_l = []
        for ch in b_chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 2 or "sku" not in mp or "mpns" not in mp:
                return u.inv(tid, "bad_input")
            sk = mp["sku"]
            parts = [x.strip() for x in mp["mpns"].split(",") if x.strip()]
            if not parts or len(sk) > 40 or " " in sk or sk in sku_set:
                return u.inv(tid, "bad_input")
            sku_set.add(sk)
            is_hit = False
            is_exp = False
            for p in parts:
                info = al_map.get(p)
                if info is not None and info[0] != "ACTIVE":
                    is_hit = True
                    if info[2] == "none" and info[1] < 90:
                        is_exp = True
            if is_hit:
                imp_l.append(sk)
            if is_exp:
                exp_l.append(sk)
        return {
            "task_id": tid,
            "status": "valid",
            "sku_count": len(sku_set),
            "impacted_skus": sorted(imp_l),
            "exposed_skus": sorted(exp_l),
            "impact_bps": rhe(len(imp_l) * 10000, len(sku_set)),
            "mitigated": len(exp_l) == 0,
        }

    def fn_check_pkg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inner_u"], 1, 500)
        c = u.int_in(d["case_in"], 1, 200)
        p = u.int_in(d["pal_cs"], 1, 500)
        l = u.int_in(d["lbl_ok"], 0, 10)
        if any(v is None for v in (i, c, p, l)):
            return u.inv(tid, "bad_input")
        cs = c * i
        pl = p * cs
        out = {"task_id": tid, "status": "valid"}
        out["units_case"] = cs
        out["units_pallet"] = pl
        out["uom_ok"] = l >= 3
        return out

    def fn_check_rob(tid, d, u):
        def rhe(n, q):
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
        r = u.int_in(d["reach_mm"], 100, 10000)
        t = u.int_in(d["tgt_mm"], 1, 15000)
        j = u.int_in(d["jnt_ok"], 0, 12)
        a = u.int_in(d["axes_n"], 1, 12)
        if any(v is None for v in (r, t, j, a)) or j > a:
            return u.inv(tid, "bad_input")
        diff = r - t
        rate = rhe(j * 10000, a)
        res = {"task_id": tid, "status": "valid"}
        res["reach_margin"] = diff
        res["jnt_bps"] = rate
        res["pose_valid"] = (r >= t) and (j == a)
        return res

    def fn_check_shf(tid, d, u):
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
        t = u.int_in(d["trq_nm"], 1, 100000)
        dm = u.int_in(d["dia_mm"], 6, 1000)
        k = u.int_in(d["key_len"], 5, 1000)
        m = u.int_in(d["max_n_mm"], 1, 100000)
        if any(v is None for v in (t, dm, k, m)):
            return u.inv(tid, "bad_input")
        ft = rhe(t * 2000, dm)
        ld = rhe(ft, k)
        out = {"task_id": tid, "status": "valid"}
        out["tang_force_n"] = ft
        out["load_n_mm"] = ld
        out["key_pass"] = ld <= m
        return out

    def fn_check_smf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["thk_um"], 200, 25000)
        b = u.int_in(d["bend_um"], 100, 100000)
        h = u.int_in(d["hole_um"], 100, 100000)
        f = u.int_in(d["flg_um"], 500, 500000)
        if any(v is None for v in (t, b, h, f)):
            return u.inv(tid, "bad_input")
        req_f = t * 4
        res = {"task_id": tid, "status": "valid"}
        res["min_flange_um"] = req_f
        res["bend_ok"] = b >= t
        res["dfm_pass"] = (b >= t) and (h >= t) and (f >= req_f)
        return res

    CHECK_FNS = {
        "mfg-pcn-eol-affected-sku-map": fn_check_pcn,
        "mfg-pkg-hierarchy-uom-audit": fn_check_pkg,
        "mfg-robot-tcp-dh-kinematics": fn_check_rob,
        "mfg-shaft-keyway-din6885-calc": fn_check_shf,
        "mfg-sheetmetal-dfm-feature-qa": fn_check_smf,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "shp_dsp": "mfg-shop-dispatch-edd-spt-seq",
        "wbl_b10": "mfg-weibull-b10-life-fit",
        "wld_wps": "mfg-weld-heat-input-wps-audit",
        "wip_yld": "mfg-wip-yield-scrap-variance",
        "edm_skm": "mfg-wire-edm-skim-offset-calc",
    }

    def fn_check_dsp2(tid, d, u):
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
        j = u.int_in(d["jobs"], 1, 5000)
        l = u.int_in(d["late_j"], 0, 5000)
        p = u.int_in(d["proc_h"], 1, 100000)
        du = u.int_in(d["due_h"], 1, 100000)
        if any(v is None for v in (j, l, p, du)) or l > j:
            return u.inv(tid, "bad_input")
        rate = rhe((j - l) * 10000, j)
        cr = rhe(du * 100, p)
        res = {"task_id": tid, "status": "valid"}
        res["on_time_bps"] = rate
        res["cr_x100"] = cr
        res["sched_ok"] = (l == 0) and (cr >= 100)
        return res

    def fn_check_wbl(tid, d, u):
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
        n = u.int_in(d["units_t"], 1, 100000)
        f = u.int_in(d["fail_n"], 0, 100000)
        b = u.int_in(d["b10_hrs"], 1, 10**7)
        r = u.int_in(d["req_hrs"], 1, 10**7)
        if any(v is None for v in (n, f, b, r)) or f > n:
            return u.inv(tid, "bad_input")
        rate = rhe(f * 10000, n)
        diff = b - r
        out = {"task_id": tid, "status": "valid"}
        out["fail_bps"] = rate
        out["b10_margin"] = diff
        out["rel_pass"] = (b >= r) and (rate <= 1000)
        return out

    def fn_check_wld(tid, d, u):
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
        a = u.int_in(d["amps"], 10, 2000)
        v = u.int_in(d["volts"], 5, 100)
        s = u.int_in(d["ipm_x10"], 10, 2000)
        m = u.int_in(d["max_kj"], 1, 500)
        if any(x is None for x in (a, v, s, m)):
            return u.inv(tid, "bad_input")
        hi = rhe(6 * a * v, s)
        res = {"task_id": tid, "status": "valid"}
        res["kj_in_x10"] = hi
        res["wps_pass"] = hi <= 10 * m
        return res

    def fn_check_wip(tid, d, u):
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
        s = u.int_in(d["start_u"], 1, 500000)
        g = u.int_in(d["good_u"], 0, 500000)
        x = u.int_in(d["scrap_u"], 0, 500000)
        c = u.int_in(d["std_cts"], 1, 1000000)
        if any(v is None for v in (s, g, x, c)) or g + x > s:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, s)
        loss = c * x
        rem = s - (g + x)
        out = {"task_id": tid, "status": "valid"}
        out["yield_bps"] = rate
        out["scrap_cts"] = loss
        out["wip_rem"] = rem
        return out

    def fn_check_edm(tid, d, u):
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
        w = u.int_in(d["wire_um"], 50, 500)
        g = u.int_in(d["gap_um"], 5, 200)
        s = u.int_in(d["skims_n"], 0, 10)
        t = u.int_in(d["thk_mm"], 1, 500)
        if any(v is None for v in (w, g, s, t)):
            return u.inv(tid, "bad_input")
        rad = rhe(w, 2)
        off = rad + g
        res = {"task_id": tid, "status": "valid"}
        res["offset_um"] = off
        res["total_passes"] = 1 + s
        res["fine_finish"] = s >= 2
        return res

    CHECK_FNS = {
        "mfg-shop-dispatch-edd-spt-seq": fn_check_dsp2,
        "mfg-weibull-b10-life-fit": fn_check_wbl,
        "mfg-weld-heat-input-wps-audit": fn_check_wld,
        "mfg-wip-yield-scrap-variance": fn_check_wip,
        "mfg-wire-edm-skim-offset-calc": fn_check_edm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Multi-level BOM + supplier PCR/PIR % certs to Product Passport mass balance": "mfg-dpp-recycled-mass-balance",
  "Hole depth, drill point angle & thread pitch to breakthrough & G84 tap feed": "mfg-drill-peck-rigid-tap-calc",
  "2D CAD DXF entity dump to open contour, zero-length & duplicate-line lint": "mfg-dxf-laser-contour-lint",
  "ECO redline BOM delta + serial cut-in ranges to effective assembly config": "mfg-eco-ecn-bom-effectivity",
  "Shop compressed-gas rack inventory coordinates to OSHA 20-ft oxygen-fuel QA": "mfg-gas-cylinder-20ft-segregate",
  "ASME Y14.5 true-position & MMC hole/pin measurements to bonus-tol pass/fail": "mfg-gdt-mmc-bonus-tolerance",
  "PCB Gerber RS-274X/X2 archive file list & headers to layer-stack completeness": "mfg-gerber-rs274x-layer-audit",
  "Subcontract plating/anodize POs + lot slips to OSP yield & billing tie-out": "mfg-outside-processing-osp-tie",
  "PCB layer dielectric Er/H, trace W/S & copper oz to target Z0/Zdiff check": "mfg-pcb-impedance-stackup-calc",
  "PCB panelization array dims + mouse-bite/V-score specs to SMT line DFM QA": "mfg-pcb-panel-vscore-fiducial",
  "Distributor PCN/PDN XML alerts + where-used BOM to impacted finished SKUs": "mfg-pcn-eol-affected-sku-map",
  "Finished-goods packaging BOM to inner-pack, master-case & label UOM check": "mfg-pkg-hierarchy-uom-audit",
  "6-axis robot joint angles + DH link table to TCP pose & workspace reach QA": "mfg-robot-tcp-dh-kinematics",
  "Shaft torque, RPM & diameter to DIN 6885/ANSI B17.1 key shear & crush check": "mfg-shaft-keyway-din6885-calc",
  "Sheet-metal CAD feature list (thickness, holes, flanges) to DFM bend rules": "mfg-sheetmetal-dfm-feature-qa",
  "Job-shop queue (process time, due date) to EDD/SPT/CR dispatch & lateness": "mfg-shop-dispatch-edd-spt-seq",
  "Field failure & right-censored suspension hours to Weibull beta, eta & B10": "mfg-weibull-b10-life-fit",
  "Weld pass logs (amps, volts, travel ipm, preheat) to kJ/in & AWS WPS audit": "mfg-weld-heat-input-wps-audit",
  "Shop-order operation move/scrap tickets to WIP yield & rework cost variance": "mfg-wip-yield-scrap-variance",
  "Wire-EDM die thickness, wire dia & skim passes to spark-gap offset & wire kg": "mfg-wire-edm-skim-offset-calc"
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
