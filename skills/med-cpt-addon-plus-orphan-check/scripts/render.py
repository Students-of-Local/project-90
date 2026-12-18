#!/usr/bin/env python3
"""Deterministic renderer for med-cpt-addon-plus-orphan-check."""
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
  "med-cpt-addon-plus-orphan-check": "med-cpt-addon-plus-orphan-check",
  "med-cpt-asa-crosswalk-anesthesia": "med-cpt-asa-crosswalk-anesthesia",
  "med-cpt-betos-rbcs-category-rollup": "med-cpt-betos-rbcs-category-rollup",
  "med-cpt-category-1-2-3-pla-router": "med-cpt-category-1-2-3-pla-router",
  "med-cpt-digit-fa-f9-ta-t9-mod-check": "med-cpt-digit-fa-f9-ta-t9-mod-check",
  "med-eob-paper-text-to-835-json": "med-eob-paper-text-to-835-json",
  "med-era-contract-variance-audit": "med-era-contract-variance-audit",
  "med-era-patient-resp-cap-check": "med-era-patient-resp-cap-check",
  "med-esrd-pps-dialysis-tdapa": "med-esrd-pps-dialysis-tdapa",
  "med-facility-generator-life-safety-ics": "med-facility-generator-life-safety-ics",
  "med-snf-pdpm-variable-perdiem": "med-snf-pdpm-variable-perdiem",
  "med-spd-autoclave-sterilization-log": "med-spd-autoclave-sterilization-log",
  "med-specimen-courier-route-sla-check": "med-specimen-courier-route-sla-check",
  "med-split-shared-em-time-audit": "med-split-shared-em-time-audit",
  "med-split-surgical-54-55-56-prorate": "med-split-surgical-54-55-56-prorate",
  "med-state-license-expiry-regex-audit": "med-state-license-expiry-regex-audit",
  "med-subrogation-lien-proration": "med-subrogation-lien-proration",
  "med-supply-chain-par-udi-reorder": "med-supply-chain-par-udi-reorder",
  "med-surgical-assistant-80-82-fee": "med-surgical-assistant-80-82-fee",
  "med-tdm-vancomycin-draw-window-audit": "med-tdm-vancomycin-draw-window-audit"
}
REQ_FIELDS = {
  "med-cpt-addon-plus-orphan-check": [
    "patient_id",
    "dos",
    "codes"
  ],
  "med-cpt-asa-crosswalk-anesthesia": [
    "cpt_codes"
  ],
  "med-cpt-betos-rbcs-category-rollup": [
    "claims"
  ],
  "med-cpt-category-1-2-3-pla-router": [
    "codes"
  ],
  "med-cpt-digit-fa-f9-ta-t9-mod-check": [
    "modifier",
    "digit_label"
  ],
  "med-eob-paper-text-to-835-json": [
    "dos",
    "cpt",
    "billed",
    "allowed",
    "ded",
    "coins",
    "copay",
    "plan_paid",
    "reason"
  ],
  "med-era-contract-variance-audit": [
    "cpt",
    "mod",
    "pos",
    "allowed",
    "fee",
    "tol"
  ],
  "med-era-patient-resp-cap-check": [
    "pr1",
    "pr2",
    "pr3",
    "oop_rem",
    "copay_cap",
    "ded_rem"
  ],
  "med-esrd-pps-dialysis-tdapa": [
    "base",
    "age",
    "bsa_x100",
    "onset_days",
    "tdapa_units",
    "tdapa_rate"
  ],
  "med-facility-generator-life-safety-ics": [
    "site",
    "start",
    "months"
  ],
  "med-snf-pdpm-variable-perdiem": [
    "sd",
    "days",
    "ptb",
    "otb",
    "slpb",
    "nrsb",
    "ntab",
    "ptm",
    "otm",
    "slpm",
    "nrsm",
    "ntam"
  ],
  "med-spd-autoclave-sterilization-log": [
    "mode",
    "temp",
    "exposure",
    "bi_pass",
    "recall"
  ],
  "med-specimen-courier-route-sla-check": [
    "pd",
    "dd",
    "pm",
    "dm",
    "temp",
    "sla",
    "total",
    "ontime"
  ],
  "med-split-shared-em-time-audit": [
    "phys_npi",
    "app_npi",
    "phys_min",
    "app_min",
    "level"
  ],
  "med-split-surgical-54-55-56-prorate": [
    "fee",
    "p54",
    "p55",
    "p56",
    "pdays",
    "cdays"
  ],
  "med-state-license-expiry-regex-audit": [
    "as_of",
    "state",
    "license_no",
    "license_type",
    "compact",
    "expiry"
  ],
  "med-subrogation-lien-proration": [
    "items",
    "fee_pct"
  ],
  "med-supply-chain-par-udi-reorder": [
    "gtin",
    "on_hand",
    "min_level",
    "par_level",
    "pack_size",
    "demand",
    "ord_cost",
    "hold_cost"
  ],
  "med-surgical-assistant-80-82-fee": [
    "cpt",
    "indicator",
    "modifier",
    "allowed_cents"
  ],
  "med-tdm-vancomycin-draw-window-audit": [
    "infusion_end",
    "next_dose_start",
    "draw_time",
    "window_min"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-cpt-addon-plus-orphan-check": [
    "codes",
    "dos",
    "patient_id"
  ],
  "med-cpt-asa-crosswalk-anesthesia": [
    "cpt_codes"
  ],
  "med-cpt-betos-rbcs-category-rollup": [
    "claims"
  ],
  "med-cpt-category-1-2-3-pla-router": [
    "codes"
  ],
  "med-cpt-digit-fa-f9-ta-t9-mod-check": [
    "digit_label",
    "modifier"
  ],
  "med-eob-paper-text-to-835-json": [
    "allowed",
    "billed",
    "coins",
    "copay",
    "cpt",
    "ded",
    "dos",
    "modifier",
    "plan_paid",
    "reason"
  ],
  "med-era-contract-variance-audit": [
    "allowed",
    "cpt",
    "fee",
    "mod",
    "pos",
    "tol"
  ],
  "med-era-patient-resp-cap-check": [
    "copay_cap",
    "ded_rem",
    "oop_rem",
    "pr1",
    "pr2",
    "pr3"
  ],
  "med-esrd-pps-dialysis-tdapa": [
    "age",
    "base",
    "bsa_x100",
    "onset_days",
    "tdapa_rate",
    "tdapa_units"
  ],
  "med-facility-generator-life-safety-ics": [
    "contact",
    "months",
    "site",
    "start"
  ],
  "med-snf-pdpm-variable-perdiem": [
    "days",
    "nrsb",
    "nrsm",
    "ntab",
    "ntam",
    "otb",
    "otm",
    "ptb",
    "ptm",
    "sd",
    "slpb",
    "slpm"
  ],
  "med-spd-autoclave-sterilization-log": [
    "bi_pass",
    "exposure",
    "mode",
    "recall",
    "temp"
  ],
  "med-specimen-courier-route-sla-check": [
    "dd",
    "dm",
    "ontime",
    "pd",
    "pm",
    "sla",
    "temp",
    "total"
  ],
  "med-split-shared-em-time-audit": [
    "app_min",
    "app_npi",
    "level",
    "phys_min",
    "phys_npi"
  ],
  "med-split-surgical-54-55-56-prorate": [
    "cdays",
    "fee",
    "p54",
    "p55",
    "p56",
    "pdays"
  ],
  "med-state-license-expiry-regex-audit": [
    "as_of",
    "compact",
    "expiry",
    "license_no",
    "license_type",
    "state"
  ],
  "med-subrogation-lien-proration": [
    "fee_pct",
    "items"
  ],
  "med-supply-chain-par-udi-reorder": [
    "demand",
    "gtin",
    "hold_cost",
    "min_level",
    "on_hand",
    "ord_cost",
    "pack_size",
    "par_level",
    "sub_approved",
    "sub_gtin"
  ],
  "med-surgical-assistant-80-82-fee": [
    "allowed_cents",
    "cpt",
    "indicator",
    "modifier"
  ],
  "med-tdm-vancomycin-draw-window-audit": [
    "draw_time",
    "infusion_end",
    "next_dose_start",
    "window_min"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_addon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        pid = u.str_id(d.get("patient_id"), 64)
        if pid is None:
            return u.inv(tid, "bad_patient")
        dos = u.parse_date(d.get("dos"))
        if dos is None:
            return u.inv(tid, "bad_dos")
        codes = d.get("codes")
        if type(codes) is not list or len(codes) == 0 or len(codes) > 200:
            return u.inv(tid, "bad_codes")
        clean = []
        for c in codes:
            if type(c) is not str or len(c) != 5:
                return u.inv(tid, "bad_code")
            for ch in c:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_code")
            clean.append(c)
        parents = {"99359": ("99358",), "96376": ("96374", "96375"),
                   "64462": ("64461",), "95940": ("95937",), "76937": ("76942",)}
        present = set(clean)
        addons = sorted({c for c in clean if c in parents})
        orphans = []
        for c in addons:
            if not any(p in present for p in parents[c]):
                orphans.append(c)
        return {"task_id": tid, "status": "valid", "patient_id": pid, "dos": dos.isoformat(),
                "addon_codes": addons, "orphan_addons": orphans,
                "orphan_count": len(orphans), "ok": len(orphans) == 0}

    def fn_render_asa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        codes = d.get("cpt_codes")
        if type(codes) is not list or len(codes) == 0 or len(codes) > 100:
            return u.inv(tid, "bad_codes")
        tab = {"29881": ("01382", "01382", 5), "47562": ("00790", "00790", 7),
               "49505": ("00840", "00832", 5), "31231": ("00160", "00164", 4),
               "27447": ("01382", "01380", 5), "33533": ("00562", "00567", 12),
               "44140": ("00790", "00800", 7)}
        maps = []
        total = 0
        for c in codes:
            if type(c) is not str or len(c) != 5 or any(ch < "0" or ch > "9" for ch in c):
                return u.inv(tid, "bad_code")
            row = tab.get(c)
            if row is None:
                return u.inv(tid, "unknown_cpt")
            a, b, n = row
            maps.append({"cpt": c, "anesthesia_code": a, "alternate_code": b, "base_units": n})
            total += n
        return {"task_id": tid, "status": "valid", "mappings": maps,
                "total_base_units": total, "count": len(maps)}

    def fn_render_rbcs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        claims = d.get("claims")
        if type(claims) is not list or len(claims) == 0 or len(claims) > 100:
            return u.inv(tid, "bad_claims")
        rbcs = {"99213": "EvalMgmt", "99214": "EvalMgmt", "36415": "EvalMgmt",
                "93000": "Cardio", "93010": "Cardio", "71046": "Pulm",
                "80053": "Lab", "J1885": "Drugs", "20610": "Musc", "12001": "Skin"}
        groups = {}
        total_cents = 0
        for it in claims:
            if type(it) is not dict or len(it) != 2 or "code" not in it or "allowed_cents" not in it:
                return u.inv(tid, "bad_row")
            c = it.get("code")
            if type(c) is not str or len(c) != 5 or c not in rbcs:
                return u.inv(tid, "bad_code")
            cents = u.int_in(it.get("allowed_cents"), 0, 1000000000000)
            if cents is None:
                return u.inv(tid, "bad_cent")
            cat = rbcs[c]
            if cat not in groups:
                groups[cat] = [0, 0]
            groups[cat][0] += 1
            groups[cat][1] += cents
            total_cents += cents
        rows = []
        sum_count = 0
        sum_cents = 0
        for cat in sorted(groups):
            cnt, amt = groups[cat]
            rows.append({"category": cat, "count": cnt, "allowed_cents": amt})
            sum_count += cnt
            sum_cents += amt
        return {"task_id": tid, "status": "valid", "rows": rows,
                "total_count": len(claims), "total_allowed_cents": total_cents,
                "tieout": sum_count == len(claims) and sum_cents == total_cents}

    def fn_render_cptcat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        codes = d.get("codes")
        if type(codes) is not list or len(codes) == 0 or len(codes) > 200:
            return u.inv(tid, "bad_codes")
        results = []
        counts = {"I": 0, "II": 0, "III": 0, "PLA": 0, "MAAA": 0}
        for c in codes:
            if type(c) is not str or len(c) != 5:
                return u.inv(tid, "bad_code")
            all_digits = all("0" <= ch <= "9" for ch in c)
            if all_digits:
                cls = "I"
            else:
                p = c[:4]
                last = c[4]
                if not all("0" <= ch <= "9" for ch in p):
                    return u.inv(tid, "bad_code")
                n = int(p)
                if last == "F":
                    if not (1 <= n <= 9007):
                        return u.inv(tid, "bad_code")
                    cls = "II"
                elif last == "T":
                    if not (1 <= n <= 9999):
                        return u.inv(tid, "bad_code")
                    cls = "III"
                elif last == "U":
                    if not (1 <= n <= 9999):
                        return u.inv(tid, "bad_code")
                    cls = "PLA"
                elif last == "M":
                    if not (1 <= n <= 9999):
                        return u.inv(tid, "bad_code")
                    cls = "MAAA"
                else:
                    return u.inv(tid, "bad_code")
            results.append({"code": c, "category": cls})
            counts[cls] += 1
        return {"task_id": tid, "status": "valid", "results": results,
                "counts": counts, "total": len(results)}

    def fn_render_digit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        mp = {"FA": ("left_thumb", "finger", "left"), "F1": ("left_index", "finger", "left"),
              "F2": ("left_middle", "finger", "left"), "F3": ("left_ring", "finger", "left"),
              "F4": ("left_little", "finger", "left"), "F5": ("right_thumb", "finger", "right"),
              "F6": ("right_index", "finger", "right"), "F7": ("right_middle", "finger", "right"),
              "F8": ("right_ring", "finger", "right"), "F9": ("right_little", "finger", "right"),
              "TA": ("left_great_toe", "toe", "left"), "T1": ("left_second_toe", "toe", "left"),
              "T2": ("left_third_toe", "toe", "left"), "T3": ("left_fourth_toe", "toe", "left"),
              "T4": ("left_fifth_toe", "toe", "left"), "T5": ("right_great_toe", "toe", "right"),
              "T6": ("right_second_toe", "toe", "right"), "T7": ("right_third_toe", "toe", "right"),
              "T8": ("right_fourth_toe", "toe", "right"), "T9": ("right_fifth_toe", "toe", "right")}
        mod = d.get("modifier")
        if type(mod) is not str:
            return u.inv(tid, "bad_mod")
        if mod == "LT" or mod == "RT":
            return u.inv(tid, "generic_mod")
        if mod not in mp:
            return u.inv(tid, "bad_mod")
        lab = u.str_id(d.get("digit_label"), 40)
        if lab is None:
            return u.inv(tid, "bad_label")
        known = False
        for k in mp:
            if mp[k][0] == lab:
                known = True
        if not known:
            return u.inv(tid, "bad_label")
        exp, kind, side = mp[mod]
        if lab != exp:
            return u.inv(tid, "mismatch")
        return {"task_id": tid, "status": "valid", "modifier": mod,
                "digit_kind": kind, "laterality": side, "matched": True}

    RENDER_FNS = {
        "med-cpt-addon-plus-orphan-check": fn_render_addon,
        "med-cpt-asa-crosswalk-anesthesia": fn_render_asa,
        "med-cpt-betos-rbcs-category-rollup": fn_render_rbcs,
        "med-cpt-category-1-2-3-pla-router": fn_render_cptcat,
        "med-cpt-digit-fa-f9-ta-t9-mod-check": fn_render_digit,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_eob(tid, d, u):
        allowed = {"dos", "cpt", "modifier", "billed", "allowed", "ded", "coins", "copay", "plan_paid", "reason"}
        req = ("dos", "cpt", "billed", "allowed", "ded", "coins", "copay", "plan_paid", "reason")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        dos = u.parse_date(d["dos"])
        cpt = u.str_id(d["cpt"], 10)
        reason = u.str_id(d["reason"], 8)
        if dos is None or cpt is None or reason is None or not cpt:
            return u.inv(tid, "invalid_input")
        if not all(("0" <= c <= "9") or ("A" <= c <= "Z") for c in cpt):
            return u.inv(tid, "invalid_input")
        mv = d.get("modifier", "")
        if mv is None:
            mv = ""
        if mv == "":
            mod = ""
        else:
            mod = u.str_id(mv, 4)
            if mod is None or not all(("0" <= c <= "9") or ("A" <= c <= "Z") for c in mod):
                return u.inv(tid, "invalid_input")
        billed = u.int_in(d["billed"], 0, 100000000)
        allowed_c = u.int_in(d["allowed"], 0, 100000000)
        ded = u.int_in(d["ded"], 0, 100000000)
        coins = u.int_in(d["coins"], 0, 100000000)
        copay = u.int_in(d["copay"], 0, 100000000)
        paid = u.int_in(d["plan_paid"], 0, 100000000)
        if billed is None or allowed_c is None or ded is None or coins is None or copay is None or paid is None:
            return u.inv(tid, "invalid_input")
        if billed < allowed_c or ded + coins + copay + paid != allowed_c:
            return u.inv(tid, "invalid_input")
        patient = ded + coins + copay
        return {
            "task_id": tid, "status": "valid", "dos": dos.isoformat(), "cpt": cpt, "modifier": mod, "reason": reason,
            "clp": {"charge_cents": billed, "allowed_cents": allowed_c, "patient_resp_cents": patient, "plan_paid_cents": paid},
            "svc": {"cpt": cpt, "modifier": mod, "units": 1, "billed_cents": billed, "allowed_cents": allowed_c,
                    "deductible_cents": ded, "coinsurance_cents": coins, "copay_cents": copay, "plan_paid_cents": paid},
            "balanced": True,
        }

    def fn_render_era_audit(tid, d, u):
        allowed = {"cpt", "mod", "pos", "allowed", "fee", "tol"}
        req = ("cpt", "mod", "pos", "allowed", "fee", "tol")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        cpt = u.str_id(d["cpt"], 10)
        mod = u.str_id(d["mod"], 4)
        pos = u.str_id(d["pos"], 2)
        allowed_c = u.int_in(d["allowed"], 0, 100000000)
        fee = u.int_in(d["fee"], 0, 100000000)
        tol = u.int_in(d["tol"], 0, 1000000)
        if None in (cpt, mod, pos, allowed_c, fee, tol):
            return u.inv(tid, "invalid_input")
        if not cpt or not mod or not all(("0" <= c <= "9") or ("A" <= c <= "Z") for c in cpt + mod):
            return u.inv(tid, "invalid_input")
        if len(pos) != 2 or not all("0" <= c <= "9" for c in pos):
            return u.inv(tid, "invalid_input")
        variance = fee - allowed_c
        return {
            "task_id": tid, "status": "valid", "cpt": cpt, "modifier": mod, "pos": pos,
            "allowed_cents": allowed_c, "expected_allowed_cents": fee, "variance_cents": variance,
            "underpaid": variance > 0, "within_tolerance": variance <= tol, "flag": variance > tol,
            "underpayment_excess_cents": max(0, variance - tol),
        }

    def fn_render_era_pr_cap(tid, d, u):
        allowed = {"pr1", "pr2", "pr3", "oop_rem", "copay_cap", "ded_rem"}
        req = ("pr1", "pr2", "pr3", "oop_rem", "copay_cap", "ded_rem")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        pr1 = u.int_in(d["pr1"], 0, 100000000)
        pr2 = u.int_in(d["pr2"], 0, 100000000)
        pr3 = u.int_in(d["pr3"], 0, 100000000)
        oop = u.int_in(d["oop_rem"], 0, 100000000)
        copay_cap = u.int_in(d["copay_cap"], 0, 100000000)
        ded_rem = u.int_in(d["ded_rem"], 0, 100000000)
        if None in (pr1, pr2, pr3, oop, copay_cap, ded_rem):
            return u.inv(tid, "invalid_input")
        total = pr1 + pr2 + pr3
        over_oop = max(0, total - oop)
        over_copay = max(0, pr3 - copay_cap)
        over_ded = max(0, pr1 - ded_rem)
        return {
            "task_id": tid, "status": "valid", "pr1_cents": pr1, "pr2_cents": pr2, "pr3_cents": pr3,
            "patient_resp_cents": total, "oop_remaining_cents": oop, "copay_cap_cents": copay_cap,
            "deductible_remaining_cents": ded_rem, "over_oop_cents": over_oop, "over_copay_cents": over_copay,
            "over_deductible_cents": over_ded, "compliant": over_oop == 0 and over_copay == 0 and over_ded == 0,
        }

    def fn_render_esrd_pps(tid, d, u):
        allowed = {"base", "age", "bsa_x100", "onset_days", "tdapa_units", "tdapa_rate"}
        req = ("base", "age", "bsa_x100", "onset_days", "tdapa_units", "tdapa_rate")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        base = u.int_in(d["base"], 0, 10000000)
        age = u.int_in(d["age"], 0, 120)
        bsa = u.int_in(d["bsa_x100"], 50, 300)
        onset = u.int_in(d["onset_days"], 0, 10000)
        units = u.int_in(d["tdapa_units"], 0, 1000)
        rate = u.int_in(d["tdapa_rate"], 0, 10000000)
        if None in (base, age, bsa, onset, units, rate):
            return u.inv(tid, "invalid_input")
        age_bp = 12000 if age < 18 else (11000 if age >= 75 else 10000)
        bsa_bp = 9500 if bsa < 150 else (10500 if bsa > 200 else 10000)
        onset_bp = 11000 if onset < 120 else 10000
        step1 = u.div_he(base * age_bp, 10000)
        step2 = u.div_he(step1 * bsa_bp, 10000)
        pps = u.div_he(step2 * onset_bp, 10000)
        tdapa = units * rate
        return {
            "task_id": tid, "status": "valid", "base_rate_cents": base,
            "age_multiplier_bp": age_bp, "bsa_multiplier_bp": bsa_bp, "onset_multiplier_bp": onset_bp,
            "pps_adjusted_cents": pps, "tdapa_cents": tdapa, "total_cents": pps + tdapa,
        }

    def fn_render_facility_ics(tid, d, u):
        import datetime
        allowed = {"site", "start", "months", "contact"}
        req = ("site", "start", "months")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        site = u.str_id(d["site"], 32)
        start = u.parse_date(d["start"])
        months = u.int_in(d["months"], 1, 60)
        if site is None or start is None or months is None:
            return u.inv(tid, "invalid_input")
        if start.day > 28 or not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "-_" for c in site):
            return u.inv(tid, "invalid_input")
        if "contact" in d and d["contact"] is not None:
            if u.str_id(d["contact"], 32) is None:
                return u.inv(tid, "invalid_input")
        gen_n = months
        drill_n = (months + 2) // 3
        annual_n = (months + 11) // 12
        events = []
        for i in range(gen_n):
            idx = start.month - 1 + i
            events.append(("gen", datetime.date(start.year + idx // 12, idx % 12 + 1, start.day), "Monthly generator load test (30 min)"))
        for j in range(drill_n):
            idx = start.month - 1 + 3 * j
            events.append(("drill", datetime.date(start.year + idx // 12, idx % 12 + 1, start.day), "Quarterly shift fire drill"))
        for k in range(annual_n):
            idx = start.month - 1 + 12 * k
            events.append(("inspect", datetime.date(start.year + idx // 12, idx % 12 + 1, start.day), "Annual sprinkler inspection"))
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MagnusFleet//HealthcareCompliance//EN", "CALSCALE:GREGORIAN"]
        for kind, dt, summary in events:
            ymd = f"{dt.year:04d}{dt.month:02d}{dt.day:02d}"
            nxt = dt + datetime.timedelta(days=1)
            nymd = f"{nxt.year:04d}{nxt.month:02d}{nxt.day:02d}"
            lines.extend(["BEGIN:VEVENT", f"UID:{kind}-{ymd}@{site}", "DTSTAMP:20260101T000000Z",
                          f"DTSTART;VALUE=DATE:{ymd}", f"DTEND;VALUE=DATE:{nymd}", f"SUMMARY:{summary}", "END:VEVENT"])
        lines.append("END:VCALENDAR")
        return {
            "task_id": tid, "status": "valid", "site": site, "start": start.isoformat(), "months": months,
            "generator_tests": gen_n, "fire_drills": drill_n, "annual_inspections": annual_n,
            "event_count": len(events), "ics": "\r\n".join(lines) + "\r\n",
        }

    RENDER_FNS = {
        "med-eob-paper-text-to-835-json": fn_render_eob,
        "med-era-contract-variance-audit": fn_render_era_audit,
        "med-era-patient-resp-cap-check": fn_render_era_pr_cap,
        "med-esrd-pps-dialysis-tdapa": fn_render_esrd_pps,
        "med-facility-generator-life-safety-ics": fn_render_facility_ics,
    }
    return RENDER_FNS


def _init_b2():
    def fn_snf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("sd", "days", "ptb", "otb", "slpb", "nrsb", "ntab", "ptm", "otm", "slpm", "nrsm", "ntam")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sd = u.parse_date(d["sd"])
        days = u.int_in(d["days"], 1, 100)
        ptb = u.int_in(d["ptb"], 0, 1000000000)
        otb = u.int_in(d["otb"], 0, 1000000000)
        slpb = u.int_in(d["slpb"], 0, 1000000000)
        nrsb = u.int_in(d["nrsb"], 0, 1000000000)
        ntab = u.int_in(d["ntab"], 0, 1000000000)
        ptm = u.int_in(d["ptm"], 1, 1000)
        otm = u.int_in(d["otm"], 1, 1000)
        slpm = u.int_in(d["slpm"], 1, 1000)
        nrsm = u.int_in(d["nrsm"], 1, 1000)
        ntam = u.int_in(d["ntam"], 1, 1000)
        if None in (sd, days, ptb, otb, slpb, nrsb, ntab, ptm, otm, slpm, nrsm, ntam):
            return u.inv(tid, "bad_value")
        pt = ot = slp = nrs = nta = 0
        for day in range(1, days + 1):
            if day <= 20:
                pf = 100
            else:
                pf = 100 - 2 * ((day - 14) // 7)
                if pf < 0:
                    pf = 0
            nf = 300 if day <= 3 else 100
            pt += u.div_he(ptb * pf * ptm, 10000)
            ot += u.div_he(otb * pf * otm, 10000)
            slp += u.div_he(slpb * 100 * slpm, 10000)
            nrs += u.div_he(nrsb * 100 * nrsm, 10000)
            nta += u.div_he(ntab * nf * ntam, 10000)
        tot = pt + ot + slp + nrs + nta
        return {"task_id": tid, "status": "valid", "total_cents": tot, "pt_cents": pt,
                "ot_cents": ot, "slp_cents": slp, "nrs_cents": nrs, "nta_cents": nta}

    def fn_spd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("mode", "temp", "exposure", "bi_pass", "recall")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        mode = u.str_id(d["mode"])
        temp = u.int_in(d["temp"], 0, 300)
        exp = u.int_in(d["exposure"], 0, 10000)
        bi = d["bi_pass"]
        rec = d["recall"]
        if mode not in ("prevacuum", "gravity") or temp is None or exp is None or not isinstance(bi, bool) or not isinstance(rec, bool):
            return u.inv(tid, "bad_value")
        if mode == "prevacuum":
            min_t = 132
            min_e = 4
        else:
            min_t = 121
            min_e = 30
        tok = temp >= min_t
        eok = exp >= min_e
        return {"task_id": tid, "status": "valid", "temp_ok": tok, "time_ok": eok,
                "bi_ok": bi, "recall_ok": rec, "passed": tok and eok and bi and rec}

    def fn_courier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("pd", "dd", "pm", "dm", "temp", "sla", "total", "ontime")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pd = u.parse_date(d["pd"])
        dd = u.parse_date(d["dd"])
        pm = u.int_in(d["pm"], 0, 1439)
        dm = u.int_in(d["dm"], 0, 1439)
        temp = u.int_in(d["temp"], 0, 200)
        sla = u.int_in(d["sla"], 1, 10080)
        total = u.int_in(d["total"], 1, 100000)
        ontime = u.int_in(d["ontime"], 0, 100000)
        if None in (pd, dd, pm, dm, temp, sla, total, ontime) or ontime > total:
            return u.inv(tid, "bad_value")
        transit = (dd - pd).days * 1440 + (dm - pm)
        if transit < 0:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "transit_min": transit,
                "temp_ok": 20 <= temp <= 80, "current_on_time": transit <= sla,
                "sla_pct_bps": u.div_he(ontime * 10000, total)}

    def fn_em(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("phys_npi", "app_npi", "phys_min", "app_min", "level")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pn = u.str_id(d["phys_npi"])
        an = u.str_id(d["app_npi"])
        pm = u.int_in(d["phys_min"], 0, 1440)
        am = u.int_in(d["app_min"], 0, 1440)
        lvl = u.int_in(d["level"], 1, 5)
        if pn is None or an is None or pm is None or am is None or lvl is None:
            return u.inv(tid, "bad_value")
        total = pm + am
        if total <= 0:
            return u.inv(tid, "bad_value")
        if lvl == 1:
            thr = 10
        elif lvl == 2:
            thr = 20
        elif lvl == 3:
            thr = 30
        elif lvl == 4:
            thr = 40
        else:
            thr = 55
        if pm * 2 > total:
            role = "physician"
            npi = pn
        elif am * 2 > total:
            role = "app"
            npi = an
        else:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "total_min": total,
                "threshold_met": total >= thr, "billing_npi": npi, "billing_role": role}

    def fn_surg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("fee", "p54", "p55", "p56", "pdays", "cdays")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fee = u.int_in(d["fee"], 0, 1000000000)
        p54 = u.int_in(d["p54"], 0, 100)
        p55 = u.int_in(d["p55"], 0, 100)
        p56 = u.int_in(d["p56"], 0, 100)
        pdays = u.int_in(d["pdays"], 1, 366)
        cdays = u.int_in(d["cdays"], 0, 366)
        if None in (fee, p54, p55, p56, pdays, cdays):
            return u.inv(tid, "bad_value")
        if p54 + p55 + p56 != 100 or cdays > pdays:
            return u.inv(tid, "bad_value")
        f54 = (fee * p54) // 100
        f55 = (fee * p55) // 100
        f56 = fee - f54 - f55
        pr = u.div_he(f55 * cdays, pdays)
        return {"task_id": tid, "status": "valid", "fee54_cents": f54,
                "fee55_full_cents": f55, "fee55_prorated_cents": pr,
                "fee56_cents": f56, "total_cents": f54 + f56 + pr}

    RENDER_FNS = {
        "med-snf-pdpm-variable-perdiem": fn_snf,
        "med-spd-autoclave-sterilization-log": fn_spd,
        "med-specimen-courier-route-sla-check": fn_courier,
        "med-split-shared-em-time-audit": fn_em,
        "med-split-surgical-54-55-56-prorate": fn_surg,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_license(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("as_of", "state", "license_no", "license_type", "compact", "expiry")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        as_of, state, lic = d["as_of"], d["state"], d["license_no"]
        ltype, compact, expiry = d["license_type"], d["compact"], d["expiry"]
        if not isinstance(as_of, str) or not isinstance(expiry, str):
            return u.inv(tid, "bad_input")
        da, de = u.parse_date(as_of), u.parse_date(expiry)
        if da is None or de is None:
            return u.inv(tid, "bad_input")
        if not isinstance(state, str) or re.fullmatch(r"[A-Z]{2}", state, re.ASCII) is None:
            return u.inv(tid, "bad_input")
        if not isinstance(lic, str) or not isinstance(ltype, str) or not isinstance(compact, bool):
            return u.inv(tid, "bad_input")
        if ltype not in ("MD", "DO", "RN", "PharmD"):
            return u.inv(tid, "bad_input")
        pats = {"CA": r"[A-Z]\d{5}", "NY": r"\d{6}", "TX": r"[A-Z]{2}\d{4}", "FL": r"[A-Z]{2}\d{5}"}
        if re.fullmatch(pats.get(state, r"[A-Z0-9]{4,10}"), lic, re.ASCII) is None:
            return u.inv(tid, "bad_input")
        days = (de - da).days
        if days < 0:
            bucket = "expired"
        elif days <= 30:
            bucket = "within_30"
        elif days <= 60:
            bucket = "within_60"
        elif days <= 90:
            bucket = "within_90"
        else:
            bucket = "beyond_90"
        return {"task_id": tid, "status": "valid", "days_remaining": days, "expiry_bucket": bucket, "compact_privilege": compact}

    def fn_render_lien(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("items", "fee_pct")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        items, fee_pct = d["items"], d["fee_pct"]
        fp = u.int_in(fee_pct, 0, 100)
        if not isinstance(items, list) or len(items) == 0 or len(items) > 100 or fp is None:
            return u.inv(tid, "bad_input")
        billed = paid = cnt = 0
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            if not all(k in it and it[k] is not None for k in ("billed", "paid", "accident", "icd")):
                return u.inv(tid, "bad_input")
            b = u.int_in(it["billed"], 0, 10**12)
            p = u.int_in(it["paid"], 0, 10**12)
            acc, icd = it["accident"], it["icd"]
            if b is None or p is None or not isinstance(acc, bool) or not isinstance(icd, bool):
                return u.inv(tid, "bad_input")
            if acc and icd:
                billed += b
                paid += p
                cnt += 1
        fee = u.div_he(paid * fp, 100)
        return {"task_id": tid, "status": "valid", "accident_billed_cents": billed, "lien_paid_cents": paid, "attorney_fee_cents": fee, "net_recovery_cents": paid - fee, "included_items": cnt}

    def fn_render_par(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("gtin", "on_hand", "min_level", "par_level", "pack_size", "demand", "ord_cost", "hold_cost")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        gtin = d["gtin"]
        if not isinstance(gtin, str) or not gtin.isascii() or not gtin.isdigit() or not (8 <= len(gtin) <= 14):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hand"], 0, 10**9)
        mn = u.int_in(d["min_level"], 0, 10**9)
        par = u.int_in(d["par_level"], 0, 10**9)
        pack = u.int_in(d["pack_size"], 1, 10**6)
        dem = u.int_in(d["demand"], 0, 10**9)
        oc = u.int_in(d["ord_cost"], 0, 10**9)
        hc = u.int_in(d["hold_cost"], 1, 10**9)
        if any(v is None for v in (oh, mn, par, pack, dem, oc, hc)):
            return u.inv(tid, "bad_input")
        sub_gtin = d.get("sub_gtin", "")
        if sub_gtin is None:
            sub_gtin = ""
        sub_ok = d.get("sub_approved", False)
        if sub_ok is None:
            sub_ok = False
        if not isinstance(sub_gtin, str):
            return u.inv(tid, "bad_input")
        if sub_gtin != "" and (not sub_gtin.isascii() or not sub_gtin.isdigit() or not (8 <= len(sub_gtin) <= 14)):
            return u.inv(tid, "bad_input")
        if not isinstance(sub_ok, bool):
            return u.inv(tid, "bad_input")
        target = par if par >= mn else mn
        shortage = target - oh
        if shortage > 0:
            reorder_needed = True
            reorder_qty = ((shortage + pack - 1) // pack) * pack
        else:
            reorder_needed = False
            reorder_qty = 0
        eoq_units = math.isqrt((2 * dem * oc) // hc)
        eoq_cases = (eoq_units + pack - 1) // pack
        return {"task_id": tid, "status": "valid", "below_min": oh < mn, "below_par": oh < par, "reorder_needed": reorder_needed, "reorder_qty": reorder_qty, "eoq_units": eoq_units, "eoq_cases": eoq_cases, "eoq_pack_units": eoq_cases * pack, "using_substitute": sub_gtin != "" and sub_ok}

    def fn_render_surg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cpt", "indicator", "modifier", "allowed_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cpt, modifier = d["cpt"], d["modifier"]
        if not isinstance(cpt, str) or not cpt.isascii() or not cpt.isdigit() or len(cpt) != 5:
            return u.inv(tid, "bad_input")
        ind = u.int_in(d["indicator"], 0, 9)
        if ind is None or ind not in (0, 1, 2, 9):
            return u.inv(tid, "bad_input")
        if not isinstance(modifier, str) or modifier not in ("80", "81", "82", "AS"):
            return u.inv(tid, "bad_input")
        allowed = u.int_in(d["allowed_cents"], 0, 10**12)
        if allowed is None:
            return u.inv(tid, "bad_input")
        if ind in (0, 1, 9):
            payable = False
            fee = 0
        else:
            payable = True
            fee = u.div_he(allowed * 136, 1000) if modifier == "AS" else u.div_he(allowed * 16, 100)
        return {"task_id": tid, "status": "valid", "assistant_payable": payable, "assistant_fee_cents": fee, "indicator": ind}

    def fn_render_tdm(tid, d, u):
        import datetime, re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("infusion_end", "next_dose_start", "draw_time", "window_min")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        window = u.int_in(d["window_min"], 0, 1440)
        if window is None:
            return u.inv(tid, "bad_input")
        pat = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
        dts = []
        for key in ("infusion_end", "next_dose_start", "draw_time"):
            s = d[key]
            if not isinstance(s, str) or re.fullmatch(pat, s, re.ASCII) is None:
                return u.inv(tid, "bad_input")
            try:
                dts.append(datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M"))
            except ValueError:
                return u.inv(tid, "bad_input")
        t_end, t_next, t_draw = dts
        db = t_next - t_draw
        m_before = db.days * 1440 + db.seconds // 60
        de = t_draw - t_end
        m_from_end = de.days * 1440 + de.seconds // 60
        if m_before < 0:
            cls = "late"
        elif m_before <= window:
            cls = "on_time"
        else:
            cls = "early"
        return {"task_id": tid, "status": "valid", "minutes_from_infusion_end": m_from_end, "minutes_before_next_dose": m_before, "classification": cls}

    RENDER_FNS = {
        "med-state-license-expiry-regex-audit": fn_render_license,
        "med-subrogation-lien-proration": fn_render_lien,
        "med-supply-chain-par-udi-reorder": fn_render_par,
        "med-surgical-assistant-80-82-fee": fn_render_surg,
        "med-tdm-vancomycin-draw-window-audit": fn_render_tdm,
    }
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
    if type(inp) is not dict:
        raise ValueError("input must be a JSON object")
    if len(inp) == 1:
        rk = next(iter(inp))
        if rk in KEY_TO_TASK:
            if KEY_TO_TASK[rk] != handler:
                raise ValueError("handler does not match input route key")
            payload = inp[rk]
        else:
            payload = inp
    else:
        payload = inp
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
