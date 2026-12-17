#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-1d-bar-stock-cut-nesting."""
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
    def fn_check_bar_nest(tid, d, u):
        vals_raw = d.get("cuts")
        b = u.int_in(d.get("bar"), 1, 100000)
        k = u.int_in(d.get("kerf"), 0, 10000)
        if b is None or k is None or k >= b:
            return u.inv(tid, "bad_val")
        if type(vals_raw) is not list or len(vals_raw) < 1 or len(vals_raw) > 40:
            return u.inv(tid, "bad_shape")
        vals = []
        for x in vals_raw:
            v = u.int_in(x, 1, 100000)
            if v is None or v + k > b:
                return u.inv(tid, "bad_val")
            vals.append(v)
        idx = sorted(range(len(vals)), key=lambda q: (-vals[q], q))
        remain = []
        bins = []
        for q in idx:
            v = vals[q]
            done = False
            for t in range(len(remain)):
                if remain[t] >= v + k:
                    remain[t] -= v + k
                    bins[t].append(v)
                    done = True
                    break
            if not done:
                remain.append(b - v - k)
                bins.append([v])
        cnt = len(bins)
        scrap = cnt * b - (sum(vals) + len(vals) * k)
        return {
            "task_id": tid, "status": "valid", "bars_used": cnt, "cut_count": len(vals),
            "scrap": scrap, "scrap_bp": u.div_he(scrap * 10000, cnt * b), "bars": bins,
        }

    def fn_check_sheet_nest(tid, d, u):
        sw = u.int_in(d.get("sheet_w"), 1, 100000)
        sh = u.int_in(d.get("sheet_h"), 1, 100000)
        mg = u.int_in(d.get("margin"), 0, 10000)
        grain = d.get("grain")
        blanks = d.get("blanks")
        if sw is None or sh is None or mg is None:
            return u.inv(tid, "bad_val")
        if sw - 2 * mg <= 0 or sh - 2 * mg <= 0:
            return u.inv(tid, "bad_val")
        if type(grain) is not str or grain not in ("x", "y", "none"):
            return u.inv(tid, "bad_val")
        if type(blanks) is not list or len(blanks) < 1 or len(blanks) > 50:
            return u.inv(tid, "bad_shape")
        rects = []
        for row in blanks:
            if type(row) is not list or len(row) != 2:
                return u.inv(tid, "bad_shape")
            w = u.int_in(row[0], 1, 100000)
            h = u.int_in(row[1], 1, 100000)
            if w is None or h is None:
                return u.inv(tid, "bad_val")
            if (grain == "x" and w < h) or (grain == "y" and h < w):
                return u.inv(tid, "bad_val")
            rects.append((w, h))
        W = sw - 2 * mg
        H = sh - 2 * mg
        order = sorted(range(len(rects)), key=lambda i: (
            -rects[i][0] * rects[i][1], -max(rects[i]), -rects[i][0], -rects[i][1], i
        ))
        placed = []
        for i in order:
            w, h = rects[i]
            xs = sorted({0} | {p[0] for p in placed} | {p[0] + p[2] for p in placed})
            ys = sorted({0} | {p[1] for p in placed} | {p[1] + p[3] for p in placed})
            put = None
            for y in ys:
                if y + h > H:
                    continue
                for x in xs:
                    if x + w > W:
                        continue
                    bad = False
                    for p in placed:
                        if x < p[0] + p[2] and x + w > p[0] and y < p[1] + p[3] and y + h > p[1]:
                            bad = True
                            break
                    if not bad:
                        put = (x, y, w, h)
                        break
                if put is not None:
                    break
            if put is not None:
                placed.append(put)
        used = sum(p[2] * p[3] for p in placed)
        out_places = [[p[0], p[1], p[2], p[3]] for p in placed]
        unplaced = len(rects) - len(placed)
        return {
            "task_id": tid, "status": "valid", "placements": out_places,
            "placed": len(placed), "unplaced": unplaced, "fits": unplaced == 0,
            "util_bp": u.div_he(used * 10000, W * H),
        }

    def fn_check_capa(tid, d, u):
        o = u.parse_date(d.get("opened"))
        c = u.parse_date(d.get("contained"))
        z = u.parse_date(d.get("closed"))
        if o is None or c is None or z is None:
            return u.inv(tid, "bad_date")
        dm = u.int_in(d.get("done_mask"), 0, 255)
        rm = u.int_in(d.get("roles_mask"), 0, 31)
        wc = u.int_in(d.get("why_count"), 0, 10)
        if dm is None or rm is None or wc is None:
            return u.inv(tid, "bad_val")
        ish = d.get("ishikawa")
        rec = d.get("recurrence_free")
        if type(ish) is not bool or type(rec) is not bool:
            return u.inv(tid, "bad_val")
        if c.toordinal() < o.toordinal() or z.toordinal() < c.toordinal():
            return u.inv(tid, "bad_date")
        missing = [("D" + str(i + 1)) for i in range(8) if (dm >> i) & 1 == 0]
        sections_ok = not missing
        roles_ok = sum(1 for i in range(5) if (rm >> i) & 1) >= 2
        containment_24h = c.toordinal() - o.toordinal() <= 1
        five_why_ok = wc >= 5
        root_ok = bool(ish and five_why_ok)
        signoff_ok = bool(rec)
        return {
            "task_id": tid, "status": "valid", "missing_sections": missing,
            "sections_ok": sections_ok, "roles_ok": roles_ok,
            "containment_24h": containment_24h, "five_why_ok": five_why_ok,
            "root_cause_ok": root_ok, "signoff_ok": signoff_ok,
            "audit_pass": bool(sections_ok and roles_ok and containment_24h and root_ok and signoff_ok),
        }

    def fn_check_adhesive(tid, d, u):
        bw = u.int_in(d.get("bead_w"), 1, 1000)
        bh = u.int_in(d.get("bead_h"), 1, 1000)
        ln = u.int_in(d.get("length_mm"), 1, 100000)
        cart = u.int_in(d.get("cartridge_ul"), 1, 100000000)
        pot = u.int_in(d.get("potlife_min"), 0, 100000)
        mix = u.int_in(d.get("mix_min"), 0, 100000)
        apps = d.get("apply_mins")
        if bw is None or bh is None or ln is None or cart is None or pot is None or mix is None:
            return u.inv(tid, "bad_val")
        if type(apps) is not list or len(apps) < 1 or len(apps) > 50:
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
        late = 0
        for t in times:
            if t - mix > pot:
                late += 1
        return {
            "task_id": tid, "status": "valid", "vol_per_assembly_ul": per,
            "total_ul": total, "shots": (total + cart - 1) // cart,
            "late_count": late, "potlife_ok": late == 0,
        }

    def fn_check_pfmea(tid, d, u):
        modes = d.get("modes")
        if type(modes) is not list or len(modes) < 1 or len(modes) > 100:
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

    CHECK_FNS = {
        "mfg-1d-bar-stock-cut-nesting": fn_check_bar_nest,
        "mfg-2d-sheet-blank-nesting-qa": fn_check_sheet_nest,
        "mfg-8d-capa-completeness-audit": fn_check_capa,
        "mfg-adhesive-dispense-potlife": fn_check_adhesive,
        "mfg-aiag-vda-pfmea-ap-score": fn_check_pfmea,
    }
    return CHECK_FNS


def _init_b1():
    import math

    def check_derating(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "standard" not in d or d.get("standard") is None:
            return u.need(tid, ["standard"])
        std = d.get("standard")
        if not isinstance(std, str) or std not in ("mil", "nasa"):
            return u.inv(tid, "bad_standard")
        fac = {"mlcc": (500, 1000, 1000, 800), "resistor": (1000, 1000, 700, 800),
               "capacitor": (500, 800, 1000, 800), "semiconductor": (800, 800, 800, 800),
               "diode": (800, 800, 800, 800), "inductor": (1000, 800, 800, 800),
               "connector": (1000, 800, 1000, 800)}
        csv_mode = False
        if d.get("components") is not None:
            data_rows = d.get("components")
        elif d.get("components_csv") is not None:
            raw = d.get("components_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = ("ref", "category", "rated_v", "op_v", "rated_i", "op_i", "rated_w", "op_w", "rated_tj", "op_tj")
            data_rows = u.parse_csv(raw, hdr)
            csv_mode = True
            if data_rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["components", "components_csv"])
        if not isinstance(data_rows, list) or not data_rows or len(data_rows) > 50:
            return u.inv(tid, "bad_rows")
        count = 0
        bad = []
        top_ppm = 0
        for entry in data_rows:
            if csv_mode:
                if not isinstance(entry, list) or len(entry) != 10:
                    return u.inv(tid, "bad_row")
                ref = u.str_id(entry[0])
                if ref is None:
                    return u.inv(tid, "bad_ref")
                cat = entry[1]
                if not isinstance(cat, str) or cat not in fac:
                    return u.inv(tid, "bad_category")
                vals = []
                for idx, lo, hi in ((2, 1, 100000000), (3, 0, 100000000), (4, 1, 100000000),
                                    (5, 0, 100000000), (6, 1, 100000000), (7, 0, 100000000),
                                    (8, 1, 1000), (9, 0, 1000)):
                    x = u.csv_int(entry[idx], lo, hi)
                    if x is None:
                        return u.inv(tid, "bad_number")
                    vals.append(x)
            else:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_row")
                ref = u.str_id(entry.get("ref"))
                if ref is None:
                    return u.inv(tid, "bad_ref")
                cat = entry.get("category")
                if not isinstance(cat, str) or cat not in fac:
                    return u.inv(tid, "bad_category")
                vals = []
                for name, lo, hi in (("rated_v", 1, 100000000), ("op_v", 0, 100000000),
                                     ("rated_i", 1, 100000000), ("op_i", 0, 100000000),
                                     ("rated_w", 1, 100000000), ("op_w", 0, 100000000),
                                     ("rated_tj", 1, 1000), ("op_tj", 0, 1000)):
                    x = u.int_in(entry.get(name), lo, hi)
                    if x is None:
                        return u.inv(tid, "bad_number")
                    vals.append(x)
            rv, ov, ri, oi, rw, ow, rt, ot = vals
            fv, fi, fw, ft = fac[cat]
            for num, den in ((ov, rv), (oi, ri), (ow, rw), (ot, rt)):
                ppm = u.div_he(num * 1000000, den)
                if ppm > top_ppm:
                    top_ppm = ppm
            if ov * 1000 > rv * fv or oi * 1000 > ri * fi or ow * 1000 > rw * fw or ot * 1000 > rt * ft:
                bad.append(ref)
            count += 1
        if bad:
            return u.inv(tid, "derating_exceeded")
        return {"task_id": tid, "status": "valid", "standard": std, "checked": count,
                "violations": [], "max_ratio_ppm": top_ppm}

    def check_endmill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("D_um", "ae_um", "fz_um", "L_mm", "E_mpa", "I_mm4", "F_n", "tol_um")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        limits = {"D_um": (1, 1000000), "ae_um": (1, 1000000), "fz_um": (1, 10000),
                  "L_mm": (1, 10000), "E_mpa": (1, 1000000), "I_mm4": (1, 1000000),
                  "F_n": (1, 1000000), "tol_um": (0, 1000000)}
        vals = {}
        for k in fields:
            lo, hi = limits[k]
            z = u.int_in(d.get(k), lo, hi)
            if z is None:
                return u.inv(tid, "bad_input")
            vals[k] = z
        if 2 * vals["ae_um"] >= vals["D_um"]:
            return u.inv(tid, "radial_engagement_too_large")
        factor = math.isqrt((vals["D_um"] * 1000000) // (2 * vals["ae_um"]))
        adjusted = u.div_he(vals["fz_um"] * factor, 1000)
        bend = u.div_he(vals["F_n"] * vals["L_mm"] * vals["L_mm"] * vals["L_mm"] * 1000,
                        3 * vals["E_mpa"] * vals["I_mm4"])
        if bend > vals["tol_um"]:
            return u.inv(tid, "deflection_exceeds_tol")
        return {"task_id": tid, "status": "valid", "adjusted_fz_um": adjusted,
                "radial_factor_milli": factor, "deflection_um": bend}

    def check_esd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("date", "operators") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        if u.parse_date(d.get("date")) is None:
            return u.inv(tid, "bad_date")
        op_list = d.get("operators")
        if not isinstance(op_list, list) or not op_list:
            return u.inv(tid, "bad_operators")
        clean_ops = []
        for item in op_list:
            sid = u.str_id(item)
            if sid is None:
                return u.inv(tid, "bad_operators")
            clean_ops.append(sid)
        roster = set(clean_ops)
        csv_mode = False
        if d.get("tests") is not None:
            data_rows = d.get("tests")
        elif d.get("tests_csv") is not None:
            raw = d.get("tests_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            data_rows = u.parse_csv(raw, ("operator", "wrist_ohm", "mat_ohm", "tested"))
            csv_mode = True
            if data_rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["tests", "tests_csv"])
        if not isinstance(data_rows, list) or len(data_rows) > 50:
            return u.inv(tid, "bad_rows")
        seen = set()
        bad_list = []
        for entry in data_rows:
            if csv_mode:
                if not isinstance(entry, list) or len(entry) != 4:
                    return u.inv(tid, "bad_row")
                op = u.str_id(entry[0])
                wr = u.csv_int(entry[1], 0, 100000000)
                mt = u.csv_int(entry[2], 0, 2000000000)
                ok = u.csv_bool(entry[3])
            else:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_row")
                op = u.str_id(entry.get("operator"))
                wr = u.int_in(entry.get("wrist_ohm"), 0, 100000000)
                mt = u.int_in(entry.get("mat_ohm"), 0, 2000000000)
                ok = entry.get("tested")
                if not isinstance(ok, bool):
                    return u.inv(tid, "bad_bool")
            if op is None or wr is None or mt is None or ok is None:
                return u.inv(tid, "bad_row_value")
            if op not in roster:
                return u.inv(tid, "unknown_operator")
            if ok:
                seen.add(op)
            if wr < 750000 or wr > 35000000 or mt >= 1000000000:
                bad_list.append(op)
        if bad_list:
            return u.inv(tid, "resistance_violation")
        absent = sorted(roster - seen)
        if absent:
            return u.inv(tid, "missing_preshift_test")
        return {"task_id": tid, "status": "valid", "checked": len(data_rows),
                "operators": len(roster), "violations": [], "missing": []}

    def check_excellon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("board_thickness_um", "drill_text") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        thickness = u.int_in(d.get("board_thickness_um"), 1, 1000000)
        content = d.get("drill_text")
        if thickness is None or not isinstance(content, str):
            return u.inv(tid, "bad_input")
        import re
        def to_scaled(s, mult):
            if "." in s:
                whole, frac_s = s.split(".", 1)
            else:
                whole, frac_s = s, ""
            if not whole:
                whole = "0"
            if not whole.isdigit() or (frac_s and not frac_s.isdigit()) or len(frac_s) > 6:
                return None
            padded = (frac_s + "000000")[:6]
            return ((int(whole) * 1000000 + int(padded)) * mult) // 1000000
        tpat = re.compile(r"^T(\d+)C(\d+(?:\.\d+)?)([PN]?)$")
        cpat = re.compile(r"^X(\d+(?:\.\d+)?)Y(\d+(?:\.\d+)?)$")
        mult = 1000
        tool_map = {}
        active = None
        used_tools = set()
        hit_count = 0
        for raw in content.splitlines():
            ln = raw.strip()
            if not ln or ln.startswith(";"):
                continue
            if ln == "METRIC":
                mult = 1000
                continue
            if ln == "INCH":
                mult = 25400
                continue
            if ln.startswith("%") or ln.startswith("M"):
                continue
            m1 = tpat.match(ln)
            if m1:
                num = int(m1.group(1))
                dia = to_scaled(m1.group(2), mult)
                if dia is None or dia <= 0:
                    return u.inv(tid, "bad_tool")
                tool_map[num] = (dia, m1.group(3) != "N")
                active = num
                continue
            m2 = cpat.match(ln)
            if m2:
                if active is None or active not in tool_map:
                    return u.inv(tid, "bad_coord")
                if to_scaled(m2.group(1), mult) is None or to_scaled(m2.group(2), mult) is None:
                    return u.inv(tid, "bad_coord")
                used_tools.add(active)
                hit_count += 1
                continue
            return u.inv(tid, "bad_drill")
        if not tool_map or hit_count == 0 or not used_tools:
            return u.inv(tid, "no_hits")
        smallest = min(tool_map[t][0] for t in used_tools)
        if thickness > 10 * smallest:
            return u.inv(tid, "aspect_exceeds_10")
        ratio = u.div_he(thickness * 1000, smallest)
        pl = sum(1 for t in used_tools if tool_map[t][1])
        np = len(used_tools) - pl
        return {"task_id": tid, "status": "valid", "min_hole_um": smallest,
                "aspect_ratio_milli": ratio, "plated_tools": pl,
                "npth_tools": np, "hits": hit_count}

    def check_extrusion(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        spec_keys = ("od_lo", "od_hi", "ov_max", "ecc_max", "mass_lo", "mass_hi")
        miss = [k for k in spec_keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        spec = {}
        for k in spec_keys:
            val = u.int_in(d.get(k), 0, 10000000)
            if val is None:
                return u.inv(tid, "bad_spec")
            spec[k] = val
        if spec["od_lo"] > spec["od_hi"] or spec["mass_lo"] > spec["mass_hi"]:
            return u.inv(tid, "bad_spec")
        csv_mode = False
        if d.get("rows") is not None:
            data_rows = d.get("rows")
        elif d.get("rows_csv") is not None:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            data_rows = u.parse_csv(raw, ("len_m", "od_x", "od_y", "wmin", "wmax", "gm"))
            csv_mode = True
            if data_rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["rows", "rows_csv"])
        if not isinstance(data_rows, list) or not data_rows or len(data_rows) > 50:
            return u.inv(tid, "bad_rows")
        sum_len = 0
        oval_top = 0
        ecc_top = 0
        for entry in data_rows:
            if csv_mode:
                if not isinstance(entry, list) or len(entry) != 6:
                    return u.inv(tid, "bad_row")
                cells = []
                for i, lo, hi in ((0, 1, 1000000), (1, 1, 10000000), (2, 1, 10000000),
                                  (3, 0, 10000000), (4, 0, 10000000), (5, 0, 10000000)):
                    c = u.csv_int(entry[i], lo, hi)
                    if c is None:
                        return u.inv(tid, "bad_number")
                    cells.append(c)
            else:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_row")
                cells = []
                for name, lo, hi in (("len_m", 1, 1000000), ("od_x", 1, 10000000),
                                     ("od_y", 1, 10000000), ("wmin", 0, 10000000),
                                     ("wmax", 0, 10000000), ("gm", 0, 10000000)):
                    c = u.int_in(entry.get(name), lo, hi)
                    if c is None:
                        return u.inv(tid, "bad_number")
                    cells.append(c)
            length, ox, oy, wmin, wmax, gm = cells
            if wmax < wmin:
                return u.inv(tid, "bad_wall")
            sum_len += length
            oval = abs(ox - oy)
            ecc = wmax - wmin
            if oval > oval_top:
                oval_top = oval
            if ecc > ecc_top:
                ecc_top = ecc
            if (ox < spec["od_lo"] or ox > spec["od_hi"] or oy < spec["od_lo"] or oy > spec["od_hi"]
                    or oval > spec["ov_max"] or ecc > spec["ecc_max"]
                    or gm < spec["mass_lo"] or gm > spec["mass_hi"]):
                return u.inv(tid, "profile_out_of_spec")
        return {"task_id": tid, "status": "valid", "samples": len(data_rows),
                "total_length_m": sum_len, "max_ovality_um": oval_top, "max_ecc_um": ecc_top}

    CHECK_FNS = {
        "mfg-ee-component-derating-qa": check_derating,
        "mfg-endmill-radial-chip-thin": check_endmill,
        "mfg-esd-workstation-s2020-log": check_esd,
        "mfg-excellon-drill-dfm-lint": check_excellon,
        "mfg-extrusion-die-linemass-qa": check_extrusion,
    }
    return CHECK_FNS


def _init_b2():
    def check_heattreat(tid, d, u):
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
            is_csv = True
        elif src_j is not None:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_input")
            rows = src_j
            is_csv = False
        else:
            return u.need(tid, ["chart_csv"])
        if len(rows) < 2 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        band_lo, band_hi = target - 15, target + 15
        worst_spread = 0
        longest = 0
        start_t = None
        end_t = None
        last_ok_t = None
        first_q = None
        prior = None
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            if is_csv:
                t = u.csv_int(row[0], 0, 1000000)
                x = u.csv_int(row[1], -500, 5000)
                y = u.csv_int(row[2], -500, 5000)
                z = u.csv_int(row[3], -500, 5000)
                q = u.csv_bool(row[4])
            else:
                t = u.int_in(row[0], 0, 1000000)
                x = u.int_in(row[1], -500, 5000)
                y = u.int_in(row[2], -500, 5000)
                z = u.int_in(row[3], -500, 5000)
                q = row[4] if type(row[4]) is bool else None
            if t is None or x is None or y is None or z is None or q is None or (prior is not None and t < prior):
                return u.inv(tid, "bad_input")
            prior = t
            spread = max(x, y, z) - min(x, y, z)
            if spread > worst_spread:
                worst_spread = spread
            in_band = band_lo <= x <= band_hi and band_lo <= y <= band_hi and band_lo <= z <= band_hi
            if q:
                if first_q is None:
                    first_q = t
            elif in_band:
                if start_t is None:
                    start_t = t
                end_t = t
                if end_t - start_t > longest:
                    longest = end_t - start_t
                last_ok_t = t
            else:
                start_t = None
                end_t = None
        if first_q is None or last_ok_t is None or first_q < last_ok_t:
            return u.inv(tid, "bad_input")
        q_delay = first_q - last_ok_t
        sp_ok = worst_spread <= 15
        sk_ok = longest >= min_soak
        q_ok = q_delay <= max_quench
        return {
            "task_id": tid,
            "status": "valid",
            "max_spread_f": worst_spread,
            "soak_s": longest,
            "quench_delay_s": q_delay,
            "spread_ok": sp_ok,
            "soak_ok": sk_ok,
            "quench_ok": q_ok,
            "pass": sp_ok and sk_ok and q_ok,
        }

    def check_helium(tid, d, u):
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
            is_csv = True
        elif src_j is not None:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_input")
            rows = src_j
            is_csv = False
        else:
            return u.need(tid, ["leak_csv"])
        if len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        base_units = bg * 100000
        cap_units = spec * 101325
        peak = 0
        ok_n = 0
        bad_n = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_input")
            pid = u.str_id(row[0])
            unit = row[2]
            if is_csv:
                val = u.csv_int(row[1], 0, 100000000)
                live = u.csv_bool(row[3])
            else:
                val = u.int_in(row[1], 0, 100000000)
                live = row[3] if type(row[3]) is bool else None
            if pid is None or val is None or live is None or not isinstance(unit, str):
                return u.inv(tid, "bad_input")
            if unit == "mbar_l_s":
                raw_units = val * 100000
            elif unit == "atm_cc_s":
                raw_units = val * 101325
            elif unit == "pa_m3_s":
                raw_units = val * 1000000
            else:
                return u.inv(tid, "bad_input")
            if not live:
                continue
            net_units = raw_units - base_units
            if net_units < 0:
                net_units = 0
            if net_units > peak:
                peak = net_units
            if net_units <= cap_units:
                ok_n += 1
            else:
                bad_n += 1
        if ok_n + bad_n == 0:
            return u.inv(tid, "bad_input")
        atm_scaled = u.div_he(peak * 100000, 101325)
        pa_scaled = u.div_he(peak * 100000, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "net_mbar_l_s_x1e5": peak,
            "net_atm_cc_s_x1e5": atm_scaled,
            "net_pa_m3_s_x1e5": pa_scaled,
            "pass_count": ok_n,
            "fail_count": bad_n,
            "pass": bad_n == 0,
        }

    def check_hydro(tid, d, u):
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
            corrected = u.div_he(p2 * t1, t2)
            net_drop = p1 - corrected
            return {
                "task_id": tid,
                "status": "valid",
                "p2_corrected_psi": corrected,
                "decay_psi": net_drop,
                "limit_psi": lim,
                "pass": net_drop <= lim,
            }
        except Exception:
            return u.inv(tid, "bad_input")

    def check_ict(tid, d, u):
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
            is_csv = True
        elif src_j is not None:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_input")
            rows = src_j
            is_csv = False
        else:
            return u.need(tid, ["points_csv"])
        if len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        coords = []
        nets = set()
        over_height = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            nid = u.str_id(row[0])
            if is_csv:
                px = u.csv_int(row[1], -1000000, 1000000)
                py = u.csv_int(row[2], -1000000, 1000000)
                ph = u.csv_int(row[3], 0, 100000)
                pok = u.csv_bool(row[4])
            else:
                px = u.int_in(row[1], -1000000, 1000000)
                py = u.int_in(row[2], -1000000, 1000000)
                ph = u.int_in(row[3], 0, 100000)
                pok = row[4] if type(row[4]) is bool else None
            if nid is None or px is None or py is None or ph is None or pok is None:
                return u.inv(tid, "bad_input")
            coords.append((px, py))
            if ph > clear:
                over_height += 1
            if pok and ph <= clear:
                nets.add(nid)
        collisions = 0
        for a in range(len(coords)):
            ax, ay = coords[a]
            for b in range(a + 1, len(coords)):
                bx, by = coords[b]
                ddx = ax - bx
                ddy = ay - by
                if ddx * ddx + ddy * ddy < 2500:
                    collisions += 1
        covered = len(nets)
        if covered > total:
            covered = total
        cov_pct = u.div_he(covered * 100, total)
        p_ok = collisions == 0
        c_ok = cov_pct >= min_cov
        k_ok = over_height == 0
        return {
            "task_id": tid,
            "status": "valid",
            "covered_nets": covered,
            "coverage_pct": cov_pct,
            "pitch_collision_pairs": collisions,
            "keepout_violations": over_height,
            "pitch_ok": p_ok,
            "coverage_ok": c_ok,
            "pass": p_ok and c_ok and k_ok,
        }

    def check_ih(tid, d, u):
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
            table5 = (1000000, 1148698, 1319508, 1515717, 1741101)
            table3 = (1000000, 1259921, 1587401)
            delta5 = dba - 90
            rem5 = delta5 % 5
            pow5 = (delta5 - rem5) // 5
            top5 = nmin * 100 * table5[rem5]
            bot5 = 480 * scale
            if pow5 >= 0:
                top5 = top5 << pow5
            else:
                bot5 = bot5 << (-pow5)
            d5 = u.div_he(top5, bot5)
            delta3 = dba - 85
            rem3 = delta3 % 3
            pow3 = (delta3 - rem3) // 3
            top3 = nmin * 100 * table3[rem3]
            bot3 = 480 * scale
            if pow3 >= 0:
                top3 = top3 << pow3
            else:
                bot3 = bot3 << (-pow3)
            d3 = u.div_he(top3, bot3)
            chem_twa = u.div_he(cppm * cmin, 480)
            al_noise = d5 >= 50
            over_noise = d5 > 100
            al_chem = chem_twa * 2 >= cpel
            over_chem = chem_twa > cpel
            return {
                "task_id": tid,
                "status": "valid",
                "noise_dose5_pct": d5,
                "noise_dose3_pct": d3,
                "chem_twa_ppm": chem_twa,
                "noise_al": al_noise,
                "noise_pel_exceeded": over_noise,
                "chem_al": al_chem,
                "chem_pel_exceeded": over_chem,
                "pass": (not over_noise) and (not over_chem),
            }
        except Exception:
            return u.inv(tid, "bad_input")

    CHECK_FNS = {
        "mfg-heattreat-furnace-soak-qa": check_heattreat,
        "mfg-helium-mass-spec-leak-qa": check_helium,
        "mfg-hydro-pressure-decay-test": check_hydro,
        "mfg-ict-flying-probe-coverage": check_ict,
        "mfg-ih-twa-stel-dosimetry-qa": check_ih,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_vdrop(tid, d, u):
        req = ("amps", "volts", "distance_ft", "max_drop_pct", "material")
        ok_keys = {"amps", "volts", "distance_ft", "max_drop_pct", "material"}
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for k in req:
            if k not in d or d[k] is None or (type(d[k]) is str and d[k] == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        for k in d.keys():
            if type(k) is not str or k not in ok_keys:
                return u.inv(tid, "unknown_field")
        amps = u.int_in(d["amps"], 1, 100000)
        if amps is None:
            return u.inv(tid, "bad_amps")
        volts = u.int_in(d["volts"], 1, 1000000)
        if volts is None:
            return u.inv(tid, "bad_volts")
        distance_ft = u.int_in(d["distance_ft"], 1, 1000000)
        if distance_ft is None:
            return u.inv(tid, "bad_distance_ft")
        pct = d["max_drop_pct"]
        limit = None
        if type(pct) is int:
            pv = u.int_in(pct, 1, 100)
            if pv is not None:
                limit = pv * 1000000
        elif type(pct) is str:
            t = pct.strip()
            if t and t.isascii() and len(t) <= 12 and t.count(".") <= 1:
                if t.count(".") == 0:
                    if len(t) <= 3 and all(ch in "0123456789" for ch in t):
                        v = int(t) * 1000000
                        if v >= 1000000 and v <= 100000000:
                            limit = v
                else:
                    left, right = t.split(".")
                    if left and right and len(left) <= 3 and len(right) <= 6:
                        good = True
                        for ch in left + right:
                            if ch not in "0123456789":
                                good = False
                                break
                        if good:
                            v = int(left) * 1000000 + int(right.ljust(6, "0"))
                            if v >= 1000000 and v <= 100000000:
                                limit = v
        if limit is None:
            return u.inv(tid, "bad_max_drop_pct")
        material = d["material"]
        if type(material) is not str or (material != "copper" and material != "aluminum"):
            return u.inv(tid, "bad_material")
        cu = [
            ("14", "2.08", 3100000, 15), ("12", "3.31", 1930000, 20),
            ("10", "5.26", 1210000, 30), ("8", "8.37", 764000, 40),
            ("6", "13.3", 491000, 55), ("4", "21.2", 308000, 70),
            ("3", "26.7", 245000, 85), ("2", "33.6", 194000, 95),
            ("1", "42.4", 154000, 110), ("1/0", "53.5", 122000, 125),
            ("2/0", "67.4", 96700, 145), ("3/0", "85.0", 76600, 165),
            ("4/0", "107", 60800, 195), ("250", "127", 51500, 215),
            ("300", "152", 42900, 240), ("350", "177", 36700, 260),
            ("400", "203", 32100, 280), ("500", "253", 25800, 320),
        ]
        al = [
            ("8", "8.37", 1260000, 40), ("6", "13.3", 808000, 50),
            ("4", "21.2", 508000, 65), ("3", "26.7", 403000, 75),
            ("2", "33.6", 319000, 90), ("1", "42.4", 253000, 100),
            ("1/0", "53.5", 201000, 120), ("2/0", "67.4", 159000, 135),
            ("3/0", "85.0", 126000, 155), ("4/0", "107", 100000, 180),
            ("250", "127", 84700, 205), ("300", "152", 70700, 230),
            ("350", "177", 60500, 250), ("400", "203", 52900, 270),
            ("500", "253", 42500, 310),
        ]
        rows = cu if material == "copper" else al
        pick = None
        vnum = 0
        for row in rows:
            if row[3] < amps:
                continue
            cand = amps * row[2] * (2 * distance_ft)
            if cand <= limit * (10 * volts):
                pick = row
                vnum = cand
                break
        if pick is None:
            return u.inv(tid, "no_safe_wire_size")
        mv = u.div_he(vnum, 1000000)
        hundredths = u.div_he(vnum, 100000 * volts)
        text = str(hundredths // 100) + "." + str(hundredths % 100).rjust(2, "0")
        return {
            "task_id": tid,
            "status": "valid",
            "material": material,
            "wire_gauge_awg": pick[0],
            "area_mm2": pick[1],
            "ampacity_a": pick[3],
            "ampacity_ok": True,
            "voltage_drop_mv": mv,
            "voltage_drop_pct": text,
            "drop_ok": True,
        }

    CHECK_FNS = {"wire-gauge-voltage-drop": fn_check_vdrop}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
