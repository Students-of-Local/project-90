#!/usr/bin/env python3
"""Deterministic renderer for mfg-1d-bar-stock-cut-nesting."""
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
  "mfg-1d-bar-stock-cut-nesting": "mfg-1d-bar-stock-cut-nesting",
  "mfg-2d-sheet-blank-nesting-qa": "mfg-2d-sheet-blank-nesting-qa",
  "mfg-8d-capa-completeness-audit": "mfg-8d-capa-completeness-audit",
  "mfg-adhesive-dispense-potlife": "mfg-adhesive-dispense-potlife",
  "mfg-aiag-vda-pfmea-ap-score": "mfg-aiag-vda-pfmea-ap-score",
  "mfg-ee-component-derating-qa": "mfg-ee-component-derating-qa",
  "mfg-endmill-radial-chip-thin": "mfg-endmill-radial-chip-thin",
  "mfg-esd-workstation-s2020-log": "mfg-esd-workstation-s2020-log",
  "mfg-excellon-drill-dfm-lint": "mfg-excellon-drill-dfm-lint",
  "mfg-extrusion-die-linemass-qa": "mfg-extrusion-die-linemass-qa",
  "mfg-heattreat-furnace-soak-qa": "mfg-heattreat-furnace-soak-qa",
  "mfg-helium-mass-spec-leak-qa": "mfg-helium-mass-spec-leak-qa",
  "mfg-hydro-pressure-decay-test": "mfg-hydro-pressure-decay-test",
  "mfg-ict-flying-probe-coverage": "mfg-ict-flying-probe-coverage",
  "mfg-ih-twa-stel-dosimetry-qa": "mfg-ih-twa-stel-dosimetry-qa",
  "wire-gauge-voltage-drop": "wire-gauge-voltage-drop"
}
REQ_FIELDS = {
  "mfg-1d-bar-stock-cut-nesting": [
    "cuts",
    "bar",
    "kerf"
  ],
  "mfg-2d-sheet-blank-nesting-qa": [
    "sheet_w",
    "sheet_h",
    "margin",
    "grain",
    "blanks"
  ],
  "mfg-8d-capa-completeness-audit": [
    "opened",
    "contained",
    "closed",
    "done_mask",
    "roles_mask",
    "why_count",
    "ishikawa",
    "recurrence_free"
  ],
  "mfg-adhesive-dispense-potlife": [
    "bead_w",
    "bead_h",
    "length_mm",
    "cartridge_ul",
    "potlife_min",
    "mix_min",
    "apply_mins"
  ],
  "mfg-aiag-vda-pfmea-ap-score": [
    "modes"
  ],
  "mfg-ee-component-derating-qa": [
    "standard"
  ],
  "mfg-endmill-radial-chip-thin": [
    "D_um",
    "ae_um",
    "fz_um",
    "L_mm",
    "E_mpa",
    "I_mm4",
    "F_n",
    "tol_um"
  ],
  "mfg-esd-workstation-s2020-log": [
    "date",
    "operators"
  ],
  "mfg-excellon-drill-dfm-lint": [
    "board_thickness_um",
    "drill_text"
  ],
  "mfg-extrusion-die-linemass-qa": [
    "od_lo",
    "od_hi",
    "ov_max",
    "ecc_max",
    "mass_lo",
    "mass_hi"
  ],
  "mfg-heattreat-furnace-soak-qa": [
    "target_f",
    "min_soak_s",
    "max_quench_s"
  ],
  "mfg-helium-mass-spec-leak-qa": [
    "bg_mbar_l_s",
    "spec_atm_cc_s"
  ],
  "mfg-hydro-pressure-decay-test": [
    "p1_psi",
    "t1_k",
    "p2_psi",
    "t2_k",
    "max_decay_psi"
  ],
  "mfg-ict-flying-probe-coverage": [
    "total_nets",
    "fixture_clearance_mil",
    "min_coverage_pct"
  ],
  "mfg-ih-twa-stel-dosimetry-qa": [
    "noise_dba",
    "noise_min",
    "chem_ppm",
    "chem_pel_ppm",
    "chem_min"
  ],
  "wire-gauge-voltage-drop": [
    "amps",
    "volts",
    "distance_ft",
    "max_drop_pct",
    "material"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-1d-bar-stock-cut-nesting": [
    "bar",
    "cuts",
    "kerf"
  ],
  "mfg-2d-sheet-blank-nesting-qa": [
    "blanks",
    "grain",
    "margin",
    "sheet_h",
    "sheet_w"
  ],
  "mfg-8d-capa-completeness-audit": [
    "closed",
    "contained",
    "done_mask",
    "ishikawa",
    "opened",
    "recurrence_free",
    "roles_mask",
    "why_count"
  ],
  "mfg-adhesive-dispense-potlife": [
    "apply_mins",
    "bead_h",
    "bead_w",
    "cartridge_ul",
    "length_mm",
    "mix_min",
    "potlife_min"
  ],
  "mfg-aiag-vda-pfmea-ap-score": [
    "modes"
  ],
  "mfg-ee-component-derating-qa": [
    "components",
    "components_csv",
    "standard"
  ],
  "mfg-endmill-radial-chip-thin": [
    "D_um",
    "E_mpa",
    "F_n",
    "I_mm4",
    "L_mm",
    "ae_um",
    "fz_um",
    "tol_um"
  ],
  "mfg-esd-workstation-s2020-log": [
    "date",
    "operators",
    "tests",
    "tests_csv"
  ],
  "mfg-excellon-drill-dfm-lint": [
    "board_thickness_um",
    "drill_text"
  ],
  "mfg-extrusion-die-linemass-qa": [
    "ecc_max",
    "mass_hi",
    "mass_lo",
    "od_hi",
    "od_lo",
    "ov_max",
    "rows",
    "rows_csv"
  ],
  "mfg-heattreat-furnace-soak-qa": [
    "chart_csv",
    "chart_rows",
    "max_quench_s",
    "min_soak_s",
    "target_f"
  ],
  "mfg-helium-mass-spec-leak-qa": [
    "bg_mbar_l_s",
    "leak_csv",
    "leak_rows",
    "spec_atm_cc_s"
  ],
  "mfg-hydro-pressure-decay-test": [
    "max_decay_psi",
    "p1_psi",
    "p2_psi",
    "t1_k",
    "t2_k"
  ],
  "mfg-ict-flying-probe-coverage": [
    "fixture_clearance_mil",
    "min_coverage_pct",
    "points_csv",
    "test_points",
    "total_nets"
  ],
  "mfg-ih-twa-stel-dosimetry-qa": [
    "chem_min",
    "chem_pel_ppm",
    "chem_ppm",
    "noise_dba",
    "noise_min"
  ],
  "wire-gauge-voltage-drop": [
    "amps",
    "distance_ft",
    "material",
    "max_drop_pct",
    "volts"
  ]
}.items()}
CSV_MODES = {
  "mfg-ee-component-derating-qa": [
    "components",
    "components_csv"
  ],
  "mfg-esd-workstation-s2020-log": [
    "tests",
    "tests_csv"
  ],
  "mfg-extrusion-die-linemass-qa": [
    "rows",
    "rows_csv"
  ],
  "mfg-heattreat-furnace-soak-qa": [
    "chart_rows",
    "chart_csv"
  ],
  "mfg-helium-mass-spec-leak-qa": [
    "leak_rows",
    "leak_csv"
  ],
  "mfg-ict-flying-probe-coverage": [
    "test_points",
    "points_csv"
  ]
}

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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_bar_nest(tid, d, u):
        cuts = d.get("cuts")
        bar = u.int_in(d.get("bar"), 1, 100000)
        kerf = u.int_in(d.get("kerf"), 0, 10000)
        if bar is None or kerf is None:
            return u.inv(tid, "bad_val")
        if kerf >= bar:
            return u.inv(tid, "bad_val")
        if type(cuts) is not list or not (1 <= len(cuts) <= 40):
            return u.inv(tid, "bad_shape")
        vals = []
        for c in cuts:
            v = u.int_in(c, 1, 100000)
            if v is None or v + kerf > bar:
                return u.inv(tid, "bad_val")
            vals.append(v)
        order = sorted(range(len(vals)), key=lambda i: (-vals[i], i))
        rem = []
        packs = []
        for i in order:
            v = vals[i]
            ok = False
            for j in range(len(rem)):
                if rem[j] >= v + kerf:
                    rem[j] -= v + kerf
                    packs[j].append(v)
                    ok = True
                    break
            if not ok:
                rem.append(bar - v - kerf)
                packs.append([v])
        n = len(packs)
        used = sum(vals) + len(vals) * kerf
        scrap = n * bar - used
        return {
            "task_id": tid, "status": "valid", "bars_used": n, "cut_count": len(vals),
            "scrap": scrap, "scrap_bp": u.div_he(scrap * 10000, n * bar), "bars": packs,
        }

    def fn_render_sheet_nest(tid, d, u):
        sw = u.int_in(d.get("sheet_w"), 1, 100000)
        sh = u.int_in(d.get("sheet_h"), 1, 100000)
        mg = u.int_in(d.get("margin"), 0, 10000)
        grain = d.get("grain")
        blanks = d.get("blanks")
        if sw is None or sh is None or mg is None:
            return u.inv(tid, "bad_val")
        if sw <= 2 * mg or sh <= 2 * mg:
            return u.inv(tid, "bad_val")
        if type(grain) is not str or grain not in ("none", "x", "y"):
            return u.inv(tid, "bad_val")
        if type(blanks) is not list or not (1 <= len(blanks) <= 50):
            return u.inv(tid, "bad_shape")
        rects = []
        for row in blanks:
            if type(row) is not list or len(row) != 2:
                return u.inv(tid, "bad_shape")
            w = u.int_in(row[0], 1, 100000)
            h = u.int_in(row[1], 1, 100000)
            if w is None or h is None:
                return u.inv(tid, "bad_val")
            if grain == "x" and w < h:
                return u.inv(tid, "bad_val")
            if grain == "y" and h < w:
                return u.inv(tid, "bad_val")
            rects.append((w, h))
        W = sw - 2 * mg
        H = sh - 2 * mg
        idx = sorted(range(len(rects)), key=lambda i: (
            -(rects[i][0] * rects[i][1]), -max(rects[i]), -rects[i][0], -rects[i][1], i
        ))
        placed = []
        for i in idx:
            w, h = rects[i]
            xs = sorted({0} | {p[0] for p in placed} | {p[0] + p[2] for p in placed})
            ys = sorted({0} | {p[1] for p in placed} | {p[1] + p[3] for p in placed})
            hit = None
            for y in ys:
                if y + h > H:
                    continue
                for x in xs:
                    if x + w > W:
                        continue
                    clash = False
                    for p in placed:
                        if x < p[0] + p[2] and x + w > p[0] and y < p[1] + p[3] and y + h > p[1]:
                            clash = True
                            break
                    if not clash:
                        hit = (x, y, w, h)
                        break
                if hit is not None:
                    break
            if hit is not None:
                placed.append(hit)
        used = sum(p[2] * p[3] for p in placed)
        out_places = [[p[0], p[1], p[2], p[3]] for p in placed]
        unplaced = len(rects) - len(placed)
        return {
            "task_id": tid, "status": "valid", "placements": out_places,
            "placed": len(placed), "unplaced": unplaced, "fits": unplaced == 0,
            "util_bp": u.div_he(used * 10000, W * H),
        }

    def fn_render_capa(tid, d, u):
        opened = u.parse_date(d.get("opened"))
        contained = u.parse_date(d.get("contained"))
        closed = u.parse_date(d.get("closed"))
        if opened is None or contained is None or closed is None:
            return u.inv(tid, "bad_date")
        dm = u.int_in(d.get("done_mask"), 0, 255)
        rm = u.int_in(d.get("roles_mask"), 0, 31)
        wc = u.int_in(d.get("why_count"), 0, 10)
        if dm is None or rm is None or wc is None:
            return u.inv(tid, "bad_val")
        if type(d.get("ishikawa")) is not bool or type(d.get("recurrence_free")) is not bool:
            return u.inv(tid, "bad_val")
        if contained < opened or closed < contained:
            return u.inv(tid, "bad_date")
        missing = []
        for i in range(8):
            if not (dm & (1 << i)):
                missing.append("D" + str(i + 1))
        sections_ok = len(missing) == 0
        bits = 0
        for i in range(5):
            if rm & (1 << i):
                bits += 1
        roles_ok = bits >= 2
        containment_24h = (contained.toordinal() - opened.toordinal()) <= 1
        five_why_ok = wc >= 5
        root_ok = d.get("ishikawa") and five_why_ok
        signoff_ok = d.get("recurrence_free") and closed >= contained
        return {
            "task_id": tid, "status": "valid", "missing_sections": missing,
            "sections_ok": sections_ok, "roles_ok": roles_ok,
            "containment_24h": containment_24h, "five_why_ok": five_why_ok,
            "root_cause_ok": root_ok, "signoff_ok": signoff_ok,
            "audit_pass": sections_ok and roles_ok and containment_24h and root_ok and signoff_ok,
        }

    def fn_render_adhesive(tid, d, u):
        bw = u.int_in(d.get("bead_w"), 1, 1000)
        bh = u.int_in(d.get("bead_h"), 1, 1000)
        ln = u.int_in(d.get("length_mm"), 1, 100000)
        cart = u.int_in(d.get("cartridge_ul"), 1, 100000000)
        pot = u.int_in(d.get("potlife_min"), 0, 100000)
        mix = u.int_in(d.get("mix_min"), 0, 100000)
        apps = d.get("apply_mins")
        if bw is None or bh is None or ln is None or cart is None or pot is None or mix is None:
            return u.inv(tid, "bad_val")
        if type(apps) is not list or not (1 <= len(apps) <= 50):
            return u.inv(tid, "bad_shape")
        times = []
        for a in apps:
            v = u.int_in(a, 0, 100000)
            if v is None:
                return u.inv(tid, "bad_val")
            if v < mix:
                return u.inv(tid, "bad_time")
            times.append(v)
        per = bw * bh * ln
        total = per * len(times)
        shots = (total + cart - 1) // cart
        late = sum(1 for t in times if t - mix > pot)
        return {
            "task_id": tid, "status": "valid", "vol_per_assembly_ul": per,
            "total_ul": total, "shots": shots, "late_count": late, "potlife_ok": late == 0,
        }

    def fn_render_pfmea(tid, d, u):
        modes = d.get("modes")
        if type(modes) is not list or not (1 <= len(modes) <= 100):
            return u.inv(tid, "bad_shape")
        grid = {
            ("9-10", "8-10"): "HHHH", ("9-10", "6-7"): "HHHH",
            ("9-10", "4-5"): "HHHM", ("9-10", "2-3"): "HMLL",
            ("9-10", "1"): "LLLL",
            ("7-8", "8-10"): "HHHH", ("7-8", "6-7"): "HHHM",
            ("7-8", "4-5"): "HMMM", ("7-8", "2-3"): "MMLL",
            ("7-8", "1"): "LLLL",
            ("4-6", "8-10"): "HHMM", ("4-6", "6-7"): "MMML",
            ("4-6", "4-5"): "MLLL", ("4-6", "2-3"): "LLLL",
            ("4-6", "1"): "LLLL",
            ("2-3", "8-10"): "MMLL", ("2-3", "6-7"): "LLLL",
            ("2-3", "4-5"): "LLLL", ("2-3", "2-3"): "LLLL",
            ("2-3", "1"): "LLLL",
        }
        out = []
        hi = me = lo = 0
        mx = 0
        for row in modes:
            if type(row) is not list or len(row) != 3:
                return u.inv(tid, "bad_val")
            s = u.int_in(row[0], 1, 10)
            o = u.int_in(row[1], 1, 10)
            dd = u.int_in(row[2], 1, 10)
            if s is None or o is None or dd is None:
                return u.inv(tid, "bad_val")
            if s == 1:
                ap = "L"
            else:
                sb = "9-10" if s >= 9 else ("7-8" if s >= 7 else ("4-6" if s >= 4 else "2-3"))
                ob = "8-10" if o >= 8 else ("6-7" if o >= 6 else ("4-5" if o >= 4 else ("2-3" if o >= 2 else "1")))
                col = 0 if dd >= 7 else (1 if dd >= 5 else (2 if dd >= 2 else 3))
                ap = grid[(sb, ob)][col]
            rpn = s * o * dd
            out.append([s, o, dd, rpn, ap])
            if ap == "H":
                hi += 1
            elif ap == "M":
                me += 1
            else:
                lo += 1
            if rpn > mx:
                mx = rpn
        return {
            "task_id": tid, "status": "valid", "results": out,
            "high": hi, "medium": me, "low": lo, "max_rpn": mx,
        }

    RENDER_FNS = {
        "mfg-1d-bar-stock-cut-nesting": fn_render_bar_nest,
        "mfg-2d-sheet-blank-nesting-qa": fn_render_sheet_nest,
        "mfg-8d-capa-completeness-audit": fn_render_capa,
        "mfg-adhesive-dispense-potlife": fn_render_adhesive,
        "mfg-aiag-vda-pfmea-ap-score": fn_render_pfmea,
    }
    return RENDER_FNS


def _init_b1():
    import math

    def render_derating(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "standard" not in d or d.get("standard") is None:
            return u.need(tid, ["standard"])
        std = d.get("standard")
        if not isinstance(std, str) or std not in ("mil", "nasa"):
            return u.inv(tid, "bad_standard")
        factors = {"mlcc": (500, 1000, 1000, 800), "resistor": (1000, 1000, 700, 800),
                   "capacitor": (500, 800, 1000, 800), "semiconductor": (800, 800, 800, 800),
                   "diode": (800, 800, 800, 800), "inductor": (1000, 800, 800, 800),
                   "connector": (1000, 800, 1000, 800)}
        use_csv = False
        if d.get("components") is not None:
            rows = d.get("components")
        elif d.get("components_csv") is not None:
            raw = d.get("components_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            header = ("ref", "category", "rated_v", "op_v", "rated_i", "op_i", "rated_w", "op_w", "rated_tj", "op_tj")
            rows = u.parse_csv(raw, header)
            use_csv = True
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["components", "components_csv"])
        if not isinstance(rows, list) or not rows or len(rows) > 50:
            return u.inv(tid, "bad_rows")
        checked = 0
        bad_refs = []
        max_ppm = 0
        for row in rows:
            if use_csv:
                if not isinstance(row, list) or len(row) != 10:
                    return u.inv(tid, "bad_row")
                ref = u.str_id(row[0])
                if ref is None:
                    return u.inv(tid, "bad_ref")
                cat = row[1]
                if not isinstance(cat, str) or cat not in factors:
                    return u.inv(tid, "bad_category")
                vals = []
                for idx, lo, hi in ((2, 1, 100000000), (3, 0, 100000000), (4, 1, 100000000),
                                    (5, 0, 100000000), (6, 1, 100000000), (7, 0, 100000000),
                                    (8, 1, 1000), (9, 0, 1000)):
                    v = u.csv_int(row[idx], lo, hi)
                    if v is None:
                        return u.inv(tid, "bad_number")
                    vals.append(v)
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                ref = u.str_id(row.get("ref"))
                if ref is None:
                    return u.inv(tid, "bad_ref")
                cat = row.get("category")
                if not isinstance(cat, str) or cat not in factors:
                    return u.inv(tid, "bad_category")
                vals = []
                for name, lo, hi in (("rated_v", 1, 100000000), ("op_v", 0, 100000000),
                                     ("rated_i", 1, 100000000), ("op_i", 0, 100000000),
                                     ("rated_w", 1, 100000000), ("op_w", 0, 100000000),
                                     ("rated_tj", 1, 1000), ("op_tj", 0, 1000)):
                    v = u.int_in(row.get(name), lo, hi)
                    if v is None:
                        return u.inv(tid, "bad_number")
                    vals.append(v)
            rv, ov, ri, oi, rw, ow, rt, ot = vals
            fv, fi, fw, ft = factors[cat]
            for num, den in ((ov, rv), (oi, ri), (ow, rw), (ot, rt)):
                r = u.div_he(num * 1000000, den)
                if r > max_ppm:
                    max_ppm = r
            if ov * 1000 > rv * fv or oi * 1000 > ri * fi or ow * 1000 > rw * fw or ot * 1000 > rt * ft:
                bad_refs.append(ref)
            checked += 1
        if bad_refs:
            return u.inv(tid, "derating_exceeded")
        return {"task_id": tid, "status": "valid", "standard": std, "checked": checked,
                "violations": [], "max_ratio_ppm": max_ppm}

    def render_endmill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("D_um", "ae_um", "fz_um", "L_mm", "E_mpa", "I_mm4", "F_n", "tol_um")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        bounds = {"D_um": (1, 1000000), "ae_um": (1, 1000000), "fz_um": (1, 10000),
                  "L_mm": (1, 10000), "E_mpa": (1, 1000000), "I_mm4": (1, 1000000),
                  "F_n": (1, 1000000), "tol_um": (0, 1000000)}
        v = {}
        for k in req:
            lo, hi = bounds[k]
            x = u.int_in(d.get(k), lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            v[k] = x
        if 2 * v["ae_um"] >= v["D_um"]:
            return u.inv(tid, "radial_engagement_too_large")
        q = math.isqrt((v["D_um"] * 1000000) // (2 * v["ae_um"]))
        adj = u.div_he(v["fz_um"] * q, 1000)
        defl = u.div_he(v["F_n"] * v["L_mm"] * v["L_mm"] * v["L_mm"] * 1000, 3 * v["E_mpa"] * v["I_mm4"])
        if defl > v["tol_um"]:
            return u.inv(tid, "deflection_exceeds_tol")
        return {"task_id": tid, "status": "valid", "adjusted_fz_um": adj,
                "radial_factor_milli": q, "deflection_um": defl}

    def render_esd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("date", "operators") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        if u.parse_date(d.get("date")) is None:
            return u.inv(tid, "bad_date")
        ops_raw = d.get("operators")
        if not isinstance(ops_raw, list) or not ops_raw:
            return u.inv(tid, "bad_operators")
        ops = []
        for x in ops_raw:
            s = u.str_id(x)
            if s is None:
                return u.inv(tid, "bad_operators")
            ops.append(s)
        op_set = set(ops)
        use_csv = False
        if d.get("tests") is not None:
            rows = d.get("tests")
        elif d.get("tests_csv") is not None:
            raw = d.get("tests_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("operator", "wrist_ohm", "mat_ohm", "tested"))
            use_csv = True
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["tests", "tests_csv"])
        if not isinstance(rows, list) or len(rows) > 50:
            return u.inv(tid, "bad_rows")
        covered = set()
        violations = []
        for row in rows:
            if use_csv:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                op = u.str_id(row[0])
                w = u.csv_int(row[1], 0, 100000000)
                m = u.csv_int(row[2], 0, 2000000000)
                tested = u.csv_bool(row[3])
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                op = u.str_id(row.get("operator"))
                w = u.int_in(row.get("wrist_ohm"), 0, 100000000)
                m = u.int_in(row.get("mat_ohm"), 0, 2000000000)
                tested = row.get("tested")
                if not isinstance(tested, bool):
                    return u.inv(tid, "bad_bool")
            if op is None or w is None or m is None or tested is None:
                return u.inv(tid, "bad_row_value")
            if op not in op_set:
                return u.inv(tid, "unknown_operator")
            if tested:
                covered.add(op)
            if w < 750000 or w > 35000000 or m >= 1000000000:
                violations.append(op)
        if violations:
            return u.inv(tid, "resistance_violation")
        missing_ops = sorted(op_set - covered)
        if missing_ops:
            return u.inv(tid, "missing_preshift_test")
        return {"task_id": tid, "status": "valid", "checked": len(rows),
                "operators": len(op_set), "violations": [], "missing": []}

    def render_excellon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("board_thickness_um", "drill_text") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        thick = u.int_in(d.get("board_thickness_um"), 1, 1000000)
        text = d.get("drill_text")
        if thick is None or not isinstance(text, str):
            return u.inv(tid, "bad_input")
        import re
        def dec_scaled(s, scale):
            if "." in s:
                a, b = s.split(".", 1)
            else:
                a, b = s, ""
            if not a:
                a = "0"
            if not a.isdigit() or (b and not b.isdigit()) or len(b) > 6:
                return None
            frac = (b + "000000")[:6]
            return ((int(a) * 1000000 + int(frac)) * scale) // 1000000
        tool_re = re.compile(r"^T(\d+)C(\d+(?:\.\d+)?)([PN]?)$")
        coord_re = re.compile(r"^X(\d+(?:\.\d+)?)Y(\d+(?:\.\d+)?)$")
        scale = 1000
        tools = {}
        cur = None
        used = set()
        hits = 0
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or line.startswith(";"):
                continue
            if line in ("METRIC",):
                scale = 1000
                continue
            if line in ("INCH",):
                scale = 25400
                continue
            if line.startswith("%") or line.startswith("M"):
                continue
            mt = tool_re.match(line)
            if mt:
                code = int(mt.group(1))
                dval = dec_scaled(mt.group(2), scale)
                if dval is None or dval <= 0:
                    return u.inv(tid, "bad_tool")
                tools[code] = (dval, mt.group(3) != "N")
                cur = code
                continue
            mc = coord_re.match(line)
            if mc:
                if cur is None or cur not in tools:
                    return u.inv(tid, "bad_coord")
                if dec_scaled(mc.group(1), scale) is None or dec_scaled(mc.group(2), scale) is None:
                    return u.inv(tid, "bad_coord")
                used.add(cur)
                hits += 1
                continue
            return u.inv(tid, "bad_drill")
        if not tools or hits == 0 or not used:
            return u.inv(tid, "no_hits")
        min_hole = min(tools[c][0] for c in used)
        if thick > 10 * min_hole:
            return u.inv(tid, "aspect_exceeds_10")
        aspect = u.div_he(thick * 1000, min_hole)
        p_count = sum(1 for c in used if tools[c][1])
        n_count = len(used) - p_count
        return {"task_id": tid, "status": "valid", "min_hole_um": min_hole,
                "aspect_ratio_milli": aspect, "plated_tools": p_count,
                "npth_tools": n_count, "hits": hits}

    def render_extrusion(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        specs = ("od_lo", "od_hi", "ov_max", "ecc_max", "mass_lo", "mass_hi")
        missing = [k for k in specs if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        v = {}
        for k in specs:
            x = u.int_in(d.get(k), 0, 10000000)
            if x is None:
                return u.inv(tid, "bad_spec")
            v[k] = x
        if v["od_lo"] > v["od_hi"] or v["mass_lo"] > v["mass_hi"]:
            return u.inv(tid, "bad_spec")
        use_csv = False
        if d.get("rows") is not None:
            rows = d.get("rows")
        elif d.get("rows_csv") is not None:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("len_m", "od_x", "od_y", "wmin", "wmax", "gm"))
            use_csv = True
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["rows", "rows_csv"])
        if not isinstance(rows, list) or not rows or len(rows) > 50:
            return u.inv(tid, "bad_rows")
        total_len = 0
        max_ov = 0
        max_ecc = 0
        for row in rows:
            if use_csv:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad_row")
                vals = []
                for i, lo, hi in ((0, 1, 1000000), (1, 1, 10000000), (2, 1, 10000000),
                                  (3, 0, 10000000), (4, 0, 10000000), (5, 0, 10000000)):
                    x = u.csv_int(row[i], lo, hi)
                    if x is None:
                        return u.inv(tid, "bad_number")
                    vals.append(x)
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                vals = []
                for name, lo, hi in (("len_m", 1, 1000000), ("od_x", 1, 10000000),
                                     ("od_y", 1, 10000000), ("wmin", 0, 10000000),
                                     ("wmax", 0, 10000000), ("gm", 0, 10000000)):
                    x = u.int_in(row.get(name), lo, hi)
                    if x is None:
                        return u.inv(tid, "bad_number")
                    vals.append(x)
            length, ox, oy, wmin, wmax, gm = vals
            if wmax < wmin:
                return u.inv(tid, "bad_wall")
            total_len += length
            ov = abs(ox - oy)
            ecc = wmax - wmin
            if ov > max_ov:
                max_ov = ov
            if ecc > max_ecc:
                max_ecc = ecc
            if (ox < v["od_lo"] or ox > v["od_hi"] or oy < v["od_lo"] or oy > v["od_hi"]
                    or ov > v["ov_max"] or ecc > v["ecc_max"]
                    or gm < v["mass_lo"] or gm > v["mass_hi"]):
                return u.inv(tid, "profile_out_of_spec")
        return {"task_id": tid, "status": "valid", "samples": len(rows),
                "total_length_m": total_len, "max_ovality_um": max_ov, "max_ecc_um": max_ecc}

    RENDER_FNS = {
        "mfg-ee-component-derating-qa": render_derating,
        "mfg-endmill-radial-chip-thin": render_endmill,
        "mfg-esd-workstation-s2020-log": render_esd,
        "mfg-excellon-drill-dfm-lint": render_excellon,
        "mfg-extrusion-die-linemass-qa": render_extrusion,
    }
    return RENDER_FNS


def _init_b2():
    def render_heattreat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("target_f", "min_soak_s", "max_quench_s")
        miss = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if miss:
            return u.need(tid, miss)
        target = u.int_in(d.get("target_f"), 100, 3000)
        min_soak = u.int_in(d.get("min_soak_s"), 1, 100000)
        max_quench = u.int_in(d.get("max_quench_s"), 1, 100000)
        if target is None or min_soak is None or max_quench is None:
            return u.inv(tid, "bad_input")
        src_j = d.get("chart_rows")
        src_c = d.get("chart_csv")
        if src_c is not None and src_j is not None:
            return u.inv(tid, "bad_input")
        if src_c is not None:
            if not isinstance(src_c, str) or not src_c.strip():
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(src_c, ("t_s", "tc1_f", "tc2_f", "tc3_f", "quenched"))
            if rows is None:
                return u.inv(tid, "bad_input")
            csv_mode = True
        elif src_j is not None:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_input")
            rows = src_j
            csv_mode = False
        else:
            return u.need(tid, ["chart_csv"])
        if len(rows) < 2 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        lo, hi = target - 15, target + 15
        max_spread = 0
        best_soak = 0
        seg_start = None
        seg_end = None
        last_soak_t = None
        quench_t = None
        prev_t = None
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            if csv_mode:
                t = u.csv_int(row[0], 0, 1000000)
                a = u.csv_int(row[1], -500, 5000)
                b = u.csv_int(row[2], -500, 5000)
                c = u.csv_int(row[3], -500, 5000)
                q = u.csv_bool(row[4])
            else:
                t = u.int_in(row[0], 0, 1000000)
                a = u.int_in(row[1], -500, 5000)
                b = u.int_in(row[2], -500, 5000)
                c = u.int_in(row[3], -500, 5000)
                q = row[4] if type(row[4]) is bool else None
            if t is None or a is None or b is None or c is None or q is None:
                return u.inv(tid, "bad_input")
            if prev_t is not None and t < prev_t:
                return u.inv(tid, "bad_input")
            prev_t = t
            sp = max(a, b, c) - min(a, b, c)
            if sp > max_spread:
                max_spread = sp
            if q:
                if quench_t is None:
                    quench_t = t
            elif lo <= a <= hi and lo <= b <= hi and lo <= c <= hi:
                if seg_start is None:
                    seg_start = t
                seg_end = t
                span = seg_end - seg_start
                if span > best_soak:
                    best_soak = span
                last_soak_t = t
            else:
                seg_start = None
                seg_end = None
        if quench_t is None or last_soak_t is None:
            return u.inv(tid, "bad_input")
        delay = quench_t - last_soak_t
        if delay < 0:
            return u.inv(tid, "bad_input")
        spread_ok = max_spread <= 15
        soak_ok = best_soak >= min_soak
        quench_ok = delay <= max_quench
        return {
            "task_id": tid,
            "status": "valid",
            "max_spread_f": max_spread,
            "soak_s": best_soak,
            "quench_delay_s": delay,
            "spread_ok": spread_ok,
            "soak_ok": soak_ok,
            "quench_ok": quench_ok,
            "pass": spread_ok and soak_ok and quench_ok,
        }

    def render_helium(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("bg_mbar_l_s", "spec_atm_cc_s")
        miss = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if miss:
            return u.need(tid, miss)
        bg = u.int_in(d.get("bg_mbar_l_s"), 0, 100000000)
        spec = u.int_in(d.get("spec_atm_cc_s"), 0, 100000000)
        if bg is None or spec is None:
            return u.inv(tid, "bad_input")
        src_j = d.get("leak_rows")
        src_c = d.get("leak_csv")
        if src_c is not None and src_j is not None:
            return u.inv(tid, "bad_input")
        if src_c is not None:
            if not isinstance(src_c, str) or not src_c.strip():
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(src_c, ("part", "reading", "unit", "active"))
            if rows is None:
                return u.inv(tid, "bad_input")
            csv_mode = True
        elif src_j is not None:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_input")
            rows = src_j
            csv_mode = False
        else:
            return u.need(tid, ["leak_csv"])
        if len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        bg_common = bg * 100000
        spec_common = spec * 101325
        max_net = 0
        pass_n = 0
        fail_n = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_input")
            part = u.str_id(row[0])
            unit = row[2]
            if csv_mode:
                reading = u.csv_int(row[1], 0, 100000000)
                active = u.csv_bool(row[3])
            else:
                reading = u.int_in(row[1], 0, 100000000)
                active = row[3] if type(row[3]) is bool else None
            if part is None or reading is None or active is None or not isinstance(unit, str):
                return u.inv(tid, "bad_input")
            if unit == "mbar_l_s":
                common = reading * 100000
            elif unit == "atm_cc_s":
                common = reading * 101325
            elif unit == "pa_m3_s":
                common = reading * 1000000
            else:
                return u.inv(tid, "bad_input")
            if not active:
                continue
            net = common - bg_common
            if net < 0:
                net = 0
            if net > max_net:
                max_net = net
            if net <= spec_common:
                pass_n += 1
            else:
                fail_n += 1
        if pass_n + fail_n == 0:
            return u.inv(tid, "bad_input")
        max_atm = u.div_he(max_net * 100000, 101325)
        max_pa = u.div_he(max_net * 100000, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "net_mbar_l_s_x1e5": max_net,
            "net_atm_cc_s_x1e5": max_atm,
            "net_pa_m3_s_x1e5": max_pa,
            "pass_count": pass_n,
            "fail_count": fail_n,
            "pass": fail_n == 0,
        }

    def render_hydro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("p1_psi", "t1_k", "p2_psi", "t2_k", "max_decay_psi")
        miss = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if miss:
            return u.need(tid, miss)
        try:
            p1 = u.int_in(d.get("p1_psi"), 1, 100000)
            t1 = u.int_in(d.get("t1_k"), 1, 2000)
            p2 = u.int_in(d.get("p2_psi"), 1, 100000)
            t2 = u.int_in(d.get("t2_k"), 1, 2000)
            lim = u.int_in(d.get("max_decay_psi"), 0, 100000)
            if p1 is None or t1 is None or p2 is None or t2 is None or lim is None:
                return u.inv(tid, "bad_input")
            corr = u.div_he(p2 * t1, t2)
            decay = p1 - corr
            ok = decay <= lim
            return {
                "task_id": tid,
                "status": "valid",
                "p2_corrected_psi": corr,
                "decay_psi": decay,
                "limit_psi": lim,
                "pass": ok,
            }
        except Exception:
            return u.inv(tid, "bad_input")

    def render_ict(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("total_nets", "fixture_clearance_mil", "min_coverage_pct")
        miss = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if miss:
            return u.need(tid, miss)
        total = u.int_in(d.get("total_nets"), 1, 100000)
        clear = u.int_in(d.get("fixture_clearance_mil"), 1, 100000)
        min_cov = u.int_in(d.get("min_coverage_pct"), 0, 100)
        if total is None or clear is None or min_cov is None:
            return u.inv(tid, "bad_input")
        src_j = d.get("test_points")
        src_c = d.get("points_csv")
        if src_c is not None and src_j is not None:
            return u.inv(tid, "bad_input")
        if src_c is not None:
            if not isinstance(src_c, str) or not src_c.strip():
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(src_c, ("net", "x_mil", "y_mil", "height_mil", "probe_ok"))
            if rows is None:
                return u.inv(tid, "bad_input")
            csv_mode = True
        elif src_j is not None:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_input")
            rows = src_j
            csv_mode = False
        else:
            return u.need(tid, ["points_csv"])
        if len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        pts = []
        usable_nets = set()
        keepout_bad = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            net = u.str_id(row[0])
            if csv_mode:
                x = u.csv_int(row[1], -1000000, 1000000)
                y = u.csv_int(row[2], -1000000, 1000000)
                h = u.csv_int(row[3], 0, 100000)
                ok = u.csv_bool(row[4])
            else:
                x = u.int_in(row[1], -1000000, 1000000)
                y = u.int_in(row[2], -1000000, 1000000)
                h = u.int_in(row[3], 0, 100000)
                ok = row[4] if type(row[4]) is bool else None
            if net is None or x is None or y is None or h is None or ok is None:
                return u.inv(tid, "bad_input")
            pts.append((x, y))
            if h > clear:
                keepout_bad += 1
            if ok and h <= clear:
                usable_nets.add(net)
        pairs = 0
        for i in range(len(pts)):
            xi, yi = pts[i]
            for j in range(i + 1, len(pts)):
                xj, yj = pts[j]
                dx = xi - xj
                dy = yi - yj
                if dx * dx + dy * dy < 2500:
                    pairs += 1
        cov_n = len(usable_nets)
        if cov_n > total:
            cov_n = total
        pct = u.div_he(cov_n * 100, total)
        pitch_ok = pairs == 0
        cov_ok = pct >= min_cov
        keep_ok = keepout_bad == 0
        return {
            "task_id": tid,
            "status": "valid",
            "covered_nets": cov_n,
            "coverage_pct": pct,
            "pitch_collision_pairs": pairs,
            "keepout_violations": keepout_bad,
            "pitch_ok": pitch_ok,
            "coverage_ok": cov_ok,
            "pass": pitch_ok and cov_ok and keep_ok,
        }

    def render_ih(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("noise_dba", "noise_min", "chem_ppm", "chem_pel_ppm", "chem_min")
        miss = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if miss:
            return u.need(tid, miss)
        try:
            dba = u.int_in(d.get("noise_dba"), 0, 140)
            nmin = u.int_in(d.get("noise_min"), 0, 1440)
            cppm = u.int_in(d.get("chem_ppm"), 0, 1000000)
            cpel = u.int_in(d.get("chem_pel_ppm"), 1, 1000000)
            cmin = u.int_in(d.get("chem_min"), 0, 1440)
            if dba is None or nmin is None or cppm is None or cpel is None or cmin is None:
                return u.inv(tid, "bad_input")
            scale = 1000000
            f5 = (1000000, 1148698, 1319508, 1515717, 1741101)
            f3 = (1000000, 1259921, 1587401)
            diff5 = dba - 90
            r5 = diff5 % 5
            k5 = (diff5 - r5) // 5
            n5 = nmin * 100 * f5[r5]
            dn5 = 480 * scale
            if k5 >= 0:
                n5 = n5 << k5
            else:
                dn5 = dn5 << (-k5)
            dose5 = u.div_he(n5, dn5)
            diff3 = dba - 85
            r3 = diff3 % 3
            k3 = (diff3 - r3) // 3
            n3 = nmin * 100 * f3[r3]
            dn3 = 480 * scale
            if k3 >= 0:
                n3 = n3 << k3
            else:
                dn3 = dn3 << (-k3)
            dose3 = u.div_he(n3, dn3)
            twa = u.div_he(cppm * cmin, 480)
            noise_al = dose5 >= 50
            noise_pel = dose5 > 100
            chem_al = twa * 2 >= cpel
            chem_pel = twa > cpel
            return {
                "task_id": tid,
                "status": "valid",
                "noise_dose5_pct": dose5,
                "noise_dose3_pct": dose3,
                "chem_twa_ppm": twa,
                "noise_al": noise_al,
                "noise_pel_exceeded": noise_pel,
                "chem_al": chem_al,
                "chem_pel_exceeded": chem_pel,
                "pass": (not noise_pel) and (not chem_pel),
            }
        except Exception:
            return u.inv(tid, "bad_input")

    RENDER_FNS = {
        "mfg-heattreat-furnace-soak-qa": render_heattreat,
        "mfg-helium-mass-spec-leak-qa": render_helium,
        "mfg-hydro-pressure-decay-test": render_hydro,
        "mfg-ict-flying-probe-coverage": render_ict,
        "mfg-ih-twa-stel-dosimetry-qa": render_ih,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_vdrop(tid, d, u):
        required = ("amps", "volts", "distance_ft", "max_drop_pct", "material")
        allowed = {"amps", "volts", "distance_ft", "max_drop_pct", "material"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in required:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")

        amps = u.int_in(d["amps"], 1, 100000)
        if amps is None:
            return u.inv(tid, "bad_amps")
        volts = u.int_in(d["volts"], 1, 1000000)
        if volts is None:
            return u.inv(tid, "bad_volts")
        dist = u.int_in(d["distance_ft"], 1, 1000000)
        if dist is None:
            return u.inv(tid, "bad_distance_ft")

        raw_pct = d["max_drop_pct"]
        limit_upct = None
        if isinstance(raw_pct, bool):
            return u.inv(tid, "bad_max_drop_pct")
        if isinstance(raw_pct, int):
            p = u.int_in(raw_pct, 1, 100)
            if p is not None:
                limit_upct = p * 1000000
        elif isinstance(raw_pct, str):
            s = raw_pct.strip()
            if s and s.isascii() and len(s) <= 12:
                parts = s.split(".")
                if len(parts) == 1 and all(c in "0123456789" for c in parts[0]) and len(parts[0]) <= 3:
                    val = int(parts[0]) * 1000000
                    if 1000000 <= val <= 100000000:
                        limit_upct = val
                elif len(parts) == 2 and all(c in "0123456789" for c in parts[0]) and all(c in "0123456789" for c in parts[1]):
                    whole = parts[0]
                    frac = parts[1]
                    if len(whole) >= 1 and len(whole) <= 3 and len(frac) <= 6 and len(frac) >= 1:
                        val = int(whole) * 1000000 + int(frac.ljust(6, "0"))
                        if 1000000 <= val <= 100000000:
                            limit_upct = val
        if limit_upct is None:
            return u.inv(tid, "bad_max_drop_pct")

        mat = d["material"]
        if not isinstance(mat, str) or mat not in ("copper", "aluminum"):
            return u.inv(tid, "bad_material")

        copper = (
            ("14", "2.08", 3100000, 15), ("12", "3.31", 1930000, 20),
            ("10", "5.26", 1210000, 30), ("8", "8.37", 764000, 40),
            ("6", "13.3", 491000, 55), ("4", "21.2", 308000, 70),
            ("3", "26.7", 245000, 85), ("2", "33.6", 194000, 95),
            ("1", "42.4", 154000, 110), ("1/0", "53.5", 122000, 125),
            ("2/0", "67.4", 96700, 145), ("3/0", "85.0", 76600, 165),
            ("4/0", "107", 60800, 195), ("250", "127", 51500, 215),
            ("300", "152", 42900, 240), ("350", "177", 36700, 260),
            ("400", "203", 32100, 280), ("500", "253", 25800, 320),
        )
        aluminum = (
            ("8", "8.37", 1260000, 40), ("6", "13.3", 808000, 50),
            ("4", "21.2", 508000, 65), ("3", "26.7", 403000, 75),
            ("2", "33.6", 319000, 90), ("1", "42.4", 253000, 100),
            ("1/0", "53.5", 201000, 120), ("2/0", "67.4", 159000, 135),
            ("3/0", "85.0", 126000, 155), ("4/0", "107", 100000, 180),
            ("250", "127", 84700, 205), ("300", "152", 70700, 230),
            ("350", "177", 60500, 250), ("400", "203", 52900, 270),
            ("500", "253", 42500, 310),
        )
        table = copper if mat == "copper" else aluminum
        chosen = None
        chosen_vnum = 0
        for gauge, area, res_uohm, ampacity in table:
            if ampacity < amps:
                continue
            vnum = amps * res_uohm * (2 * dist)
            den = 10 * volts
            if vnum <= limit_upct * den:
                chosen = (gauge, area, res_uohm, ampacity)
                chosen_vnum = vnum
                break
        if chosen is None:
            return u.inv(tid, "no_safe_wire_size")

        gauge, area, res_uohm, ampacity = chosen
        drop_mv = u.div_he(chosen_vnum, 1000000)
        bp = u.div_he(chosen_vnum, 100000 * volts)
        pct_text = str(bp // 100) + "." + str(bp % 100).rjust(2, "0")
        return {
            "task_id": tid,
            "status": "valid",
            "material": mat,
            "wire_gauge_awg": gauge,
            "area_mm2": area,
            "ampacity_a": ampacity,
            "ampacity_ok": True,
            "voltage_drop_mv": drop_mv,
            "voltage_drop_pct": pct_text,
            "drop_ok": True,
        }

    RENDER_FNS = {"wire-gauge-voltage-drop": fn_render_vdrop}
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
