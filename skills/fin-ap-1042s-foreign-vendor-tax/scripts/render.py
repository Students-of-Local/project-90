#!/usr/bin/env python3
"""Deterministic renderer for fin-ap-1042s-foreign-vendor-tax."""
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
  "fin-ap-1042s-foreign-vendor-tax": "fin-ap-1042s-foreign-vendor-tax",
  "fin-ap-ach-prenote-batch-gen": "fin-ap-ach-prenote-batch-gen",
  "fin-ap-check-stock-micr-audit": "fin-ap-check-stock-micr-audit",
  "fin-ap-client-billback-markup": "fin-ap-client-billback-markup",
  "fin-ap-credit-memo-fifo-offset": "fin-ap-credit-memo-fifo-offset",
  "fin-ap-mileage-rate-year-split": "fin-ap-mileage-rate-year-split",
  "fin-ap-multi-po-single-invoice": "fin-ap-multi-po-single-invoice",
  "fin-ap-positive-pay-issue-file": "fin-ap-positive-pay-issue-file",
  "fin-ap-rebate-accrual-cap-alloc": "fin-ap-rebate-accrual-cap-alloc",
  "fin-ap-rebate-accrual-trueup": "fin-ap-rebate-accrual-trueup",
  "fin-ap-service-entry-sheet-tie": "fin-ap-service-entry-sheet-tie",
  "fin-ap-shared-bill-dept-alloc": "fin-ap-shared-bill-dept-alloc",
  "fin-ap-split-tender-hotel-folio": "fin-ap-split-tender-hotel-folio",
  "fin-ap-sub-g703-stored-mat-tie": "fin-ap-sub-g703-stored-mat-tie",
  "fin-ap-subcontractor-coi-hold": "fin-ap-subcontractor-coi-hold",
  "fin-ar-card-surcharge-cap-audit": "fin-ar-card-surcharge-cap-audit",
  "fin-ar-carrier-freight-rebill": "fin-ar-carrier-freight-rebill",
  "fin-ar-cash-collected-commiss": "fin-ar-cash-collected-commiss",
  "fin-ar-channel-reseller-margin": "fin-ar-channel-reseller-margin",
  "fin-ar-co-unit-rate-ohp-bill": "fin-ar-co-unit-rate-ohp-bill"
}
REQ_FIELDS = {
  "fin-ap-1042s-foreign-vendor-tax": [
    "cs",
    "f8233",
    "w8",
    "rate",
    "gross"
  ],
  "fin-ap-ach-prenote-batch-gen": [
    "bdate",
    "vendors"
  ],
  "fin-ap-check-stock-micr-audit": [
    "start",
    "printed",
    "issued",
    "voided",
    "ending",
    "voids"
  ],
  "fin-ap-client-billback-markup": [
    "project",
    "lines"
  ],
  "fin-ap-credit-memo-fifo-offset": [
    "bills"
  ],
  "fin-ap-mileage-rate-year-split": [
    "rates",
    "trips",
    "payout"
  ],
  "fin-ap-multi-po-single-invoice": [
    "lines",
    "recs",
    "prices"
  ],
  "fin-ap-positive-pay-issue-file": [
    "account"
  ],
  "fin-ap-rebate-accrual-cap-alloc": [
    "tiers",
    "layers",
    "cap"
  ],
  "fin-ap-rebate-accrual-trueup": [
    "accrued",
    "actual",
    "inv_bps"
  ],
  "fin-ap-service-entry-sheet-tie": [
    "sow_cap_cents",
    "rate_cents",
    "ses_id",
    "ses_hours",
    "ses_status",
    "billed_hours",
    "billed_rate_cents"
  ],
  "fin-ap-shared-bill-dept-alloc": [
    "total_cents"
  ],
  "fin-ap-split-tender-hotel-folio": [
    "room_cents",
    "room_tax_cents",
    "meals_cents",
    "personal_cents",
    "meal_cap_cents",
    "points_cents",
    "cash_cents"
  ],
  "fin-ap-sub-g703-stored-mat-tie": [
    "lines",
    "retainage_bps"
  ],
  "fin-ap-subcontractor-coi-hold": [
    "pay_date",
    "batch_total_cents"
  ],
  "fin-ar-card-surcharge-cap-audit": [
    "state",
    "amount_cents",
    "surcharge_cents",
    "mdr_bp",
    "network"
  ],
  "fin-ar-carrier-freight-rebill": [
    "threshold_cents"
  ],
  "fin-ar-cash-collected-commiss": [
    "ae_bp",
    "se_bp",
    "channel_bp"
  ],
  "fin-ar-channel-reseller-margin": [
    "list_cents",
    "margin_bp",
    "registered"
  ],
  "fin-ar-co-unit-rate-ohp-bill": [
    "co_number",
    "labor_cents",
    "material_cents",
    "overhead_bp",
    "profit_bp",
    "bond_bp"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-ap-1042s-foreign-vendor-tax": [
    "cs",
    "f8233",
    "gross",
    "rate",
    "w8"
  ],
  "fin-ap-ach-prenote-batch-gen": [
    "bdate",
    "vendors"
  ],
  "fin-ap-check-stock-micr-audit": [
    "ending",
    "issued",
    "printed",
    "start",
    "voided",
    "voids"
  ],
  "fin-ap-client-billback-markup": [
    "lines",
    "project"
  ],
  "fin-ap-credit-memo-fifo-offset": [
    "bills",
    "memos",
    "memos_csv"
  ],
  "fin-ap-mileage-rate-year-split": [
    "payout",
    "rates",
    "trips"
  ],
  "fin-ap-multi-po-single-invoice": [
    "lines",
    "prices",
    "recs"
  ],
  "fin-ap-positive-pay-issue-file": [
    "account",
    "checks",
    "checks_csv"
  ],
  "fin-ap-rebate-accrual-cap-alloc": [
    "cap",
    "layers",
    "tiers"
  ],
  "fin-ap-rebate-accrual-trueup": [
    "accrued",
    "actual",
    "inv_bps"
  ],
  "fin-ap-service-entry-sheet-tie": [
    "billed_hours",
    "billed_rate_cents",
    "prior_billed_cents",
    "rate_cents",
    "ses_hours",
    "ses_id",
    "ses_status",
    "sow_cap_cents"
  ],
  "fin-ap-shared-bill-dept-alloc": [
    "dept_csv",
    "dept_rows",
    "total_cents"
  ],
  "fin-ap-split-tender-hotel-folio": [
    "cash_cents",
    "meal_cap_cents",
    "meals_cents",
    "personal_cents",
    "points_cents",
    "room_cents",
    "room_tax_cents"
  ],
  "fin-ap-sub-g703-stored-mat-tie": [
    "lines",
    "retainage_bps"
  ],
  "fin-ap-subcontractor-coi-hold": [
    "batch_total_cents",
    "pay_date",
    "vendors",
    "vendors_csv"
  ],
  "fin-ar-card-surcharge-cap-audit": [
    "amount_cents",
    "mdr_bp",
    "network",
    "state",
    "surcharge_cents"
  ],
  "fin-ar-carrier-freight-rebill": [
    "items",
    "items_csv",
    "threshold_cents"
  ],
  "fin-ar-cash-collected-commiss": [
    "ae_bp",
    "channel_bp",
    "receipts",
    "receipts_csv",
    "se_bp"
  ],
  "fin-ar-channel-reseller-margin": [
    "list_cents",
    "margin_bp",
    "registered"
  ],
  "fin-ar-co-unit-rate-ohp-bill": [
    "bond_bp",
    "co_number",
    "labor_cents",
    "material_cents",
    "overhead_bp",
    "profit_bp"
  ]
}.items()}
CSV_MODES = {
  "fin-ap-credit-memo-fifo-offset": [
    "memos",
    "memos_csv"
  ],
  "fin-ap-positive-pay-issue-file": [
    "checks",
    "checks_csv"
  ],
  "fin-ap-shared-bill-dept-alloc": [
    "dept_rows",
    "dept_csv"
  ],
  "fin-ap-subcontractor-coi-hold": [
    "vendors",
    "vendors_csv"
  ],
  "fin-ar-carrier-freight-rebill": [
    "items",
    "items_csv"
  ],
  "fin-ar-cash-collected-commiss": [
    "receipts",
    "receipts_csv"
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
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_vendor_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("cs", "f8233", "w8", "rate", "gross")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cs, f8233, w8 = d["cs"], d["f8233"], d["w8"]
        if not isinstance(cs, str) or cs not in ("us_person", "foreign_offshore", "foreign_us_services"):
            return u.inv(tid, "invalid_input")
        if not isinstance(f8233, str) or f8233 not in ("valid", "missing", "not_required"):
            return u.inv(tid, "invalid_input")
        if not isinstance(w8, str) or w8 not in ("valid", "missing"):
            return u.inv(tid, "invalid_input")
        rate = u.int_in(d["rate"], 0, 30)
        gross = u.int_in(d["gross"], 0, 1000000000000)
        if rate is None or gross is None:
            return u.inv(tid, "invalid_input")
        if cs == "foreign_offshore":
            if f8233 != "not_required" or w8 != "valid" or rate != 0:
                return u.inv(tid, "invalid_input")
            return {"task_id": tid, "status": "valid", "classification": cs, "withholding_rate_pct": 0,
                    "withheld_cents": 0, "reportable_cents": 0, "reportable_1042s": False,
                    "form_1042t_required": False, "tie_out": True}
        if cs == "us_person":
            if f8233 != "not_required" or rate != 0:
                return u.inv(tid, "invalid_input")
            return {"task_id": tid, "status": "valid", "classification": cs, "withholding_rate_pct": 0,
                    "withheld_cents": 0, "reportable_cents": 0, "reportable_1042s": False,
                    "form_1042t_required": False, "tie_out": True}
        if w8 != "valid":
            return u.inv(tid, "invalid_input")
        if f8233 == "valid":
            eff = rate
        elif f8233 == "missing":
            eff = 30
        else:
            return u.inv(tid, "invalid_input")
        withheld = u.div_he(gross * eff, 100)
        return {"task_id": tid, "status": "valid", "classification": cs, "withholding_rate_pct": eff,
                "withheld_cents": withheld, "reportable_cents": gross, "reportable_1042s": True,
                "form_1042t_required": True, "tie_out": (0 <= withheld <= gross)}

    def fn_render_ach_prenote(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("bdate", "vendors") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        braw = d["bdate"]
        if not isinstance(braw, str):
            return u.inv(tid, "invalid_input")
        bdate = u.parse_date(braw)
        if bdate is None:
            return u.inv(tid, "invalid_input")
        vendors = d["vendors"]
        if not isinstance(vendors, list) or len(vendors) < 1 or len(vendors) > 50:
            return u.inv(tid, "invalid_input")
        earliest = bdate
        added = 0
        while added < 3:
            earliest = earliest + datetime.timedelta(days=1)
            if earliest.weekday() < 5:
                added += 1
        for v in vendors:
            if not isinstance(v, dict):
                return u.inv(tid, "invalid_input")
            routing, account, kind, araw = v.get("routing"), v.get("account"), v.get("kind"), v.get("activate")
            if not isinstance(routing, str) or len(routing) != 9:
                return u.inv(tid, "invalid_input")
            for ch in routing:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            chk = 3 * (int(routing[0]) + int(routing[3]) + int(routing[6]))
            chk += 7 * (int(routing[1]) + int(routing[4]) + int(routing[7]))
            chk += int(routing[2]) + int(routing[5]) + int(routing[8])
            if chk % 10 != 0:
                return u.inv(tid, "invalid_input")
            if not isinstance(account, str) or len(account) < 4 or len(account) > 17:
                return u.inv(tid, "invalid_input")
            for ch in account:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            if not isinstance(kind, str) or kind not in ("checking", "savings"):
                return u.inv(tid, "invalid_input")
            if not isinstance(araw, str):
                return u.inv(tid, "invalid_input")
            ad = u.parse_date(araw)
            if ad is None or ad < earliest:
                return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "prenote_count": len(vendors),
                "total_cents": 0, "routing_ok": True, "lead_ok": True}

    def fn_render_check_stock(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("start", "printed", "issued", "voided", "ending", "voids")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        start = u.int_in(d["start"], 1, 1000000000)
        printed = u.int_in(d["printed"], 1, 1000000)
        issued = u.int_in(d["issued"], 0, 1000000)
        voided = u.int_in(d["voided"], 0, 1000000)
        ending = u.int_in(d["ending"], 0, 1000000)
        if start is None or printed is None or issued is None or voided is None or ending is None:
            return u.inv(tid, "invalid_input")
        voids = d["voids"]
        if not isinstance(voids, list) or len(voids) > 100:
            return u.inv(tid, "invalid_input")
        if len(voids) != voided:
            return u.inv(tid, "invalid_input")
        last = start + printed - 1
        seen = []
        for x in voids:
            v = u.int_in(x, 1, 2000000000)
            if v is None or v < start or v > last or v in seen:
                return u.inv(tid, "invalid_input")
            seen.append(v)
        if issued + voided + ending != printed:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "ending_serial": last,
                "accounted_total": printed, "gap_count": 0, "voided_count": voided,
                "unique_voids": True}

    def fn_render_billback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("project", "lines") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        project = u.str_id(d["project"], cap=80)
        if project is None:
            return u.inv(tid, "invalid_input")
        lines = d["lines"]
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 50:
            return u.inv(tid, "invalid_input")
        cost = 0
        markup = 0
        total = 0
        unbill = 0
        for ln in lines:
            if not isinstance(ln, dict):
                return u.inv(tid, "invalid_input")
            p = u.str_id(ln.get("project"), cap=80)
            kind = ln.get("kind")
            cents = u.int_in(ln.get("cents"), 0, 1000000000)
            billable = ln.get("billable")
            if p is None or cents is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(kind, str) or kind not in ("travel", "subs", "other"):
                return u.inv(tid, "invalid_input")
            if not isinstance(billable, bool):
                return u.inv(tid, "invalid_input")
            if p != project:
                continue
            if billable:
                cost += cents
                m = u.div_he(cents * 10, 100) if kind == "subs" else 0
                markup += m
                total += cents + m
            else:
                unbill += cents
        return {"task_id": tid, "status": "valid", "billable_cost_cents": cost,
                "markup_cents": markup, "billed_total_cents": total,
                "unbillable_cents": unbill, "tie_out": (total == cost + markup)}

    def fn_render_credit_fifo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        if "bills" not in d or d["bills"] is None:
            missing.append("bills")
        if ("memos" not in d or d["memos"] is None) and ("memos_csv" not in d or d["memos_csv"] is None):
            missing.append("memos")
        if missing:
            return u.need(tid, missing)
        br = d["bills"]
        if not isinstance(br, list) or len(br) < 1 or len(br) > 50:
            return u.inv(tid, "invalid_input")
        bills = []
        for b in br:
            if not isinstance(b, dict):
                return u.inv(tid, "invalid_input")
            v = u.str_id(b.get("v"), cap=80)
            bid = u.str_id(b.get("b"), cap=80)
            amt = u.int_in(b.get("a"), 1, 1000000000)
            ds = b.get("d")
            if not isinstance(ds, str):
                return u.inv(tid, "invalid_input")
            dt = u.parse_date(ds)
            ok = b.get("o")
            if v is None or bid is None or amt is None or dt is None or not isinstance(ok, bool):
                return u.inv(tid, "invalid_input")
            if ok:
                bills.append([v, bid, amt, dt])
        memos = []
        if "memos_csv" in d and d["memos_csv"] is not None:
            raw = d["memos_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("v", "m", "a", "o"), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_input")
                v = u.str_id(row[0], cap=80)
                mid = u.str_id(row[1], cap=80)
                amt = u.csv_int(row[2], 1, 1000000000)
                ok = u.csv_bool(row[3])
                if v is None or mid is None or amt is None or ok is None:
                    return u.inv(tid, "invalid_input")
                memos.append([v, mid, amt, ok])
        else:
            mr = d["memos"]
            if not isinstance(mr, list) or len(mr) > 50:
                return u.inv(tid, "invalid_input")
            for m in mr:
                if not isinstance(m, dict):
                    return u.inv(tid, "invalid_input")
                v = u.str_id(m.get("v"), cap=80)
                mid = u.str_id(m.get("m"), cap=80)
                amt = u.int_in(m.get("a"), 1, 1000000000)
                ok = m.get("o")
                if v is None or mid is None or amt is None or not isinstance(ok, bool):
                    return u.inv(tid, "invalid_input")
                memos.append([v, mid, amt, ok])
        bills.sort(key=lambda x: (x[3], x[1]))
        rem = [[b[0], b[1], b[2]] for b in bills]
        initial = 0
        for b in bills:
            initial += b[2]
        applied = 0
        unalloc = 0
        for m in memos:
            if not m[3]:
                continue
            left = m[2]
            for r in rem:
                if left <= 0:
                    break
                if r[0] != m[0] or r[2] <= 0:
                    continue
                take = r[2] if r[2] < left else left
                r[2] -= take
                left -= take
                applied += take
            if left > 0:
                unalloc += left
        if unalloc != 0:
            return u.inv(tid, "invalid_input")
        total_rem = 0
        count = 0
        for r in rem:
            if r[2] < 0:
                return u.inv(tid, "invalid_input")
            if r[2] > 0:
                total_rem += r[2]
                count += 1
        if total_rem + applied != initial:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "remittance_count": count,
                "total_remittance_cents": total_rem, "applied_credit_cents": applied,
                "unallocated_credit_cents": 0, "all_positive": True}

    RENDER_FNS = {
        "fin-ap-1042s-foreign-vendor-tax": fn_render_vendor_tax,
        "fin-ap-ach-prenote-batch-gen": fn_render_ach_prenote,
        "fin-ap-check-stock-micr-audit": fn_render_check_stock,
        "fin-ap-client-billback-markup": fn_render_billback,
        "fin-ap-credit-memo-fifo-offset": fn_render_credit_fifo,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_mileage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("rates", "trips", "payout")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("rates", "trips", "payout") for k in d.keys()):
            return u.inv(tid, "invalid_input")
        rates, trips = d["rates"], d["trips"]
        if not isinstance(rates, list) or not 1 <= len(rates) <= 20:
            return u.inv(tid, "invalid_input")
        pr, seen = [], set()
        for r in rates:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid_input")
            if any(k not in ("eff", "cents") for k in r.keys()) or "eff" not in r or "cents" not in r:
                return u.inv(tid, "invalid_input")
            eff = u.parse_date(r["eff"])
            cents = u.int_in(r["cents"], 0, 10000)
            if eff is None or cents is None or eff in seen:
                return u.inv(tid, "invalid_input")
            seen.add(eff)
            pr.append((eff, cents))
        pr.sort(key=lambda x: x[0])
        if not isinstance(trips, list) or not 1 <= len(trips) <= 50:
            return u.inv(tid, "invalid_input")
        pt = []
        for t in trips:
            if not isinstance(t, dict):
                return u.inv(tid, "invalid_input")
            if any(k not in ("day", "miles", "commute") for k in t.keys()):
                return u.inv(tid, "invalid_input")
            if "day" not in t or "miles" not in t or "commute" not in t:
                return u.inv(tid, "invalid_input")
            day = u.parse_date(t["day"])
            miles = u.int_in(t["miles"], 0, 100000)
            if day is None or miles is None or type(t["commute"]) is not bool:
                return u.inv(tid, "invalid_input")
            pt.append((day, miles, t["commute"]))
        payout = u.int_in(d["payout"], 0, 10 ** 12)
        if payout is None:
            return u.inv(tid, "invalid_input")
        total, flagged = 0, 0
        for day, miles, commute in pt:
            if commute:
                flagged += 1
                continue
            rate = None
            for eff, cents in pr:
                if eff <= day:
                    rate = cents
                else:
                    break
            if rate is None:
                return u.inv(tid, "invalid_input")
            total += miles * rate
        if total != payout:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "payout_cents": total,
                "reimbursed_cents": total, "flagged_commute_legs": flagged,
                "leg_count": len(pt)}

    def fn_render_multipo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("lines", "recs", "prices")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("lines", "recs", "prices") for k in d.keys()):
            return u.inv(tid, "invalid_input")
        prices, recs, lines = d["prices"], d["recs"], d["lines"]
        if not isinstance(prices, list) or not 1 <= len(prices) <= 50:
            return u.inv(tid, "invalid_input")
        pmap = {}
        for p in prices:
            if not isinstance(p, dict):
                return u.inv(tid, "invalid_input")
            if set(p.keys()) - {"po", "sku", "price"} or not all(k in p for k in ("po", "sku", "price")):
                return u.inv(tid, "invalid_input")
            po, sku = u.str_id(p["po"], 20), u.str_id(p["sku"], 20)
            price = u.int_in(p["price"], 0, 10 ** 9)
            if po is None or sku is None or price is None:
                return u.inv(tid, "invalid_input")
            if (po, sku) in pmap:
                return u.inv(tid, "invalid_input")
            pmap[(po, sku)] = price
        if not isinstance(recs, list) or not 1 <= len(recs) <= 100:
            return u.inv(tid, "invalid_input")
        rmap = {}
        for r in recs:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid_input")
            if set(r.keys()) - {"po", "sku", "qty"} or not all(k in r for k in ("po", "sku", "qty")):
                return u.inv(tid, "invalid_input")
            po, sku = u.str_id(r["po"], 20), u.str_id(r["sku"], 20)
            qty = u.int_in(r["qty"], 0, 10 ** 9)
            if po is None or sku is None or qty is None:
                return u.inv(tid, "invalid_input")
            key = (po, sku)
            rmap[key] = rmap.get(key, 0) + qty
        if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
            return u.inv(tid, "invalid_input")
        lmap, total = {}, 0
        for ln in lines:
            if not isinstance(ln, dict):
                return u.inv(tid, "invalid_input")
            if set(ln.keys()) - {"po", "sku", "qty", "price"} or not all(k in ln for k in ("po", "sku", "qty", "price")):
                return u.inv(tid, "invalid_input")
            po, sku = u.str_id(ln["po"], 20), u.str_id(ln["sku"], 20)
            qty = u.int_in(ln["qty"], 0, 10 ** 9)
            price = u.int_in(ln["price"], 0, 10 ** 9)
            if po is None or sku is None or qty is None or price is None:
                return u.inv(tid, "invalid_input")
            key = (po, sku)
            if key not in pmap or pmap[key] != price:
                return u.inv(tid, "invalid_input")
            lmap[key] = lmap.get(key, 0) + qty
            total += qty * price
        if set(lmap.keys()) != set(rmap.keys()):
            return u.inv(tid, "invalid_input")
        for k in lmap:
            if lmap[k] != rmap[k]:
                return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "total_cents": total,
                "line_count": len(lines), "po_count": len({k[0] for k in lmap})}

    def fn_render_pospay(tid, d, u):
        import hashlib
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "account" not in d or d.get("account") is None:
            return u.need(tid, ["account"])
        if any(k not in ("account", "checks", "checks_csv") for k in d.keys()):
            return u.inv(tid, "invalid_input")
        account = u.str_id(d["account"], 20)
        if account is None:
            return u.inv(tid, "invalid_input")
        checks = d.get("checks")
        raw = d.get("checks_csv")
        if checks is None and raw is None:
            return u.need(tid, ["checks", "checks_csv"])
        parsed = []
        if checks is not None:
            if not isinstance(checks, list) or not 1 <= len(checks) <= 50:
                return u.inv(tid, "invalid_input")
            for c in checks:
                if not isinstance(c, dict):
                    return u.inv(tid, "invalid_input")
                if set(c.keys()) - {"serial", "payee", "date", "amount", "void"} or not all(
                        k in c for k in ("serial", "payee", "date", "amount", "void")):
                    return u.inv(tid, "invalid_input")
                serial = u.str_id(c["serial"], 10)
                payee = u.str_id(c["payee"], 30)
                day = u.parse_date(c["date"])
                amount = u.int_in(c["amount"], 0, 10 ** 12 - 1)
                if serial is None or payee is None or day is None or amount is None or type(c["void"]) is not bool:
                    return u.inv(tid, "invalid_input")
                parsed.append((serial, payee, day, amount, c["void"]))
        else:
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("serial", "payee", "date", "amount", "void"), 50)
            if not isinstance(rows, list) or not 1 <= len(rows) <= 50:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "invalid_input")
                serial = u.str_id(row[0], 10)
                payee = u.str_id(row[1], 30)
                day = u.parse_date(row[2])
                amount = u.csv_int(row[3], 0, 10 ** 12 - 1)
                void = u.csv_bool(row[4])
                if serial is None or payee is None or day is None or amount is None or void is None:
                    return u.inv(tid, "invalid_input")
                parsed.append((serial, payee, day, amount, void))
        serials = [x[0] for x in parsed]
        if len(set(serials)) != len(serials):
            return u.inv(tid, "invalid_input")
        parsed.sort(key=lambda x: x[0])
        records, total, issued, voided = [], 0, 0, 0
        for serial, payee, day, amount, void in parsed:
            records.append(f"{serial:<10}{payee:<30}{day.isoformat():>10}{amount:0>12}{'V' if void else 'I'}")
            total += amount
            if void:
                voided += amount
            else:
                issued += amount
        digest = hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()
        return {"task_id": tid, "status": "valid", "record_count": len(records),
                "issue_count": len(parsed) - sum(1 for x in parsed if x[4]),
                "void_count": sum(1 for x in parsed if x[4]),
                "total_cents": total, "issued_cents": issued, "voided_cents": voided,
                "record_hash": digest, "records": records}

    def fn_render_rebatecap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("tiers", "layers", "cap")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("tiers", "layers", "cap") for k in d.keys()):
            return u.inv(tid, "invalid_input")
        tiers, layers = d["tiers"], d["layers"]
        if not isinstance(tiers, list) or not 1 <= len(tiers) <= 20:
            return u.inv(tid, "invalid_input")
        pt = []
        for t in tiers:
            if not isinstance(t, dict):
                return u.inv(tid, "invalid_input")
            if set(t.keys()) - {"to", "bps"} or not all(k in t for k in ("to", "bps")):
                return u.inv(tid, "invalid_input")
            to = u.int_in(t["to"], 1, 10 ** 12)
            bps = u.int_in(t["bps"], 0, 10000)
            if to is None or bps is None:
                return u.inv(tid, "invalid_input")
            pt.append((to, bps))
        pt.sort(key=lambda x: x[0])
        for i in range(1, len(pt)):
            if pt[i][0] == pt[i - 1][0]:
                return u.inv(tid, "invalid_input")
        if not isinstance(layers, list) or not 1 <= len(layers) <= 100:
            return u.inv(tid, "invalid_input")
        pl = []
        total_cost = 0
        for lay in layers:
            if not isinstance(lay, dict):
                return u.inv(tid, "invalid_input")
            if set(lay.keys()) - {"sku", "kind", "cost"} or not all(k in lay for k in ("sku", "kind", "cost")):
                return u.inv(tid, "invalid_input")
            sku = u.str_id(lay["sku"], 20)
            kind = lay["kind"]
            cost = u.int_in(lay["cost"], 0, 10 ** 12)
            if sku is None or kind not in ("inventory", "cogs") or cost is None:
                return u.inv(tid, "invalid_input")
            pl.append((sku, kind, cost))
            total_cost += cost
        if total_cost <= 0:
            return u.inv(tid, "invalid_input")
        cap = u.int_in(d["cap"], 0, 10 ** 12)
        if cap is None:
            return u.inv(tid, "invalid_input")
        prev, rebate = 0, 0
        for to, bps in pt:
            if total_cost <= prev:
                break
            upper = total_cost if total_cost < to else to
            band = upper - prev
            if band > 0:
                rebate += u.div_he(band * bps, 10000)
            prev = to
        earned = rebate if rebate < cap else cap
        qs, rems = [], []
        for sku, kind, cost in pl:
            q, r = divmod(earned * cost, total_cost)
            qs.append(q)
            rems.append(r)
        left = earned - sum(qs)
        order = sorted(range(len(pl)), key=lambda i: (-rems[i], i))
        for j in range(left):
            qs[order[j]] += 1
        allocs = []
        inv_credit = 0
        for i, (sku, kind, cost) in enumerate(pl):
            allocs.append({"sku": sku, "kind": kind, "credit_cents": qs[i]})
            if kind == "inventory":
                inv_credit += qs[i]
        return {"task_id": tid, "status": "valid", "uncapped_rebate_cents": rebate,
                "earned_rebate_cents": earned, "capped": rebate > cap,
                "inventory_credit_cents": inv_credit, "cogs_credit_cents": earned - inv_credit,
                "layer_count": len(pl), "allocations": allocs}

    def fn_render_rebatetrueup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("accrued", "actual", "inv_bps")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("accrued", "actual", "inv_bps") for k in d.keys()):
            return u.inv(tid, "invalid_input")
        accrued, actual = d["accrued"], d["actual"]
        if not isinstance(accrued, list) or not 1 <= len(accrued) <= 100:
            return u.inv(tid, "invalid_input")
        amap = {}
        for a in accrued:
            if not isinstance(a, dict):
                return u.inv(tid, "invalid_input")
            if set(a.keys()) - {"sup", "amt"} or not all(k in a for k in ("sup", "amt")):
                return u.inv(tid, "invalid_input")
            sup = u.str_id(a["sup"], 30)
            amt = u.int_in(a["amt"], 0, 10 ** 12)
            if sup is None or amt is None:
                return u.inv(tid, "invalid_input")
            amap[sup] = amap.get(sup, 0) + amt
        if not isinstance(actual, list) or not 1 <= len(actual) <= 100:
            return u.inv(tid, "invalid_input")
        cmap = {}
        for a in actual:
            if not isinstance(a, dict):
                return u.inv(tid, "invalid_input")
            if set(a.keys()) - {"sup", "credit"} or not all(k in a for k in ("sup", "credit")):
                return u.inv(tid, "invalid_input")
            sup = u.str_id(a["sup"], 30)
            credit = u.int_in(a["credit"], 0, 10 ** 12)
            if sup is None or credit is None:
                return u.inv(tid, "invalid_input")
            cmap[sup] = cmap.get(sup, 0) + credit
        bps = u.int_in(d["inv_bps"], 0, 10000)
        if bps is None:
            return u.inv(tid, "invalid_input")
        entries = []
        total = inv_total = 0
        for sup in sorted(set(amap.keys()) | set(cmap.keys())):
            delta = cmap.get(sup, 0) - amap.get(sup, 0)
            inv = u.div_he(delta * bps, 10000)
            entries.append({"supplier": sup, "trueup_cents": delta,
                            "inventory_trueup_cents": inv, "cogs_trueup_cents": delta - inv})
            total += delta
            inv_total += inv
        return {"task_id": tid, "status": "valid", "entries": entries,
                "trueup_cents": total, "inventory_trueup_cents": inv_total,
                "cogs_trueup_cents": total - inv_total}

    RENDER_FNS = {
        "fin-ap-mileage-rate-year-split": fn_render_mileage,
        "fin-ap-multi-po-single-invoice": fn_render_multipo,
        "fin-ap-positive-pay-issue-file": fn_render_pospay,
        "fin-ap-rebate-accrual-cap-alloc": fn_render_rebatecap,
        "fin-ap-rebate-accrual-trueup": fn_render_rebatetrueup,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_ses(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("sow_cap_cents", "rate_cents", "ses_id", "ses_hours", "ses_status", "billed_hours", "billed_rate_cents")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        allowed = set(req) | {"prior_billed_cents"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        cap = u.int_in(d["sow_cap_cents"], 0, 10**15)
        rate = u.int_in(d["rate_cents"], 1, 10**12)
        ses_id = u.str_id(d["ses_id"], 80)
        ses_h = u.int_in(d["ses_hours"], 0, 10**9)
        status = d["ses_status"]
        bill_h = u.int_in(d["billed_hours"], 0, 10**9)
        bill_r = u.int_in(d["billed_rate_cents"], 1, 10**12)
        prior = u.int_in(d.get("prior_billed_cents", 0), 0, 10**15)
        if cap is None or rate is None or ses_h is None or bill_h is None or bill_r is None or prior is None:
            return u.inv(tid, "bad_number")
        if ses_id is None:
            return u.inv(tid, "bad_ses_id")
        if status != "approved":
            return u.inv(tid, "ses_not_approved")
        if bill_r != rate:
            return u.inv(tid, "rate_mismatch")
        if bill_h > ses_h:
            return u.inv(tid, "hours_exceed_ses")
        billed = bill_h * bill_r
        total = prior + billed
        if total > cap:
            return u.inv(tid, "sow_cap_exceeded")
        return {"task_id": tid, "status": "valid", "ses_id": ses_id, "billed_cents": billed,
                "prior_billed_cents": prior, "total_billed_cents": total, "remaining_cap_cents": cap - total}

    def fn_render_alloc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        miss = [f for f in ("total_cents",) if f not in d]
        if "dept_rows" not in d and "dept_csv" not in d:
            miss.append("dept_rows")
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in {"total_cents", "dept_rows", "dept_csv"}:
                return u.inv(tid, "unknown_field")
        if "dept_rows" in d and "dept_csv" in d:
            return u.inv(tid, "multiple_row_sources")
        total = u.int_in(d["total_cents"], 0, 10**15)
        if total is None:
            return u.inv(tid, "bad_total")
        rows = []
        if "dept_csv" in d:
            raw = u.parse_csv(d["dept_csv"], ("dept", "pct_bps", "active"), max_rows=50)
            if raw is None:
                return u.inv(tid, "bad_csv")
            for r in raw:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "bad_row")
                dept = u.str_id(r[0], 80)
                pct = u.csv_int(r[1], 0, 10000)
                act = u.csv_bool(r[2])
                if dept is None or pct is None or act is None:
                    return u.inv(tid, "bad_row_value")
                rows.append((dept, pct, act))
        else:
            items = d["dept_rows"]
            if not isinstance(items, list):
                return u.inv(tid, "bad_rows")
            for it in items:
                if not isinstance(it, dict) or "dept" not in it or "pct_bps" not in it:
                    return u.inv(tid, "bad_row")
                dept = u.str_id(it["dept"], 80)
                pct = u.int_in(it["pct_bps"], 0, 10000)
                av = it.get("active", True)
                act = av if isinstance(av, bool) else u.csv_bool(av)
                if dept is None or pct is None or act is None:
                    return u.inv(tid, "bad_row_value")
                rows.append((dept, pct, act))
        if len(rows) == 0:
            return u.inv(tid, "no_rows")
        if len(rows) > 50:
            return u.inv(tid, "too_many_rows")
        seen = set()
        for dept, pct, act in rows:
            if dept in seen:
                return u.inv(tid, "duplicate_dept")
            seen.add(dept)
        active_rows = [(dept, pct) for dept, pct, act in rows if act]
        if not active_rows:
            return u.inv(tid, "no_active_rows")
        if sum(p for _, p in active_rows) != 10000:
            return u.inv(tid, "pct_sum_not_10000")
        base = [(total * p) // 10000 for _, p in active_rows]
        rem = [(total * p) % 10000 for _, p in active_rows]
        left = total - sum(base)
        order = sorted(range(len(active_rows)), key=lambda i: (-rem[i], -active_rows[i][1], active_rows[i][0]))
        for i in order[:left]:
            base[i] += 1
        alloc = [{"dept": active_rows[i][0], "pct_bps": active_rows[i][1], "amount_cents": base[i]} for i in range(len(active_rows))]
        return {"task_id": tid, "status": "valid", "total_cents": total, "allocations": alloc}

    def fn_render_folio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("room_cents", "room_tax_cents", "meals_cents", "personal_cents", "meal_cap_cents", "points_cents", "cash_cents")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in set(req):
                return u.inv(tid, "unknown_field")
        vals = {}
        for f in req:
            v = u.int_in(d[f], 0, 10**15)
            if v is None:
                return u.inv(tid, "bad_number")
            vals[f] = v
        folio_total = vals["room_cents"] + vals["room_tax_cents"] + vals["meals_cents"] + vals["personal_cents"]
        if folio_total != vals["cash_cents"] + vals["points_cents"]:
            return u.inv(tid, "tender_mismatch")
        meals_ok = min(vals["meals_cents"], vals["meal_cap_cents"])
        allowed = vals["room_cents"] + vals["room_tax_cents"] + meals_ok
        applied = min(vals["points_cents"], allowed)
        return {"task_id": tid, "status": "valid", "allowed_before_points_cents": allowed,
                "deductible_meals_cents": meals_ok, "points_applied_cents": applied,
                "net_claim_cents": allowed - applied, "excluded_personal_cents": vals["personal_cents"]}

    def fn_render_g703(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        missing = [f for f in ("lines", "retainage_bps") if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in {"lines", "retainage_bps"}:
                return u.inv(tid, "unknown_field")
        bps = u.int_in(d["retainage_bps"], 0, 10000)
        if bps is None:
            return u.inv(tid, "bad_retainage")
        lines = d["lines"]
        if not isinstance(lines, list):
            return u.inv(tid, "bad_lines")
        if len(lines) == 0:
            return u.inv(tid, "no_lines")
        if len(lines) > 100:
            return u.inv(tid, "too_many_lines")
        seen = set()
        tot_s = 0
        tot_b = 0
        tot_st = 0
        for it in lines:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_line")
            for f in ("line_id", "scheduled_cents", "billed_cents", "stored_cents", "has_receipt"):
                if f not in it:
                    return u.inv(tid, "bad_line")
            lid = u.str_id(it["line_id"], 80)
            sched = u.int_in(it["scheduled_cents"], 0, 10**15)
            billed = u.int_in(it["billed_cents"], 0, 10**15)
            stored = u.int_in(it["stored_cents"], 0, 10**15)
            has = it["has_receipt"]
            if lid is None or sched is None or billed is None or stored is None:
                return u.inv(tid, "bad_line_value")
            if not isinstance(has, bool):
                return u.inv(tid, "bad_receipt_flag")
            if lid in seen:
                return u.inv(tid, "duplicate_line_id")
            seen.add(lid)
            if billed > sched:
                return u.inv(tid, "line_exceeds_scheduled")
            if stored > 0 and not has:
                return u.inv(tid, "stored_missing_receipt")
            tot_s += sched
            tot_b += billed
            tot_st += stored
        retain = u.div_he(tot_b * bps, 10000)
        return {"task_id": tid, "status": "valid", "total_scheduled_cents": tot_s,
                "total_billed_cents": tot_b, "total_stored_cents": tot_st,
                "retainage_cents": retain, "net_billable_cents": tot_b - retain}

    def fn_render_coi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        miss = [f for f in ("pay_date", "batch_total_cents") if f not in d]
        if "vendors" not in d and "vendors_csv" not in d:
            miss.append("vendors")
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in {"pay_date", "batch_total_cents", "vendors", "vendors_csv"}:
                return u.inv(tid, "unknown_field")
        if "vendors" in d and "vendors_csv" in d:
            return u.inv(tid, "multiple_row_sources")
        pay = u.parse_date(d["pay_date"])
        if pay is None:
            return u.inv(tid, "bad_pay_date")
        batch = u.int_in(d["batch_total_cents"], 0, 10**15)
        if batch is None:
            return u.inv(tid, "bad_batch_total")
        rows = []
        if "vendors_csv" in d:
            raw = u.parse_csv(d["vendors_csv"], ("vendor", "gl_exp", "wc_exp", "amount_cents"), max_rows=50)
            if raw is None:
                return u.inv(tid, "bad_csv")
            for r in raw:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_row")
                vendor = u.str_id(r[0], 80)
                gl = u.parse_date(r[1])
                wc = u.parse_date(r[2])
                amt = u.csv_int(r[3], 0, 10**15)
                if vendor is None or gl is None or wc is None or amt is None:
                    return u.inv(tid, "bad_row_value")
                rows.append((vendor, gl, wc, amt))
        else:
            items = d["vendors"]
            if not isinstance(items, list):
                return u.inv(tid, "bad_rows")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                for f in ("vendor", "gl_exp", "wc_exp", "amount_cents"):
                    if f not in it:
                        return u.inv(tid, "bad_row")
                vendor = u.str_id(it["vendor"], 80)
                gl = u.parse_date(it["gl_exp"])
                wc = u.parse_date(it["wc_exp"])
                amt = u.int_in(it["amount_cents"], 0, 10**15)
                if vendor is None or gl is None or wc is None or amt is None:
                    return u.inv(tid, "bad_row_value")
                rows.append((vendor, gl, wc, amt))
        if len(rows) == 0:
            return u.inv(tid, "no_rows")
        if len(rows) > 50:
            return u.inv(tid, "too_many_rows")
        seen = set()
        total = 0
        for vendor, gl, wc, amt in rows:
            if vendor in seen:
                return u.inv(tid, "duplicate_vendor")
            seen.add(vendor)
            total += amt
        if total != batch:
            return u.inv(tid, "batch_sum_mismatch")
        rel = 0
        held = 0
        held_v = []
        rel_v = []
        for vendor, gl, wc, amt in rows:
            if gl < pay or wc < pay:
                held += amt
                held_v.append(vendor)
            else:
                rel += amt
                rel_v.append(vendor)
        return {"task_id": tid, "status": "valid", "pay_date": pay.isoformat(), "batch_total_cents": batch,
                "released_cents": rel, "held_cents": held, "held_vendors": sorted(held_v), "released_vendors": sorted(rel_v)}

    T_SES = "fin-ap-service-entry-sheet-tie"

    T_ALLOC = "fin-ap-shared-bill-dept-alloc"

    T_FOLIO = "fin-ap-split-tender-hotel-folio"

    T_G703 = "fin-ap-sub-g703-stored-mat-tie"

    T_COI = "fin-ap-subcontractor-coi-hold"

    RENDER_FNS = {T_SES: fn_render_ses, T_ALLOC: fn_render_alloc, T_FOLIO: fn_render_folio, T_G703: fn_render_g703, T_COI: fn_render_coi}
    return RENDER_FNS


def _init_b3():
    def fn_render_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        need = []
        for k in ("state", "amount_cents", "surcharge_cents", "mdr_bp", "network"):
            if k not in d:
                need.append(k)
        if need:
            return u.need(tid, need)
        state = u.str_id(d.get("state"), 8)
        network = u.str_id(d.get("network"), 16)
        amount = u.int_in(d.get("amount_cents"), 0, 100000000000)
        surcharge = u.int_in(d.get("surcharge_cents"), 0, 100000000000)
        mdr_bp = u.int_in(d.get("mdr_bp"), 0, 10000)
        if state is None or network is None or amount is None or surcharge is None or mdr_bp is None:
            return u.inv(tid, "BAD_FIELD")
        st = state.upper()
        net = network.lower()
        if len(st) != 2 or not st.isalpha() or not st.isascii():
            return u.inv(tid, "BAD_FIELD")
        if net not in ("visa", "mastercard", "amex", "discover"):
            return u.inv(tid, "BAD_FIELD")
        cap_bp = 300 if net == "visa" or net == "mastercard" else 400
        cost_cap = u.div_he(amount * mdr_bp, 10000)
        net_cap = u.div_he(amount * cap_bp, 10000)
        allowed = cost_cap if cost_cap <= net_cap else net_cap
        if st in ("CT", "MA", "ME", "PR"):
            jur = "prohibited"
            ok = surcharge == 0
        elif st == "NY":
            jur = "restricted_display"
            ok = surcharge <= allowed
        else:
            jur = "standard"
            ok = surcharge <= allowed
        return {"task_id": tid, "status": "valid", "jurisdiction": jur, "cap_bp": cap_bp, "allowed_cents": allowed, "compliant": ok}

    def fn_render_freight(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "threshold_cents" not in d:
            return u.need(tid, ["threshold_cents"])
        threshold = u.int_in(d.get("threshold_cents"), 0, 100000000000)
        if threshold is None:
            return u.inv(tid, "BAD_FIELD")
        rows = []
        if "items" in d:
            items = d.get("items")
            if not isinstance(items, list) or len(items) > 50:
                return u.inv(tid, "BAD_FIELD")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_ROW")
                tracking = u.str_id(it.get("tracking"), 80)
                invoice = u.int_in(it.get("invoice_cents"), 0, 100000000000)
                billed = u.int_in(it.get("billed_cents"), 0, 100000000000)
                billable = it.get("billable")
                if not isinstance(billable, bool):
                    return u.inv(tid, "BAD_ROW")
                if tracking is None or invoice is None or billed is None:
                    return u.inv(tid, "BAD_ROW")
                rows.append((tracking, invoice, billed, billable))
        elif "items_csv" in d:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            parsed = u.parse_csv(raw, ("tracking", "invoice_cents", "billed_cents", "billable"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "BAD_CSV")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "BAD_ROW")
                tracking = u.str_id(row[0], 80)
                invoice = u.csv_int(row[1], 0, 100000000000)
                billed = u.csv_int(row[2], 0, 100000000000)
                billable = u.csv_bool(row[3])
                if tracking is None or invoice is None or billed is None or billable is None:
                    return u.inv(tid, "BAD_ROW")
                rows.append((tracking, invoice, billed, billable))
        else:
            return u.need(tid, ["items"])
        lines = []
        total = 0
        for tracking, invoice, billed, billable in rows:
            if not billable:
                continue
            var = billed - invoice
            mag = -var if var < 0 else var
            if mag > threshold:
                lines.append({"tracking": tracking, "invoice_cents": invoice, "billed_cents": billed, "variance_cents": var})
                total += var
        return {"task_id": tid, "status": "valid", "threshold_cents": threshold, "count": len(lines), "total_variance_cents": total, "lines": lines}

    def fn_render_commiss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        need = []
        for k in ("ae_bp", "se_bp", "channel_bp"):
            if k not in d:
                need.append(k)
        if need:
            return u.need(tid, need)
        ae_bp = u.int_in(d.get("ae_bp"), 0, 10000)
        se_bp = u.int_in(d.get("se_bp"), 0, 10000)
        ch_bp = u.int_in(d.get("channel_bp"), 0, 10000)
        if ae_bp is None or se_bp is None or ch_bp is None:
            return u.inv(tid, "BAD_FIELD")
        if ae_bp + se_bp + ch_bp != 10000:
            return u.inv(tid, "BAD_SPLIT")
        rows = []
        if "receipts" in d:
            recs = d.get("receipts")
            if not isinstance(recs, list) or len(recs) > 50:
                return u.inv(tid, "BAD_FIELD")
            for it in recs:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_ROW")
                rid = u.str_id(it.get("receipt_id"), 80)
                col = u.int_in(it.get("collected_cents"), 0, 1000000000000)
                wo = u.int_in(it.get("writeoff_cents"), 0, 1000000000000)
                cm = u.int_in(it.get("credit_memo_cents"), 0, 1000000000000)
                cleared = it.get("cleared")
                if not isinstance(cleared, bool):
                    return u.inv(tid, "BAD_ROW")
                if rid is None or col is None or wo is None or cm is None:
                    return u.inv(tid, "BAD_ROW")
                rows.append((rid, col, wo, cm, cleared))
        elif "receipts_csv" in d:
            raw = d.get("receipts_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            parsed = u.parse_csv(raw, ("receipt_id", "collected_cents", "writeoff_cents", "credit_memo_cents", "cleared"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "BAD_CSV")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "BAD_ROW")
                rid = u.str_id(row[0], 80)
                col = u.csv_int(row[1], 0, 1000000000000)
                wo = u.csv_int(row[2], 0, 1000000000000)
                cm = u.csv_int(row[3], 0, 1000000000000)
                cleared = u.csv_bool(row[4])
                if rid is None or col is None or wo is None or cm is None or cleared is None:
                    return u.inv(tid, "BAD_ROW")
                rows.append((rid, col, wo, cm, cleared))
        else:
            return u.need(tid, ["receipts"])
        base = 0
        for rid, col, wo, cm, cleared in rows:
            if cleared:
                net = col - wo - cm
                if net < 0:
                    return u.inv(tid, "BAD_ROW")
                base += net
        bps = (ae_bp, se_bp, ch_bp)
        shares = [0, 0, 0]
        rems = []
        for idx, bp in enumerate(bps):
            q, r = divmod(base * bp, 10000)
            shares[idx] = q
            if bp > 0:
                rems.append((r, idx))
        left = base - sum(shares)
        rems.sort(key=lambda item: (-item[0], item[1]))
        for k in range(left):
            shares[rems[k][1]] += 1
        ae, se, ch = shares
        return {"task_id": tid, "status": "valid", "commissionable_cents": base, "ae_cents": ae, "se_cents": se, "channel_cents": ch, "tie_ok": ae + se + ch == base}

    def fn_render_margin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        need = [k for k in ("list_cents", "margin_bp", "registered") if k not in d]
        if need:
            return u.need(tid, need)
        lst = u.int_in(d.get("list_cents"), 0, 1000000000000)
        bp = u.int_in(d.get("margin_bp"), 0, 10000)
        reg = d.get("registered")
        if lst is None or bp is None or not isinstance(reg, bool):
            return u.inv(tid, "BAD_FIELD")
        eff = bp if reg else 0
        disc = u.div_he(lst * eff, 10000)
        net = lst - disc
        return {"task_id": tid, "status": "valid", "list_cents": lst, "discount_bp": eff, "discount_cents": disc, "net_cents": net, "reconciled": True}

    def fn_render_co(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("co_number", "labor_cents", "material_cents", "overhead_bp", "profit_bp", "bond_bp")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        co = u.str_id(d.get("co_number"), 80)
        labor = u.int_in(d.get("labor_cents"), 0, 1000000000000)
        mat = u.int_in(d.get("material_cents"), 0, 1000000000000)
        oh_bp = u.int_in(d.get("overhead_bp"), 0, 10000)
        pr_bp = u.int_in(d.get("profit_bp"), 0, 10000)
        bd_bp = u.int_in(d.get("bond_bp"), 0, 10000)
        if co is None or labor is None or mat is None or oh_bp is None or pr_bp is None or bd_bp is None:
            return u.inv(tid, "BAD_FIELD")
        direct = labor + mat
        oh = u.div_he(direct * oh_bp, 10000)
        with_oh = direct + oh
        pr = u.div_he(with_oh * pr_bp, 10000)
        with_pr = with_oh + pr
        bond = u.div_he(with_pr * bd_bp, 10000)
        total = with_pr + bond
        return {"task_id": tid, "status": "valid", "co_number": co, "direct_cents": direct, "overhead_cents": oh, "profit_cents": pr, "bond_cents": bond, "total_cents": total}

    RENDER_FNS = {
        "fin-ar-card-surcharge-cap-audit": fn_render_card,
        "fin-ar-carrier-freight-rebill": fn_render_freight,
        "fin-ar-cash-collected-commiss": fn_render_commiss,
        "fin-ar-channel-reseller-margin": fn_render_margin,
        "fin-ar-co-unit-rate-ohp-bill": fn_render_co,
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
    if type(inp) is dict and len(inp) == 1 and next(iter(inp)) in KEY_TO_TASK:
        rk = next(iter(inp))
        if KEY_TO_TASK.get(rk) != handler:
            raise ValueError("handler does not match input route key")
        payload = inp[rk]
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
