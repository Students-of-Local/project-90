#!/usr/bin/env python3
"""Clean-room independent verifier for ops-post-ocr-structured-audit (text-only post-OCR structured audit)."""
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
  "ops-vl-blood-pressure-log-ocr": "ops-vl-blood-pressure-log-ocr",
  "ops-vl-browser-devtools-net-ocr": "ops-vl-browser-devtools-net-ocr",
  "ops-vl-chart-bar-pie-sum-ocr": "ops-vl-chart-bar-pie-sum-ocr",
  "ops-vl-classroom-rubric-ocr-sum": "ops-vl-classroom-rubric-ocr-sum",
  "ops-vl-coffee-bag-roast-ocr": "ops-vl-coffee-bag-roast-ocr",
  "ops-vl-lab-calibration-cert-ocr": "ops-vl-lab-calibration-cert-ocr",
  "ops-vl-lease-abstract-ocr-terms": "ops-vl-lease-abstract-ocr-terms",
  "ops-vl-library-spine-isbn-ocr": "ops-vl-library-spine-isbn-ocr",
  "ops-vl-medical-eob-ocr-tieout": "ops-vl-medical-eob-ocr-tieout",
  "ops-vl-mobile-screen-contrast-qa": "ops-vl-mobile-screen-contrast-qa",
  "ops-vl-mortgage-escrow-ocr-audit": "ops-vl-mortgage-escrow-ocr-audit",
  "ops-vl-multimeter-display-ocr": "ops-vl-multimeter-display-ocr",
  "ops-vl-museum-archive-index-ocr": "ops-vl-museum-archive-index-ocr",
  "ops-vl-nutrition-recipe-card-ocr": "ops-vl-nutrition-recipe-card-ocr",
  "ops-vl-oscilloscope-measure-ocr": "ops-vl-oscilloscope-measure-ocr",
  "ops-vl-scanned-timesheet-ocr-sum": "ops-vl-scanned-timesheet-ocr-sum",
  "ops-vl-shipping-customs-cn22-ocr": "ops-vl-shipping-customs-cn22-ocr",
  "ops-vl-solar-inverter-screen-ocr": "ops-vl-solar-inverter-screen-ocr",
  "ops-vl-store-receipt-warranty-ocr": "ops-vl-store-receipt-warranty-ocr",
  "ops-vl-syllabus-photo-deadlines": "ops-vl-syllabus-photo-deadlines"
}
REQ_FIELDS = {
  "ops-vl-blood-pressure-log-ocr": [
    "patient_id"
  ],
  "ops-vl-browser-devtools-net-ocr": [
    "session_id"
  ],
  "ops-vl-chart-bar-pie-sum-ocr": [
    "chart_id",
    "slices",
    "legend"
  ],
  "ops-vl-classroom-rubric-ocr-sum": [
    "student_id",
    "rubric",
    "total_score"
  ],
  "ops-vl-coffee-bag-roast-ocr": [
    "roaster",
    "origin",
    "process",
    "roast_date",
    "net_value",
    "net_unit",
    "price_cents"
  ],
  "ops-vl-lab-calibration-cert-ocr": [
    "gauge_serial",
    "cal_date",
    "next_due_date",
    "as_found",
    "as_left",
    "uncertainty"
  ],
  "ops-vl-lease-abstract-ocr-terms": [
    "start_date",
    "end_date",
    "monthly_rent_cents",
    "deposit_cents",
    "pet_fee_cents",
    "parking_fee_cents"
  ],
  "ops-vl-library-spine-isbn-ocr": [
    "title",
    "author",
    "publisher",
    "edition_year",
    "isbn"
  ],
  "ops-vl-medical-eob-ocr-tieout": [
    "claim_id",
    "billed_cents",
    "discount_cents",
    "insurer_paid_cents",
    "patient_resp_cents"
  ],
  "ops-vl-mobile-screen-contrast-qa": [
    "fg_hex",
    "bg_hex"
  ],
  "ops-vl-mortgage-escrow-ocr-audit": [
    "opening_cents",
    "deposits_cents",
    "disbursements_cents",
    "ending_cents"
  ],
  "ops-vl-multimeter-display-ocr": [
    "readout",
    "unit",
    "min",
    "max"
  ],
  "ops-vl-museum-archive-index-ocr": [
    "creator",
    "title",
    "call_number",
    "date",
    "subject"
  ],
  "ops-vl-nutrition-recipe-card-ocr": [
    "ingredients",
    "temp",
    "yield"
  ],
  "ops-vl-oscilloscope-measure-ocr": [
    "timebase",
    "v_per_div",
    "vpp",
    "vrms",
    "period",
    "frequency",
    "duty"
  ],
  "ops-vl-scanned-timesheet-ocr-sum": [
    "rows",
    "weekly_min"
  ],
  "ops-vl-shipping-customs-cn22-ocr": [
    "items",
    "gross_g",
    "declared_c"
  ],
  "ops-vl-solar-inverter-screen-ocr": [
    "ac_w",
    "daily_wh",
    "lifetime_wh",
    "dc_dv",
    "hz_dhz"
  ],
  "ops-vl-store-receipt-warranty-ocr": [
    "store",
    "date",
    "serial",
    "subtotal_c",
    "tax_bp",
    "tax_c",
    "total_c",
    "return_days"
  ],
  "ops-vl-syllabus-photo-deadlines": [
    "categories",
    "events"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-vl-blood-pressure-log-ocr": [
    "patient_id",
    "readings",
    "readings_csv"
  ],
  "ops-vl-browser-devtools-net-ocr": [
    "entries",
    "entries_csv",
    "session_id"
  ],
  "ops-vl-chart-bar-pie-sum-ocr": [
    "chart_id",
    "legend",
    "slices"
  ],
  "ops-vl-classroom-rubric-ocr-sum": [
    "rubric",
    "student_id",
    "total_score"
  ],
  "ops-vl-coffee-bag-roast-ocr": [
    "net_unit",
    "net_value",
    "origin",
    "price_cents",
    "process",
    "roast_date",
    "roaster"
  ],
  "ops-vl-lab-calibration-cert-ocr": [
    "as_found",
    "as_left",
    "cal_date",
    "gauge_serial",
    "next_due_date",
    "uncertainty"
  ],
  "ops-vl-lease-abstract-ocr-terms": [
    "deposit_cents",
    "end_date",
    "monthly_rent_cents",
    "parking_fee_cents",
    "pet_fee_cents",
    "start_date"
  ],
  "ops-vl-library-spine-isbn-ocr": [
    "author",
    "edition_year",
    "isbn",
    "publisher",
    "title"
  ],
  "ops-vl-medical-eob-ocr-tieout": [
    "billed_cents",
    "claim_id",
    "discount_cents",
    "insurer_paid_cents",
    "patient_resp_cents"
  ],
  "ops-vl-mobile-screen-contrast-qa": [
    "bg_hex",
    "fg_hex"
  ],
  "ops-vl-mortgage-escrow-ocr-audit": [
    "deposits_cents",
    "disbursements_cents",
    "ending_cents",
    "opening_cents"
  ],
  "ops-vl-multimeter-display-ocr": [
    "max",
    "min",
    "readout",
    "unit"
  ],
  "ops-vl-museum-archive-index-ocr": [
    "call_number",
    "creator",
    "date",
    "subject",
    "title"
  ],
  "ops-vl-nutrition-recipe-card-ocr": [
    "ingredients",
    "temp",
    "yield"
  ],
  "ops-vl-oscilloscope-measure-ocr": [
    "duty",
    "frequency",
    "period",
    "timebase",
    "v_per_div",
    "vpp",
    "vrms"
  ],
  "ops-vl-scanned-timesheet-ocr-sum": [
    "rows",
    "weekly_min"
  ],
  "ops-vl-shipping-customs-cn22-ocr": [
    "declared_c",
    "gross_g",
    "items"
  ],
  "ops-vl-solar-inverter-screen-ocr": [
    "ac_w",
    "daily_wh",
    "dc_dv",
    "hz_dhz",
    "lifetime_wh"
  ],
  "ops-vl-store-receipt-warranty-ocr": [
    "date",
    "return_days",
    "serial",
    "store",
    "subtotal_c",
    "tax_bp",
    "tax_c",
    "total_c"
  ],
  "ops-vl-syllabus-photo-deadlines": [
    "categories",
    "events"
  ]
}.items()}
CSV_MODES = {
  "ops-vl-blood-pressure-log-ocr": [
    "readings",
    "readings_csv"
  ],
  "ops-vl-browser-devtools-net-ocr": [
    "entries",
    "entries_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_bp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD")
        if "patient_id" not in d or d.get("patient_id") is None:
            return u.need(tid, ["patient_id"])
        pv = d.get("patient_id")
        if not isinstance(pv, str):
            return u.inv(tid, "E_BAD")
        pid = u.str_id(pv, 40)
        if pid is None:
            return u.inv(tid, "E_BAD")
        jv = d.get("readings") if "readings" in d else None
        cv = d.get("readings_csv") if "readings_csv" in d else None
        if jv is None and cv is None:
            return u.need(tid, ["readings", "readings_csv"])
        rows = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "E_BAD")
            tb = u.parse_csv(cv, ("date", "sbp", "dbp", "bpm"), 50)
            if tb is None or not isinstance(tb, list) or len(tb) == 0 or len(tb) > 50:
                return u.inv(tid, "E_BAD")
            for r in tb:
                if not isinstance(r, list) or len(r) != 4 or not isinstance(r[0], str):
                    return u.inv(tid, "E_BAD")
                if u.parse_date(r[0]) is None:
                    return u.inv(tid, "E_BAD")
                a = u.csv_int(r[1], 50, 300)
                b = u.csv_int(r[2], 30, 200)
                c = u.csv_int(r[3], 20, 250)
                if a is None or b is None or c is None:
                    return u.inv(tid, "E_BAD")
                rows.append((r[0], a, b, c))
        else:
            if not isinstance(jv, list) or len(jv) == 0 or len(jv) > 50:
                return u.inv(tid, "E_BAD")
            for it in jv:
                if not isinstance(it, dict):
                    return u.inv(tid, "E_BAD")
                if "date" not in it or "sbp" not in it or "dbp" not in it or "bpm" not in it:
                    return u.inv(tid, "E_BAD")
                dv = it.get("date")
                if not isinstance(dv, str) or u.parse_date(dv) is None:
                    return u.inv(tid, "E_BAD")
                a = u.int_in(it.get("sbp"), 50, 300)
                b = u.int_in(it.get("dbp"), 30, 200)
                c = u.int_in(it.get("bpm"), 20, 250)
                if a is None or b is None or c is None:
                    return u.inv(tid, "E_BAD")
                rows.append((dv, a, b, c))
        prev = None
        for r in rows:
            if not (r[1] > r[2]):
                return u.inv(tid, "E_BAD")
            dt = u.parse_date(r[0])
            if dt is None or (prev is not None and not (dt > prev)):
                return u.inv(tid, "E_BAD")
            prev = dt
        ss = [r[1] for r in rows]
        ds = [r[2] for r in rows]
        bs = [r[3] for r in rows]
        out = ["date,sbp,dbp,bpm"]
        for r in rows:
            out.append(r[0] + "," + str(r[1]) + "," + str(r[2]) + "," + str(r[3]))
        return {"task_id": tid, "status": "valid", "patient_id": pid, "count": len(rows),
                "sbp_min": min(ss), "sbp_max": max(ss), "dbp_min": min(ds), "dbp_max": max(ds),
                "bpm_min": min(bs), "bpm_max": max(bs), "iso_csv": "\n".join(out)}

    def fn_check_net(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD")
        if "session_id" not in d or d.get("session_id") is None:
            return u.need(tid, ["session_id"])
        sv = d.get("session_id")
        if not isinstance(sv, str):
            return u.inv(tid, "E_BAD")
        sid = u.str_id(sv, 40)
        if sid is None:
            return u.inv(tid, "E_BAD")
        jv = d.get("entries") if "entries" in d else None
        cv = d.get("entries_csv") if "entries_csv" in d else None
        if jv is None and cv is None:
            return u.need(tid, ["entries", "entries_csv"])
        rows = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "E_BAD")
            tb = u.parse_csv(cv, ("path", "status", "kb", "ms"), 50)
            if tb is None or not isinstance(tb, list) or len(tb) == 0 or len(tb) > 50:
                return u.inv(tid, "E_BAD")
            for r in tb:
                if not isinstance(r, list) or len(r) != 4 or not isinstance(r[0], str):
                    return u.inv(tid, "E_BAD")
                p = u.str_id(r[0], 80)
                st = u.csv_int(r[1], 100, 599)
                kb = u.csv_int(r[2], 0, 1000000)
                ms = u.csv_int(r[3], 0, 600000)
                if p is None or st is None or kb is None or ms is None:
                    return u.inv(tid, "E_BAD")
                rows.append((p, st, kb, ms))
        else:
            if not isinstance(jv, list) or len(jv) == 0 or len(jv) > 50:
                return u.inv(tid, "E_BAD")
            for it in jv:
                if not isinstance(it, dict):
                    return u.inv(tid, "E_BAD")
                if "path" not in it or "status" not in it or "kb" not in it or "ms" not in it:
                    return u.inv(tid, "E_BAD")
                pv = it.get("path")
                if not isinstance(pv, str):
                    return u.inv(tid, "E_BAD")
                p = u.str_id(pv, 80)
                st = u.int_in(it.get("status"), 100, 599)
                kb = u.int_in(it.get("kb"), 0, 1000000)
                ms = u.int_in(it.get("ms"), 0, 600000)
                if p is None or st is None or kb is None or ms is None:
                    return u.inv(tid, "E_BAD")
                rows.append((p, st, kb, ms))
        tkb = 0
        sp = None
        sm = -1
        for r in rows:
            tkb += r[2]
            if r[3] > sm:
                sm = r[3]
                sp = r[0]
        return {"task_id": tid, "status": "valid", "session_id": sid, "count": len(rows),
                "total_kb": tkb, "total_bytes": tkb * 1024, "slowest_path": sp, "slowest_ms": sm}

    def fn_check_chart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD")
        miss = []
        for k in ("chart_id", "slices", "legend"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        cv = d.get("chart_id")
        if not isinstance(cv, str):
            return u.inv(tid, "E_BAD")
        cid = u.str_id(cv, 40)
        if cid is None:
            return u.inv(tid, "E_BAD")
        slices = d.get("slices")
        legend = d.get("legend")
        if not isinstance(slices, list) or len(slices) == 0 or len(slices) > 50:
            return u.inv(tid, "E_BAD")
        if not isinstance(legend, list) or len(legend) == 0 or len(legend) > 50:
            return u.inv(tid, "E_BAD")
        labels = []
        ps = 0
        ct = 0
        for it in slices:
            if not isinstance(it, dict):
                return u.inv(tid, "E_BAD")
            lv = it.get("label")
            if not isinstance(lv, str):
                return u.inv(tid, "E_BAD")
            lb = u.str_id(lv, 40)
            pc = u.int_in(it.get("pct_tenths"), 0, 1000)
            cn = u.int_in(it.get("count"), 0, 1000000)
            if lb is None or pc is None or cn is None:
                return u.inv(tid, "E_BAD")
            labels.append(lb)
            ps += pc
            ct += cn
        leg = []
        for x in legend:
            if not isinstance(x, str):
                return u.inv(tid, "E_BAD")
            lx = u.str_id(x, 40)
            if lx is None:
                return u.inv(tid, "E_BAD")
            leg.append(lx)
        if len(set(labels)) != len(labels) or len(set(leg)) != len(leg):
            return u.inv(tid, "E_BAD")
        if set(labels) != set(leg) or ps < 995 or ps > 1005:
            return u.inv(tid, "E_BAD")
        return {"task_id": tid, "status": "valid", "chart_id": cid,
                "slice_count": len(slices), "pct_sum_tenths": ps, "count_total": ct}

    def fn_check_rubric(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD")
        miss = []
        for k in ("student_id", "rubric", "total_score"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        sv = d.get("student_id")
        if not isinstance(sv, str):
            return u.inv(tid, "E_BAD")
        sid = u.str_id(sv, 40)
        if sid is None:
            return u.inv(tid, "E_BAD")
        rub = d.get("rubric")
        if not isinstance(rub, list) or len(rub) == 0 or len(rub) > 50:
            return u.inv(tid, "E_BAD")
        ps = 0
        mt = 0
        for it in rub:
            if not isinstance(it, dict):
                return u.inv(tid, "E_BAD")
            cr = it.get("criterion")
            if not isinstance(cr, str) or u.str_id(cr, 40) is None:
                return u.inv(tid, "E_BAD")
            mx = u.int_in(it.get("max_pts"), 0, 1000)
            pt = u.int_in(it.get("pts"), 0, 1000)
            if mx is None or pt is None or pt < 0 or pt > mx:
                return u.inv(tid, "E_BAD")
            ps += pt
            mt += mx
        tot = u.int_in(d.get("total_score"), 0, 50000)
        if tot is None or ps != tot:
            return u.inv(tid, "E_BAD")
        return {"task_id": tid, "status": "valid", "student_id": sid, "criteria_count": len(rub),
                "points_sum": ps, "max_total": mt, "total_score": tot}

    def fn_check_coffee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "E_BAD")
        req_fields = ("roaster", "origin", "process", "roast_date", "net_value", "net_unit", "price_cents")
        lacking = sorted(k for k in req_fields if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        roaster = u.str_id(d["roaster"], 40) if type(d["roaster"]) is str else None
        origin = u.str_id(d["origin"], 40) if type(d["origin"]) is str else None
        proc = u.str_id(d["process"], 40) if type(d["process"]) is str else None
        rdate_raw = d["roast_date"]
        rdate_ok = type(rdate_raw) is str and u.parse_date(rdate_raw) is not None
        net_val = u.int_in(d["net_value"], 1, 100000)
        unit = d["net_unit"]
        price = u.int_in(d["price_cents"], 1, 10000000)
        if (
            roaster is None
            or origin is None
            or proc is None
            or not rdate_ok
            or net_val is None
            or price is None
            or type(unit) is not str
            or unit not in frozenset(("g", "oz"))
        ):
            return u.inv(tid, "E_BAD")
        num_g, den_g = (net_val, 1) if unit == "g" else (net_val * 28349523125, 1000000000)
        return {
            "task_id": tid,
            "status": "valid",
            "roaster": roaster,
            "origin": origin,
            "process": proc,
            "roast_date": rdate_raw,
            "grams_rounded": u.div_he(num_g, den_g),
            "price_per_kg_cents": u.div_he(price * 1000 * den_g, num_g),
        }

    CHECK_FNS = {
        "ops-vl-blood-pressure-log-ocr": fn_check_bp,
        "ops-vl-browser-devtools-net-ocr": fn_check_net,
        "ops-vl-chart-bar-pie-sum-ocr": fn_check_chart,
        "ops-vl-classroom-rubric-ocr-sum": fn_check_rubric,
        "ops-vl-coffee-bag-roast-ocr": fn_check_coffee,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_cal(tid, d, u):
        schema = frozenset(("gauge_serial", "cal_date", "next_due_date", "as_found", "as_left", "uncertainty"))
        if type(d) is not dict or not set(d.keys()).issubset(schema):
            return u.inv(tid, "bad_input")
        lacking = sorted(k for k in schema if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        serial = d["gauge_serial"].strip() if type(d["gauge_serial"]) is str else ""
        unc_s = d["uncertainty"].strip() if type(d["uncertainty"]) is str else ""
        if (
            not (1 <= len(serial) <= 40)
            or not (1 <= len(unc_s) <= 40)
            or not all(32 <= ord(ch) <= 126 for ch in serial)
            or not all(32 <= ord(ch) <= 126 for ch in unc_s)
        ):
            return u.inv(tid, "bad_input")
        cal_dt = u.parse_date(d["cal_date"]) if type(d["cal_date"]) is str else None
        due_dt = u.parse_date(d["next_due_date"]) if type(d["next_due_date"]) is str else None
        as_f, as_l = d["as_found"], d["as_left"]
        if (
            cal_dt is None
            or due_dt is None
            or due_dt <= cal_dt
            or type(as_f) is not str
            or type(as_l) is not str
            or as_f not in frozenset(("PASS", "FAIL"))
            or as_l not in frozenset(("PASS", "FAIL"))
        ):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "gauge_serial": serial,
            "cal_date": cal_dt.isoformat(),
            "next_due_date": due_dt.isoformat(),
            "as_found": as_f,
            "as_left": as_l,
            "uncertainty": unc_s,
        }

    def fn_check_lease(tid, d, u):
        schema = frozenset(("start_date", "end_date", "monthly_rent_cents", "deposit_cents", "pet_fee_cents", "parking_fee_cents"))
        if type(d) is not dict or not set(d.keys()).issubset(schema):
            return u.inv(tid, "bad_input")
        lacking = sorted(k for k in schema if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        st_dt = u.parse_date(d["start_date"]) if type(d["start_date"]) is str else None
        en_dt = u.parse_date(d["end_date"]) if type(d["end_date"]) is str else None
        if st_dt is None or en_dt is None or en_dt <= st_dt:
            return u.inv(tid, "bad_input")
        rent = u.int_in(d["monthly_rent_cents"], 1, 10 ** 9)
        deposit = u.int_in(d["deposit_cents"], 0, 10 ** 9)
        pet_fee = u.int_in(d["pet_fee_cents"], 0, 10 ** 9)
        park_fee = u.int_in(d["parking_fee_cents"], 0, 10 ** 9)
        if any(v is None for v in (rent, deposit, pet_fee, park_fee)):
            return u.inv(tid, "bad_input")
        base_m = (en_dt.year - st_dt.year) * 12 + (en_dt.month - st_dt.month)
        if base_m <= 0 or deposit > 2 * rent:
            return u.inv(tid, "bad_input")
        term_m = base_m + int(en_dt.day > st_dt.day)
        return {
            "task_id": tid,
            "status": "valid",
            "start_date": st_dt.isoformat(),
            "end_date": en_dt.isoformat(),
            "monthly_rent_cents": rent,
            "deposit_cents": deposit,
            "pet_fee_cents": pet_fee,
            "parking_fee_cents": park_fee,
            "lease_months": term_m,
            "total_rent_cents": rent * term_m,
            "deposit_ok": True,
        }

    def fn_check_isbn(tid, d, u):
        schema = frozenset(("title", "author", "publisher", "edition_year", "isbn"))
        if type(d) is not dict or not set(d.keys()).issubset(schema):
            return u.inv(tid, "bad_input")
        lacking = sorted(k for k in schema if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        clean_fields = {}
        for k, max_len in (("title", 120), ("author", 80), ("publisher", 80)):
            val = d[k]
            if type(val) is not str:
                return u.inv(tid, "bad_input")
            stripped = val.strip()
            if not (1 <= len(stripped) <= max_len) or not all(32 <= ord(c) <= 126 for c in stripped):
                return u.inv(tid, "bad_input")
            clean_fields[k] = stripped
        ed_year = u.int_in(d["edition_year"], 1450, 2099)
        raw_isbn = d["isbn"]
        if ed_year is None or type(raw_isbn) is not str:
            return u.inv(tid, "bad_input")
        buf = []
        for ch in raw_isbn:
            if ch == "-" or ch == " ":
                continue
            if ch.isascii() and ch.isdigit():
                buf.append(ch)
            elif ch == "X" or ch == "x":
                buf.append("X")
            else:
                return u.inv(tid, "bad_input")
        norm = "".join(buf)
        if len(norm) == 10:
            if not norm[:9].isdigit() or (norm[9] != "X" and not norm[9].isdigit()):
                return u.inv(tid, "bad_input")
            chk_sum = sum((10 - idx) * (10 if ch == "X" else int(ch)) for idx, ch in enumerate(norm))
            if chk_sum % 11 != 0:
                return u.inv(tid, "bad_input")
            fmt = "isbn10"
        elif len(norm) == 13:
            if not norm.isdigit():
                return u.inv(tid, "bad_input")
            chk_sum = sum((3 if (idx & 1) else 1) * int(ch) for idx, ch in enumerate(norm))
            if chk_sum % 10 != 0:
                return u.inv(tid, "bad_input")
            fmt = "isbn13"
        else:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "title": clean_fields["title"],
            "author": clean_fields["author"],
            "publisher": clean_fields["publisher"],
            "edition_year": ed_year,
            "isbn": norm,
            "isbn_kind": fmt,
        }

    def fn_check_eob(tid, d, u):
        schema = frozenset(("claim_id", "billed_cents", "discount_cents", "insurer_paid_cents", "patient_resp_cents"))
        if type(d) is not dict or not set(d.keys()).issubset(schema):
            return u.inv(tid, "bad_input")
        lacking = sorted(k for k in schema if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        claim = d["claim_id"].strip() if type(d["claim_id"]) is str else ""
        if not (1 <= len(claim) <= 40) or not all(32 <= ord(c) <= 126 for c in claim):
            return u.inv(tid, "bad_input")
        billed = u.int_in(d["billed_cents"], 0, 10 ** 9)
        discount = u.int_in(d["discount_cents"], 0, 10 ** 9)
        ins_paid = u.int_in(d["insurer_paid_cents"], 0, 10 ** 9)
        pat_resp = u.int_in(d["patient_resp_cents"], 0, 10 ** 9)
        if any(v is None for v in (billed, discount, ins_paid, pat_resp)):
            return u.inv(tid, "bad_input")
        if discount + ins_paid + pat_resp != billed:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "claim_id": claim,
            "billed_cents": billed,
            "discount_cents": discount,
            "insurer_paid_cents": ins_paid,
            "patient_resp_cents": pat_resp,
        }

    def fn_check_contrast(tid, d, u):
        schema = frozenset(("fg_hex", "bg_hex"))
        if type(d) is not dict or not set(d.keys()).issubset(schema):
            return u.inv(tid, "bad_input")
        lacking = sorted(k for k in schema if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        scale = 10 ** 9
        hex_digits = frozenset("0123456789abcdefABCDEF")

        def parse_color(val):
            if type(val) is not str:
                return None
            raw_c = val.strip()
            body = raw_c[1:] if raw_c.startswith("#") else raw_c
            if len(body) != 6 or not all(ch in hex_digits for ch in body):
                return None
            return "#" + body.upper()

        fg_col = parse_color(d["fg_hex"])
        bg_col = parse_color(d["bg_hex"])
        if fg_col is None or bg_col is None:
            return u.inv(tid, "bad_input")

        def fifth_root_floor(val):
            left, right = 0, scale + 1
            while left + 1 < right:
                m = (left + right) >> 1
                if m * m * m * m * m <= val:
                    left = m
                else:
                    right = m
            return left

        def channel_lin(byte_v):
            if byte_v <= 10:
                return (byte_v * 100 * scale) // (255 * 1292)
            num_v = 1000 * byte_v + 14025
            den_v = 269025
            return fifth_root_floor((scale ** 5) * (num_v ** 12) // (den_v ** 12))

        def rel_lum(col):
            rgb = int(col[1:], 16)
            rv, gv, bv = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
            return 2126 * channel_lin(rv) + 7152 * channel_lin(gv) + 722 * channel_lin(bv)

        lum_fg, lum_bg = rel_lum(fg_col), rel_lum(bg_col)
        bright, dark = (lum_fg, lum_bg) if lum_fg >= lum_bg else (lum_bg, lum_fg)
        pad = 500 * scale
        aa_ok = 2 * (bright + pad) >= 9 * (dark + pad)
        ratio_x100 = u.div_he(100 * (bright + pad), dark + pad)
        return {
            "task_id": tid,
            "status": "valid",
            "fg_hex": fg_col,
            "bg_hex": bg_col,
            "contrast_ratio_x100": ratio_x100,
            "passes_aa_text": aa_ok,
            "defect": not aa_ok,
        }

    CHECK_FNS = {
        "ops-vl-lab-calibration-cert-ocr": fn_check_cal,
        "ops-vl-lease-abstract-ocr-terms": fn_check_lease,
        "ops-vl-library-spine-isbn-ocr": fn_check_isbn,
        "ops-vl-medical-eob-ocr-tieout": fn_check_eob,
        "ops-vl-mobile-screen-contrast-qa": fn_check_contrast,
    }
    return CHECK_FNS


def _init_b2():
    import math

    def fn_check_escrow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        allowed = {"opening_cents", "deposits_cents", "disbursements_cents", "ending_cents"}
        req = ("opening_cents", "deposits_cents", "disbursements_cents", "ending_cents")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in req:
            v = d[k]
            if type(v) is not int:
                return u.inv(tid, "bad_field")
            x = u.int_in(v, 0, 10 ** 12)
            if x is None:
                return u.inv(tid, "bad_field")
            vals[k] = x
        end = vals["opening_cents"] + vals["deposits_cents"] - vals["disbursements_cents"]
        diff = vals["ending_cents"] - end
        return {"task_id": tid, "status": "valid", "computed_ending_cents": end, "delta_cents": diff, "reconciled": diff == 0}

    def fn_check_meter(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        allowed = {"readout", "unit", "min", "max"}
        req = ("readout", "unit", "min", "max")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        def pd(s):
            if type(s) is not str:
                return None
            s = s.strip()
            if len(s) == 0 or len(s) > 24:
                return None
            neg = False
            if s[0] == "-":
                neg = True
                s = s[1:]
            if len(s) == 0:
                return None
            parts = s.split(".")
            if len(parts) > 2:
                return None
            whole = parts[0]
            frac = parts[1] if len(parts) == 2 else ""
            if whole == "" and frac == "":
                return None
            if whole == "":
                whole = "0"
            if not all("0" <= c <= "9" for c in whole):
                return None
            if frac != "" and not all("0" <= c <= "9" for c in frac):
                return None
            if len(frac) > 6 or len(whole) > 12:
                return None
            n = int(whole) * 10 ** 6
            if frac:
                n += int(frac.ljust(6, "0"))
            return -n if neg else n
        unit = d["unit"]
        if type(unit) is not str or unit not in {"V", "mV", "A", "mA", "Ohm", "kOhm"}:
            return u.inv(tid, "bad_field")
        rv = pd(d["readout"])
        low = pd(d["min"])
        high = pd(d["max"])
        if rv is None or low is None or high is None or low > high:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "value_micro": rv, "unit": unit, "passed": low <= rv <= high}

    def fn_check_archive(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        allowed = {"creator", "title", "call_number", "date", "subject"}
        req = ("creator", "title", "call_number", "date", "subject")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in req:
            v = d[k]
            if type(v) is not str:
                return u.inv(tid, "bad_field")
            s = u.str_id(v, 120)
            if s is None:
                return u.inv(tid, "bad_field")
            vals[k] = s
        if not vals["call_number"].strip():
            return u.inv(tid, "bad_field")
        dt = vals["date"]
        norm = None
        if len(dt) == 4 and all("0" <= c <= "9" for c in dt):
            if u.int_in(int(dt), 1000, 2100) is not None:
                norm = dt
        elif dt.startswith("circa "):
            ys = dt[6:].strip()
            if len(ys) == 4 and all("0" <= c <= "9" for c in ys):
                if u.int_in(int(ys), 1000, 2100) is not None:
                    norm = "circa " + ys
        if norm is None:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "dc:creator": vals["creator"], "dc:title": vals["title"], "dc:identifier": vals["call_number"], "dc:date": norm, "dc:subject": vals["subject"]}

    def fn_check_recipe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        allowed = {"ingredients", "temp", "yield"}
        req = ("ingredients", "temp", "yield")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        units = {"cup": "cup", "cups": "cup", "tbsp": "tbsp", "tsp": "tsp", "oz": "oz", "g": "g", "kg": "kg", "ml": "ml", "l": "l", "piece": "piece", "pieces": "piece"}
        ing = d["ingredients"]
        if not isinstance(ing, list) or len(ing) == 0 or len(ing) > 20:
            return u.inv(tid, "bad_field")
        outi = []
        for it in ing:
            if not isinstance(it, dict) or set(it.keys()) != {"qty", "unit"}:
                return u.inv(tid, "bad_field")
            q = it["qty"]
            un = it["unit"]
            if type(q) is not str or type(un) is not str:
                return u.inv(tid, "bad_field")
            qs = q.strip()
            if not qs or len(qs) > 24:
                return u.inv(tid, "bad_field")
            num = None
            den = None
            if " " in qs:
                p = qs.split(" ")
                if len(p) != 2 or "/" not in p[1]:
                    return u.inv(tid, "bad_field")
                w, fr = p
                ab = fr.split("/")
                if not (w.isascii() and w.isdigit()) or len(ab) != 2:
                    return u.inv(tid, "bad_field")
                if not (ab[0].isascii() and ab[0].isdigit() and ab[1].isascii() and ab[1].isdigit()):
                    return u.inv(tid, "bad_field")
                a = int(ab[0])
                b = int(ab[1])
                if b == 0:
                    return u.inv(tid, "bad_field")
                num = int(w) * b + a
                den = b
            elif "/" in qs:
                ab = qs.split("/")
                if len(ab) != 2 or not (ab[0].isascii() and ab[0].isdigit() and ab[1].isascii() and ab[1].isdigit()):
                    return u.inv(tid, "bad_field")
                a = int(ab[0])
                b = int(ab[1])
                if b == 0:
                    return u.inv(tid, "bad_field")
                num = a
                den = b
            else:
                if not (qs.isascii() and qs.isdigit()):
                    return u.inv(tid, "bad_field")
                num = int(qs)
                den = 1
            if num <= 0 or den <= 0:
                return u.inv(tid, "bad_field")
            g = math.gcd(num, den)
            num = num // g
            den = den // g
            if num > 10 ** 6 or den > 10 ** 6:
                return u.inv(tid, "bad_field")
            nu = units.get(un.strip().lower())
            if nu is None:
                return u.inv(tid, "bad_field")
            outi.append({"qty_num": num, "qty_den": den, "unit": nu})
        ts = d["temp"]
        if type(ts) is not str:
            return u.inv(tid, "bad_field")
        t = ts.strip().upper()
        if len(t) < 2 or t[-1] not in ("F", "C"):
            return u.inv(tid, "bad_field")
        tv = t[:-1].strip()
        if len(tv) > 10 or not (tv.isascii() and tv.isdigit()):
            return u.inv(tid, "bad_field")
        val = u.int_in(int(tv), 0, 2000)
        if val is None:
            return u.inv(tid, "bad_field")
        if t[-1] == "F":
            if val < 100 or val > 550:
                return u.inv(tid, "bad_field")
        else:
            if val < 40 or val > 290:
                return u.inv(tid, "bad_field")
        y = d["yield"]
        if type(y) is not int:
            return u.inv(tid, "bad_field")
        yv = u.int_in(y, 1, 100)
        if yv is None:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "ingredients": outi, "temp_value": val, "temp_unit": t[-1], "yield_count": yv}

    def fn_check_scope(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        allowed = {"timebase", "v_per_div", "vpp", "vrms", "period", "frequency", "duty"}
        req = ("timebase", "v_per_div", "vpp", "vrms", "period", "frequency", "duty")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        def pd(s):
            if type(s) is not str:
                return None
            s = s.strip()
            if len(s) == 0 or len(s) > 24:
                return None
            neg = False
            if s[0] == "-":
                neg = True
                s = s[1:]
            if len(s) == 0:
                return None
            parts = s.split(".")
            if len(parts) > 2:
                return None
            whole = parts[0]
            frac = parts[1] if len(parts) == 2 else ""
            if whole == "" and frac == "":
                return None
            if whole == "":
                whole = "0"
            if not all("0" <= c <= "9" for c in whole):
                return None
            if frac != "" and not all("0" <= c <= "9" for c in frac):
                return None
            if len(frac) > 6 or len(whole) > 12:
                return None
            n = int(whole) * 10 ** 6
            if frac:
                n += int(frac.ljust(6, "0"))
            return -n if neg else n
        def pu(s, scales):
            if type(s) is not str:
                return None
            s = s.strip()
            i = len(s)
            while i > 0 and (("A" <= s[i - 1] <= "Z") or ("a" <= s[i - 1] <= "z")):
                i -= 1
            sc = scales.get(s[i:])
            if sc is None:
                return None
            n = pd(s[:i])
            if n is None:
                return None
            return n * sc
        t_sc = {"s": 10 ** 6, "ms": 10 ** 3, "us": 1}
        f_sc = {"Hz": 1, "kHz": 10 ** 3, "MHz": 10 ** 6}
        tb = pu(d["timebase"], t_sc)
        per = pu(d["period"], t_sc)
        frq = pu(d["frequency"], f_sc)
        vpd = pd(d["v_per_div"])
        vpp = pd(d["vpp"])
        vrms = pd(d["vrms"])
        duty = pd(d["duty"])
        if None in (tb, per, frq, vpd, vpp, vrms, duty):
            return u.inv(tid, "bad_field")
        if tb <= 0 or per <= 0 or frq <= 0 or vpd <= 0 or vpp < 0 or vrms < 0:
            return u.inv(tid, "bad_field")
        prod = per * frq
        rok = abs(prod - 10 ** 18) <= 10 ** 16
        dok = 0 <= duty <= 100 * 10 ** 6
        return {"task_id": tid, "status": "valid", "reciprocal_ok": rok, "duty_ok": dok, "consistent": rok and dok}

    CHECK_FNS = {
        "ops-vl-mortgage-escrow-ocr-audit": fn_check_escrow,
        "ops-vl-multimeter-display-ocr": fn_check_meter,
        "ops-vl-museum-archive-index-ocr": fn_check_archive,
        "ops-vl-nutrition-recipe-card-ocr": fn_check_recipe,
        "ops-vl-oscilloscope-measure-ocr": fn_check_scope,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_timesheet(tid, d, u):
        req = ("rows", "weekly_min")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(k not in {"rows", "weekly_min"} for k in d):
            return u.inv(tid, "invalid_input")
        rows = d["rows"]
        wm = u.int_in(d["weekly_min"], 0, 100000)
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 31 or wm is None:
            return u.inv(tid, "invalid_input")
        verified, total = [], 0
        for r in rows:
            if not isinstance(r, dict) or len(r) != 3 or not all(k in r for k in ("in", "out", "min")):
                return u.inv(tid, "invalid_input")
            vals = []
            for key in ("in", "out"):
                s = r[key]
                if not isinstance(s, str) or len(s) != 5 or s[2] != ":":
                    return u.inv(tid, "invalid_input")
                if any(ch not in "0123456789" for ch in (s[0], s[1], s[3], s[4])):
                    return u.inv(tid, "invalid_input")
                hh, mm = int(s[0:2]), int(s[3:5])
                if hh > 23 or mm > 59:
                    return u.inv(tid, "invalid_input")
                vals.append(hh * 60 + mm)
            m = u.int_in(r["min"], 0, 1440)
            if m is None:
                return u.inv(tid, "invalid_input")
            elapsed = (vals[1] - vals[0]) % 1440
            if elapsed == 0 or elapsed != m:
                return u.inv(tid, "invalid_input")
            total += elapsed
            verified.append({"in": r["in"], "out": r["out"], "min": m})
        if total != wm:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "rows": verified, "total_min": total, "total_hours": "%02d:%02d" % (total // 60, total % 60)}

    def fn_check_cn22(tid, d, u):
        req = ("items", "gross_g", "declared_c")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(k not in {"items", "gross_g", "declared_c"} for k in d):
            return u.inv(tid, "invalid_input")
        items = d["items"]
        gg = u.int_in(d["gross_g"], 0, 10000000)
        dc = u.int_in(d["declared_c"], 0, 100000000)
        if not isinstance(items, list) or len(items) == 0 or len(items) > 50 or gg is None or dc is None:
            return u.inv(tid, "invalid_input")
        net_total, value_total = 0, 0
        for it in items:
            if not isinstance(it, dict) or len(it) != 3 or not all(k in it for k in ("hs", "net_g", "value_c")):
                return u.inv(tid, "invalid_input")
            hs = it["hs"]
            if not isinstance(hs, str) or len(hs) != 6:
                return u.inv(tid, "invalid_input")
            for ch in hs:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            ng = u.int_in(it["net_g"], 0, 10000000)
            vc = u.int_in(it["value_c"], 0, 100000000)
            if ng is None or vc is None:
                return u.inv(tid, "invalid_input")
            net_total += ng
            value_total += vc
        if net_total > gg or value_total != dc:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "item_count": len(items), "net_total_g": net_total, "value_total_c": value_total, "gross_g": gg, "declared_c": dc}

    def fn_check_solar(tid, d, u):
        req = ("ac_w", "daily_wh", "lifetime_wh", "dc_dv", "hz_dhz")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(k not in {"ac_w", "daily_wh", "lifetime_wh", "dc_dv", "hz_dhz"} for k in d):
            return u.inv(tid, "invalid_input")
        vals = {}
        bounds = {"ac_w": (0, 1000000), "daily_wh": (0, 100000000), "lifetime_wh": (0, 100000000000), "dc_dv": (0, 100000), "hz_dhz": (0, 10000)}
        for k in req:
            v = u.int_in(d[k], bounds[k][0], bounds[k][1])
            if v is None:
                return u.inv(tid, "invalid_input")
            vals[k] = v
        hz = vals["hz_dhz"]
        if 495 <= hz <= 505:
            cls = "50hz"
        elif 595 <= hz <= 605:
            cls = "60hz"
        else:
            return u.inv(tid, "invalid_input")
        if vals["lifetime_wh"] < vals["daily_wh"]:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "ac_w": vals["ac_w"], "daily_wh": vals["daily_wh"], "lifetime_wh": vals["lifetime_wh"], "dc_dv": vals["dc_dv"], "hz_dhz": hz, "hz_class": cls}

    def fn_check_receipt(tid, d, u):
        req = ("store", "date", "serial", "subtotal_c", "tax_bp", "tax_c", "total_c", "return_days")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(k not in set(req) for k in d):
            return u.inv(tid, "invalid_input")
        store = u.str_id(d["store"], 80)
        serial = u.str_id(d["serial"], 80)
        dt = u.parse_date(d["date"])
        sub = u.int_in(d["subtotal_c"], 0, 100000000)
        bp = u.int_in(d["tax_bp"], 0, 10000)
        tax = u.int_in(d["tax_c"], 0, 100000000)
        tot = u.int_in(d["total_c"], 0, 200000000)
        rd = u.int_in(d["return_days"], 0, 365)
        if store is None or serial is None or dt is None or sub is None or bp is None or tax is None or tot is None or rd is None:
            return u.inv(tid, "invalid_input")
        if u.div_he(sub * bp, 10000) != tax:
            return u.inv(tid, "invalid_input")
        if sub + tax != tot:
            return u.inv(tid, "invalid_input")
        import datetime as _dt2
        end = dt + _dt2.timedelta(days=rd)
        return {"task_id": tid, "status": "valid", "store": store, "date": d["date"], "serial": serial, "subtotal_c": sub, "tax_bp": bp, "tax_c": tax, "total_c": tot, "return_days": rd, "return_date": end.isoformat()}

    def fn_check_syllabus(tid, d, u):
        req = ("categories", "events")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(k not in {"categories", "events"} for k in d):
            return u.inv(tid, "invalid_input")
        cats, evs = d["categories"], d["events"]
        if not isinstance(cats, list) or len(cats) == 0 or len(cats) > 30:
            return u.inv(tid, "invalid_input")
        if not isinstance(evs, list) or len(evs) == 0 or len(evs) > 50:
            return u.inv(tid, "invalid_input")
        wsum = 0
        for c in cats:
            if not isinstance(c, dict) or len(c) != 2 or not all(k in c for k in ("name", "weight")):
                return u.inv(tid, "invalid_input")
            nm = u.str_id(c["name"], 80)
            w = u.int_in(c["weight"], 0, 100)
            if nm is None or w is None:
                return u.inv(tid, "invalid_input")
            wsum += w
        if wsum != 100:
            return u.inv(tid, "invalid_input")
        out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz-factory//syllabus//EN"]
        for idx, ev in enumerate(evs):
            if not isinstance(ev, dict) or len(ev) != 2 or "title" not in ev or "date" not in ev:
                return u.inv(tid, "invalid_input")
            ttl = u.str_id(ev["title"], 80)
            day = u.parse_date(ev["date"])
            if ttl is None or day is None or "\r" in ttl or "\n" in ttl:
                return u.inv(tid, "invalid_input")
            safe = ttl.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            d8 = "%04d%02d%02d" % (day.year, day.month, day.day)
            out.append("BEGIN:VEVENT")
            out.append("UID:%d-%s@syllabus" % (idx + 1, d8))
            out.append("DTSTART;VALUE=DATE:" + d8)
            out.append("SUMMARY:" + safe)
            out.append("END:VEVENT")
        out.append("END:VCALENDAR")
        return {"task_id": tid, "status": "valid", "weight_total": wsum, "event_count": len(evs), "ics": "\r\n".join(out) + "\r\n"}

    CHECK_FNS = {
        "ops-vl-scanned-timesheet-ocr-sum": fn_check_timesheet,
        "ops-vl-shipping-customs-cn22-ocr": fn_check_cn22,
        "ops-vl-solar-inverter-screen-ocr": fn_check_solar,
        "ops-vl-store-receipt-warranty-ocr": fn_check_receipt,
        "ops-vl-syllabus-photo-deadlines": fn_check_syllabus,
    }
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
