#!/usr/bin/env python3
"""Deterministic renderer for cell-count-hemocytometer."""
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
  "cell-count-hemocytometer": "cell-count-hemocytometer",
  "dental-medical-superbill": "dental-medical-superbill",
  "irb-consent-readability": "irb-consent-readability",
  "lab-protocol-timer-plan": "lab-protocol-timer-plan",
  "med-acgme-resident-duty-hours-audit": "med-acgme-resident-duty-hours-audit",
  "med-acip-school-vax-interval-check": "med-acip-school-vax-interval-check",
  "med-adc-pyxis-discrepancy-witness-log": "med-adc-pyxis-discrepancy-witness-log",
  "med-ambulance-air-a0430-a0431-calc": "med-ambulance-air-a0430-a0431-calc",
  "med-ambulance-mileage-hcpcs-calc": "med-ambulance-mileage-hcpcs-calc",
  "med-ambulance-part-b-vs-snf-cb": "med-ambulance-part-b-vs-snf-cb",
  "med-anesthesia-concurrency-audit": "med-anesthesia-concurrency-audit",
  "med-anesthesia-time-unit-math": "med-anesthesia-time-unit-math",
  "med-aprdrg-hac-poa-exclusion": "med-aprdrg-hac-poa-exclusion",
  "med-ar-aging-bucket-reconcile": "med-ar-aging-bucket-reconcile",
  "med-asc-device-intensive-offset": "med-asc-device-intensive-offset",
  "med-asc-multiple-proc-discount": "med-asc-multiple-proc-discount",
  "med-auto-pip-policy-exhaust-tracker": "med-auto-pip-policy-exhaust-tracker",
  "med-bh-iop-php-perdiem-check": "med-bh-iop-php-perdiem-check",
  "med-bh-timed-cpt-duration-check": "med-bh-timed-cpt-duration-check",
  "med-biomed-pm-calibration-overdue": "med-biomed-pm-calibration-overdue"
}
REQ_FIELDS = {
  "cell-count-hemocytometer": [
    "live",
    "dead",
    "dilution",
    "target",
    "wells"
  ],
  "dental-medical-superbill": [
    "npi",
    "icd",
    "cpt",
    "charges"
  ],
  "irb-consent-readability": [
    "text",
    "voluntary",
    "withdrawal",
    "contact"
  ],
  "lab-protocol-timer-plan": [
    "steps"
  ],
  "med-acgme-resident-duty-hours-audit": [
    "start",
    "shifts"
  ],
  "med-acip-school-vax-interval-check": [
    "dob",
    "cvx",
    "admin_date"
  ],
  "med-adc-pyxis-discrepancy-witness-log": [
    "events"
  ],
  "med-ambulance-air-a0430-a0431-calc": [
    "lat1",
    "lon1",
    "lat2",
    "lon2",
    "code",
    "base_c",
    "rate_c"
  ],
  "med-ambulance-mileage-hcpcs-calc": [
    "miles",
    "origin",
    "dest",
    "code",
    "base_c",
    "rate_c"
  ],
  "med-ambulance-part-b-vs-snf-cb": [
    "snf_start",
    "snf_end",
    "service_date",
    "origin",
    "dest",
    "cpt"
  ],
  "med-anesthesia-concurrency-audit": [
    "supervisor_npi",
    "cases"
  ],
  "med-anesthesia-time-unit-math": [
    "start_min",
    "stop_min",
    "asa_base",
    "p_units",
    "cf_cents",
    "rounding"
  ],
  "med-aprdrg-hac-poa-exclusion": [
    "claim_id",
    "drg",
    "diagnoses"
  ],
  "med-ar-aging-bucket-reconcile": [
    "as_of",
    "total_ar_cents"
  ],
  "med-asc-device-intensive-offset": [
    "cpt_code",
    "asc_rate_cents",
    "device_offset_cents",
    "modifier"
  ],
  "med-asc-multiple-proc-discount": [
    "lines"
  ],
  "med-auto-pip-policy-exhaust-tracker": [
    "limit",
    "claims"
  ],
  "med-bh-iop-php-perdiem-check": [
    "lvl",
    "rev",
    "days"
  ],
  "med-bh-timed-cpt-duration-check": [
    "code",
    "mins",
    "addon"
  ],
  "med-biomed-pm-calibration-overdue": [
    "asof",
    "devs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cell-count-hemocytometer": [
    "dead",
    "dilution",
    "live",
    "target",
    "wells"
  ],
  "dental-medical-superbill": [
    "charges",
    "cpt",
    "icd",
    "npi"
  ],
  "irb-consent-readability": [
    "contact",
    "text",
    "voluntary",
    "withdrawal"
  ],
  "lab-protocol-timer-plan": [
    "steps"
  ],
  "med-acgme-resident-duty-hours-audit": [
    "shifts",
    "start"
  ],
  "med-acip-school-vax-interval-check": [
    "admin_date",
    "cvx",
    "dob",
    "prior_date"
  ],
  "med-adc-pyxis-discrepancy-witness-log": [
    "events"
  ],
  "med-ambulance-air-a0430-a0431-calc": [
    "base_c",
    "code",
    "lat1",
    "lat2",
    "lon1",
    "lon2",
    "rate_c",
    "rural",
    "total_c"
  ],
  "med-ambulance-mileage-hcpcs-calc": [
    "base_c",
    "code",
    "dest",
    "miles",
    "origin",
    "rate_c",
    "rural",
    "total_c"
  ],
  "med-ambulance-part-b-vs-snf-cb": [
    "cpt",
    "dest",
    "origin",
    "service_date",
    "snf_end",
    "snf_start"
  ],
  "med-anesthesia-concurrency-audit": [
    "cases",
    "supervisor_npi"
  ],
  "med-anesthesia-time-unit-math": [
    "asa_base",
    "cf_cents",
    "p_units",
    "rounding",
    "start_min",
    "stop_min"
  ],
  "med-aprdrg-hac-poa-exclusion": [
    "claim_id",
    "diagnoses",
    "drg"
  ],
  "med-ar-aging-bucket-reconcile": [
    "as_of",
    "rows",
    "rows_csv",
    "total_ar_cents"
  ],
  "med-asc-device-intensive-offset": [
    "asc_rate_cents",
    "cpt_code",
    "device_offset_cents",
    "modifier"
  ],
  "med-asc-multiple-proc-discount": [
    "lines"
  ],
  "med-auto-pip-policy-exhaust-tracker": [
    "claims",
    "limit"
  ],
  "med-bh-iop-php-perdiem-check": [
    "days",
    "lvl",
    "rev"
  ],
  "med-bh-timed-cpt-duration-check": [
    "addon",
    "code",
    "mins"
  ],
  "med-biomed-pm-calibration-overdue": [
    "asof",
    "devs"
  ]
}.items()}
CSV_MODES = {
  "med-ar-aging-bucket-reconcile": [
    "rows",
    "rows_csv"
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
    def fn_render_hemo(tid, d, u):
        live = d.get("live")
        dead = d.get("dead")
        if type(live) is not list or type(dead) is not list:
            return u.inv(tid, "bad_num")
        if not (1 <= len(live) <= 8) or len(live) != len(dead):
            return u.inv(tid, "len_bad")
        lsum = 0
        dsum = 0
        for v in live:
            x = u.int_in(v, 0, 1000000)
            if x is None:
                return u.inv(tid, "bad_num")
            lsum += x
        for v in dead:
            x = u.int_in(v, 0, 1000000)
            if x is None:
                return u.inv(tid, "bad_num")
            dsum += x
        dilution = u.int_in(d.get("dilution"), 1, 10000)
        target = u.int_in(d.get("target"), 1, 100000000)
        wells = u.int_in(d.get("wells"), 1, 10000)
        if dilution is None or target is None or wells is None:
            return u.inv(tid, "bad_num")
        total = lsum + dsum
        if total == 0:
            return u.inv(tid, "zero_total")
        n = len(live)
        cpm = u.div_he(lsum * dilution * 10000, n)
        if cpm == 0:
            return u.inv(tid, "zero_live")
        vibp = u.div_he(lsum * 10000, total)
        vpct = u.div_he(lsum * 100, total)
        seed = u.div_he(target * 1000, cpm)
        return {
            "task_id": tid, "status": "valid", "live_total": lsum,
            "dead_total": dsum, "viability_bp": vibp, "viability_pct": vpct,
            "cells_per_ml": cpm, "seed_vol_ul": seed, "total_seed_ul": seed * wells,
        }

    def fn_render_superbill(tid, d, u):
        npi = d.get("npi")
        if type(npi) is not str or len(npi) != 10:
            return u.inv(tid, "bad_npi")
        for c in npi:
            if c < "0" or c > "9":
                return u.inv(tid, "bad_npi")
        acc = 0
        idx = 0
        for c in reversed("80840" + npi):
            dig = ord(c) - 48
            if idx % 2 == 1:
                dig *= 2
                if dig > 9:
                    dig -= 9
            acc += dig
            idx += 1
        if acc % 10 != 0:
            return u.inv(tid, "bad_npi")
        icd = d.get("icd")
        if type(icd) is not str or len(icd) < 3 or len(icd) > 10:
            return u.inv(tid, "bad_icd")
        if "." in icd:
            bits = icd.split(".")
            if len(bits) != 2:
                return u.inv(tid, "bad_icd")
            b0, b1 = bits[0], bits[1]
            if len(b0) != 3 or len(b1) < 1 or len(b1) > 4:
                return u.inv(tid, "bad_icd")
            full = b0 + b1
        else:
            b0, b1 = icd, ""
            if len(icd) < 3 or len(icd) > 7:
                return u.inv(tid, "bad_icd")
            full = icd
        if len(full) < 3 or len(full) > 7:
            return u.inv(tid, "bad_icd")
        if not ("A" <= full[0] <= "Z"):
            return u.inv(tid, "bad_icd")
        if not ("0" <= full[1] <= "9"):
            return u.inv(tid, "bad_icd")
        for c in full[2:]:
            if not (("A" <= c <= "Z") or ("0" <= c <= "9")):
                return u.inv(tid, "bad_icd")
        cpt = d.get("cpt")
        if type(cpt) is not str or len(cpt) != 5:
            return u.inv(tid, "bad_cpt")
        for i in range(4):
            if not ("0" <= cpt[i] <= "9"):
                return u.inv(tid, "bad_cpt")
        last = cpt[4]
        if not (("0" <= last <= "9") or ("A" <= last <= "Z")):
            return u.inv(tid, "bad_cpt")
        charges = d.get("charges")
        if type(charges) is not list or not (1 <= len(charges) <= 50):
            return u.inv(tid, "bad_charges")
        tot = 0
        for v in charges:
            q = u.int_in(v, 0, 100000000)
            if q is None:
                return u.inv(tid, "bad_charges")
            tot += q
        return {
            "task_id": tid, "status": "valid", "total_cents": tot,
            "line_count": len(charges), "npi_valid": True,
            "icd_valid": True, "cpt_valid": True,
        }

    def fn_render_irb(tid, d, u):
        text = d.get("text")
        if type(text) is not str or not text or len(text) > 10000:
            return u.inv(tid, "bad_text")
        for c in text:
            if ord(c) > 126 or (ord(c) < 32 and c not in "\n\r\t"):
                return u.inv(tid, "bad_text")
        if not text.strip():
            return u.inv(tid, "bad_text")
        vol = d.get("voluntary")
        wd = d.get("withdrawal")
        con = d.get("contact")
        if type(vol) is not bool or type(wd) is not bool or type(con) is not bool:
            return u.inv(tid, "bad_flag")
        words = []
        for tok in text.split():
            ok = False
            for c in tok:
                if ("a" <= c <= "z") or ("A" <= c <= "Z"):
                    ok = True
                    break
            if ok:
                words.append(tok)
        if not words:
            return u.inv(tid, "no_words")
        syllables = 0
        for w in words:
            prev_v = False
            cnt = 0
            last_ch = ""
            for c in w:
                lc = c.lower() if ("A" <= c <= "Z") else c
                if "a" <= lc <= "z":
                    last_ch = lc
                    isv = lc in "aeiouy"
                    if isv and not prev_v:
                        cnt += 1
                    prev_v = isv
                else:
                    prev_v = False
            if cnt == 0:
                cnt = 1
            elif last_ch == "e" and cnt > 1:
                cnt -= 1
            syllables += cnt
        sents = 0
        prev_t = False
        for c in text:
            t = c in ".!?"
            if t and not prev_t:
                sents += 1
            prev_t = t
        if sents == 0:
            sents = 1
        nw, ns, ny = len(words), sents, syllables
        gx100 = u.div_he(39 * nw * nw + 1180 * ny * ns - 1559 * ns * nw, ns * nw)
        missing = []
        if not vol:
            missing.append("voluntary")
        if not wd:
            missing.append("withdrawal")
        if not con:
            missing.append("contact")
        grade_ok = gx100 <= 800
        return {
            "task_id": tid, "status": "valid", "word_count": nw,
            "sentence_count": ns, "syllable_count": ny, "fk_grade_x100": gx100,
            "grade_ok": grade_ok, "missing": missing,
            "compliant": grade_ok and not missing,
        }

    def fn_render_protocol(tid, d, u):
        steps = d.get("steps")
        if type(steps) is not list or not (1 <= len(steps) <= 20):
            return u.inv(tid, "bad_steps")
        parsed = []
        seen = set()
        for item in steps:
            if type(item) is not dict:
                return u.inv(tid, "bad_step")
            for k in item.keys():
                if k not in ("id", "dur", "after"):
                    return u.inv(tid, "bad_step")
            sid = u.str_id(item.get("id"), 16)
            if sid is None:
                return u.inv(tid, "bad_id")
            for c in sid:
                if not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-"):
                    return u.inv(tid, "bad_id")
            dur = u.int_in(item.get("dur"), 1, 1440)
            if dur is None:
                return u.inv(tid, "bad_dur")
            if sid in seen:
                return u.inv(tid, "dup_id")
            seen.add(sid)
            if "after" in item:
                after = item.get("after")
                if type(after) is not list or len(after) > 8:
                    return u.inv(tid, "bad_after")
            else:
                after = []
            deps = []
            for a in after:
                if type(a) is not str or u.str_id(a, 16) is None:
                    return u.inv(tid, "bad_after")
                deps.append(a)
            parsed.append({"id": sid, "dur": dur, "after": deps})
        for p in parsed:
            for a in p["after"]:
                if a not in seen:
                    return u.inv(tid, "unknown_dep")
                if a == p["id"]:
                    return u.inv(tid, "cycle")
        start = {}
        end = {}
        remaining = len(parsed)
        while remaining > 0:
            moved = False
            for p in parsed:
                sid = p["id"]
                if sid in start:
                    continue
                ready = True
                for a in p["after"]:
                    if a not in start:
                        ready = False
                        break
                if not ready:
                    continue
                st = 0
                for a in p["after"]:
                    if end[a] > st:
                        st = end[a]
                start[sid] = st
                end[sid] = st + p["dur"]
                remaining -= 1
                moved = True
            if not moved:
                return u.inv(tid, "cycle")
        schedule = []
        for p in parsed:
            sid = p["id"]
            schedule.append({"id": sid, "start": start[sid], "end": end[sid]})
        total = max(end.values())
        return {"task_id": tid, "status": "valid", "total_min": total, "schedule": schedule}

    def fn_render_acgme(tid, d, u):
        sd0 = u.parse_date(d.get("start"))
        if sd0 is None:
            return u.inv(tid, "bad_date")
        shifts = d.get("shifts")
        if type(shifts) is not list or not (1 <= len(shifts) <= 200):
            return u.inv(tid, "bad_shifts")
        base = sd0.toordinal()
        recs = []
        duty_days = set()
        for item in shifts:
            if type(item) is not dict:
                return u.inv(tid, "bad_shift")
            for k in item.keys():
                if k not in ("date", "start", "dur"):
                    return u.inv(tid, "bad_shift")
            sd = u.parse_date(item.get("date"))
            if sd is None:
                return u.inv(tid, "bad_date")
            off = sd.toordinal() - base
            if off < 0 or off > 27:
                return u.inv(tid, "out_window")
            sm = u.int_in(item.get("start"), 0, 1439)
            dur = u.int_in(item.get("dur"), 1, 4320)
            if sm is None or dur is None:
                return u.inv(tid, "bad_num")
            ab = sd.toordinal() * 1440 + sm
            recs.append((ab, ab + dur, dur, off))
            duty_days.add(off)
        recs.sort(key=lambda x: (x[0], x[1]))
        prev_end = None
        gaps = []
        total_min = 0
        max_dur = 0
        for ab, ae, dur, off in recs:
            if prev_end is not None:
                if ab < prev_end:
                    return u.inv(tid, "overlap")
                gaps.append(ab - prev_end)
            prev_end = ae
            total_min += dur
            if dur > max_dur:
                max_dur = dur
        rest_ok = True
        for i in range(len(recs) - 1):
            gap = recs[i + 1][0] - recs[i][1]
            if gap < 480:
                rest_ok = False
            if recs[i][2] >= 1440 and gap < 840:
                rest_ok = False
        min_rest = min(gaps) if gaps else 1440
        avg_x100 = u.div_he(total_min * 100, 240)
        days_off = 28 - len(duty_days)
        ok80 = avg_x100 <= 8000
        ok28 = max_dur <= 1680
        ok1 = days_off >= 4
        return {
            "task_id": tid, "status": "valid", "total_min": total_min,
            "avg_week_x100": avg_x100, "max_duty_min": max_dur,
            "min_rest_min": min_rest, "days_off": days_off, "ok_80": ok80,
            "ok_28": ok28, "ok_rest": rest_ok, "ok_1in7": ok1,
            "compliant": ok80 and ok28 and rest_ok and ok1,
        }

    RENDER_FNS = {
        "cell-count-hemocytometer": fn_render_hemo,
        "dental-medical-superbill": fn_render_superbill,
        "irb-consent-readability": fn_render_irb,
        "lab-protocol-timer-plan": fn_render_protocol,
        "med-acgme-resident-duty-hours-audit": fn_render_acgme,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_acip(tid, d, u):
        miss = []
        for k in ("dob", "cvx", "admin_date"):
            v = d.get(k)
            if v is None or v == "":
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        dob = u.parse_date(d.get("dob"))
        adm = u.parse_date(d.get("admin_date"))
        cvx = u.str_id(d.get("cvx"), cap=10)
        if dob is None or adm is None or cvx is None:
            return u.inv(tid, "bad_field")
        if cvx == "" or any(ch < "0" or ch > "9" for ch in cvx):
            return u.inv(tid, "bad_cvx")
        rules = {
            "03": (42, None), "08": (42, None), "10": (42, 28),
            "20": (365, 28), "21": (365, 28), "83": (42, 28), "115": (365, 28),
        }
        if cvx not in rules:
            return u.inv(tid, "unknown_cvx")
        ma, mi = rules[cvx]
        age = (adm - dob).days
        if age < 0:
            return u.inv(tid, "bad_date_order")
        age_ok = age >= ma
        prior_raw = d.get("prior_date")
        if prior_raw is None or prior_raw == "":
            interval_days = None
            min_interval = mi
            grace = False
            interval_ok = True
        else:
            prior = u.parse_date(prior_raw)
            if prior is None:
                return u.inv(tid, "bad_prior_date")
            interval_days = (adm - prior).days
            if interval_days < 0:
                return u.inv(tid, "bad_prior_order")
            if mi is None:
                min_interval = None
                grace = False
                interval_ok = True
            else:
                min_interval = mi
                grace = interval_days < mi and interval_days >= mi - 4
                interval_ok = interval_days >= mi or grace
        compliant = age_ok and interval_ok
        return {
            "task_id": tid, "status": "valid", "age_days": age,
            "min_age_days": ma, "age_ok": age_ok, "interval_days": interval_days,
            "min_interval_days": min_interval, "grace_4day": grace,
            "interval_ok": interval_ok, "compliant": compliant,
        }

    def fn_render_adc(tid, d, u):
        ev = d.get("events")
        if ev is None:
            return u.need(tid, ["events"])
        if not isinstance(ev, list) or len(ev) == 0 or len(ev) > 200:
            return u.inv(tid, "bad_events")
        unres = 0
        waste_n = 0
        waste_no_wit = 0
        ovr_n = 0
        ovr_no_ord = 0
        for row in ev:
            if not isinstance(row, str) or len(row) > 120:
                return u.inv(tid, "bad_events")
            parts = row.split("|")
            if len(parts) < 3:
                return u.inv(tid, "bad_events")
            kind = parts[0].strip()
            kv = {}
            for p in parts[2:]:
                if "=" not in p:
                    return u.inv(tid, "bad_events")
                k, v = p.split("=", 1)
                kv[k.strip()] = v.strip()
            if kind == "BIN":
                if "exp" not in kv or "act" not in kv or "res" not in kv:
                    return u.inv(tid, "bad_events")
                if not (kv["exp"].isascii() and kv["exp"].isdigit() and kv["act"].isascii() and kv["act"].isdigit()):
                    return u.inv(tid, "bad_int")
                if kv["res"] not in ("yes", "no"):
                    return u.inv(tid, "bad_events")
                if int(kv["exp"]) != int(kv["act"]) and kv["res"] == "no":
                    unres += 1
            elif kind == "WASTE":
                if "qty" not in kv or "wit" not in kv:
                    return u.inv(tid, "bad_events")
                if not (kv["qty"].isascii() and kv["qty"].isdigit()):
                    return u.inv(tid, "bad_int")
                waste_n += 1
                if kv["wit"].lower() in ("none", ""):
                    waste_no_wit += 1
            elif kind == "OVR":
                if "ord" not in kv:
                    return u.inv(tid, "bad_events")
                ovr_n += 1
                if kv["ord"].lower() in ("none", ""):
                    ovr_no_ord += 1
            else:
                return u.inv(tid, "bad_events")
        f1 = unres > 0
        f2 = waste_no_wit > 0
        f3 = ovr_no_ord > 0
        return {
            "task_id": tid, "status": "valid",
            "unresolved_discrepancies": unres,
            "waste_events": waste_n,
            "waste_without_witness": waste_no_wit,
            "override_txns": ovr_n,
            "overrides_without_order": ovr_no_ord,
            "discrepancy_flag": f1,
            "witness_flag": f2, "override_order_flag": f3,
            "audit_clean": (not f1 and not f2 and not f3),
        }

    def fn_render_air(tid, d, u):
        req = ("lat1", "lon1", "lat2", "lon2", "code", "base_c", "rate_c")
        miss = [k for k in req if d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)

        def pdeg(v):
            if not isinstance(v, str):
                return None
            s = v.strip()
            if s == "" or len(s) > 20:
                return None
            sign = 1
            if s[0] == "-":
                sign = -1
                s = s[1:]
            if s == "" or s.count(".") > 1:
                return None
            if "." in s:
                a, b = s.split(".")
            else:
                a, b = s, ""
            if a == "" and b == "":
                return None
            for ch in a + b:
                if ch < "0" or ch > "9":
                    return None
            if len(b) > 6:
                return None
            ip = int(a) if a else 0
            fp = int((b + "000000")[:6]) if b else 0
            return sign * (ip * 1000000 + fp)

        lat1 = pdeg(d.get("lat1"))
        lon1 = pdeg(d.get("lon1"))
        lat2 = pdeg(d.get("lat2"))
        lon2 = pdeg(d.get("lon2"))
        if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
            return u.inv(tid, "bad_coord")
        if not (-90000000 <= lat1 <= 90000000 and -90000000 <= lat2 <= 90000000 and
                -180000000 <= lon1 <= 180000000 and -180000000 <= lon2 <= 180000000):
            return u.inv(tid, "coord_range")
        code = d.get("code")
        if not isinstance(code, str) or code not in ("A0435", "A0436"):
            return u.inv(tid, "unknown_code")
        base = u.int_in(d.get("base_c"), 0, 10000000)
        rate = u.int_in(d.get("rate_c"), 0, 1000000)
        if base is None or rate is None:
            return u.inv(tid, "bad_money")
        rural_raw = d.get("rural")
        if rural_raw is None or rural_raw == "":
            rural = False
        elif isinstance(rural_raw, bool):
            rural = rural_raw
        elif isinstance(rural_raw, str) and rural_raw in ("true", "false"):
            rural = rural_raw == "true"
        else:
            return u.inv(tid, "bad_rural")
        dlat = abs(lat2 - lat1)
        dlon = abs(lon2 - lon1)
        mid = (lat1 + lat2) // 2
        r2 = (mid * mid * 1000000000000) // (90000000 * 90000000)
        if r2 > 1000000000000:
            r2 = 1000000000000
        import math
        cos_scaled = math.isqrt(1000000000000 - r2)
        east = (dlon * cos_scaled) // 1000000
        dist_micro = math.isqrt(dlat * dlat + east * east)
        dist_tenths = u.div_he(dist_micro * 690, 1000000)
        mileage = u.div_he(dist_tenths * rate, 10)
        subtotal = base + mileage
        rural_eligible = bool(rural and dist_tenths > 0)
        total = u.div_he(subtotal * 3, 2) if rural_eligible else subtotal
        total_raw = d.get("total_c")
        if total_raw is None or total_raw == "":
            reconciled = None
        else:
            tot_in = u.int_in(total_raw, 0, 1000000000)
            if tot_in is None:
                return u.inv(tid, "bad_total")
            reconciled = tot_in == total
        return {
            "task_id": tid, "status": "valid", "distance_tenths": dist_tenths,
            "mileage_cents": mileage, "subtotal_cents": subtotal,
            "rural_eligible": rural_eligible, "total_cents": total,
            "reconciled": reconciled,
        }

    def fn_render_miles(tid, d, u):
        req = ("miles", "origin", "dest", "code", "base_c", "rate_c")
        miss = [k for k in req if d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)

        def pmiles(v):
            if not isinstance(v, str):
                return None
            s = v.strip()
            if s == "" or len(s) > 20 or s.count(".") > 1:
                return None
            if "." in s:
                a, b = s.split(".")
            else:
                a, b = s, ""
            if a == "" and b == "":
                return None
            for ch in a + b:
                if ch < "0" or ch > "9":
                    return None
            if len(b) > 3:
                return None
            ip = int(a) if a else 0
            fp = int((b + "000")[:3]) if b else 0
            return ip * 1000 + fp

        milli = pmiles(d.get("miles"))
        if milli is None:
            return u.inv(tid, "bad_miles")
        origin = d.get("origin")
        dest = d.get("dest")
        for v in (origin, dest):
            if not (isinstance(v, str) and len(v) == 2 and
                    all("A" <= ch <= "Z" for ch in v)):
                return u.inv(tid, "bad_modifier")
        code = d.get("code")
        valid_codes = (
            "A0425", "A0426", "A0427", "A0428", "A0429",
            "A0430", "A0431", "A0432", "A0433", "A0434",
        )
        if not isinstance(code, str) or code not in valid_codes:
            return u.inv(tid, "unknown_code")
        base = u.int_in(d.get("base_c"), 0, 10000000)
        rate = u.int_in(d.get("rate_c"), 0, 1000000)
        if base is None or rate is None:
            return u.inv(tid, "bad_money")
        rural_raw = d.get("rural")
        if rural_raw is None or rural_raw == "":
            rural = False
        elif isinstance(rural_raw, bool):
            rural = rural_raw
        elif isinstance(rural_raw, str) and rural_raw in ("true", "false"):
            rural = rural_raw == "true"
        else:
            return u.inv(tid, "bad_rural")
        tenths = u.div_he(milli, 100)
        if rural:
            mileage = u.div_he(tenths * rate * 3, 20)
        else:
            mileage = u.div_he(tenths * rate, 10)
        total = base + mileage
        total_raw = d.get("total_c")
        if total_raw is None or total_raw == "":
            reconciled = None
        else:
            tot = u.int_in(total_raw, 0, 1000000000)
            if tot is None:
                return u.inv(tid, "bad_total")
            reconciled = tot == total
        return {
            "task_id": tid, "status": "valid", "distance_tenths": tenths,
            "modifier_ok": True, "base_cents": base, "mileage_cents": mileage,
            "total_cents": total, "rural_tier": bool(rural), "reconciled": reconciled,
        }

    def fn_render_snf(tid, d, u):
        req = ("snf_start", "snf_end", "service_date", "origin", "dest", "cpt")
        miss = [k for k in req if d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)
        s = u.parse_date(d.get("snf_start"))
        e = u.parse_date(d.get("snf_end"))
        sd = u.parse_date(d.get("service_date"))
        if s is None or e is None or sd is None:
            return u.inv(tid, "bad_date")
        if s > e:
            return u.inv(tid, "bad_span")
        places = ("SNF", "HOME", "HOSPITAL", "OTHER")
        origin = d.get("origin")
        dest = d.get("dest")
        if (not isinstance(origin, str) or origin not in places or
                not isinstance(dest, str) or dest not in places):
            return u.inv(tid, "bad_place")
        cpt = d.get("cpt")
        if (not isinstance(cpt, str) or len(cpt) != 5 or
                not all("0" <= ch <= "9" for ch in cpt)):
            return u.inv(tid, "bad_cpt")
        excluded = ("99285", "99291", "31500", "36556", "92950")
        in_span = s <= sd <= e
        is_excl = cpt in excluded
        link = origin == "SNF" or dest == "SNF"
        if in_span and link and not is_excl:
            payer = "SNF"
            bundled = True
            reason = "snf_bundled"
        else:
            payer = "MAC"
            bundled = False
            if is_excl:
                reason = "excluded_cpt"
            elif not in_span:
                reason = "outside_span"
            else:
                reason = "not_snf_link"
        return {
            "task_id": tid, "status": "valid", "in_span": in_span,
            "snf_link": link, "excluded_cpt": is_excl, "payer": payer,
            "bundled": bundled, "reason": reason,
        }

    RENDER_FNS = {
        "med-acip-school-vax-interval-check": fn_render_acip,
        "med-adc-pyxis-discrepancy-witness-log": fn_render_adc,
        "med-ambulance-air-a0430-a0431-calc": fn_render_air,
        "med-ambulance-mileage-hcpcs-calc": fn_render_miles,
        "med-ambulance-part-b-vs-snf-cb": fn_render_snf,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_anesth_conc(tid, d, u):
        miss = [k for k in ("supervisor_npi", "cases") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        npi = u.str_id(d.get("supervisor_npi"))
        cases = d.get("cases")
        if npi is None or not isinstance(cases, list) or not cases or len(cases) > 50:
            return u.inv(tid, "bad_cases")
        ev = []
        mods = []
        for c in cases:
            if not isinstance(c, dict):
                return u.inv(tid, "bad_cases")
            s = u.int_in(c.get("start_min"), 0, 2880)
            e = u.int_in(c.get("stop_min"), 0, 2880)
            m = u.str_id(c.get("modifier"))
            if s is None or e is None or e <= s or m not in ("QK", "QX", "QY", "QZ", "AD"):
                return u.inv(tid, "bad_cases")
            ev.append((s, 1))
            ev.append((e, -1))
            mods.append(m)
        ev.sort(key=lambda x: (x[0], x[1]))
        cur = 0
        peak = 0
        for _, delta in ev:
            cur += delta
            if cur > peak:
                peak = cur
        ratio_ok = peak <= 4
        mod_ok = all(m in ("QK", "QY", "AD") for m in mods)
        violations = sum(1 for m in mods if m not in ("QK", "QY", "AD"))
        if not ratio_ok:
            violations += 1
        return {
            "task_id": tid, "status": "valid", "peak_concurrency": peak,
            "case_count": len(cases), "ratio_ok": ratio_ok, "modifier_ok": mod_ok,
            "compliant": ratio_ok and mod_ok, "violation_count": violations,
        }

    def fn_render_anesth_units(tid, d, u):
        req = ("start_min", "stop_min", "asa_base", "p_units", "cf_cents", "rounding")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        s = u.int_in(d.get("start_min"), 0, 1440)
        e = u.int_in(d.get("stop_min"), 0, 1440)
        base = u.int_in(d.get("asa_base"), 0, 100)
        pu = u.int_in(d.get("p_units"), 0, 10)
        cf = u.int_in(d.get("cf_cents"), 0, 1000000)
        rule = u.str_id(d.get("rounding"))
        if s is None or e is None or base is None or pu is None or cf is None:
            return u.inv(tid, "bad_fields")
        if e <= s:
            return u.inv(tid, "bad_interval")
        if rule not in ("exact", "nearest_15", "round_up_15"):
            return u.inv(tid, "bad_rounding")
        elapsed = e - s
        if rule == "exact":
            tu = u.div_he(elapsed, 15)
            tc = u.div_he(elapsed * cf, 15)
        elif rule == "nearest_15":
            tu = u.div_he(elapsed, 15)
            tc = tu * cf
        else:
            tu = (elapsed + 14) // 15
            tc = tu * cf
        bc = (base + pu) * cf
        return {
            "task_id": tid, "status": "valid", "elapsed_min": elapsed,
            "time_units": tu, "total_units": base + pu + tu,
            "time_cents": tc, "base_cents": bc, "allowed_cents": bc + tc,
        }

    def fn_render_hac_poa(tid, d, u):
        req = ("claim_id", "drg", "diagnoses")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("claim_id")) is None or u.str_id(d.get("drg")) is None:
            return u.inv(tid, "bad_claim")
        dxs = d.get("diagnoses")
        if not isinstance(dxs, list) or not dxs or len(dxs) > 100:
            return u.inv(tid, "bad_diagnoses")
        hac = {"I97.610", "J95.851", "T81.4XXA"}
        flagged = []
        adjusted = []
        for item in dxs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_diagnoses")
            code = u.str_id(item.get("code"))
            poa = u.str_id(item.get("poa"))
            if code is None or poa not in ("Y", "N", "U", "W", "1"):
                return u.inv(tid, "bad_diagnoses")
            if code in hac and poa in ("N", "U"):
                flagged.append(code)
            else:
                adjusted.append(code)
        hc = sorted(set(flagged))
        adj = sorted(set(adjusted))
        return {
            "task_id": tid, "status": "valid", "hac_count": len(hc),
            "hac_codes": hc, "adjusted_secondary_dx": adj,
            "drg_excluded": len(hc) > 0,
        }

    def fn_render_ar_aging(tid, d, u):
        req = ("as_of", "total_ar_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_header")
        total = u.int_in(d.get("total_ar_cents"), 0, 1000000000000)
        if total is None:
            return u.inv(tid, "bad_header")
        rows = []
        if d.get("rows") is not None:
            raw = d.get("rows")
            if not isinstance(raw, list) or not raw or len(raw) > 50:
                return u.inv(tid, "bad_rows")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_rows")
                aid = u.str_id(r.get("account_id"))
                bal = u.int_in(r.get("balance_cents"), 0, 1000000000000)
                days = u.int_in(r.get("days"), 0, 10000)
                ins = r.get("insurance")
                if aid is None or bal is None or days is None or not isinstance(ins, bool):
                    return u.inv(tid, "bad_rows")
                rows.append((days, bal))
        elif d.get("rows_csv") is not None:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_rows")
            parsed = u.parse_csv(raw, ("account_id", "balance_cents", "days", "insurance"), 50)
            if parsed is None:
                return u.inv(tid, "bad_rows")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_rows")
                aid = u.str_id(row[0])
                bal = u.csv_int(row[1], 0, 1000000000000)
                days = u.csv_int(row[2], 0, 10000)
                ins = u.csv_bool(row[3])
                if aid is None or bal is None or days is None or ins is None:
                    return u.inv(tid, "bad_rows")
                rows.append((days, bal))
            if not rows:
                return u.inv(tid, "bad_rows")
        else:
            return u.need(tid, ["rows"])
        buckets = {"0-30": 0, "31-60": 0, "61-90": 0, "91-120": 0, "120+": 0}
        sop = 0
        refs = 0
        for days, bal in rows:
            sop += bal
            if days <= 30:
                buckets["0-30"] += bal
            elif days <= 60:
                buckets["31-60"] += bal
            elif days <= 90:
                buckets["61-90"] += bal
            elif days <= 120:
                buckets["91-120"] += bal
            else:
                buckets["120+"] += bal
                refs += 1
        return {
            "task_id": tid, "status": "valid", "row_count": len(rows),
            "buckets": buckets, "total_open_cents": sop,
            "reconciled": sop == total, "referral_count": refs,
        }

    def fn_render_asc_offset(tid, d, u):
        req = ("cpt_code", "asc_rate_cents", "device_offset_cents", "modifier")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        cpt = u.str_id(d.get("cpt_code"))
        rate = u.int_in(d.get("asc_rate_cents"), 0, 1000000000)
        off = u.int_in(d.get("device_offset_cents"), 0, 1000000000)
        mod = u.str_id(d.get("modifier"))
        if cpt is None or rate is None or off is None:
            return u.inv(tid, "bad_fields")
        if mod not in ("FB", "FC", "none"):
            return u.inv(tid, "bad_modifier")
        if mod == "FB":
            ded = off
        elif mod == "FC":
            ded = u.div_he(off, 2)
        else:
            ded = 0
        if ded > rate:
            return u.inv(tid, "offset_exceeds_rate")
        return {
            "task_id": tid, "status": "valid", "deduction_cents": ded,
            "adjusted_payment_cents": rate - ded,
        }

    RENDER_FNS = {
        "med-anesthesia-concurrency-audit": fn_render_anesth_conc,
        "med-anesthesia-time-unit-math": fn_render_anesth_units,
        "med-aprdrg-hac-poa-exclusion": fn_render_hac_poa,
        "med-ar-aging-bucket-reconcile": fn_render_ar_aging,
        "med-asc-device-intensive-offset": fn_render_asc_offset,
    }
    return RENDER_FNS


def _init_b3():
    from datetime import date, timedelta

    def fn_render_asc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("lines",) if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        raw = d.get("lines")
        if not isinstance(raw, list) or not raw or len(raw) > 50:
            return u.inv(tid, "bad_input")
        rows = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            cpt = u.str_id(item.get("cpt"))
            fee = u.int_in(item.get("fee"), 0, 10**9)
            dev = u.int_in(item.get("dev"), 0, 10**9)
            wt = u.int_in(item.get("w"), 0, 10**6)
            ex = item.get("ex")
            if cpt is None or fee is None or dev is None or wt is None or not isinstance(ex, bool):
                return u.inv(tid, "bad_input")
            if dev > fee or cpt in seen:
                return u.inv(tid, "bad_input")
            seen.add(cpt)
            rows.append({"cpt": cpt, "fee": fee, "dev": dev, "w": wt, "ex": ex})
        ordered = sorted(rows, key=lambda r: (-r["w"], r["cpt"]))
        out = []
        total = 0
        for idx, r in enumerate(ordered):
            if idx == 0:
                pay = r["fee"]
                tier = "primary"
            elif r["ex"]:
                pay = r["fee"]
                tier = "secondary_100"
            else:
                pay = r["dev"] + u.div_he(r["fee"] - r["dev"], 2)
                tier = "secondary_50"
            total += pay
            out.append({"cpt": r["cpt"], "tier": tier, "payable": pay})
        out.sort(key=lambda x: x["cpt"])
        return {"task_id": tid, "status": "valid", "primary_cpt": ordered[0]["cpt"], "total": total, "lines": out}

    def fn_render_pip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("limit", "claims") if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        limit = u.int_in(d.get("limit"), 0, 10**12)
        raw = d.get("claims")
        if limit is None or not isinstance(raw, list) or not raw or len(raw) > 50:
            return u.inv(tid, "bad_input")
        claims = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            cid = u.str_id(item.get("id"))
            amt = u.int_in(item.get("amt"), 0, 10**12)
            if cid is None or amt is None or cid in seen:
                return u.inv(tid, "bad_input")
            seen.add(cid)
            claims.append({"id": cid, "amt": amt})
        rem = limit
        exhausted = None
        paid = []
        secondary = []
        for c in claims:
            take = c["amt"] if c["amt"] <= rem else rem
            rem -= take
            if exhausted is None and rem == 0:
                exhausted = c["id"]
            paid.append({"id": c["id"], "paid": take})
            if take < c["amt"] or (exhausted is not None and c["id"] != exhausted):
                secondary.append(c["id"])
        return {
            "task_id": tid,
            "status": "valid",
            "exhausted_at": exhausted,
            "remaining": rem,
            "paid": paid,
            "secondary": secondary,
        }

    def fn_render_iop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("lvl", "rev", "days") if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        lvl = d.get("lvl")
        rev = u.str_id(d.get("rev"))
        mapping = {"IOP": "0906", "PHP": "0905"}
        if not isinstance(lvl, str) or lvl not in mapping or rev is None:
            return u.inv(tid, "bad_input")
        raw = d.get("days")
        if not isinstance(raw, list) or not raw or len(raw) > 31:
            return u.inv(tid, "bad_input")
        rows = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            dt = u.parse_date(item.get("d"))
            mins = u.int_in(item.get("m"), 0, 1440)
            if dt is None or mins is None or dt in seen:
                return u.inv(tid, "bad_input")
            seen.add(dt)
            rows.append((dt, mins))
        rows.sort(key=lambda x: x[0])
        floor_min = 180 if lvl == "IOP" else 240
        qcount = 0
        total = 0
        for _, mins in rows:
            total += mins
            if mins >= floor_min:
                qcount += 1
        weekly_met = True if lvl == "IOP" else (total >= 1200)
        rev_ok = rev == mapping[lvl]
        units = qcount if (rev_ok and weekly_met) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "per_diem_units": units,
            "qualifying_days": qcount,
            "weekly_met": weekly_met,
            "rev_ok": rev_ok,
        }

    def fn_render_cpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("code", "mins", "addon") if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        code = u.str_id(d.get("code"))
        bounds = {"90832": (16, 37), "90834": (38, 52), "90837": (53, 240), "90846": (38, 52), "90847": (38, 52)}
        if code is None or code not in bounds:
            return u.inv(tid, "bad_input")
        mins = u.int_in(d.get("mins"), 0, 1440)
        addon = d.get("addon")
        if mins is None or not isinstance(addon, bool):
            return u.inv(tid, "bad_input")
        lo, hi = bounds[code]
        duration_ok = lo <= mins <= hi
        addon_ok = True
        if addon:
            addon_ok = code in bounds and mins >= 16
        billable = duration_ok and addon_ok
        return {
            "task_id": tid,
            "status": "valid",
            "code": code,
            "duration_ok": duration_ok,
            "addon_ok": addon_ok,
            "billable": billable,
        }

    def fn_render_biomed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("asof", "devs") if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        asof = u.parse_date(d.get("asof"))
        raw = d.get("devs")
        if asof is None or not isinstance(raw, list) or not raw or len(raw) > 50:
            return u.inv(tid, "bad_input")

        def addm(dt, n):
            m = dt.month - 1 + n
            y = dt.year + m // 12
            mm = m % 12 + 1
            if mm == 12:
                nxt = date(y + 1, 1, 1)
            else:
                nxt = date(y, mm + 1, 1)
            last = (nxt - timedelta(days=1)).day
            day = dt.day if dt.day <= last else last
            return date(y, mm, day)

        rows = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            did = u.str_id(item.get("id"))
            pm = u.parse_date(item.get("pm"))
            es = u.parse_date(item.get("es"))
            mo = u.int_in(item.get("mo"), 0, 10000)
            if did is None or pm is None or es is None or mo is None or did in seen:
                return u.inv(tid, "bad_input")
            if mo != 6 and mo != 12 and mo != 24:
                return u.inv(tid, "bad_input")
            seen.add(did)
            rows.append((did, pm, es, mo))
        overdue = []
        upcoming = []
        days_map = {}
        for did, pm, es, mo in rows:
            n1 = addm(pm, mo)
            n2 = addm(es, mo)
            due = n1 if n1 <= n2 else n2
            delta = (due - asof).days
            days_map[did] = delta
            if delta < 0:
                overdue.append(did)
            elif delta <= 30:
                upcoming.append(did)
        overdue.sort()
        upcoming.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "overdue": overdue,
            "upcoming": upcoming,
            "days_to_due": days_map,
        }

    RENDER_FNS = {
        "med-asc-multiple-proc-discount": fn_render_asc,
        "med-auto-pip-policy-exhaust-tracker": fn_render_pip,
        "med-bh-iop-php-perdiem-check": fn_render_iop,
        "med-bh-timed-cpt-duration-check": fn_render_cpt,
        "med-biomed-pm-calibration-overdue": fn_render_biomed,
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
