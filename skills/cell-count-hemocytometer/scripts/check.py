#!/usr/bin/env python3
"""Clean-room independent verifier for cell-count-hemocytometer."""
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
    def fn_check_hemo(tid, d, u):
        live = d.get("live")
        dead = d.get("dead")
        if not (type(live) is list and type(dead) is list):
            return u.inv(tid, "bad_num")
        if len(live) < 1 or len(live) > 8 or len(live) != len(dead):
            return u.inv(tid, "len_bad")
        ls = 0
        for x in live:
            q = u.int_in(x, 0, 1000000)
            if q is None:
                return u.inv(tid, "bad_num")
            ls += q
        ds = 0
        for x in dead:
            q = u.int_in(x, 0, 1000000)
            if q is None:
                return u.inv(tid, "bad_num")
            ds += q
        dil = u.int_in(d.get("dilution"), 1, 10000)
        tgt = u.int_in(d.get("target"), 1, 100000000)
        wel = u.int_in(d.get("wells"), 1, 10000)
        if dil is None or tgt is None or wel is None:
            return u.inv(tid, "bad_num")
        tot = ls + ds
        if tot == 0:
            return u.inv(tid, "zero_total")
        n = len(live)
        cpm = u.div_he(ls * dil * 10000, n)
        if cpm == 0:
            return u.inv(tid, "zero_live")
        vb = u.div_he(ls * 10000, tot)
        vp = u.div_he(ls * 100, tot)
        sv = u.div_he(tgt * 1000, cpm)
        return {
            "task_id": tid, "status": "valid", "live_total": ls,
            "dead_total": ds, "viability_bp": vb, "viability_pct": vp,
            "cells_per_ml": cpm, "seed_vol_ul": sv, "total_seed_ul": sv * wel,
        }

    def fn_check_superbill(tid, d, u):
        npi = d.get("npi")
        if type(npi) is not str or len(npi) != 10:
            return u.inv(tid, "bad_npi")
        for ch in npi:
            if not ("0" <= ch <= "9"):
                return u.inv(tid, "bad_npi")
        total = 0
        pos = 0
        for ch in reversed("80840" + npi):
            n = int(ch)
            if pos % 2 == 1:
                n = n * 2
                if n > 9:
                    n = n - 9
            total += n
            pos += 1
        if total % 10 != 0:
            return u.inv(tid, "bad_npi")
        icd = d.get("icd")
        if type(icd) is not str or len(icd) < 3 or len(icd) > 10:
            return u.inv(tid, "bad_icd")
        if "." in icd:
            pieces = icd.split(".")
            if len(pieces) != 2 or len(pieces[0]) != 3 or not (1 <= len(pieces[1]) <= 4):
                return u.inv(tid, "bad_icd")
            body = pieces[0] + pieces[1]
        else:
            if not (3 <= len(icd) <= 7):
                return u.inv(tid, "bad_icd")
            body = icd
        if not (3 <= len(body) <= 7):
            return u.inv(tid, "bad_icd")
        if body[0] < "A" or body[0] > "Z":
            return u.inv(tid, "bad_icd")
        if body[1] < "0" or body[1] > "9":
            return u.inv(tid, "bad_icd")
        for ch in body[2:]:
            if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                return u.inv(tid, "bad_icd")
        cpt = d.get("cpt")
        if type(cpt) is not str or len(cpt) != 5:
            return u.inv(tid, "bad_cpt")
        for i in range(4):
            if not ("0" <= cpt[i] <= "9"):
                return u.inv(tid, "bad_cpt")
        if not (("0" <= cpt[4] <= "9") or ("A" <= cpt[4] <= "Z")):
            return u.inv(tid, "bad_cpt")
        charges = d.get("charges")
        if type(charges) is not list or not (1 <= len(charges) <= 50):
            return u.inv(tid, "bad_charges")
        s = 0
        for v in charges:
            q = u.int_in(v, 0, 100000000)
            if q is None:
                return u.inv(tid, "bad_charges")
            s += q
        return {
            "task_id": tid, "status": "valid", "total_cents": s,
            "line_count": len(charges), "npi_valid": True,
            "icd_valid": True, "cpt_valid": True,
        }

    def fn_check_irb(tid, d, u):
        text = d.get("text")
        if type(text) is not str or len(text) == 0 or len(text) > 10000:
            return u.inv(tid, "bad_text")
        for c in text:
            oc = ord(c)
            if oc > 126 or (oc < 32 and c not in "\n\r\t"):
                return u.inv(tid, "bad_text")
        if len(text.strip()) == 0:
            return u.inv(tid, "bad_text")
        vol = d.get("voluntary")
        wd = d.get("withdrawal")
        con = d.get("contact")
        if not (type(vol) is bool and type(wd) is bool and type(con) is bool):
            return u.inv(tid, "bad_flag")
        ws = []
        for tok in text.split():
            hit = False
            for c in tok:
                if ("a" <= c <= "z") or ("A" <= c <= "Z"):
                    hit = True
                    break
            if hit:
                ws.append(tok)
        if len(ws) == 0:
            return u.inv(tid, "no_words")
        syl = 0
        for w in ws:
            was_v = False
            n_v = 0
            end = ""
            for c in w:
                lc = c.lower() if ("A" <= c <= "Z") else c
                if "a" <= lc <= "z":
                    end = lc
                    v = lc in "aeiouy"
                    if v and not was_v:
                        n_v += 1
                    was_v = v
                else:
                    was_v = False
            if n_v == 0:
                n_v = 1
            elif end == "e" and n_v > 1:
                n_v -= 1
            syl += n_v
        sentences = 0
        in_punct = False
        for c in text:
            t = c in ".!?"
            if t and not in_punct:
                sentences += 1
            in_punct = t
        if sentences == 0:
            sentences = 1
        wc = len(ws)
        sc = sentences
        yc = syl
        g = u.div_he(39 * wc * wc + 1180 * yc * sc - 1559 * sc * wc, sc * wc)
        miss = []
        if vol is False:
            miss.append("voluntary")
        if wd is False:
            miss.append("withdrawal")
        if con is False:
            miss.append("contact")
        gok = g <= 800
        return {
            "task_id": tid, "status": "valid", "word_count": wc,
            "sentence_count": sc, "syllable_count": yc, "fk_grade_x100": g,
            "grade_ok": gok, "missing": miss,
            "compliant": gok and len(miss) == 0,
        }

    def fn_check_protocol(tid, d, u):
        steps = d.get("steps")
        if type(steps) is not list or len(steps) < 1 or len(steps) > 20:
            return u.inv(tid, "bad_steps")
        nodes = []
        ids = set()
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
            if sid in ids:
                return u.inv(tid, "dup_id")
            ids.add(sid)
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
            nodes.append({"id": sid, "dur": dur, "after": deps})
        for p in nodes:
            for a in p["after"]:
                if a not in ids:
                    return u.inv(tid, "unknown_dep")
                if a == p["id"]:
                    return u.inv(tid, "cycle")
        starts = {}
        ends = {}
        left = len(nodes)
        while left > 0:
            changed = False
            for p in nodes:
                sid = p["id"]
                if sid in starts:
                    continue
                ok = True
                for a in p["after"]:
                    if a not in starts:
                        ok = False
                        break
                if not ok:
                    continue
                mx = 0
                for a in p["after"]:
                    if ends[a] > mx:
                        mx = ends[a]
                starts[sid] = mx
                ends[sid] = mx + p["dur"]
                left -= 1
                changed = True
            if not changed:
                return u.inv(tid, "cycle")
        sched = []
        for p in nodes:
            sid = p["id"]
            sched.append({"id": sid, "start": starts[sid], "end": ends[sid]})
        return {"task_id": tid, "status": "valid", "total_min": max(ends.values()), "schedule": sched}

    def fn_check_acgme(tid, d, u):
        start_d = u.parse_date(d.get("start"))
        if start_d is None:
            return u.inv(tid, "bad_date")
        shifts = d.get("shifts")
        if type(shifts) is not list or not (1 <= len(shifts) <= 200):
            return u.inv(tid, "bad_shifts")
        base = start_d.toordinal()
        rows = []
        days = set()
        for item in shifts:
            if type(item) is not dict:
                return u.inv(tid, "bad_shift")
            for k in item.keys():
                if k not in ("date", "start", "dur"):
                    return u.inv(tid, "bad_shift")
            dt = u.parse_date(item.get("date"))
            if dt is None:
                return u.inv(tid, "bad_date")
            day = dt.toordinal() - base
            if day < 0 or day > 27:
                return u.inv(tid, "out_window")
            st = u.int_in(item.get("start"), 0, 1439)
            du = u.int_in(item.get("dur"), 1, 4320)
            if st is None or du is None:
                return u.inv(tid, "bad_num")
            a = dt.toordinal() * 1440 + st
            rows.append((a, a + du, du, day))
            days.add(day)
        rows.sort(key=lambda x: (x[0], x[1]))
        prev = None
        gap_list = []
        tot = 0
        longest = 0
        for a, b, du, day in rows:
            if prev is not None:
                if a < prev:
                    return u.inv(tid, "overlap")
                gap_list.append(a - prev)
            prev = b
            tot += du
            if du > longest:
                longest = du
        rest_ok = True
        for i in range(len(rows) - 1):
            gp = rows[i + 1][0] - rows[i][1]
            if gp < 480:
                rest_ok = False
            if rows[i][2] >= 1440 and gp < 840:
                rest_ok = False
        min_gap = min(gap_list) if gap_list else 1440
        avg = u.div_he(tot * 100, 240)
        off_days = 28 - len(days)
        ok80 = avg <= 8000
        ok28 = longest <= 1680
        ok1 = off_days >= 4
        return {
            "task_id": tid, "status": "valid", "total_min": tot,
            "avg_week_x100": avg, "max_duty_min": longest,
            "min_rest_min": min_gap, "days_off": off_days, "ok_80": ok80,
            "ok_28": ok28, "ok_rest": rest_ok, "ok_1in7": ok1,
            "compliant": ok80 and ok28 and rest_ok and ok1,
        }

    CHECK_FNS = {
        "cell-count-hemocytometer": fn_check_hemo,
        "dental-medical-superbill": fn_check_superbill,
        "irb-consent-readability": fn_check_irb,
        "lab-protocol-timer-plan": fn_check_protocol,
        "med-acgme-resident-duty-hours-audit": fn_check_acgme,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_acip(tid, d, u):
        missing = []
        for k in ("dob", "cvx", "admin_date"):
            if d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        dob = u.parse_date(d.get("dob"))
        adm = u.parse_date(d.get("admin_date"))
        cvx = u.str_id(d.get("cvx"), cap=10)
        if dob is None or adm is None or cvx is None:
            return u.inv(tid, "bad_field")
        if cvx == "":
            return u.inv(tid, "bad_cvx")
        for ch in cvx:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_cvx")
        table = {
            "03": (42, None), "08": (42, None), "10": (42, 28),
            "20": (365, 28), "21": (365, 28), "83": (42, 28), "115": (365, 28),
        }
        if cvx not in table:
            return u.inv(tid, "unknown_cvx")
        ma, mi = table[cvx]
        age = (adm - dob).days
        if age < 0:
            return u.inv(tid, "bad_date_order")
        age_ok = age >= ma
        p = d.get("prior_date")
        if p is None or p == "":
            iv = None
            mi_out = mi
            g = False
            iv_ok = True
        else:
            pd = u.parse_date(p)
            if pd is None:
                return u.inv(tid, "bad_prior_date")
            iv = (adm - pd).days
            if iv < 0:
                return u.inv(tid, "bad_prior_order")
            if mi is None:
                mi_out = None
                g = False
                iv_ok = True
            else:
                mi_out = mi
                g = iv < mi and iv + 4 >= mi
                iv_ok = iv >= mi or g
        ok = age_ok and iv_ok
        return {
            "task_id": tid, "status": "valid", "age_days": age,
            "min_age_days": ma, "age_ok": age_ok, "interval_days": iv,
            "min_interval_days": mi_out, "grace_4day": g,
            "interval_ok": iv_ok, "compliant": ok,
        }

    def fn_check_adc(tid, d, u):
        rows = d.get("events")
        if rows is None:
            return u.need(tid, ["events"])
        if not isinstance(rows, list) or not rows or len(rows) > 200:
            return u.inv(tid, "bad_events")
        u_d = w_e = w_wo = o_t = o_wo = 0
        for rec in rows:
            if not isinstance(rec, str) or len(rec) > 120:
                return u.inv(tid, "bad_events")
            toks = rec.split("|")
            if len(toks) < 3:
                return u.inv(tid, "bad_events")
            tag = toks[0].strip()
            m = {}
            for item in toks[2:]:
                if "=" not in item:
                    return u.inv(tid, "bad_events")
                k, v = item.split("=", 1)
                m[k.strip()] = v.strip()
            if tag == "BIN":
                if not {"exp", "act", "res"}.issubset(m):
                    return u.inv(tid, "bad_events")
                if not (m["exp"].isascii() and m["exp"].isdigit() and m["act"].isascii() and m["act"].isdigit()):
                    return u.inv(tid, "bad_int")
                if m["res"] not in ("yes", "no"):
                    return u.inv(tid, "bad_events")
                if int(m["exp"]) != int(m["act"]) and m["res"] == "no":
                    u_d += 1
            elif tag == "WASTE":
                if not {"qty", "wit"}.issubset(m):
                    return u.inv(tid, "bad_events")
                if not (m["qty"].isascii() and m["qty"].isdigit()):
                    return u.inv(tid, "bad_int")
                w_e += 1
                if m["wit"].lower() in ("none", ""):
                    w_wo += 1
            elif tag == "OVR":
                if "ord" not in m:
                    return u.inv(tid, "bad_events")
                o_t += 1
                if m["ord"].lower() in ("none", ""):
                    o_wo += 1
            else:
                return u.inv(tid, "bad_events")
        dflag = u_d > 0
        wflag = w_wo > 0
        oflag = o_wo > 0
        return {
            "task_id": tid, "status": "valid",
            "unresolved_discrepancies": u_d,
            "waste_events": w_e,
            "waste_without_witness": w_wo,
            "override_txns": o_t,
            "overrides_without_order": o_wo,
            "discrepancy_flag": dflag,
            "witness_flag": wflag, "override_order_flag": oflag,
            "audit_clean": (not dflag and not wflag and not oflag),
        }

    def fn_check_air(tid, d, u):
        keys = ("lat1", "lon1", "lat2", "lon2", "code", "base_c", "rate_c")
        miss = [k for k in keys if d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)

        def parse_deg(v):
            if not isinstance(v, str):
                return None
            s = v.strip()
            if not s or len(s) > 20:
                return None
            neg = s[0] == "-"
            if neg:
                s = s[1:]
            if not s:
                return None
            dot = s.find(".")
            if dot != -1 and s.find(".", dot + 1) != -1:
                return None
            if dot == -1:
                whole, frac = s, ""
            else:
                whole, frac = s[:dot], s[dot + 1:]
            if not whole and not frac:
                return None
            if len(frac) > 6:
                return None
            for ch in whole + frac:
                if not ("0" <= ch <= "9"):
                    return None
            val = (int(whole) if whole else 0) * 1000000
            if frac:
                val += int((frac + "000000")[:6])
            return -val if neg else val

        a1 = parse_deg(d.get("lat1"))
        o1 = parse_deg(d.get("lon1"))
        a2 = parse_deg(d.get("lat2"))
        o2 = parse_deg(d.get("lon2"))
        if a1 is None or o1 is None or a2 is None or o2 is None:
            return u.inv(tid, "bad_coord")
        if a1 < -90000000 or a1 > 90000000 or a2 < -90000000 or a2 > 90000000:
            return u.inv(tid, "coord_range")
        if o1 < -180000000 or o1 > 180000000 or o2 < -180000000 or o2 > 180000000:
            return u.inv(tid, "coord_range")
        code = d.get("code")
        if code != "A0435" and code != "A0436":
            return u.inv(tid, "unknown_code")
        base = u.int_in(d.get("base_c"), 0, 10000000)
        rate = u.int_in(d.get("rate_c"), 0, 1000000)
        if base is None or rate is None:
            return u.inv(tid, "bad_money")
        rraw = d.get("rural")
        if rraw is None or rraw == "":
            rural = False
        elif isinstance(rraw, bool):
            rural = rraw
        elif isinstance(rraw, str) and (rraw == "true" or rraw == "false"):
            rural = rraw == "true"
        else:
            return u.inv(tid, "bad_rural")
        import math
        dlat = abs(a2 - a1)
        dlon = abs(o2 - o1)
        mid = (a1 + a2) // 2
        r2 = (mid * mid * 1000000000000) // (90000000 * 90000000)
        if r2 > 1000000000000:
            r2 = 1000000000000
        cos_scaled = math.isqrt(1000000000000 - r2)
        east = (dlon * cos_scaled) // 1000000
        dist_micro = math.isqrt(dlat * dlat + east * east)
        dist_tenths = u.div_he(dist_micro * 690, 1000000)
        mileage = u.div_he(dist_tenths * rate, 10)
        subtotal = base + mileage
        rural_eligible = bool(rural and dist_tenths > 0)
        total = u.div_he(subtotal * 3, 2) if rural_eligible else subtotal
        traw = d.get("total_c")
        if traw is None or traw == "":
            reconciled = None
        else:
            tv = u.int_in(traw, 0, 1000000000)
            if tv is None:
                return u.inv(tid, "bad_total")
            reconciled = tv == total
        return {
            "task_id": tid, "status": "valid", "distance_tenths": dist_tenths,
            "mileage_cents": mileage, "subtotal_cents": subtotal,
            "rural_eligible": rural_eligible, "total_cents": total,
            "reconciled": reconciled,
        }

    def fn_check_miles(tid, d, u):
        keys = ("miles", "origin", "dest", "code", "base_c", "rate_c")
        miss = [k for k in keys if d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)

        def parse_miles(v):
            if not isinstance(v, str):
                return None
            s = v.strip()
            if not s or len(s) > 20:
                return None
            dot = s.find(".")
            if dot != -1 and s.find(".", dot + 1) != -1:
                return None
            if dot == -1:
                whole, frac = s, ""
            else:
                whole, frac = s[:dot], s[dot + 1:]
            if not whole and not frac:
                return None
            if len(frac) > 3:
                return None
            for ch in whole + frac:
                if not ("0" <= ch <= "9"):
                    return None
            val = (int(whole) if whole else 0) * 1000
            if frac:
                val += int((frac + "000")[:3])
            return val

        milli = parse_miles(d.get("miles"))
        if milli is None:
            return u.inv(tid, "bad_miles")
        origin = d.get("origin")
        dest = d.get("dest")
        if not (isinstance(origin, str) and len(origin) == 2 and
                all("A" <= ch <= "Z" for ch in origin)):
            return u.inv(tid, "bad_modifier")
        if not (isinstance(dest, str) and len(dest) == 2 and
                all("A" <= ch <= "Z" for ch in dest)):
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
        rraw = d.get("rural")
        if rraw is None or rraw == "":
            rural = False
        elif isinstance(rraw, bool):
            rural = rraw
        elif isinstance(rraw, str) and (rraw == "true" or rraw == "false"):
            rural = rraw == "true"
        else:
            return u.inv(tid, "bad_rural")
        tenths = u.div_he(milli, 100)
        if rural:
            mileage = u.div_he(tenths * rate * 3, 20)
        else:
            mileage = u.div_he(tenths * rate, 10)
        total = base + mileage
        traw = d.get("total_c")
        if traw is None or traw == "":
            reconciled = None
        else:
            tv = u.int_in(traw, 0, 1000000000)
            if tv is None:
                return u.inv(tid, "bad_total")
            reconciled = tv == total
        return {
            "task_id": tid, "status": "valid", "distance_tenths": tenths,
            "modifier_ok": True, "base_cents": base, "mileage_cents": mileage,
            "total_cents": total, "rural_tier": bool(rural), "reconciled": reconciled,
        }

    def fn_check_snf(tid, d, u):
        keys = ("snf_start", "snf_end", "service_date", "origin", "dest", "cpt")
        miss = [k for k in keys if d.get(k) is None or d.get(k) == ""]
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
        if not isinstance(origin, str) or origin not in places:
            return u.inv(tid, "bad_place")
        if not isinstance(dest, str) or dest not in places:
            return u.inv(tid, "bad_place")
        cpt = d.get("cpt")
        if not isinstance(cpt, str) or len(cpt) != 5:
            return u.inv(tid, "bad_cpt")
        for ch in cpt:
            if ch < "0" or ch > "9":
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

    CHECK_FNS = {
        "med-acip-school-vax-interval-check": fn_check_acip,
        "med-adc-pyxis-discrepancy-witness-log": fn_check_adc,
        "med-ambulance-air-a0430-a0431-calc": fn_check_air,
        "med-ambulance-mileage-hcpcs-calc": fn_check_miles,
        "med-ambulance-part-b-vs-snf-cb": fn_check_snf,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_anesth_conc(tid, d, u):
        need = [k for k in ("supervisor_npi", "cases") if k not in d or d[k] is None]
        if need:
            return u.need(tid, need)
        if u.str_id(d.get("supervisor_npi")) is None:
            return u.inv(tid, "bad_cases")
        items = d.get("cases")
        if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
            return u.inv(tid, "bad_cases")
        starts = []
        stops = []
        ms = []
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_cases")
            a = u.int_in(it.get("start_min"), 0, 2880)
            b = u.int_in(it.get("stop_min"), 0, 2880)
            m = u.str_id(it.get("modifier"))
            if a is None or b is None or b <= a or m not in ("QK", "QX", "QY", "QZ", "AD"):
                return u.inv(tid, "bad_cases")
            starts.append(a)
            stops.append(b)
            ms.append(m)
        starts.sort()
        stops.sort()
        i = 0
        j = 0
        cur = 0
        peak = 0
        n = len(items)
        while i < n:
            if starts[i] < stops[j]:
                cur += 1
                if cur > peak:
                    peak = cur
                i += 1
            else:
                cur -= 1
                j += 1
        ratio_ok = peak <= 4
        bad_mods = 0
        for m in ms:
            if m not in ("QK", "QY", "AD"):
                bad_mods += 1
        mod_ok = bad_mods == 0
        return {
            "task_id": tid, "status": "valid", "peak_concurrency": peak,
            "case_count": len(items), "ratio_ok": ratio_ok, "modifier_ok": mod_ok,
            "compliant": ratio_ok and mod_ok,
            "violation_count": bad_mods + (0 if ratio_ok else 1),
        }

    def fn_check_anesth_units(tid, d, u):
        required = ("start_min", "stop_min", "asa_base", "p_units", "cf_cents", "rounding")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        start = u.int_in(d["start_min"], 0, 1440)
        stop = u.int_in(d["stop_min"], 0, 1440)
        asa = u.int_in(d["asa_base"], 0, 100)
        p = u.int_in(d["p_units"], 0, 10)
        cf = u.int_in(d["cf_cents"], 0, 1000000)
        rounding = u.str_id(d["rounding"])
        if start is None or stop is None or asa is None or p is None or cf is None:
            return u.inv(tid, "bad_fields")
        if stop <= start:
            return u.inv(tid, "bad_interval")
        if rounding not in ("exact", "nearest_15", "round_up_15"):
            return u.inv(tid, "bad_rounding")
        minutes = stop - start
        if rounding == "round_up_15":
            units = (minutes + 14) // 15
            time_cents = units * cf
        elif rounding == "nearest_15":
            units = u.div_he(minutes, 15)
            time_cents = units * cf
        else:
            units = u.div_he(minutes, 15)
            time_cents = u.div_he(minutes * cf, 15)
        base_cents = (asa + p) * cf
        return {
            "task_id": tid, "status": "valid", "elapsed_min": minutes,
            "time_units": units, "total_units": asa + p + units,
            "time_cents": time_cents, "base_cents": base_cents,
            "allowed_cents": base_cents + time_cents,
        }

    def fn_check_hac_poa(tid, d, u):
        needed = [k for k in ("claim_id", "drg", "diagnoses") if k not in d or d[k] is None]
        if needed:
            return u.need(tid, needed)
        if u.str_id(d["claim_id"]) is None or u.str_id(d["drg"]) is None:
            return u.inv(tid, "bad_claim")
        diags = d["diagnoses"]
        if not isinstance(diags, list) or len(diags) == 0 or len(diags) > 100:
            return u.inv(tid, "bad_diagnoses")
        table = ("I97.610", "J95.851", "T81.4XXA")
        bad = set()
        good = set()
        for item in diags:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_diagnoses")
            code = u.str_id(item.get("code"))
            poa = u.str_id(item.get("poa"))
            if code is None or poa not in ("Y", "N", "U", "W", "1"):
                return u.inv(tid, "bad_diagnoses")
            if code in table and (poa == "N" or poa == "U"):
                bad.add(code)
            else:
                good.add(code)
        bad_list = sorted(bad)
        good_list = sorted(good)
        return {
            "task_id": tid, "status": "valid", "hac_count": len(bad_list),
            "hac_codes": bad_list, "adjusted_secondary_dx": good_list,
            "drg_excluded": bool(bad_list),
        }

    def fn_check_ar_aging(tid, d, u):
        missing = [k for k in ("as_of", "total_ar_cents") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if u.parse_date(d["as_of"]) is None:
            return u.inv(tid, "bad_header")
        declared = u.int_in(d["total_ar_cents"], 0, 1000000000000)
        if declared is None:
            return u.inv(tid, "bad_header")
        parsed_rows = []
        if d.get("rows") is not None:
            arr = d["rows"]
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_rows")
            for row in arr:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_rows")
                acc = u.str_id(row.get("account_id"))
                amt = u.int_in(row.get("balance_cents"), 0, 1000000000000)
                age = u.int_in(row.get("days"), 0, 10000)
                ins = row.get("insurance")
                if acc is None or amt is None or age is None or not isinstance(ins, bool):
                    return u.inv(tid, "bad_rows")
                parsed_rows.append((age, amt))
        elif d.get("rows_csv") is not None:
            text = d["rows_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_rows")
            table = u.parse_csv(text, ("account_id", "balance_cents", "days", "insurance"), 50)
            if table is None:
                return u.inv(tid, "bad_rows")
            for cells in table:
                if not isinstance(cells, list) or len(cells) != 4:
                    return u.inv(tid, "bad_rows")
                acc = u.str_id(cells[0])
                amt = u.csv_int(cells[1], 0, 1000000000000)
                age = u.csv_int(cells[2], 0, 10000)
                ins = u.csv_bool(cells[3])
                if acc is None or amt is None or age is None or ins is None:
                    return u.inv(tid, "bad_rows")
                parsed_rows.append((age, amt))
            if len(parsed_rows) == 0:
                return u.inv(tid, "bad_rows")
        else:
            return u.need(tid, ["rows"])
        b0 = 0
        b1 = 0
        b2 = 0
        b3 = 0
        b4 = 0
        running = 0
        referrals = 0
        for age, amt in parsed_rows:
            running += amt
            if age <= 30:
                b0 += amt
            elif age <= 60:
                b1 += amt
            elif age <= 90:
                b2 += amt
            elif age <= 120:
                b3 += amt
            else:
                b4 += amt
                referrals += 1
        return {
            "task_id": tid, "status": "valid", "row_count": len(parsed_rows),
            "buckets": {"0-30": b0, "31-60": b1, "61-90": b2, "91-120": b3, "120+": b4},
            "total_open_cents": running, "reconciled": running == declared,
            "referral_count": referrals,
        }

    def fn_check_asc_offset(tid, d, u):
        needed = [k for k in ("cpt_code", "asc_rate_cents", "device_offset_cents", "modifier")
                  if k not in d or d[k] is None]
        if needed:
            return u.need(tid, needed)
        cpt = u.str_id(d["cpt_code"])
        rate = u.int_in(d["asc_rate_cents"], 0, 1000000000)
        off = u.int_in(d["device_offset_cents"], 0, 1000000000)
        mod = u.str_id(d["modifier"])
        if cpt is None or rate is None or off is None:
            return u.inv(tid, "bad_fields")
        if mod not in ("FB", "FC", "none"):
            return u.inv(tid, "bad_modifier")
        deduction = 0
        if mod == "FB":
            deduction = off
        elif mod == "FC":
            deduction = u.div_he(off, 2)
        if deduction > rate:
            return u.inv(tid, "offset_exceeds_rate")
        return {
            "task_id": tid, "status": "valid", "deduction_cents": deduction,
            "adjusted_payment_cents": rate - deduction,
        }

    CHECK_FNS = {
        "med-anesthesia-concurrency-audit": fn_check_anesth_conc,
        "med-anesthesia-time-unit-math": fn_check_anesth_units,
        "med-aprdrg-hac-poa-exclusion": fn_check_hac_poa,
        "med-ar-aging-bucket-reconcile": fn_check_ar_aging,
        "med-asc-device-intensive-offset": fn_check_asc_offset,
    }
    return CHECK_FNS


def _init_b3():
    from datetime import date, timedelta

    def fn_check_asc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("lines") is None:
            return u.need(tid, ["lines"])
        raw = d.get("lines")
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "bad_input")
        items = []
        names = []
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            c = u.str_id(item.get("cpt"))
            f = u.int_in(item.get("fee"), 0, 10**9)
            dv = u.int_in(item.get("dev"), 0, 10**9)
            w = u.int_in(item.get("w"), 0, 10**6)
            e = item.get("ex")
            if c is None or f is None or dv is None or w is None or not isinstance(e, bool):
                return u.inv(tid, "bad_input")
            if dv > f or c in names:
                return u.inv(tid, "bad_input")
            names.append(c)
            items.append((c, f, dv, w, e))
        primary = items[0]
        for it in items[1:]:
            if it[3] > primary[3] or (it[3] == primary[3] and it[0] < primary[0]):
                primary = it
        res = []
        tot = 0
        for it in items:
            if it[0] == primary[0]:
                tier = "primary"
                pay = it[1]
            elif it[4]:
                tier = "secondary_100"
                pay = it[1]
            else:
                tier = "secondary_50"
                pay = it[2] + u.div_he(it[1] - it[2], 2)
            tot += pay
            res.append({"cpt": it[0], "tier": tier, "payable": pay})
        res.sort(key=lambda x: x["cpt"])
        return {"task_id": tid, "status": "valid", "primary_cpt": primary[0], "total": tot, "lines": res}

    def fn_check_pip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("limit", "claims"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        limit = u.int_in(d.get("limit"), 0, 10**12)
        raw = d.get("claims")
        if limit is None or not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "bad_input")
        clean = []
        ids = []
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            cid = u.str_id(item.get("id"))
            amt = u.int_in(item.get("amt"), 0, 10**12)
            if cid is None or amt is None or cid in ids:
                return u.inv(tid, "bad_input")
            ids.append(cid)
            clean.append((cid, amt))
        rem = limit
        exhausted = None
        paid = []
        secondary = []
        for cid, amt in clean:
            take = min(amt, rem)
            rem = rem - take
            if exhausted is None and rem == 0:
                exhausted = cid
            paid.append({"id": cid, "paid": take})
            if take < amt or (exhausted is not None and cid != exhausted):
                secondary.append(cid)
        return {
            "task_id": tid,
            "status": "valid",
            "exhausted_at": exhausted,
            "remaining": rem,
            "paid": paid,
            "secondary": secondary,
        }

    def fn_check_iop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("lvl", "rev", "days"):
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        lvl = d.get("lvl")
        if not isinstance(lvl, str) or (lvl != "IOP" and lvl != "PHP"):
            return u.inv(tid, "bad_input")
        rev = u.str_id(d.get("rev"))
        if rev is None:
            return u.inv(tid, "bad_input")
        raw = d.get("days")
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 31:
            return u.inv(tid, "bad_input")
        seen = []
        parsed = []
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            dt = u.parse_date(item.get("d"))
            mins = u.int_in(item.get("m"), 0, 1440)
            if dt is None or mins is None or dt in seen:
                return u.inv(tid, "bad_input")
            seen.append(dt)
            parsed.append((dt, mins))
        want = "0906" if lvl == "IOP" else "0905"
        rev_ok = rev == want
        floor_min = 180 if lvl == "IOP" else 240
        qcount = 0
        total = 0
        for pair in parsed:
            m = pair[1]
            total = total + m
            if m >= floor_min:
                qcount = qcount + 1
        weekly_met = True if lvl == "IOP" else (total >= 1200)
        units = 0
        if rev_ok and weekly_met:
            units = qcount
        return {
            "task_id": tid,
            "status": "valid",
            "per_diem_units": units,
            "qualifying_days": qcount,
            "weekly_met": weekly_met,
            "rev_ok": rev_ok,
        }

    def fn_check_cpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("code", "mins", "addon"):
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        code = u.str_id(d.get("code"))
        if code is None:
            return u.inv(tid, "bad_input")
        if code == "90832":
            lo, hi = 16, 37
        elif code == "90834" or code == "90846" or code == "90847":
            lo, hi = 38, 52
        elif code == "90837":
            lo, hi = 53, 240
        else:
            return u.inv(tid, "bad_input")
        mins = u.int_in(d.get("mins"), 0, 1440)
        addon = d.get("addon")
        if mins is None or not isinstance(addon, bool):
            return u.inv(tid, "bad_input")
        duration_ok = lo <= mins and mins <= hi
        addon_ok = (not addon) or (mins >= 16)
        billable = duration_ok and addon_ok
        return {
            "task_id": tid,
            "status": "valid",
            "code": code,
            "duration_ok": duration_ok,
            "addon_ok": addon_ok,
            "billable": billable,
        }

    def fn_check_biomed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("asof", "devs"):
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        asof = u.parse_date(d.get("asof"))
        raw = d.get("devs")
        if asof is None or not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "bad_input")
        rows = []
        seen = []
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            did = u.str_id(item.get("id"))
            pm = u.parse_date(item.get("pm"))
            es = u.parse_date(item.get("es"))
            mo = u.int_in(item.get("mo"), 0, 10000)
            if did is None or pm is None or es is None or mo is None or did in seen:
                return u.inv(tid, "bad_input")
            if mo not in (6, 12, 24):
                return u.inv(tid, "bad_input")
            seen.append(did)
            rows.append((did, pm, es, mo))
        overdue = []
        upcoming = []
        days_map = {}

        def shift(dt, n):
            total = (dt.year * 12 + (dt.month - 1)) + n
            y = total // 12
            mm = total % 12 + 1
            first_next = date(y + (1 if mm == 12 else 0), (1 if mm == 12 else mm + 1), 1)
            last = (first_next - timedelta(days=1)).day
            return date(y, mm, dt.day if dt.day <= last else last)

        for did, pm, es, mo in rows:
            a = shift(pm, mo)
            b = shift(es, mo)
            due = a if a < b else b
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

    CHECK_FNS = {
        "med-asc-multiple-proc-discount": fn_check_asc,
        "med-auto-pip-policy-exhaust-tracker": fn_check_pip,
        "med-bh-iop-php-perdiem-check": fn_check_iop,
        "med-bh-timed-cpt-duration-check": fn_check_cpt,
        "med-biomed-pm-calibration-overdue": fn_check_biomed,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Hemocytometer quadrant counts + dilution factor to cells/mL & viability %": "cell-count-hemocytometer",
  "Clinic superbill text to ICD-10/CPT/NPI check-digit & total-verified JSON": "dental-medical-superbill",
  "Research informed-consent draft to Flesch-Kincaid grade & 45 CFR 46 check": "irb-consent-readability",
  "Multi-step wet-lab assay protocol to parallel benchtop timeline & timers": "lab-protocol-timer-plan",
  "Residency duty-hour logs vs ACGME 80h/wk, 24+4h shift & 1-in-7 rules": "med-acgme-resident-duty-hours-audit",
  "Student immunization dates + DOB vs CDC ACIP min-age & min-interval table": "med-acip-school-vax-interval-check",
  "Automated Dispensing Cabinet (ADC) bin counts & waste-witness audit log": "med-adc-pyxis-discrepancy-witness-log",
  "Air ambulance fixed-wing/rotary base + statute-mile A0435/A0436 math": "med-ambulance-air-a0430-a0431-calc",
  "EMS trip loaded miles + base A0425-A0434 code to exact charge & Medicare fee": "med-ambulance-mileage-hcpcs-calc",
  "SNF consolidated billing exclusion check on ambulance & Part B claims": "med-ambulance-part-b-vs-snf-cb",
  "Anesthesiologist concurrent CRNA cases to QK/QX/QY/QZ modifier & ratio": "med-anesthesia-concurrency-audit",
  "Anesthesia ASA base units + start/stop timestamps + P-mod to allowed cents": "med-anesthesia-time-unit-math",
  "Inpatient claim DX + POA flags vs CMS HAC list to DRG exclusion audit": "med-aprdrg-hac-poa-exclusion",
  "Open patient & insurance AR ledger CSV to 0-30/31-60/61-90/91-120/120+ tie": "med-ar-aging-bucket-reconcile",
  "ASC device-intensive procedure FB/FC modifier credit reduction math": "med-asc-device-intensive-offset",
  "ASC multi-procedure claim lines to 100%/50% surgical & device-intensive math": "med-asc-multiple-proc-discount",
  "Auto-PIP claim batch vs remaining policy MEDPAY/PIP limit exhaustion math": "med-auto-pip-policy-exhaust-tracker",
  "Behavioral health IOP/PHP daily attendance hours vs Rev 0905/0906/0912 tie": "med-bh-iop-php-perdiem-check",
  "Behavioral health 90832/90834/90837/90846/90847 session-minute audit": "med-bh-timed-cpt-duration-check",
  "Clinical engineering biomedical device inventory to PM/calibration schedule": "med-biomed-pm-calibration-overdue"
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
