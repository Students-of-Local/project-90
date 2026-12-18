#!/usr/bin/env python3
"""Deterministic renderer for ops-post-ocr-structured-audit (text-only post-OCR structured audit)."""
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
    def fn_render_bp(tid, d, u):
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
        hj = ("readings" in d) and (d.get("readings") is not None)
        hc = ("readings_csv" in d) and (d.get("readings_csv") is not None)
        if not hj and not hc:
            return u.need(tid, ["readings", "readings_csv"])
        rows = []
        if hc:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "E_BAD")
            tb = u.parse_csv(raw, ("date", "sbp", "dbp", "bpm"), 50)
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
            src = d.get("readings")
            if not isinstance(src, list) or len(src) == 0 or len(src) > 50:
                return u.inv(tid, "E_BAD")
            for it in src:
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
        parts = ["date,sbp,dbp,bpm"]
        for r in rows:
            parts.append(r[0] + "," + str(r[1]) + "," + str(r[2]) + "," + str(r[3]))
        return {"task_id": tid, "status": "valid", "patient_id": pid, "count": len(rows),
                "sbp_min": min(ss), "sbp_max": max(ss), "dbp_min": min(ds), "dbp_max": max(ds),
                "bpm_min": min(bs), "bpm_max": max(bs), "iso_csv": "\n".join(parts)}

    def fn_render_net(tid, d, u):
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
        hj = ("entries" in d) and (d.get("entries") is not None)
        hc = ("entries_csv" in d) and (d.get("entries_csv") is not None)
        if not hj and not hc:
            return u.need(tid, ["entries", "entries_csv"])
        rows = []
        if hc:
            raw = d.get("entries_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "E_BAD")
            tb = u.parse_csv(raw, ("path", "status", "kb", "ms"), 50)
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
            src = d.get("entries")
            if not isinstance(src, list) or len(src) == 0 or len(src) > 50:
                return u.inv(tid, "E_BAD")
            for it in src:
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

    def fn_render_chart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD")
        miss = []
        if "chart_id" not in d or d.get("chart_id") is None:
            miss.append("chart_id")
        if "slices" not in d or d.get("slices") is None:
            miss.append("slices")
        if "legend" not in d or d.get("legend") is None:
            miss.append("legend")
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

    def fn_render_rubric(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD")
        miss = []
        if "student_id" not in d or d.get("student_id") is None:
            miss.append("student_id")
        if "rubric" not in d or d.get("rubric") is None:
            miss.append("rubric")
        if "total_score" not in d or d.get("total_score") is None:
            miss.append("total_score")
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

    def fn_render_coffee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD")
        keys = ("roaster", "origin", "process", "roast_date", "net_value", "net_unit", "price_cents")
        miss = []
        for k in keys:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        vals = []
        for k in ("roaster", "origin", "process"):
            x = d.get(k)
            if not isinstance(x, str):
                return u.inv(tid, "E_BAD")
            xv = u.str_id(x, 40)
            if xv is None:
                return u.inv(tid, "E_BAD")
            vals.append(xv)
        dv = d.get("roast_date")
        if not isinstance(dv, str) or u.parse_date(dv) is None:
            return u.inv(tid, "E_BAD")
        nv = u.int_in(d.get("net_value"), 1, 100000)
        uv = d.get("net_unit")
        pc = u.int_in(d.get("price_cents"), 1, 10000000)
        if nv is None or pc is None or not isinstance(uv, str) or uv not in ("g", "oz"):
            return u.inv(tid, "E_BAD")
        if uv == "g":
            gn = nv
            gd = 1
        else:
            gn = nv * 28349523125
            gd = 1000000000
        gr = u.div_he(gn, gd)
        ppk = u.div_he(pc * 1000 * gd, gn)
        return {"task_id": tid, "status": "valid", "roaster": vals[0], "origin": vals[1],
                "process": vals[2], "roast_date": dv, "grams_rounded": gr, "price_per_kg_cents": ppk}

    RENDER_FNS = {
        "ops-vl-blood-pressure-log-ocr": fn_render_bp,
        "ops-vl-browser-devtools-net-ocr": fn_render_net,
        "ops-vl-chart-bar-pie-sum-ocr": fn_render_chart,
        "ops-vl-classroom-rubric-ocr-sum": fn_render_rubric,
        "ops-vl-coffee-bag-roast-ocr": fn_render_coffee,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_cal(tid, d, u):
        req = ("gauge_serial", "cal_date", "next_due_date", "as_found", "as_left", "uncertainty")
        if not isinstance(d, dict) or any(k not in req for k in d):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        gs = d["gauge_serial"]
        if not isinstance(gs, str):
            return u.inv(tid, "bad_input")
        gs = gs.strip()
        if not gs or len(gs) > 40 or any(ord(c) < 32 or ord(c) > 126 for c in gs):
            return u.inv(tid, "bad_input")
        cv, nv = d["cal_date"], d["next_due_date"]
        if not isinstance(cv, str) or not isinstance(nv, str):
            return u.inv(tid, "bad_input")
        cd, nd = u.parse_date(cv), u.parse_date(nv)
        if cd is None or nd is None or nd <= cd:
            return u.inv(tid, "bad_input")
        af, al = d["as_found"], d["as_left"]
        if not isinstance(af, str) or not isinstance(al, str) or af not in ("PASS", "FAIL") or al not in ("PASS", "FAIL"):
            return u.inv(tid, "bad_input")
        unc = d["uncertainty"]
        if not isinstance(unc, str):
            return u.inv(tid, "bad_input")
        unc = unc.strip()
        if not unc or len(unc) > 40 or any(ord(c) < 32 or ord(c) > 126 for c in unc):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "gauge_serial": gs, "cal_date": cd.isoformat(), "next_due_date": nd.isoformat(), "as_found": af, "as_left": al, "uncertainty": unc}

    def fn_render_lease(tid, d, u):
        req = ("start_date", "end_date", "monthly_rent_cents", "deposit_cents", "pet_fee_cents", "parking_fee_cents")
        if not isinstance(d, dict) or any(k not in req for k in d):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        sv, ev = d["start_date"], d["end_date"]
        if not isinstance(sv, str) or not isinstance(ev, str):
            return u.inv(tid, "bad_input")
        sd, ed = u.parse_date(sv), u.parse_date(ev)
        if sd is None or ed is None or ed <= sd:
            return u.inv(tid, "bad_input")
        monthly = u.int_in(d["monthly_rent_cents"], 0, 10 ** 9)
        dep = u.int_in(d["deposit_cents"], 0, 10 ** 9)
        pet = u.int_in(d["pet_fee_cents"], 0, 10 ** 9)
        park = u.int_in(d["parking_fee_cents"], 0, 10 ** 9)
        if monthly is None or dep is None or pet is None or park is None or monthly <= 0:
            return u.inv(tid, "bad_input")
        diff = (ed.year - sd.year) * 12 + (ed.month - sd.month)
        if diff <= 0:
            return u.inv(tid, "bad_input")
        months = diff + (1 if ed.day > sd.day else 0)
        if dep > monthly * 2:
            return u.inv(tid, "bad_input")
        total = monthly * months
        return {"task_id": tid, "status": "valid", "start_date": sd.isoformat(), "end_date": ed.isoformat(), "monthly_rent_cents": monthly, "deposit_cents": dep, "pet_fee_cents": pet, "parking_fee_cents": park, "lease_months": months, "total_rent_cents": total, "deposit_ok": True}

    def fn_render_isbn(tid, d, u):
        req = ("title", "author", "publisher", "edition_year", "isbn")
        if not isinstance(d, dict) or any(k not in req for k in d):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        def txt(v, cap):
            if not isinstance(v, str):
                return None
            s = v.strip()
            if not s or len(s) > cap or any(ord(c) < 32 or ord(c) > 126 for c in s):
                return None
            return s
        title = txt(d["title"], 120)
        author = txt(d["author"], 80)
        pub = txt(d["publisher"], 80)
        year = u.int_in(d["edition_year"], 1450, 2099)
        if title is None or author is None or pub is None or year is None:
            return u.inv(tid, "bad_input")
        raw = d["isbn"]
        if not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        clean = []
        for ch in raw:
            if ch in "- ":
                continue
            if "0" <= ch <= "9":
                clean.append(ch)
            elif ch in "Xx":
                clean.append("X")
            else:
                return u.inv(tid, "bad_input")
        s = "".join(clean)
        if len(s) == 10:
            if any(not ("0" <= c <= "9") for c in s[:9]) or not (("0" <= s[9] <= "9") or s[9] == "X"):
                return u.inv(tid, "bad_input")
            tot = 0
            for i, c in enumerate(s):
                tot += (10 - i) * (10 if c == "X" else ord(c) - 48)
            if tot % 11 != 0:
                return u.inv(tid, "bad_input")
            kind = "isbn10"
        elif len(s) == 13:
            if any(not ("0" <= c <= "9") for c in s):
                return u.inv(tid, "bad_input")
            tot = 0
            for i, c in enumerate(s):
                tot += (1 if i % 2 == 0 else 3) * (ord(c) - 48)
            if tot % 10 != 0:
                return u.inv(tid, "bad_input")
            kind = "isbn13"
        else:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "title": title, "author": author, "publisher": pub, "edition_year": year, "isbn": s, "isbn_kind": kind}

    def fn_render_eob(tid, d, u):
        req = ("claim_id", "billed_cents", "discount_cents", "insurer_paid_cents", "patient_resp_cents")
        if not isinstance(d, dict) or any(k not in req for k in d):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        cid = d["claim_id"]
        if not isinstance(cid, str):
            return u.inv(tid, "bad_input")
        cid = cid.strip()
        if not cid or len(cid) > 40 or any(ord(c) < 32 or ord(c) > 126 for c in cid):
            return u.inv(tid, "bad_input")
        billed = u.int_in(d["billed_cents"], 0, 10 ** 9)
        disc = u.int_in(d["discount_cents"], 0, 10 ** 9)
        paid = u.int_in(d["insurer_paid_cents"], 0, 10 ** 9)
        resp = u.int_in(d["patient_resp_cents"], 0, 10 ** 9)
        if billed is None or disc is None or paid is None or resp is None:
            return u.inv(tid, "bad_input")
        if billed - disc - paid != resp:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "claim_id": cid, "billed_cents": billed, "discount_cents": disc, "insurer_paid_cents": paid, "patient_resp_cents": resp}

    def fn_render_contrast(tid, d, u):
        req = ("fg_hex", "bg_hex")
        if not isinstance(d, dict) or any(k not in req for k in d):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        S = 10 ** 9
        def hx(v):
            if not isinstance(v, str):
                return None
            s = v.strip()
            h = s[1:] if s.startswith("#") else s
            if len(h) != 6 or any(c not in "0123456789abcdefABCDEF" for c in h):
                return None
            return "#" + h.upper()
        fh, bh = hx(d["fg_hex"]), hx(d["bg_hex"])
        if fh is None or bh is None:
            return u.inv(tid, "bad_input")
        def r5(n):
            lo, hi = 0, S + 1
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if mid ** 5 <= n:
                    lo = mid
                else:
                    hi = mid
            return lo
        def lin(v):
            if v <= 10:
                return (v * 100 * S) // (255 * 1292)
            num = 1000 * v + 14025
            den = 269025
            return r5((S ** 5) * (num ** 12) // (den ** 12))
        def lum(h):
            r, g, b = int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
            return 2126 * lin(r) + 7152 * lin(g) + 722 * lin(b)
        lf, lb = lum(fh), lum(bh)
        hi, lo = (lf, lb) if lf >= lb else (lb, lf)
        off = 500 * S
        passes = 2 * (hi + off) >= 9 * (lo + off)
        ratio = u.div_he(100 * (hi + off), lo + off)
        return {"task_id": tid, "status": "valid", "fg_hex": fh, "bg_hex": bh, "contrast_ratio_x100": ratio, "passes_aa_text": passes, "defect": not passes}

    RENDER_FNS = {
        "ops-vl-lab-calibration-cert-ocr": fn_render_cal,
        "ops-vl-lease-abstract-ocr-terms": fn_render_lease,
        "ops-vl-library-spine-isbn-ocr": fn_render_isbn,
        "ops-vl-medical-eob-ocr-tieout": fn_render_eob,
        "ops-vl-mobile-screen-contrast-qa": fn_render_contrast,
    }
    return RENDER_FNS


def _init_b2():
    import math

    def fn_render_escrow(tid, d, u):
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
        computed = vals["opening_cents"] + vals["deposits_cents"] - vals["disbursements_cents"]
        delta = vals["ending_cents"] - computed
        return {"task_id": tid, "status": "valid", "computed_ending_cents": computed, "delta_cents": delta, "reconciled": delta == 0}

    def fn_render_meter(tid, d, u):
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
        val = pd(d["readout"])
        lo = pd(d["min"])
        hi = pd(d["max"])
        if val is None or lo is None or hi is None:
            return u.inv(tid, "bad_field")
        if lo > hi:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "value_micro": val, "unit": unit, "passed": lo <= val <= hi}

    def fn_render_archive(tid, d, u):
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
        out = {}
        for k in req:
            v = d[k]
            if type(v) is not str:
                return u.inv(tid, "bad_field")
            s = u.str_id(v, 120)
            if s is None:
                return u.inv(tid, "bad_field")
            out[k] = s
        if not out["call_number"].strip():
            return u.inv(tid, "bad_field")
        dt = out["date"]
        norm = None
        if len(dt) == 4 and all("0" <= c <= "9" for c in dt):
            y = u.int_in(int(dt), 1000, 2100)
            if y is not None:
                norm = dt
        elif dt.startswith("circa "):
            ystr = dt[6:].strip()
            if len(ystr) == 4 and all("0" <= c <= "9" for c in ystr):
                y = u.int_in(int(ystr), 1000, 2100)
                if y is not None:
                    norm = "circa " + ystr
        if norm is None:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "dc:creator": out["creator"], "dc:title": out["title"], "dc:identifier": out["call_number"], "dc:date": norm, "dc:subject": out["subject"]}

    def fn_render_recipe(tid, d, u):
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
            if not isinstance(it, dict):
                return u.inv(tid, "bad_field")
            if set(it.keys()) != {"qty", "unit"}:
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
                if not (w.isascii() and w.isdigit()):
                    return u.inv(tid, "bad_field")
                ab = fr.split("/")
                if len(ab) != 2 or not (ab[0].isascii() and ab[0].isdigit() and ab[1].isascii() and ab[1].isdigit()):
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

    def fn_render_scope(tid, d, u):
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
            unit = s[i:]
            sc = scales.get(unit)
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

    RENDER_FNS = {
        "ops-vl-mortgage-escrow-ocr-audit": fn_render_escrow,
        "ops-vl-multimeter-display-ocr": fn_render_meter,
        "ops-vl-museum-archive-index-ocr": fn_render_archive,
        "ops-vl-nutrition-recipe-card-ocr": fn_render_recipe,
        "ops-vl-oscilloscope-measure-ocr": fn_render_scope,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_timesheet(tid, d, u):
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
        if not isinstance(rows, list) or not rows or len(rows) > 31 or wm is None:
            return u.inv(tid, "invalid_input")

        def hm(s):
            if not isinstance(s, str) or len(s) != 5 or s[2] != ":":
                return None
            if not all(c in "0123456789" for c in s[:2] + s[3:]):
                return None
            h, m = int(s[:2]), int(s[3:])
            return None if h > 23 or m > 59 else h * 60 + m

        out, tot = [], 0
        for r in rows:
            if not isinstance(r, dict) or len(r) != 3 or not all(k in r for k in ("in", "out", "min")):
                return u.inv(tid, "invalid_input")
            a, b, m = hm(r["in"]), hm(r["out"]), u.int_in(r["min"], 0, 1440)
            if a is None or b is None or m is None:
                return u.inv(tid, "invalid_input")
            el = (b - a) % 1440
            if el == 0 or el != m:
                return u.inv(tid, "invalid_input")
            tot += el
            out.append({"in": r["in"], "out": r["out"], "min": m})
        if tot != wm:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "rows": out, "total_min": tot, "total_hours": "%02d:%02d" % (tot // 60, tot % 60)}

    def fn_render_cn22(tid, d, u):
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
        if not isinstance(items, list) or not items or len(items) > 50 or gg is None or dc is None:
            return u.inv(tid, "invalid_input")
        net, val = 0, 0
        for it in items:
            if not isinstance(it, dict) or len(it) != 3 or not all(k in it for k in ("hs", "net_g", "value_c")):
                return u.inv(tid, "invalid_input")
            hs = it["hs"]
            if not isinstance(hs, str) or len(hs) != 6 or not all(c in "0123456789" for c in hs):
                return u.inv(tid, "invalid_input")
            ng = u.int_in(it["net_g"], 0, 10000000)
            vc = u.int_in(it["value_c"], 0, 100000000)
            if ng is None or vc is None:
                return u.inv(tid, "invalid_input")
            net += ng
            val += vc
        if net > gg or val != dc:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "item_count": len(items), "net_total_g": net, "value_total_c": val, "gross_g": gg, "declared_c": dc}

    def fn_render_solar(tid, d, u):
        req = ("ac_w", "daily_wh", "lifetime_wh", "dc_dv", "hz_dhz")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(k not in {"ac_w", "daily_wh", "lifetime_wh", "dc_dv", "hz_dhz"} for k in d):
            return u.inv(tid, "invalid_input")
        ac = u.int_in(d["ac_w"], 0, 1000000)
        daily = u.int_in(d["daily_wh"], 0, 100000000)
        life = u.int_in(d["lifetime_wh"], 0, 100000000000)
        dcv = u.int_in(d["dc_dv"], 0, 100000)
        hz = u.int_in(d["hz_dhz"], 0, 10000)
        if ac is None or daily is None or life is None or dcv is None or hz is None:
            return u.inv(tid, "invalid_input")
        if 495 <= hz <= 505:
            cls = "50hz"
        elif 595 <= hz <= 605:
            cls = "60hz"
        else:
            return u.inv(tid, "invalid_input")
        if life < daily:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "ac_w": ac, "daily_wh": daily, "lifetime_wh": life, "dc_dv": dcv, "hz_dhz": hz, "hz_class": cls}

    def fn_render_receipt(tid, d, u):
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
        if None in (store, serial, dt, sub, bp, tax, tot, rd):
            return u.inv(tid, "invalid_input")
        import datetime as _dt
        if tax != u.div_he(sub * bp, 10000) or tot != sub + tax:
            return u.inv(tid, "invalid_input")
        end = dt + _dt.timedelta(days=rd)
        return {"task_id": tid, "status": "valid", "store": store, "date": d["date"], "serial": serial, "subtotal_c": sub, "tax_bp": bp, "tax_c": tax, "total_c": tot, "return_days": rd, "return_date": end.isoformat()}

    def fn_render_syllabus(tid, d, u):
        req = ("categories", "events")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(k not in {"categories", "events"} for k in d):
            return u.inv(tid, "invalid_input")
        cats, evs = d["categories"], d["events"]
        if not isinstance(cats, list) or not cats or len(cats) > 30:
            return u.inv(tid, "invalid_input")
        if not isinstance(evs, list) or not evs or len(evs) > 50:
            return u.inv(tid, "invalid_input")
        weight = 0
        for c in cats:
            if not isinstance(c, dict) or len(c) != 2 or "name" not in c or "weight" not in c:
                return u.inv(tid, "invalid_input")
            name = u.str_id(c["name"], 80)
            w = u.int_in(c["weight"], 0, 100)
            if name is None or w is None:
                return u.inv(tid, "invalid_input")
            weight += w
        if weight != 100:
            return u.inv(tid, "invalid_input")
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz-factory//syllabus//EN"]
        for i, e in enumerate(evs):
            if not isinstance(e, dict) or len(e) != 2 or "title" not in e or "date" not in e:
                return u.inv(tid, "invalid_input")
            title = u.str_id(e["title"], 80)
            ed = u.parse_date(e["date"])
            if title is None or ed is None or "\r" in title or "\n" in title:
                return u.inv(tid, "invalid_input")
            title = title.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            compact = "%04d%02d%02d" % (ed.year, ed.month, ed.day)
            lines.extend(["BEGIN:VEVENT", "UID:%d-%s@syllabus" % (i + 1, compact), "DTSTART;VALUE=DATE:" + compact, "SUMMARY:" + title, "END:VEVENT"])
        lines.append("END:VCALENDAR")
        ics = "\r\n".join(lines) + "\r\n"
        return {"task_id": tid, "status": "valid", "weight_total": weight, "event_count": len(evs), "ics": ics}

    RENDER_FNS = {
        "ops-vl-scanned-timesheet-ocr-sum": fn_render_timesheet,
        "ops-vl-shipping-customs-cn22-ocr": fn_render_cn22,
        "ops-vl-solar-inverter-screen-ocr": fn_render_solar,
        "ops-vl-store-receipt-warranty-ocr": fn_render_receipt,
        "ops-vl-syllabus-photo-deadlines": fn_render_syllabus,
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
