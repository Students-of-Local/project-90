#!/usr/bin/env python3
"""Deterministic renderer for mfg-dpp-recycled-mass-balance."""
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

    def fn_render_dpp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tg = u.int_in(d["tot_g"], 1, 10**8)
        pc = u.int_in(d["pcr_g"], 0, 10**8)
        pi = u.int_in(d["pir_g"], 0, 10**8)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (tg, pc, pi, mb) or pc + pi > tg:
            return u.inv(tid, "bad_input")
        rec_g = pc + pi
        rbps = u.div_he(rec_g * 10000, tg)
        return {
            "task_id": tid,
            "status": "valid",
            "recycled_g": rec_g,
            "rec_bps": rbps,
            "dpp_pass": rbps >= mb,
        }

    def fn_render_drl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dp = u.int_in(d["depth_um"], 1000, 500000)
        di = u.int_in(d["dia_um"], 500, 100000)
        pt = u.int_in(d["pitch_um"], 200, 20000)
        rp = u.int_in(d["rpm_val"], 50, 20000)
        if None in (dp, di, pt, rp):
            return u.inv(tid, "bad_input")
        tip_um = u.div_he(di * 300, 1000)
        tot_z = dp + tip_um
        feed_mm = u.div_he(rp * pt, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "tip_um": tip_um,
            "total_z_um": tot_z,
            "feed_mm_min": feed_mm,
        }

    def fn_render_dxf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["ents"], 1, 500000)
        oc = u.int_in(d["open_c"], 0, 50000)
        zl = u.int_in(d["zero_l"], 0, 50000)
        dl = u.int_in(d["dup_l"], 0, 50000)
        if None in (en, oc, zl, dl) or oc + zl + dl > en:
            return u.inv(tid, "bad_input")
        bad = oc + zl + dl
        cbps = u.div_he((en - bad) * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_ents": bad,
            "clean_bps": cbps,
            "cut_ready": bad == 0,
        }

    def fn_render_eco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 50000)
        ei = u.int_in(d["eff_in"], 0, 50000)
        ro = u.int_in(d["rev_ok"], 0, 50000)
        ov = u.int_in(d["overlap"], 0, 50000)
        if None in (it, ei, ro, ov) or ei > it or ro > it or ov > it:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, it)
        ebps = u.div_he(ei * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "eff_bps": ebps,
            "bom_clean": ro == it and ov == 0,
        }

    def fn_render_gas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["pairs"], 1, 5000)
        df = u.int_in(d["dist_ft"], 0, 1000)
        mf = u.int_in(d["min_ft"], 1, 100)
        wc = u.int_in(d["wall_cnt"], 0, 5000)
        if None in (pr, df, mf, wc) or wc > pr:
            return u.inv(tid, "bad_input")
        short = max(0, mf - df)
        wbps = u.div_he(wc * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "ft_short": short,
            "wall_bps": wbps,
            "osha_pass": short == 0 or wc == pr,
        }

    RENDER_FNS = {
        "mfg-dpp-recycled-mass-balance": fn_render_dpp,
        "mfg-drill-peck-rigid-tap-calc": fn_render_drl,
        "mfg-dxf-laser-contour-lint": fn_render_dxf,
        "mfg-eco-ecn-bom-effectivity": fn_render_eco,
        "mfg-gas-cylinder-20ft-segregate": fn_render_gas,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "gdt_mmc": "mfg-gdt-mmc-bonus-tolerance",
        "grb_lay": "mfg-gerber-rs274x-layer-audit",
        "osp_tie": "mfg-outside-processing-osp-tie",
        "pcb_imp": "mfg-pcb-impedance-stackup-calc",
        "pcb_pnl": "mfg-pcb-panel-vscore-fiducial",
    }

    def fn_render_gdt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bs = u.int_in(d["base_um"], 1, 50000)
        ac = u.int_in(d["act_um"], 100, 500000)
        mm = u.int_in(d["mmc_um"], 100, 500000)
        ps = u.int_in(d["pos_um"], 0, 50000)
        if None in (bs, ac, mm, ps) or ac < mm:
            return u.inv(tid, "bad_input")
        bonus = ac - mm
        allow = bs + bonus
        return {
            "task_id": tid,
            "status": "valid",
            "bonus_um": bonus,
            "allow_um": allow,
            "gdt_pass": ps <= allow,
        }

    def fn_render_grb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ly = u.int_in(d["layer_count"], 2, 16)
        raw = d["archive_spec"]
        if ly is None or (ly % 2) != 0:
            return u.inv(tid, "bad_input")
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
            return u.inv(tid, "bad_input")
        valid_tf = {f"Cu_L{i}" for i in range(1, 17)} | {"SM_Top", "SM_Bot", "SS_Top", "SS_Bot", "Paste_Top", "Paste_Bot", "Drill", "Edge"}
        recs = [p.strip() for p in raw.strip().split("|")]
        if not recs or len(recs) > 100 or any(not p for p in recs):
            return u.inv(tid, "bad_input")
        files = set()
        tfs = set()
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"file", "tf"}:
                return u.inv(tid, "bad_input")
            fn, tf = kv["file"], kv["tf"]
            if len(fn) > 48 or " " in fn or fn in files or tf not in valid_tf:
                return u.inv(tid, "bad_input")
            files.add(fn)
            tfs.add(tf)
        req_cu = {f"Cu_L{i}" for i in range(1, ly + 1)}
        req_all = req_cu | {"SM_Top", "SM_Bot", "Drill", "Edge"}
        cu_pres = len(req_cu & tfs)
        missing = sorted(req_all - tfs)
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(files),
            "copper_present": cu_pres,
            "layer_bps": u.div_he(cu_pres * 10000, ly),
            "missing_layers": missing,
            "fab_ready": len(missing) == 0,
        }

    def fn_render_osp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        su = u.int_in(d["sent_u"], 1, 500000)
        gu = u.int_in(d["good_u"], 0, 500000)
        sc = u.int_in(d["scrap_u"], 0, 500000)
        rc = u.int_in(d["rate_cts"], 1, 100000)
        if None in (su, gu, sc, rc) or gu + sc > su:
            return u.inv(tid, "bad_input")
        unacct = su - gu - sc
        ybps = u.div_he(gu * 10000, su)
        return {
            "task_id": tid,
            "status": "valid",
            "yield_bps": ybps,
            "bill_cts": gu * rc,
            "lot_tied": unacct == 0,
        }

    def fn_render_imp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        to = u.int_in(d["tgt_ohm"], 10, 500)
        co = u.int_in(d["calc_ohm"], 10, 500)
        tb = u.int_in(d["tol_bps"], 100, 3000)
        ln = u.int_in(d["layers_n"], 2, 64)
        if None in (to, co, tb, ln):
            return u.inv(tid, "bad_input")
        err_bps = u.div_he(abs(co - to) * 10000, to)
        return {
            "task_id": tid,
            "status": "valid",
            "ohm_diff": abs(co - to),
            "err_bps": err_bps,
            "z0_pass": err_bps <= tb,
        }

    def fn_render_pnl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["cols_n"], 1, 100)
        rw = u.int_in(d["rows_n"], 1, 100)
        fc = u.int_in(d["fid_cnt"], 0, 20)
        rm = u.int_in(d["rail_mm"], 0, 50)
        if None in (cl, rw, fc, rm):
            return u.inv(tid, "bad_input")
        up_cnt = cl * rw
        return {
            "task_id": tid,
            "status": "valid",
            "boards_up": up_cnt,
            "rail_gap": max(0, 5 - rm),
            "smt_pass": fc >= 3 and rm >= 5,
        }

    RENDER_FNS = {
        "mfg-gdt-mmc-bonus-tolerance": fn_render_gdt,
        "mfg-gerber-rs274x-layer-audit": fn_render_grb,
        "mfg-outside-processing-osp-tie": fn_render_osp,
        "mfg-pcb-impedance-stackup-calc": fn_render_imp,
        "mfg-pcb-panel-vscore-fiducial": fn_render_pnl,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pcn_sku": "mfg-pcn-eol-affected-sku-map",
        "pkg_uom": "mfg-pkg-hierarchy-uom-audit",
        "rob_tcp": "mfg-robot-tcp-dh-kinematics",
        "shf_key": "mfg-shaft-keyway-din6885-calc",
        "shm_dfm": "mfg-sheetmetal-dfm-feature-qa",
    }

    def fn_render_pcn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pa, bw = d["pcn_alerts"], d["bom_where_used"]
        for raw in (pa, bw):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
        alerts = {}
        arecs = [p.strip() for p in pa.strip().split("|")]
        if not arecs or len(arecs) > 200 or any(not p for p in arecs):
            return u.inv(tid, "bad_input")
        for rec in arecs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"mpn", "stat", "ltb", "alt"}:
                return u.inv(tid, "bad_input")
            mpn, stat, alt = kv["mpn"], kv["stat"], kv["alt"]
            ltb = u.csv_int(kv["ltb"], 0, 1800)
            if ltb is None or stat not in ("EOL", "NRND", "ACTIVE") or len(mpn) > 40 or len(alt) > 40 or " " in mpn or " " in alt or mpn in alerts:
                return u.inv(tid, "bad_input")
            alerts[mpn] = (stat, ltb, alt)
        brecs = [p.strip() for p in bw.strip().split("|")]
        if not brecs or len(brecs) > 200 or any(not p for p in brecs):
            return u.inv(tid, "bad_input")
        skus = set()
        impacted = []
        exposed = []
        for rec in brecs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"sku", "mpns"}:
                return u.inv(tid, "bad_input")
            sku = kv["sku"]
            mpns = [m.strip() for m in kv["mpns"].split(",") if m.strip()]
            if not mpns or len(sku) > 40 or " " in sku or sku in skus:
                return u.inv(tid, "bad_input")
            skus.add(sku)
            hit = False
            exp = False
            for m in mpns:
                if m in alerts:
                    st, ltb, alt = alerts[m]
                    if st in ("EOL", "NRND"):
                        hit = True
                        if alt == "none" and ltb < 90:
                            exp = True
            if hit:
                impacted.append(sku)
            if exp:
                exposed.append(sku)
        return {
            "task_id": tid,
            "status": "valid",
            "sku_count": len(skus),
            "impacted_skus": sorted(impacted),
            "exposed_skus": sorted(exposed),
            "impact_bps": u.div_he(len(impacted) * 10000, len(skus)),
            "mitigated": len(exposed) == 0,
        }

    def fn_render_pkg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iu = u.int_in(d["inner_u"], 1, 500)
        ci = u.int_in(d["case_in"], 1, 200)
        pc = u.int_in(d["pal_cs"], 1, 500)
        lo = u.int_in(d["lbl_ok"], 0, 10)
        if None in (iu, ci, pc, lo):
            return u.inv(tid, "bad_input")
        u_case = iu * ci
        u_pal = u_case * pc
        return {
            "task_id": tid,
            "status": "valid",
            "units_case": u_case,
            "units_pallet": u_pal,
            "uom_ok": lo >= 3,
        }

    def fn_render_rob(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["reach_mm"], 100, 10000)
        tm = u.int_in(d["tgt_mm"], 1, 15000)
        jo = u.int_in(d["jnt_ok"], 0, 12)
        ax = u.int_in(d["axes_n"], 1, 12)
        if None in (rm, tm, jo, ax) or jo > ax:
            return u.inv(tid, "bad_input")
        margin = rm - tm
        jbps = u.div_he(jo * 10000, ax)
        return {
            "task_id": tid,
            "status": "valid",
            "reach_margin": margin,
            "jnt_bps": jbps,
            "pose_valid": margin >= 0 and jo == ax,
        }

    def fn_render_shf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tq = u.int_in(d["trq_nm"], 1, 100000)
        dm = u.int_in(d["dia_mm"], 6, 1000)
        kl = u.int_in(d["key_len"], 5, 1000)
        mx = u.int_in(d["max_n_mm"], 1, 100000)
        if None in (tq, dm, kl, mx):
            return u.inv(tid, "bad_input")
        force_n = u.div_he(2000 * tq, dm)
        load_mm = u.div_he(force_n, kl)
        return {
            "task_id": tid,
            "status": "valid",
            "tang_force_n": force_n,
            "load_n_mm": load_mm,
            "key_pass": load_mm <= mx,
        }

    def fn_render_smf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["thk_um"], 200, 25000)
        bd = u.int_in(d["bend_um"], 100, 100000)
        hl = u.int_in(d["hole_um"], 100, 100000)
        fl = u.int_in(d["flg_um"], 500, 500000)
        if None in (tk, bd, hl, fl):
            return u.inv(tid, "bad_input")
        min_fl = 4 * tk
        return {
            "task_id": tid,
            "status": "valid",
            "min_flange_um": min_fl,
            "bend_ok": bd >= tk,
            "dfm_pass": bd >= tk and hl >= tk and fl >= min_fl,
        }

    RENDER_FNS = {
        "mfg-pcn-eol-affected-sku-map": fn_render_pcn,
        "mfg-pkg-hierarchy-uom-audit": fn_render_pkg,
        "mfg-robot-tcp-dh-kinematics": fn_render_rob,
        "mfg-shaft-keyway-din6885-calc": fn_render_shf,
        "mfg-sheetmetal-dfm-feature-qa": fn_render_smf,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "shp_dsp": "mfg-shop-dispatch-edd-spt-seq",
        "wbl_b10": "mfg-weibull-b10-life-fit",
        "wld_wps": "mfg-weld-heat-input-wps-audit",
        "wip_yld": "mfg-wip-yield-scrap-variance",
        "edm_skm": "mfg-wire-edm-skim-offset-calc",
    }

    def fn_render_dsp2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jb = u.int_in(d["jobs"], 1, 5000)
        lj = u.int_in(d["late_j"], 0, 5000)
        ph = u.int_in(d["proc_h"], 1, 100000)
        dh = u.int_in(d["due_h"], 1, 100000)
        if None in (jb, lj, ph, dh) or lj > jb:
            return u.inv(tid, "bad_input")
        obps = u.div_he((jb - lj) * 10000, jb)
        cr_x100 = u.div_he(dh * 100, ph)
        return {
            "task_id": tid,
            "status": "valid",
            "on_time_bps": obps,
            "cr_x100": cr_x100,
            "sched_ok": lj == 0 and cr_x100 >= 100,
        }

    def fn_render_wbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ut = u.int_in(d["units_t"], 1, 100000)
        fn = u.int_in(d["fail_n"], 0, 100000)
        bh = u.int_in(d["b10_hrs"], 1, 10**7)
        rh = u.int_in(d["req_hrs"], 1, 10**7)
        if None in (ut, fn, bh, rh) or fn > ut:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fn * 10000, ut)
        margin = bh - rh
        return {
            "task_id": tid,
            "status": "valid",
            "fail_bps": fbps,
            "b10_margin": margin,
            "rel_pass": margin >= 0 and fbps <= 1000,
        }

    def fn_render_wld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["amps"], 10, 2000)
        vl = u.int_in(d["volts"], 5, 100)
        ip = u.int_in(d["ipm_x10"], 10, 2000)
        mk = u.int_in(d["max_kj"], 1, 500)
        if None in (am, vl, ip, mk):
            return u.inv(tid, "bad_input")
        kj_x10 = u.div_he(am * vl * 6, ip)
        return {
            "task_id": tid,
            "status": "valid",
            "kj_in_x10": kj_x10,
            "wps_pass": kj_x10 <= mk * 10,
        }

    def fn_render_wip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        su = u.int_in(d["start_u"], 1, 500000)
        gu = u.int_in(d["good_u"], 0, 500000)
        sc = u.int_in(d["scrap_u"], 0, 500000)
        st = u.int_in(d["std_cts"], 1, 1000000)
        if None in (su, gu, sc, st) or gu + sc > su:
            return u.inv(tid, "bad_input")
        ybps = u.div_he(gu * 10000, su)
        scrap_cts = sc * st
        return {
            "task_id": tid,
            "status": "valid",
            "yield_bps": ybps,
            "scrap_cts": scrap_cts,
            "wip_rem": su - gu - sc,
        }

    def fn_render_edm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wu = u.int_in(d["wire_um"], 50, 500)
        gu = u.int_in(d["gap_um"], 5, 200)
        sn = u.int_in(d["skims_n"], 0, 10)
        tm = u.int_in(d["thk_mm"], 1, 500)
        if None in (wu, gu, sn, tm):
            return u.inv(tid, "bad_input")
        off_um = u.div_he(wu, 2) + gu
        passes = sn + 1
        return {
            "task_id": tid,
            "status": "valid",
            "offset_um": off_um,
            "total_passes": passes,
            "fine_finish": sn >= 2,
        }

    RENDER_FNS = {
        "mfg-shop-dispatch-edd-spt-seq": fn_render_dsp2,
        "mfg-weibull-b10-life-fit": fn_render_wbl,
        "mfg-weld-heat-input-wps-audit": fn_render_wld,
        "mfg-wip-yield-scrap-variance": fn_render_wip,
        "mfg-wire-edm-skim-offset-calc": fn_render_edm,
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
