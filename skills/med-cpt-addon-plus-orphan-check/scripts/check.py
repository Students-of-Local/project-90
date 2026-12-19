#!/usr/bin/env python3
"""Clean-room independent verifier for med-cpt-addon-plus-orphan-check."""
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
    def fn_check_addon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        pid = u.str_id(d.get("patient_id"), 64)
        if pid is None:
            return u.inv(tid, "bad_patient")
        dos = u.parse_date(d.get("dos"))
        if dos is None:
            return u.inv(tid, "bad_dos")
        codes = d.get("codes")
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 200:
            return u.inv(tid, "bad_codes")
        par = {"99359": ["99358"], "96376": ["96374", "96375"],
               "64462": ["64461"], "95940": ["95937"], "76937": ["76942"]}
        seen = {}
        for c in codes:
            if not isinstance(c, str) or len(c) != 5 or any(ord(x) < 48 or ord(x) > 57 for x in c):
                return u.inv(tid, "bad_code")
            seen[c] = 1
        addons = []
        for c in seen:
            if c in par:
                addons.append(c)
        addons.sort()
        orphans = []
        for c in addons:
            found = False
            for p in par[c]:
                if p in seen:
                    found = True
            if not found:
                orphans.append(c)
        return {"task_id": tid, "status": "valid", "patient_id": pid, "dos": dos.isoformat(),
                "addon_codes": addons, "orphan_addons": orphans,
                "orphan_count": len(orphans), "ok": len(orphans) == 0}

    def fn_check_asa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        codes = d.get("cpt_codes")
        if not isinstance(codes, list) or not codes or len(codes) > 100:
            return u.inv(tid, "bad_codes")
        tab = {"29881": {"a": "01382", "b": "01382", "n": 5},
               "47562": {"a": "00790", "b": "00790", "n": 7},
               "49505": {"a": "00840", "b": "00832", "n": 5},
               "31231": {"a": "00160", "b": "00164", "n": 4},
               "27447": {"a": "01382", "b": "01380", "n": 5},
               "33533": {"a": "00562", "b": "00567", "n": 12},
               "44140": {"a": "00790", "b": "00800", "n": 7}}
        maps = []
        total = 0
        for i in range(len(codes)):
            c = codes[i]
            if not isinstance(c, str) or len(c) != 5:
                return u.inv(tid, "bad_code")
            for ch in c:
                if ord(ch) < 48 or ord(ch) > 57:
                    return u.inv(tid, "bad_code")
            if c not in tab:
                return u.inv(tid, "unknown_cpt")
            r = tab[c]
            maps.append({"cpt": c, "anesthesia_code": r["a"],
                         "alternate_code": r["b"], "base_units": r["n"]})
            total += r["n"]
        return {"task_id": tid, "status": "valid", "mappings": maps,
                "total_base_units": total, "count": len(maps)}

    def fn_check_rbcs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        claims = d.get("claims")
        if not isinstance(claims, list) or len(claims) < 1 or len(claims) > 100:
            return u.inv(tid, "bad_claims")
        rbcs = {"99213": "EvalMgmt", "99214": "EvalMgmt", "36415": "EvalMgmt",
                "93000": "Cardio", "93010": "Cardio", "71046": "Pulm",
                "80053": "Lab", "J1885": "Drugs", "20610": "Musc", "12001": "Skin"}
        groups = {}
        total_cents = 0
        for it in claims:
            if not isinstance(it, dict) or len(it.keys()) != 2:
                return u.inv(tid, "bad_row")
            if "code" not in it or "allowed_cents" not in it:
                return u.inv(tid, "bad_row")
            c = it.get("code")
            if not isinstance(c, str) or len(c) != 5 or c not in rbcs:
                return u.inv(tid, "bad_code")
            cents = u.int_in(it.get("allowed_cents"), 0, 1000000000000)
            if cents is None:
                return u.inv(tid, "bad_cent")
            cat = rbcs[c]
            rec = groups.get(cat)
            if rec is None:
                rec = {"count": 0, "allowed_cents": 0}
                groups[cat] = rec
            rec["count"] += 1
            rec["allowed_cents"] += cents
            total_cents += cents
        rows = []
        sum_count = 0
        sum_cents = 0
        for cat in sorted(groups.keys()):
            rec = groups[cat]
            rows.append({"category": cat, "count": rec["count"],
                         "allowed_cents": rec["allowed_cents"]})
            sum_count += rec["count"]
            sum_cents += rec["allowed_cents"]
        return {"task_id": tid, "status": "valid", "rows": rows,
                "total_count": len(claims), "total_allowed_cents": total_cents,
                "tieout": sum_count == len(claims) and sum_cents == total_cents}

    def fn_check_cptcat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        codes = d.get("codes")
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 200:
            return u.inv(tid, "bad_codes")
        results = []
        counts = {"I": 0, "II": 0, "III": 0, "PLA": 0, "MAAA": 0}
        for i in range(len(codes)):
            c = codes[i]
            if not isinstance(c, str) or len(c) != 5:
                return u.inv(tid, "bad_code")
            prefix = c[0:4]
            tail = c[4]
            if all(ord(x) >= 48 and ord(x) <= 57 for x in c):
                cls = "I"
            else:
                if any(ord(x) < 48 or ord(x) > 57 for x in prefix):
                    return u.inv(tid, "bad_code")
                num = int(prefix)
                if tail == "F":
                    cls = "II" if (num >= 1 and num <= 9007) else None
                elif tail == "T":
                    cls = "III" if (num >= 1 and num <= 9999) else None
                elif tail == "U":
                    cls = "PLA" if (num >= 1 and num <= 9999) else None
                elif tail == "M":
                    cls = "MAAA" if (num >= 1 and num <= 9999) else None
                else:
                    cls = None
                if cls is None:
                    return u.inv(tid, "bad_code")
            results.append({"code": c, "category": cls})
            counts[cls] = counts.get(cls, 0) + 1
        return {"task_id": tid, "status": "valid", "results": results,
                "counts": counts, "total": len(results)}

    def fn_check_digit(tid, d, u):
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
        if not isinstance(mod, str):
            return u.inv(tid, "bad_mod")
        if mod in ("LT", "RT"):
            return u.inv(tid, "generic_mod")
        if mod not in mp:
            return u.inv(tid, "bad_mod")
        lab = d.get("digit_label")
        if not isinstance(lab, str) or len(lab) == 0 or len(lab) > 40:
            return u.inv(tid, "bad_label")
        if lab != lab.strip():
            return u.inv(tid, "bad_label")
        for ch in lab:
            o = ord(ch)
            if o < 32 or o == 127:
                return u.inv(tid, "bad_label")
        labels = []
        for k in mp:
            labels.append(mp[k][0])
        if lab not in labels:
            return u.inv(tid, "bad_label")
        exp, kind, side = mp[mod]
        if lab != exp:
            return u.inv(tid, "mismatch")
        return {"task_id": tid, "status": "valid", "modifier": mod,
                "digit_kind": kind, "laterality": side, "matched": True}

    CHECK_FNS = {
        "med-cpt-addon-plus-orphan-check": fn_check_addon,
        "med-cpt-asa-crosswalk-anesthesia": fn_check_asa,
        "med-cpt-betos-rbcs-category-rollup": fn_check_rbcs,
        "med-cpt-category-1-2-3-pla-router": fn_check_cptcat,
        "med-cpt-digit-fa-f9-ta-t9-mod-check": fn_check_digit,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_eob(tid, d, u):
        allowed = {"dos", "cpt", "modifier", "billed", "allowed", "ded", "coins", "copay", "plan_paid", "reason"}
        req = ("dos", "cpt", "billed", "allowed", "ded", "coins", "copay", "plan_paid", "reason")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        dos = u.parse_date(d["dos"])
        cpt = u.str_id(d["cpt"], 10)
        reason = u.str_id(d["reason"], 8)
        if dos is None or cpt is None or reason is None or len(cpt) == 0:
            return u.inv(tid, "invalid_input")
        for ch in cpt:
            if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                return u.inv(tid, "invalid_input")
        mv = d.get("modifier", "")
        if mv is None:
            mv = ""
        if mv == "":
            mod = ""
        else:
            mod = u.str_id(mv, 4)
            if mod is None:
                return u.inv(tid, "invalid_input")
            for ch in mod:
                if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                    return u.inv(tid, "invalid_input")
        billed = u.int_in(d["billed"], 0, 100000000)
        allow = u.int_in(d["allowed"], 0, 100000000)
        ded = u.int_in(d["ded"], 0, 100000000)
        coins = u.int_in(d["coins"], 0, 100000000)
        copay = u.int_in(d["copay"], 0, 100000000)
        paid = u.int_in(d["plan_paid"], 0, 100000000)
        if None in (billed, allow, ded, coins, copay, paid):
            return u.inv(tid, "invalid_input")
        if billed < allow or ded + coins + copay + paid != allow:
            return u.inv(tid, "invalid_input")
        patient = ded + coins + copay
        return {
            "task_id": tid, "status": "valid", "dos": dos.isoformat(), "cpt": cpt, "modifier": mod, "reason": reason,
            "clp": {"charge_cents": billed, "allowed_cents": allow, "patient_resp_cents": patient, "plan_paid_cents": paid},
            "svc": {"cpt": cpt, "modifier": mod, "units": 1, "billed_cents": billed, "allowed_cents": allow,
                    "deductible_cents": ded, "coinsurance_cents": coins, "copay_cents": copay, "plan_paid_cents": paid},
            "balanced": True,
        }

    def fn_check_era_audit(tid, d, u):
        allowed = {"cpt", "mod", "pos", "allowed", "fee", "tol"}
        req = ("cpt", "mod", "pos", "allowed", "fee", "tol")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        cpt = u.str_id(d["cpt"], 10)
        mod = u.str_id(d["mod"], 4)
        pos = u.str_id(d["pos"], 2)
        allowed_c = u.int_in(d["allowed"], 0, 100000000)
        fee = u.int_in(d["fee"], 0, 100000000)
        tol = u.int_in(d["tol"], 0, 1000000)
        if cpt is None or mod is None or pos is None or allowed_c is None or fee is None or tol is None:
            return u.inv(tid, "invalid_input")
        if len(cpt) == 0 or len(mod) == 0:
            return u.inv(tid, "invalid_input")
        for ch in cpt + mod:
            if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                return u.inv(tid, "invalid_input")
        if len(pos) != 2:
            return u.inv(tid, "invalid_input")
        for ch in pos:
            if not ("0" <= ch <= "9"):
                return u.inv(tid, "invalid_input")
        variance = fee - allowed_c
        return {
            "task_id": tid, "status": "valid", "cpt": cpt, "modifier": mod, "pos": pos,
            "allowed_cents": allowed_c, "expected_allowed_cents": fee, "variance_cents": variance,
            "underpaid": variance > 0, "within_tolerance": variance <= tol, "flag": variance > tol,
            "underpayment_excess_cents": max(0, variance - tol),
        }

    def fn_check_era_pr_cap(tid, d, u):
        allowed = {"pr1", "pr2", "pr3", "oop_rem", "copay_cap", "ded_rem"}
        req = ("pr1", "pr2", "pr3", "oop_rem", "copay_cap", "ded_rem")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        pr1 = u.int_in(d["pr1"], 0, 100000000)
        pr2 = u.int_in(d["pr2"], 0, 100000000)
        pr3 = u.int_in(d["pr3"], 0, 100000000)
        oop = u.int_in(d["oop_rem"], 0, 100000000)
        copay_cap = u.int_in(d["copay_cap"], 0, 100000000)
        ded_rem = u.int_in(d["ded_rem"], 0, 100000000)
        if any(x is None for x in (pr1, pr2, pr3, oop, copay_cap, ded_rem)):
            return u.inv(tid, "invalid_input")
        total = pr1 + pr2 + pr3
        over_oop = total - oop if total > oop else 0
        over_copay = pr3 - copay_cap if pr3 > copay_cap else 0
        over_ded = pr1 - ded_rem if pr1 > ded_rem else 0
        return {
            "task_id": tid, "status": "valid", "pr1_cents": pr1, "pr2_cents": pr2, "pr3_cents": pr3,
            "patient_resp_cents": total, "oop_remaining_cents": oop, "copay_cap_cents": copay_cap,
            "deductible_remaining_cents": ded_rem, "over_oop_cents": over_oop, "over_copay_cents": over_copay,
            "over_deductible_cents": over_ded, "compliant": over_oop == 0 and over_copay == 0 and over_ded == 0,
        }

    def fn_check_esrd_pps(tid, d, u):
        allowed = {"base", "age", "bsa_x100", "onset_days", "tdapa_units", "tdapa_rate"}
        req = ("base", "age", "bsa_x100", "onset_days", "tdapa_units", "tdapa_rate")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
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
        pps = u.div_he(u.div_he(u.div_he(base * age_bp, 10000) * bsa_bp, 10000) * onset_bp, 10000)
        tdapa = units * rate
        return {
            "task_id": tid, "status": "valid", "base_rate_cents": base,
            "age_multiplier_bp": age_bp, "bsa_multiplier_bp": bsa_bp, "onset_multiplier_bp": onset_bp,
            "pps_adjusted_cents": pps, "tdapa_cents": tdapa, "total_cents": pps + tdapa,
        }

    def fn_check_facility_ics(tid, d, u):
        import datetime
        allowed = {"site", "start", "months", "contact"}
        req = ("site", "start", "months")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        site = u.str_id(d["site"], 32)
        start = u.parse_date(d["start"])
        months = u.int_in(d["months"], 1, 60)
        if site is None or start is None or months is None:
            return u.inv(tid, "invalid_input")
        if start.day > 28:
            return u.inv(tid, "invalid_input")
        for ch in site:
            if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "-_"):
                return u.inv(tid, "invalid_input")
        if "contact" in d and d["contact"] is not None:
            if u.str_id(d["contact"], 32) is None:
                return u.inv(tid, "invalid_input")
        gen_n = months
        drill_n = (months + 2) // 3
        annual_n = (months + 11) // 12
        series = []
        for i in range(gen_n):
            series.append(("gen", i, "Monthly generator load test (30 min)"))
        for j in range(drill_n):
            series.append(("drill", 3 * j, "Quarterly shift fire drill"))
        for k in range(annual_n):
            series.append(("inspect", 12 * k, "Annual sprinkler inspection"))
        body = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Project90//HealthcareCompliance//EN", "CALSCALE:GREGORIAN"]
        for kind, shift, summary in series:
            idx = start.month - 1 + shift
            dt = datetime.date(start.year + idx // 12, idx % 12 + 1, start.day)
            ymd = f"{dt.year:04d}{dt.month:02d}{dt.day:02d}"
            nxt = dt + datetime.timedelta(days=1)
            nymd = f"{nxt.year:04d}{nxt.month:02d}{nxt.day:02d}"
            body.extend(["BEGIN:VEVENT", f"UID:{kind}-{ymd}@{site}", "DTSTAMP:20260101T000000Z",
                         f"DTSTART;VALUE=DATE:{ymd}", f"DTEND;VALUE=DATE:{nymd}", f"SUMMARY:{summary}", "END:VEVENT"])
        body.append("END:VCALENDAR")
        return {
            "task_id": tid, "status": "valid", "site": site, "start": start.isoformat(), "months": months,
            "generator_tests": gen_n, "fire_drills": drill_n, "annual_inspections": annual_n,
            "event_count": len(series), "ics": "\r\n".join(body) + "\r\n",
        }

    CHECK_FNS = {
        "med-eob-paper-text-to-835-json": fn_check_eob,
        "med-era-contract-variance-audit": fn_check_era_audit,
        "med-era-patient-resp-cap-check": fn_check_era_pr_cap,
        "med-esrd-pps-dialysis-tdapa": fn_check_esrd_pps,
        "med-facility-generator-life-safety-ics": fn_check_facility_ics,
    }
    return CHECK_FNS


def _init_b2():
    def chk_snf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("sd", "days", "ptb", "otb", "slpb", "nrsb", "ntab", "ptm", "otm", "slpm", "nrsm", "ntam")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        if u.parse_date(d["sd"]) is None:
            return u.inv(tid, "bad_value")
        n_days = u.int_in(d["days"], 1, 100)
        bases = [u.int_in(d[k], 0, 10**9) for k in ("ptb", "otb", "slpb", "nrsb", "ntab")]
        mults = [u.int_in(d[k], 1, 1000) for k in ("ptm", "otm", "slpm", "nrsm", "ntam")]
        if n_days is None or any(v is None for v in bases) or any(v is None for v in mults):
            return u.inv(tid, "bad_value")
        ptb, otb, slpb, nrsb, ntab = bases
        ptm, otm, slpm, nrsm, ntam = mults
        acc_pt = acc_ot = acc_slp = acc_nrs = acc_nta = 0
        for dy in range(1, n_days + 1):
            p_adj = 100 if dy <= 20 else max(0, 100 - 2 * ((dy - 14) // 7))
            n_adj = 300 if dy <= 3 else 100
            acc_pt += u.div_he(ptb * p_adj * ptm, 10000)
            acc_ot += u.div_he(otb * p_adj * otm, 10000)
            acc_slp += u.div_he(slpb * slpm, 100)
            acc_nrs += u.div_he(nrsb * nrsm, 100)
            acc_nta += u.div_he(ntab * n_adj * ntam, 10000)
        return {
            "task_id": tid, "status": "valid",
            "total_cents": acc_pt + acc_ot + acc_slp + acc_nrs + acc_nta,
            "pt_cents": acc_pt, "ot_cents": acc_ot, "slp_cents": acc_slp,
            "nrs_cents": acc_nrs, "nta_cents": acc_nta,
        }

    def chk_spd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("mode", "temp", "exposure", "bi_pass", "recall")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        mode_v = u.str_id(d["mode"])
        temp_v = u.int_in(d["temp"], 0, 300)
        exp_v = u.int_in(d["exposure"], 0, 10000)
        bi_v, rec_v = d["bi_pass"], d["recall"]
        lims = {"prevacuum": (132, 4), "gravity": (121, 30)}
        if mode_v not in lims or temp_v is None or exp_v is None or type(bi_v) is not bool or type(rec_v) is not bool:
            return u.inv(tid, "bad_value")
        req_t, req_e = lims[mode_v]
        ok_t, ok_e = temp_v >= req_t, exp_v >= req_e
        return {
            "task_id": tid, "status": "valid", "temp_ok": ok_t, "time_ok": ok_e,
            "bi_ok": bi_v, "recall_ok": rec_v, "passed": ok_t and ok_e and bi_v and rec_v,
        }

    def chk_courier(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("pd", "dd", "pm", "dm", "temp", "sla", "total", "ontime")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        p_dt, d_dt = u.parse_date(d["pd"]), u.parse_date(d["dd"])
        p_min = u.int_in(d["pm"], 0, 1439)
        d_min = u.int_in(d["dm"], 0, 1439)
        tmp = u.int_in(d["temp"], 0, 200)
        sla_m = u.int_in(d["sla"], 1, 10080)
        tot_n = u.int_in(d["total"], 1, 100000)
        on_n = u.int_in(d["ontime"], 0, 100000)
        if any(x is None for x in (p_dt, d_dt, p_min, d_min, tmp, sla_m, tot_n, on_n)) or on_n > tot_n:
            return u.inv(tid, "bad_value")
        elapsed = (d_dt - p_dt).days * 1440 + d_min - p_min
        if elapsed < 0:
            return u.inv(tid, "bad_value")
        return {
            "task_id": tid, "status": "valid", "transit_min": elapsed,
            "temp_ok": 20 <= tmp <= 80, "current_on_time": elapsed <= sla_m,
            "sla_pct_bps": u.div_he(on_n * 10000, tot_n),
        }

    def chk_em(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("phys_npi", "app_npi", "phys_min", "app_min", "level")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        p_npi = u.str_id(d["phys_npi"])
        a_npi = u.str_id(d["app_npi"])
        p_m = u.int_in(d["phys_min"], 0, 1440)
        a_m = u.int_in(d["app_min"], 0, 1440)
        lvl_v = u.int_in(d["level"], 1, 5)
        if any(x is None for x in (p_npi, a_npi, p_m, a_m, lvl_v)):
            return u.inv(tid, "bad_value")
        tot_m = p_m + a_m
        if tot_m == 0 or p_m == a_m:
            return u.inv(tid, "bad_value")
        min_by_lvl = {1: 10, 2: 20, 3: 30, 4: 40, 5: 55}
        role, bill_npi = ("physician", p_npi) if p_m > a_m else ("app", a_npi)
        return {
            "task_id": tid, "status": "valid", "total_min": tot_m,
            "threshold_met": tot_m >= min_by_lvl[lvl_v],
            "billing_npi": bill_npi, "billing_role": role,
        }

    def chk_surg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("fee", "p54", "p55", "p56", "pdays", "cdays")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        fee_c = u.int_in(d["fee"], 0, 10**9)
        s54 = u.int_in(d["p54"], 0, 100)
        s55 = u.int_in(d["p55"], 0, 100)
        s56 = u.int_in(d["p56"], 0, 100)
        p_d = u.int_in(d["pdays"], 1, 366)
        c_d = u.int_in(d["cdays"], 0, 366)
        if any(x is None for x in (fee_c, s54, s55, s56, p_d, c_d)) or s54 + s55 + s56 != 100 or c_d > p_d:
            return u.inv(tid, "bad_value")
        c54 = (fee_c * s54) // 100
        c55 = (fee_c * s55) // 100
        c56 = fee_c - c54 - c55
        c55_pro = u.div_he(c55 * c_d, p_d)
        return {
            "task_id": tid, "status": "valid", "fee54_cents": c54,
            "fee55_full_cents": c55, "fee55_prorated_cents": c55_pro,
            "fee56_cents": c56, "total_cents": c54 + c56 + c55_pro,
        }

    CHECK_FNS = {
        "med-snf-pdpm-variable-perdiem": chk_snf,
        "med-spd-autoclave-sterilization-log": chk_spd,
        "med-specimen-courier-route-sla-check": chk_courier,
        "med-split-shared-em-time-audit": chk_em,
        "med-split-surgical-54-55-56-prorate": chk_surg,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_license(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("as_of", "state", "license_no", "license_type", "compact", "expiry")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        as_of, expiry = d["as_of"], d["expiry"]
        if not isinstance(as_of, str) or not isinstance(expiry, str):
            return u.inv(tid, "bad_input")
        da, de = u.parse_date(as_of), u.parse_date(expiry)
        if da is None or de is None:
            return u.inv(tid, "bad_input")
        upper = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        digits = "0123456789"
        state, lic = d["state"], d["license_no"]
        if not isinstance(state, str) or len(state) != 2 or state[0] not in upper or state[1] not in upper:
            return u.inv(tid, "bad_input")
        if not isinstance(lic, str):
            return u.inv(tid, "bad_input")
        if state == "CA":
            ok = len(lic) == 6 and lic[0] in upper and all(c in digits for c in lic[1:])
        elif state == "NY":
            ok = len(lic) == 6 and all(c in digits for c in lic)
        elif state == "TX":
            ok = len(lic) == 6 and lic[0] in upper and lic[1] in upper and all(c in digits for c in lic[2:])
        elif state == "FL":
            ok = len(lic) == 7 and lic[0] in upper and lic[1] in upper and all(c in digits for c in lic[2:])
        else:
            ok = 4 <= len(lic) <= 10 and all(c in upper or c in digits for c in lic)
        if not ok:
            return u.inv(tid, "bad_input")
        ltype, compact = d["license_type"], d["compact"]
        if not isinstance(ltype, str) or ltype not in ("MD", "DO", "RN", "PharmD") or not isinstance(compact, bool):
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

    def fn_check_lien(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("items", "fee_pct")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        items, fee_pct = d["items"], d["fee_pct"]
        if not isinstance(items, list) or len(items) < 1 or len(items) > 100:
            return u.inv(tid, "bad_input")
        fp = u.int_in(fee_pct, 0, 100)
        if fp is None:
            return u.inv(tid, "bad_input")
        totals = [0, 0, 0]
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            for k in ("billed", "paid", "accident", "icd"):
                if k not in it or it[k] is None:
                    return u.inv(tid, "bad_input")
            b = u.int_in(it["billed"], 0, 10**12)
            p = u.int_in(it["paid"], 0, 10**12)
            if b is None or p is None:
                return u.inv(tid, "bad_input")
            if not isinstance(it["accident"], bool) or not isinstance(it["icd"], bool):
                return u.inv(tid, "bad_input")
            if it["accident"] is True and it["icd"] is True:
                totals[0] += b
                totals[1] += p
                totals[2] += 1
        fee = u.div_he(totals[1] * fp, 100)
        return {"task_id": tid, "status": "valid", "accident_billed_cents": totals[0], "lien_paid_cents": totals[1], "attorney_fee_cents": fee, "net_recovery_cents": totals[1] - fee, "included_items": totals[2]}

    def fn_check_par(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("gtin", "on_hand", "min_level", "par_level", "pack_size", "demand", "ord_cost", "hold_cost")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        gtin = d["gtin"]
        if not isinstance(gtin, str) or len(gtin) < 8 or len(gtin) > 14 or not all(c in "0123456789" for c in gtin):
            return u.inv(tid, "bad_input")
        vals = []
        for k, lo, hi in (("on_hand", 0, 10**9), ("min_level", 0, 10**9), ("par_level", 0, 10**9), ("pack_size", 1, 10**6), ("demand", 0, 10**9), ("ord_cost", 0, 10**9), ("hold_cost", 1, 10**9)):
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        oh, mn, par, pack, dem, oc, hc = vals
        sg = d.get("sub_gtin", "")
        if sg is None:
            sg = ""
        sa = d.get("sub_approved", False)
        if sa is None:
            sa = False
        if not isinstance(sg, str) or not isinstance(sa, bool):
            return u.inv(tid, "bad_input")
        if sg != "" and (len(sg) < 8 or len(sg) > 14 or not all(c in "0123456789" for c in sg)):
            return u.inv(tid, "bad_input")
        target = max(par, mn)
        shortage = target - oh
        reorder_qty = ((shortage + pack - 1) // pack) * pack if shortage > 0 else 0
        eoq_units = math.isqrt((2 * dem * oc) // hc)
        eoq_cases = (eoq_units + pack - 1) // pack
        return {"task_id": tid, "status": "valid", "below_min": oh < mn, "below_par": oh < par, "reorder_needed": shortage > 0, "reorder_qty": reorder_qty, "eoq_units": eoq_units, "eoq_cases": eoq_cases, "eoq_pack_units": eoq_cases * pack, "using_substitute": sg != "" and sa}

    def fn_check_surg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cpt", "indicator", "modifier", "allowed_cents")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        cpt = d["cpt"]
        if not isinstance(cpt, str) or len(cpt) != 5 or not all(c in "0123456789" for c in cpt):
            return u.inv(tid, "bad_input")
        ind = u.int_in(d["indicator"], 0, 9)
        if ind is None or ind not in (0, 1, 2, 9):
            return u.inv(tid, "bad_input")
        modifier = d["modifier"]
        if not isinstance(modifier, str) or modifier not in ("80", "81", "82", "AS"):
            return u.inv(tid, "bad_input")
        allowed = u.int_in(d["allowed_cents"], 0, 10**12)
        if allowed is None:
            return u.inv(tid, "bad_input")
        if ind != 2:
            return {"task_id": tid, "status": "valid", "assistant_payable": False, "assistant_fee_cents": 0, "indicator": ind}
        fee = u.div_he(allowed * 136, 1000) if modifier == "AS" else u.div_he(allowed * 16, 100)
        return {"task_id": tid, "status": "valid", "assistant_payable": True, "assistant_fee_cents": fee, "indicator": ind}

    def fn_check_tdm(tid, d, u):
        import datetime, re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("infusion_end", "next_dose_start", "draw_time", "window_min")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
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

    CHECK_FNS = {
        "med-state-license-expiry-regex-audit": fn_check_license,
        "med-subrogation-lien-proration": fn_check_lien,
        "med-supply-chain-par-udi-reorder": fn_check_par,
        "med-surgical-assistant-80-82-fee": fn_check_surg,
        "med-tdm-vancomycin-draw-window-audit": fn_check_tdm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "CPT add-on (+) procedures vs required primary CPT on same patient & DOS": "med-cpt-addon-plus-orphan-check",
  "Surgical CPT code batch to ASA Anesthesia Crosswalk base-unit table": "med-cpt-asa-crosswalk-anesthesia",
  "Claims CPT/HCPCS utilization table to CMS RBCS/BETOS service rollup": "med-cpt-betos-rbcs-category-rollup",
  "Mixed CPT code list to Category I / II (F) / III (T) / PLA (U) classifier": "med-cpt-category-1-2-3-pla-router",
  "Finger/toe procedure CPTs to FA-F9 / TA-T9 anatomical modifier audit": "med-cpt-digit-fa-f9-ta-t9-mod-check",
  "Unstructured paper EOB text extract to canonical 835-schema JSON": "med-eob-paper-text-to-835-json",
  "X12 835 ERA allowed amounts vs payer fee-schedule underpayment audit": "med-era-contract-variance-audit",
  "X12 835 PR-1/2/3 patient responsibility vs 271 eligibility benefit check": "med-era-patient-resp-cap-check",
  "ESRD dialysis treatments + patient age/onset/BSA + TDAPA add-on rate math": "med-esrd-pps-dialysis-tdapa",
  "Hospital NFPA 99/110 generator load-test, fire-drill & sprinkler .ics": "med-facility-generator-life-safety-ics",
  "SNF stay days + PDPM PT/OT/SLP/Nursing/NTA case-mix groups to daily rate tie": "med-snf-pdpm-variable-perdiem",
  "Sterile Processing (SPD) steam autoclave cycle temp/pressure/BI log audit": "med-spd-autoclave-sterilization-log",
  "Outpatient clinic-to-central-lab courier pickup/dropoff timestamps & temp": "med-specimen-courier-route-sla-check",
  "Physician vs APP split/shared E/M logged minutes to billing-NPI selector": "med-split-shared-em-time-audit",
  "Co-managed surgical care modifiers 54/55/56 post-op day split & cent tieout": "med-split-surgical-54-55-56-prorate",
  "Clinician state MD/DO/RN/PharmD license roster to format & renewal audit": "med-state-license-expiry-regex-audit",
  "Third-party liability / auto PIP medical lien ledger to settlement proration": "med-subrogation-lien-proration",
  "Hospital central-supply UDI/GTIN bin counts vs par-level & sub crosswalk": "med-supply-chain-par-udi-reorder",
  "Assistant-at-surgery modifier 80/81/82/AS 16% MPFS fee & indicator check": "med-surgical-assistant-80-82-fee",
  "IV antimicrobial infusion timestamps vs lab trough draw-window compliance": "med-tdm-vancomycin-draw-window-audit"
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
    lines = raw_text.rstrip("\r\n").split("\n")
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
        return ["FIX: bad JSON."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: bad JSON."]
    if type(out) is not dict:
        return ["FIX: bad JSON."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow slug. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow slug; match the opening Subject/Ticket/Memo/Work Request title line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed bullet key, or wrong JSON type.{cnt_hint} Copy ONLY the exact bullet keys from the memo; never invent keys from the title."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY bullet from the memo verbatim."]
        return [f"FIX: extracted payload disagrees with the memo bullets.{cnt_hint} Copy every bullet key and value verbatim without inventing, dropping, renaming, or reformatting."]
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
