#!/usr/bin/env python3
"""Clean-room independent verifier for fin-ap-1042s-foreign-vendor-tax."""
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
    def fn_check_vendor_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("cs", "f8233", "w8", "rate", "gross")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cs = d["cs"]
        f8233 = d["f8233"]
        w8 = d["w8"]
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
            use_rate = rate
        elif f8233 == "missing":
            use_rate = 30
        else:
            return u.inv(tid, "invalid_input")
        wh = u.div_he(gross * use_rate, 100)
        tie = True if (wh >= 0 and wh <= gross) else False
        return {"task_id": tid, "status": "valid", "classification": cs, "withholding_rate_pct": use_rate,
                "withheld_cents": wh, "reportable_cents": gross, "reportable_1042s": True,
                "form_1042t_required": True, "tie_out": tie}

    def fn_check_ach_prenote(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("bdate", "vendors")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        bs = d["bdate"]
        if not isinstance(bs, str):
            return u.inv(tid, "invalid_input")
        bd = u.parse_date(bs)
        if bd is None:
            return u.inv(tid, "invalid_input")
        vs = d["vendors"]
        if not isinstance(vs, list) or len(vs) < 1 or len(vs) > 50:
            return u.inv(tid, "invalid_input")
        day = bd
        count = 0
        while count < 3:
            day = day + datetime.timedelta(days=1)
            if day.weekday() != 5 and day.weekday() != 6:
                count += 1
        for item in vs:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            r = item.get("routing")
            a = item.get("account")
            k = item.get("kind")
            act = item.get("activate")
            if not isinstance(r, str) or len(r) != 9:
                return u.inv(tid, "invalid_input")
            for c in r:
                if c < "0" or c > "9":
                    return u.inv(tid, "invalid_input")
            n = 0
            for idx, weight in ((0, 3), (1, 7), (2, 1), (3, 3), (4, 7), (5, 1), (6, 3), (7, 7), (8, 1)):
                n += weight * int(r[idx])
            if n % 10 != 0:
                return u.inv(tid, "invalid_input")
            if not isinstance(a, str) or len(a) < 4 or len(a) > 17:
                return u.inv(tid, "invalid_input")
            for c in a:
                if c < "0" or c > "9":
                    return u.inv(tid, "invalid_input")
            if not isinstance(k, str) or k not in ("checking", "savings"):
                return u.inv(tid, "invalid_input")
            if not isinstance(act, str):
                return u.inv(tid, "invalid_input")
            ad = u.parse_date(act)
            if ad is None or ad < day:
                return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "prenote_count": len(vs),
                "total_cents": 0, "routing_ok": True, "lead_ok": True}

    def fn_check_check_stock(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("start", "printed", "issued", "voided", "ending", "voids")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        s = u.int_in(d["start"], 1, 1000000000)
        p = u.int_in(d["printed"], 1, 1000000)
        i = u.int_in(d["issued"], 0, 1000000)
        o = u.int_in(d["voided"], 0, 1000000)
        e = u.int_in(d["ending"], 0, 1000000)
        if s is None or p is None or i is None or o is None or e is None:
            return u.inv(tid, "invalid_input")
        vs = d["voids"]
        if not isinstance(vs, list) or len(vs) > 100:
            return u.inv(tid, "invalid_input")
        if len(vs) != o:
            return u.inv(tid, "invalid_input")
        hi = s + p - 1
        used = []
        for raw in vs:
            val = u.int_in(raw, 1, 2000000000)
            if val is None:
                return u.inv(tid, "invalid_input")
            if val < s or val > hi or val in used:
                return u.inv(tid, "invalid_input")
            used.append(val)
        if i + o + e != p:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "ending_serial": hi,
                "accounted_total": p, "gap_count": 0, "voided_count": o,
                "unique_voids": True}

    def fn_check_billback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in ("project", "lines"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        proj = u.str_id(d["project"], cap=80)
        if proj is None:
            return u.inv(tid, "invalid_input")
        rows = d["lines"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "invalid_input")
        billable_cost = 0
        markup_sum = 0
        billed_sum = 0
        nonbillable = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            rp = u.str_id(row.get("project"), cap=80)
            rk = row.get("kind")
            rc = u.int_in(row.get("cents"), 0, 1000000000)
            rb = row.get("billable")
            if rp is None or rc is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(rk, str) or rk not in ("travel", "subs", "other"):
                return u.inv(tid, "invalid_input")
            if not isinstance(rb, bool):
                return u.inv(tid, "invalid_input")
            if rp != proj:
                continue
            if rb:
                billable_cost += rc
                add = u.div_he(rc * 10, 100) if rk == "subs" else 0
                markup_sum += add
                billed_sum += rc + add
            else:
                nonbillable += rc
        ok = False
        if billed_sum == billable_cost + markup_sum:
            ok = True
        return {"task_id": tid, "status": "valid", "billable_cost_cents": billable_cost,
                "markup_cents": markup_sum, "billed_total_cents": billed_sum,
                "unbillable_cents": nonbillable, "tie_out": ok}

    def fn_check_credit_fifo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        if "bills" not in d or d["bills"] is None:
            missing.append("bills")
        if ("memos" not in d or d["memos"] is None) and ("memos_csv" not in d or d["memos_csv"] is None):
            missing.append("memos")
        if missing:
            return u.need(tid, missing)
        bills_in = d["bills"]
        if not isinstance(bills_in, list) or len(bills_in) < 1 or len(bills_in) > 50:
            return u.inv(tid, "invalid_input")
        approved_bills = []
        for item in bills_in:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            vendor = u.str_id(item.get("v"), cap=80)
            ref = u.str_id(item.get("b"), cap=80)
            cents = u.int_in(item.get("a"), 1, 1000000000)
            dstr = item.get("d")
            if not isinstance(dstr, str):
                return u.inv(tid, "invalid_input")
            dval = u.parse_date(dstr)
            approved = item.get("o")
            if vendor is None or ref is None or cents is None or dval is None or not isinstance(approved, bool):
                return u.inv(tid, "invalid_input")
            if approved:
                approved_bills.append([vendor, ref, cents, dval])
        credits = []
        if "memos_csv" in d and d["memos_csv"] is not None:
            raw = d["memos_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, ("v", "m", "a", "o"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_input")
                cv = u.str_id(row[0], cap=80)
                cm = u.str_id(row[1], cap=80)
                ca = u.csv_int(row[2], 1, 1000000000)
                co = u.csv_bool(row[3])
                if cv is None or cm is None or ca is None or co is None:
                    return u.inv(tid, "invalid_input")
                credits.append([cv, cm, ca, co])
        else:
            mlist = d["memos"]
            if not isinstance(mlist, list) or len(mlist) > 50:
                return u.inv(tid, "invalid_input")
            for memo in mlist:
                if not isinstance(memo, dict):
                    return u.inv(tid, "invalid_input")
                cv = u.str_id(memo.get("v"), cap=80)
                cm = u.str_id(memo.get("m"), cap=80)
                ca = u.int_in(memo.get("a"), 1, 1000000000)
                co = memo.get("o")
                if cv is None or cm is None or ca is None or not isinstance(co, bool):
                    return u.inv(tid, "invalid_input")
                credits.append([cv, cm, ca, co])
        approved_bills.sort(key=lambda z: (z[3], z[1]))
        initial = 0
        for b in approved_bills:
            initial += b[2]
        balances = {}
        order = {}
        for b in approved_bills:
            if b[0] not in balances:
                balances[b[0]] = []
                order[b[0]] = []
            balances[b[0]].append(b[2])
        total_applied = 0
        total_unalloc = 0
        for c in credits:
            if not c[3]:
                continue
            remaining = c[2]
            if c[0] in balances:
                arr = balances[c[0]]
                for idx in range(len(arr)):
                    if remaining <= 0:
                        break
                    if arr[idx] <= 0:
                        continue
                    take = arr[idx] if arr[idx] < remaining else remaining
                    arr[idx] -= take
                    remaining -= take
                    total_applied += take
            if remaining > 0:
                total_unalloc += remaining
        if total_unalloc != 0:
            return u.inv(tid, "invalid_input")
        total_rem = 0
        rcount = 0
        for vendor in balances:
            for bal in balances[vendor]:
                if bal < 0:
                    return u.inv(tid, "invalid_input")
                if bal > 0:
                    total_rem += bal
                    rcount += 1
        if total_rem + total_applied != initial:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "remittance_count": rcount,
                "total_remittance_cents": total_rem, "applied_credit_cents": total_applied,
                "unallocated_credit_cents": 0, "all_positive": True}

    CHECK_FNS = {
        "fin-ap-1042s-foreign-vendor-tax": fn_check_vendor_tax,
        "fin-ap-ach-prenote-batch-gen": fn_check_ach_prenote,
        "fin-ap-check-stock-micr-audit": fn_check_check_stock,
        "fin-ap-client-billback-markup": fn_check_billback,
        "fin-ap-credit-memo-fifo-offset": fn_check_credit_fifo,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_mileage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("rates", "trips", "payout"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        for k in d.keys():
            if k not in {"rates", "trips", "payout"}:
                return u.inv(tid, "invalid_input")
        rates = d["rates"]
        if not isinstance(rates, list) or len(rates) < 1 or len(rates) > 20:
            return u.inv(tid, "invalid_input")
        table = []
        for item in rates:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            if set(item.keys()) - {"eff", "cents"} or "eff" not in item or "cents" not in item:
                return u.inv(tid, "invalid_input")
            e = u.parse_date(item["eff"])
            c = u.int_in(item["cents"], 0, 10000)
            if e is None or c is None:
                return u.inv(tid, "invalid_input")
            table.append((e, c))
        dates = [x[0] for x in table]
        if len(set(dates)) != len(dates):
            return u.inv(tid, "invalid_input")
        table.sort(key=lambda x: x[0])
        trips = d["trips"]
        if not isinstance(trips, list) or len(trips) < 1 or len(trips) > 50:
            return u.inv(tid, "invalid_input")
        legs = []
        for item in trips:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            if set(item.keys()) - {"day", "miles", "commute"}:
                return u.inv(tid, "invalid_input")
            if not all(k in item for k in ("day", "miles", "commute")):
                return u.inv(tid, "invalid_input")
            day = u.parse_date(item["day"])
            miles = u.int_in(item["miles"], 0, 100000)
            com = item["commute"]
            if day is None or miles is None or type(com) is not bool:
                return u.inv(tid, "invalid_input")
            legs.append((day, miles, com))
        pay = u.int_in(d["payout"], 0, 10 ** 12)
        if pay is None:
            return u.inv(tid, "invalid_input")
        paid, com_count = 0, 0
        for day, miles, com in legs:
            if com:
                com_count += 1
                continue
            picked = None
            for e, c in table:
                if e <= day and (picked is None or e > picked[0]):
                    picked = (e, c)
            if picked is None:
                return u.inv(tid, "invalid_input")
            paid += miles * picked[1]
        if paid != pay:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "payout_cents": paid,
                "reimbursed_cents": paid, "flagged_commute_legs": com_count,
                "leg_count": len(legs)}

    def fn_check_multipo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("lines", "recs", "prices"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        for k in d.keys():
            if k not in {"lines", "recs", "prices"}:
                return u.inv(tid, "invalid_input")
        prices = d["prices"]
        if not isinstance(prices, list) or len(prices) < 1 or len(prices) > 50:
            return u.inv(tid, "invalid_input")
        allowed_prices = {}
        for p in prices:
            if not isinstance(p, dict):
                return u.inv(tid, "invalid_input")
            if set(p.keys()) - {"po", "sku", "price"} or not all(k in p for k in ("po", "sku", "price")):
                return u.inv(tid, "invalid_input")
            po, sku = u.str_id(p["po"], 20), u.str_id(p["sku"], 20)
            price = u.int_in(p["price"], 0, 10 ** 9)
            if po is None or sku is None or price is None:
                return u.inv(tid, "invalid_input")
            if (po, sku) in allowed_prices:
                return u.inv(tid, "invalid_input")
            allowed_prices[(po, sku)] = price
        recs = d["recs"]
        if not isinstance(recs, list) or len(recs) < 1 or len(recs) > 100:
            return u.inv(tid, "invalid_input")
        received = {}
        for r in recs:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid_input")
            if set(r.keys()) - {"po", "sku", "qty"} or not all(k in r for k in ("po", "sku", "qty")):
                return u.inv(tid, "invalid_input")
            po, sku = u.str_id(r["po"], 20), u.str_id(r["sku"], 20)
            qty = u.int_in(r["qty"], 0, 10 ** 9)
            if po is None or sku is None or qty is None:
                return u.inv(tid, "invalid_input")
            received[(po, sku)] = received.get((po, sku), 0) + qty
        lines = d["lines"]
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 100:
            return u.inv(tid, "invalid_input")
        billed, total = {}, 0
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
            if key not in allowed_prices or allowed_prices[key] != price:
                return u.inv(tid, "invalid_input")
            billed[key] = billed.get(key, 0) + qty
            total += qty * price
        if len(billed) != len(received):
            return u.inv(tid, "invalid_input")
        for key, qty in billed.items():
            if key not in received or received[key] != qty:
                return u.inv(tid, "invalid_input")
        pos = set()
        for key in billed:
            pos.add(key[0])
        return {"task_id": tid, "status": "valid", "total_cents": total,
                "line_count": len(lines), "po_count": len(pos)}

    def fn_check_pospay(tid, d, u):
        import hashlib
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "account" not in d or d.get("account") is None:
            return u.need(tid, ["account"])
        for k in d.keys():
            if k not in {"account", "checks", "checks_csv"}:
                return u.inv(tid, "invalid_input")
        if u.str_id(d["account"], 20) is None:
            return u.inv(tid, "invalid_input")
        checks = d.get("checks")
        csv_text = d.get("checks_csv")
        if checks is None and csv_text is None:
            return u.need(tid, ["checks", "checks_csv"])
        items = []
        if checks is not None:
            if not isinstance(checks, list) or len(checks) < 1 or len(checks) > 50:
                return u.inv(tid, "invalid_input")
            for c in checks:
                if not isinstance(c, dict):
                    return u.inv(tid, "invalid_input")
                if set(c.keys()) - {"serial", "payee", "date", "amount", "void"}:
                    return u.inv(tid, "invalid_input")
                if not all(k in c for k in ("serial", "payee", "date", "amount", "void")):
                    return u.inv(tid, "invalid_input")
                s = u.str_id(c["serial"], 10)
                p = u.str_id(c["payee"], 30)
                dt = u.parse_date(c["date"])
                amt = u.int_in(c["amount"], 0, 10 ** 12 - 1)
                v = c["void"]
                if s is None or p is None or dt is None or amt is None or type(v) is not bool:
                    return u.inv(tid, "invalid_input")
                items.append((s, p, dt, amt, v))
        else:
            if not isinstance(csv_text, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(csv_text, ("serial", "payee", "date", "amount", "void"), 50)
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "invalid_input")
                s = u.str_id(row[0], 10)
                p = u.str_id(row[1], 30)
                dt = u.parse_date(row[2])
                amt = u.csv_int(row[3], 0, 10 ** 12 - 1)
                v = u.csv_bool(row[4])
                if s is None or p is None or dt is None or amt is None or v is None:
                    return u.inv(tid, "invalid_input")
                items.append((s, p, dt, amt, v))
        unique = set()
        for x in items:
            if x[0] in unique:
                return u.inv(tid, "invalid_input")
            unique.add(x[0])
        items.sort(key=lambda x: x[0])
        records = []
        tot = iss = vid = ic = vc = 0
        for s, p, dt, amt, v in items:
            line = f"{s:<10}{p:<30}{dt.isoformat():>10}{amt:0>12}{'V' if v else 'I'}"
            records.append(line)
            tot += amt
            if v:
                vc += 1
                vid += amt
            else:
                ic += 1
                iss += amt
        h = hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()
        return {"task_id": tid, "status": "valid", "record_count": len(records),
                "issue_count": ic, "void_count": vc, "total_cents": tot,
                "issued_cents": iss, "voided_cents": vid,
                "record_hash": h, "records": records}

    def fn_check_rebatecap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("tiers", "layers", "cap"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        for k in d.keys():
            if k not in {"tiers", "layers", "cap"}:
                return u.inv(tid, "invalid_input")
        tiers = d["tiers"]
        if not isinstance(tiers, list) or len(tiers) < 1 or len(tiers) > 20:
            return u.inv(tid, "invalid_input")
        bands = []
        for t in tiers:
            if not isinstance(t, dict):
                return u.inv(tid, "invalid_input")
            if set(t.keys()) - {"to", "bps"} or not all(k in t for k in ("to", "bps")):
                return u.inv(tid, "invalid_input")
            to = u.int_in(t["to"], 1, 10 ** 12)
            bps = u.int_in(t["bps"], 0, 10000)
            if to is None or bps is None:
                return u.inv(tid, "invalid_input")
            bands.append((to, bps))
        bands.sort(key=lambda x: x[0])
        for i in range(1, len(bands)):
            if bands[i][0] == bands[i - 1][0]:
                return u.inv(tid, "invalid_input")
        layers = d["layers"]
        if not isinstance(layers, list) or len(layers) < 1 or len(layers) > 100:
            return u.inv(tid, "invalid_input")
        parsed_layers = []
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
            parsed_layers.append((sku, kind, cost))
            total_cost += cost
        if total_cost == 0:
            return u.inv(tid, "invalid_input")
        cap = u.int_in(d["cap"], 0, 10 ** 12)
        if cap is None:
            return u.inv(tid, "invalid_input")
        rebate = 0
        low = 0
        for high, bps in bands:
            if total_cost > low:
                top = min(total_cost, high)
                if top > low:
                    rebate += u.div_he((top - low) * bps, 10000)
            low = high
        earned = min(rebate, cap)
        shares = []
        remainders = []
        for sku, kind, cost in parsed_layers:
            q, r = divmod(earned * cost, total_cost)
            shares.append(q)
            remainders.append(r)
        leftover = earned - sum(shares)
        rank = sorted(range(len(parsed_layers)), key=lambda i: (remainders[i], -i), reverse=True)
        for idx in rank[:leftover]:
            shares[idx] += 1
        allocs = []
        inv_total = 0
        for idx, (sku, kind, cost) in enumerate(parsed_layers):
            allocs.append({"sku": sku, "kind": kind, "credit_cents": shares[idx]})
            if kind == "inventory":
                inv_total += shares[idx]
        return {"task_id": tid, "status": "valid", "uncapped_rebate_cents": rebate,
                "earned_rebate_cents": earned, "capped": rebate > cap,
                "inventory_credit_cents": inv_total, "cogs_credit_cents": earned - inv_total,
                "layer_count": len(parsed_layers), "allocations": allocs}

    def fn_check_rebatetrueup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("accrued", "actual", "inv_bps"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        for k in d.keys():
            if k not in {"accrued", "actual", "inv_bps"}:
                return u.inv(tid, "invalid_input")
        accrued = d["accrued"]
        if not isinstance(accrued, list) or len(accrued) < 1 or len(accrued) > 100:
            return u.inv(tid, "invalid_input")
        est = {}
        for a in accrued:
            if not isinstance(a, dict):
                return u.inv(tid, "invalid_input")
            if set(a.keys()) - {"sup", "amt"} or not all(k in a for k in ("sup", "amt")):
                return u.inv(tid, "invalid_input")
            sup = u.str_id(a["sup"], 30)
            amt = u.int_in(a["amt"], 0, 10 ** 12)
            if sup is None or amt is None:
                return u.inv(tid, "invalid_input")
            est[sup] = est.get(sup, 0) + amt
        actual = d["actual"]
        if not isinstance(actual, list) or len(actual) < 1 or len(actual) > 100:
            return u.inv(tid, "invalid_input")
        got = {}
        for a in actual:
            if not isinstance(a, dict):
                return u.inv(tid, "invalid_input")
            if set(a.keys()) - {"sup", "credit"} or not all(k in a for k in ("sup", "credit")):
                return u.inv(tid, "invalid_input")
            sup = u.str_id(a["sup"], 30)
            credit = u.int_in(a["credit"], 0, 10 ** 12)
            if sup is None or credit is None:
                return u.inv(tid, "invalid_input")
            got[sup] = got.get(sup, 0) + credit
        bps = u.int_in(d["inv_bps"], 0, 10000)
        if bps is None:
            return u.inv(tid, "invalid_input")
        keys = sorted(list(set(est.keys()) | set(got.keys())))
        entries = []
        tot = 0
        inv_tot = 0
        for sup in keys:
            diff = got.get(sup, 0) - est.get(sup, 0)
            inv = u.div_he(diff * bps, 10000)
            entry = {"supplier": sup, "trueup_cents": diff,
                     "inventory_trueup_cents": inv, "cogs_trueup_cents": diff - inv}
            entries.append(entry)
            tot += diff
            inv_tot += inv
        return {"task_id": tid, "status": "valid", "entries": entries,
                "trueup_cents": tot, "inventory_trueup_cents": inv_tot,
                "cogs_trueup_cents": tot - inv_tot}

    CHECK_FNS = {
        "fin-ap-mileage-rate-year-split": fn_check_mileage,
        "fin-ap-multi-po-single-invoice": fn_check_multipo,
        "fin-ap-positive-pay-issue-file": fn_check_pospay,
        "fin-ap-rebate-accrual-cap-alloc": fn_check_rebatecap,
        "fin-ap-rebate-accrual-trueup": fn_check_rebatetrueup,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_ses(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("sow_cap_cents", "rate_cents", "ses_id", "ses_hours", "ses_status", "billed_hours", "billed_rate_cents")
        miss = [x for x in req if x not in d]
        if miss:
            return u.need(tid, miss)
        ok = set(req) | {"prior_billed_cents"}
        for key in d:
            if key not in ok:
                return u.inv(tid, "unknown_field")
        cap = u.int_in(d["sow_cap_cents"], 0, 10**15)
        rate = u.int_in(d["rate_cents"], 1, 10**12)
        ses_id = u.str_id(d["ses_id"], 80)
        ses_h = u.int_in(d["ses_hours"], 0, 10**9)
        status = d["ses_status"]
        bill_h = u.int_in(d["billed_hours"], 0, 10**9)
        bill_r = u.int_in(d["billed_rate_cents"], 1, 10**12)
        prior = u.int_in(d.get("prior_billed_cents", 0), 0, 10**15)
        if None in (cap, rate, ses_h, bill_h, bill_r, prior):
            return u.inv(tid, "bad_number")
        if ses_id is None:
            return u.inv(tid, "bad_ses_id")
        if status != "approved":
            return u.inv(tid, "ses_not_approved")
        if bill_r != rate:
            return u.inv(tid, "rate_mismatch")
        if bill_h > ses_h:
            return u.inv(tid, "hours_exceed_ses")
        billed = bill_h * rate
        total = billed + prior
        if total > cap:
            return u.inv(tid, "sow_cap_exceeded")
        return {"task_id": tid, "status": "valid", "ses_id": ses_id, "billed_cents": billed,
                "prior_billed_cents": prior, "total_billed_cents": total, "remaining_cap_cents": cap - total}

    def fn_check_alloc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        miss = [f for f in ("total_cents",) if f not in d]
        if "dept_rows" not in d and "dept_csv" not in d:
            miss.append("dept_rows")
        if miss:
            return u.need(tid, miss)
        ok = {"total_cents", "dept_rows", "dept_csv"}
        for k in d:
            if k not in ok:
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
        qr = [divmod(total * p, 10000) for _, p in active_rows]
        base = [x[0] for x in qr]
        rem = [x[1] for x in qr]
        left = total - sum(base)
        order = sorted(range(len(active_rows)), key=lambda i: (-rem[i], -active_rows[i][1], active_rows[i][0]))
        for i in order[:left]:
            base[i] += 1
        alloc = [{"dept": active_rows[i][0], "pct_bps": active_rows[i][1], "amount_cents": base[i]} for i in range(len(active_rows))]
        return {"task_id": tid, "status": "valid", "total_cents": total, "allocations": alloc}

    def fn_check_folio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("room_cents", "room_tax_cents", "meals_cents", "personal_cents", "meal_cap_cents", "points_cents", "cash_cents")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        allowed_keys = set(req)
        for k in d:
            if k not in allowed_keys:
                return u.inv(tid, "unknown_field")
        room = u.int_in(d["room_cents"], 0, 10**15)
        tax = u.int_in(d["room_tax_cents"], 0, 10**15)
        meals = u.int_in(d["meals_cents"], 0, 10**15)
        personal = u.int_in(d["personal_cents"], 0, 10**15)
        cap = u.int_in(d["meal_cap_cents"], 0, 10**15)
        points = u.int_in(d["points_cents"], 0, 10**15)
        cash = u.int_in(d["cash_cents"], 0, 10**15)
        if None in (room, tax, meals, personal, cap, points, cash):
            return u.inv(tid, "bad_number")
        if room + tax + meals + personal != cash + points:
            return u.inv(tid, "tender_mismatch")
        meals_ok = meals if meals < cap else cap
        allowed = room + tax + meals_ok
        applied = points if points < allowed else allowed
        return {"task_id": tid, "status": "valid", "allowed_before_points_cents": allowed,
                "deductible_meals_cents": meals_ok, "points_applied_cents": applied,
                "net_claim_cents": allowed - applied, "excluded_personal_cents": personal}

    def fn_check_g703(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        missing = [f for f in ("lines", "retainage_bps") if f not in d]
        if missing:
            return u.need(tid, missing)
        allowed = {"lines", "retainage_bps"}
        for k in d:
            if k not in allowed:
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
            if None in (lid, sched, billed, stored):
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

    def fn_check_coi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        miss = [f for f in ("pay_date", "batch_total_cents") if f not in d]
        if "vendors" not in d and "vendors_csv" not in d:
            miss.append("vendors")
        if miss:
            return u.need(tid, miss)
        ok = {"pay_date", "batch_total_cents", "vendors", "vendors_csv"}
        for k in d:
            if k not in ok:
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

    CHECK_FNS = {T_SES: fn_check_ses, T_ALLOC: fn_check_alloc, T_FOLIO: fn_check_folio, T_G703: fn_check_g703, T_COI: fn_check_coi}
    return CHECK_FNS


def _init_b3():
    def fn_check_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("state", "amount_cents", "surcharge_cents", "mdr_bp", "network")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        s = u.str_id(d.get("state"), 8)
        n = u.str_id(d.get("network"), 16)
        a = u.int_in(d.get("amount_cents"), 0, 100000000000)
        sc = u.int_in(d.get("surcharge_cents"), 0, 100000000000)
        mb = u.int_in(d.get("mdr_bp"), 0, 10000)
        if s is None or n is None or a is None or sc is None or mb is None:
            return u.inv(tid, "BAD_FIELD")
        s = s.upper()
        n = n.lower()
        if len(s) != 2 or not s.isalpha() or not s.isascii():
            return u.inv(tid, "BAD_FIELD")
        if n not in ("visa", "mastercard", "amex", "discover"):
            return u.inv(tid, "BAD_FIELD")
        if n in ("visa", "mastercard"):
            cap = 300
        else:
            cap = 400
        c1 = u.div_he(a * mb, 10000)
        c2 = u.div_he(a * cap, 10000)
        allow = c1 if c1 <= c2 else c2
        if s in ("CT", "MA", "ME", "PR"):
            j = "prohibited"
            ok = sc == 0
        elif s == "NY":
            j = "restricted_display"
            ok = sc <= allow
        else:
            j = "standard"
            ok = sc <= allow
        return {"task_id": tid, "status": "valid", "jurisdiction": j, "cap_bp": cap, "allowed_cents": allow, "compliant": ok}

    def fn_check_freight(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "threshold_cents" not in d:
            return u.need(tid, ["threshold_cents"])
        th = u.int_in(d.get("threshold_cents"), 0, 100000000000)
        if th is None:
            return u.inv(tid, "BAD_FIELD")
        data = []
        if "items" in d:
            its = d.get("items")
            if not isinstance(its, list) or len(its) > 50:
                return u.inv(tid, "BAD_FIELD")
            for x in its:
                if not isinstance(x, dict):
                    return u.inv(tid, "BAD_ROW")
                t = u.str_id(x.get("tracking"), 80)
                inv = u.int_in(x.get("invoice_cents"), 0, 100000000000)
                bil = u.int_in(x.get("billed_cents"), 0, 100000000000)
                bb = x.get("billable")
                if not isinstance(bb, bool):
                    return u.inv(tid, "BAD_ROW")
                if t is None or inv is None or bil is None:
                    return u.inv(tid, "BAD_ROW")
                data.append((t, inv, bil, bb))
        elif "items_csv" in d:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            table = u.parse_csv(raw, ("tracking", "invoice_cents", "billed_cents", "billable"), max_rows=50)
            if table is None:
                return u.inv(tid, "BAD_CSV")
            for r in table:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "BAD_ROW")
                t = u.str_id(r[0], 80)
                inv = u.csv_int(r[1], 0, 100000000000)
                bil = u.csv_int(r[2], 0, 100000000000)
                bb = u.csv_bool(r[3])
                if t is None or inv is None or bil is None or bb is None:
                    return u.inv(tid, "BAD_ROW")
                data.append((t, inv, bil, bb))
        else:
            return u.need(tid, ["items"])
        out = []
        tot = 0
        for t, inv, bil, bb in data:
            if bb:
                dv = bil - inv
                m = dv if dv >= 0 else -dv
                if m > th:
                    out.append({"tracking": t, "invoice_cents": inv, "billed_cents": bil, "variance_cents": dv})
                    tot += dv
        return {"task_id": tid, "status": "valid", "threshold_cents": th, "count": len(out), "total_variance_cents": tot, "lines": out}

    def fn_check_commiss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [k for k in ("ae_bp", "se_bp", "channel_bp") if k not in d]
        if miss:
            return u.need(tid, miss)
        a = u.int_in(d.get("ae_bp"), 0, 10000)
        s = u.int_in(d.get("se_bp"), 0, 10000)
        c = u.int_in(d.get("channel_bp"), 0, 10000)
        if a is None or s is None or c is None:
            return u.inv(tid, "BAD_FIELD")
        if a + s + c != 10000:
            return u.inv(tid, "BAD_SPLIT")
        data = []
        if "receipts" in d:
            rs = d.get("receipts")
            if not isinstance(rs, list) or len(rs) > 50:
                return u.inv(tid, "BAD_FIELD")
            for x in rs:
                if not isinstance(x, dict):
                    return u.inv(tid, "BAD_ROW")
                rid = u.str_id(x.get("receipt_id"), 80)
                col = u.int_in(x.get("collected_cents"), 0, 1000000000000)
                wo = u.int_in(x.get("writeoff_cents"), 0, 1000000000000)
                cm = u.int_in(x.get("credit_memo_cents"), 0, 1000000000000)
                cl = x.get("cleared")
                if not isinstance(cl, bool):
                    return u.inv(tid, "BAD_ROW")
                if rid is None or col is None or wo is None or cm is None:
                    return u.inv(tid, "BAD_ROW")
                data.append((rid, col, wo, cm, cl))
        elif "receipts_csv" in d:
            raw = d.get("receipts_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            table = u.parse_csv(raw, ("receipt_id", "collected_cents", "writeoff_cents", "credit_memo_cents", "cleared"), max_rows=50)
            if table is None:
                return u.inv(tid, "BAD_CSV")
            for r in table:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "BAD_ROW")
                rid = u.str_id(r[0], 80)
                col = u.csv_int(r[1], 0, 1000000000000)
                wo = u.csv_int(r[2], 0, 1000000000000)
                cm = u.csv_int(r[3], 0, 1000000000000)
                cl = u.csv_bool(r[4])
                if rid is None or col is None or wo is None or cm is None or cl is None:
                    return u.inv(tid, "BAD_ROW")
                data.append((rid, col, wo, cm, cl))
        else:
            return u.need(tid, ["receipts"])
        base = 0
        for rid, col, wo, cm, cl in data:
            if cl:
                n = col - wo - cm
                if n < 0:
                    return u.inv(tid, "BAD_ROW")
                base += n
        weights = (a, s, c)
        alloc = [0, 0, 0]
        order = []
        for idx, w in enumerate(weights):
            quot, rem = divmod(base * w, 10000)
            alloc[idx] = quot
            if w > 0:
                order.append((rem, idx))
        rem_cents = base - sum(alloc)
        order.sort(key=lambda pair: (-pair[0], pair[1]))
        for k in range(rem_cents):
            alloc[order[k][1]] += 1
        ae, se, ch = alloc
        return {"task_id": tid, "status": "valid", "commissionable_cents": base, "ae_cents": ae, "se_cents": se, "channel_cents": ch, "tie_ok": ae + se + ch == base}

    def fn_check_margin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        missing = [k for k in ("list_cents", "margin_bp", "registered") if k not in d]
        if missing:
            return u.need(tid, missing)
        lst = u.int_in(d.get("list_cents"), 0, 1000000000000)
        bp = u.int_in(d.get("margin_bp"), 0, 10000)
        reg = d.get("registered")
        if lst is None or bp is None or not isinstance(reg, bool):
            return u.inv(tid, "BAD_FIELD")
        e = bp if reg else 0
        disc = u.div_he(lst * e, 10000)
        net = lst - disc
        return {"task_id": tid, "status": "valid", "list_cents": lst, "discount_bp": e, "discount_cents": disc, "net_cents": net, "reconciled": True}

    def fn_check_co(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("co_number", "labor_cents", "material_cents", "overhead_bp", "profit_bp", "bond_bp")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        co = u.str_id(d.get("co_number"), 80)
        lab = u.int_in(d.get("labor_cents"), 0, 1000000000000)
        mat = u.int_in(d.get("material_cents"), 0, 1000000000000)
        ohb = u.int_in(d.get("overhead_bp"), 0, 10000)
        prb = u.int_in(d.get("profit_bp"), 0, 10000)
        bdb = u.int_in(d.get("bond_bp"), 0, 10000)
        if co is None or lab is None or mat is None or ohb is None or prb is None or bdb is None:
            return u.inv(tid, "BAD_FIELD")
        direct = lab + mat
        oh = u.div_he(direct * ohb, 10000)
        w1 = direct + oh
        pr = u.div_he(w1 * prb, 10000)
        w2 = w1 + pr
        bd = u.div_he(w2 * bdb, 10000)
        total = w2 + bd
        return {"task_id": tid, "status": "valid", "co_number": co, "direct_cents": direct, "overhead_cents": oh, "profit_cents": pr, "bond_cents": bd, "total_cents": total}

    CHECK_FNS = {
        "fin-ar-card-surcharge-cap-audit": fn_check_card,
        "fin-ar-carrier-freight-rebill": fn_check_freight,
        "fin-ar-cash-collected-commiss": fn_check_commiss,
        "fin-ar-channel-reseller-margin": fn_check_margin,
        "fin-ar-co-unit-rate-ohp-bill": fn_check_co,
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
