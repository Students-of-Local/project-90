#!/usr/bin/env python3
"""Deterministic renderer for prop-ins-edu-gov-suite-a."""
from __future__ import annotations
import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any
WORKFLOWS = {
    "gov-re-unit-turn-budget-variance",
    "gov-re-tax-appeal-equity-grid",
    "gov-re-workorder-sla-countdown",
    "gov-re-vendor-coi-w9-dispatch",
    "gov-re-vacant-winterization-log",
    "gov-ins-wc-ttd-aww-weekly-cap",
    "gov-ins-xact-scope-op-tieout",
    "gov-ins-producer-ce-deficit-chk",
    "gov-ins-producer-new-renew-tier",
    "gov-ins-wc-posting-mod-delivery",
    "gov-edu-ctt-item-discrimination",
    "gov-edu-weighted-drop-lowest-calc",
    "gov-edu-exam-curve-zscore-clamp",
    "gov-edu-interrater-calibration",
    "gov-edu-bloom-objective-align",
    "gov-edu-excused-weight-rebalance",
    "gov-edu-grad-time-to-degree-clock",
    "gov-edu-admissions-file-rubric",
    "gov-edu-study-pomodoro-hour-tie",
    "gov-edu-error-log-retest-sched",
}
def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"dup:{key}")
        out[key] = value
    return out
def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"const:{token}")
def _parse_json(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_reject_duplicate_keys, parse_constant=_reject_json_constant)
def _is_int(value: Any) -> bool:
    return type(value) is int
def _is_num_text(text: str) -> bool:
    return len(text) > 0 and all("0" <= ch <= "9" for ch in text)
def _is_signed_num_text(text: str) -> bool:
    if len(text) == 0:
        return False
    if text[0] == "-":
        return len(text) > 1 and _is_num_text(text[1:])
    return _is_num_text(text)
def _as_text(value: Any) -> str | None:
    if type(value) is not str:
        return None
    if len(value) == 0 or value != value.strip():
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return None
    return value
def _as_date(value: Any) -> str | None:
    text = _as_text(value)
    if text is None or len(text) != 10:
        return None
    if text[4] != "-" or text[7] != "-":
        return None
    y, m, d = text[0:4], text[5:7], text[8:10]
    if not (_is_num_text(y) and _is_num_text(m) and _is_num_text(d)):
        return None
    yi, mi, di = int(y), int(m), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12 or di < 1 or di > 31:
        return None
    if mi in (4, 6, 9, 11) and di > 30:
        return None
    if mi == 2:
        leap = (yi % 4 == 0 and (yi % 100 != 0 or yi % 400 == 0))
        if di > (29 if leap else 28):
            return None
    return text
def _date_ord(date_text: str) -> int:
    y = int(date_text[0:4])
    m = int(date_text[5:7])
    d = int(date_text[8:10])
    if m <= 2:
        y -= 1
        m += 12
    return 365 * y + y // 4 - y // 100 + y // 400 + (153 * (m - 3) + 2) // 5 + d - 306
def _day_diff(later: str, earlier: str) -> int:
    return _date_ord(later) - _date_ord(earlier)
def _add_days(date_text: str, days: int) -> str:
    y = int(date_text[0:4])
    m = int(date_text[5:7])
    d = int(date_text[8:10])
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    jdn = d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045
    j = jdn + days
    f = j + 1401 + (((4 * j + 274277) // 146097) * 3) // 4 - 38
    e = 4 * f + 3
    g = (e % 1461) // 4
    h = 5 * g + 2
    day = (h % 153) // 5 + 1
    month = ((h // 153 + 2) % 12) + 1
    year = e // 1461 - 4716 + (14 - month) // 12
    return f"{year:04d}-{month:02d}-{day:02d}"
def _add_years(date_text: str, years: int) -> str:
    y = int(date_text[0:4]) + years
    m = date_text[5:7]
    d = date_text[8:10]
    candidate = f"{y:04d}-{m}-{d}"
    if _as_date(candidate) is None and m == "02" and d == "29":
        return f"{y:04d}-02-28"
    return candidate
def _q_money_cents(numerator: int, denominator: int) -> int:
    if denominator == 0:
        raise ValueError("bad_input")
    neg = (numerator < 0) != (denominator < 0)
    n = abs(numerator)
    d = abs(denominator)
    q = n // d
    r = n % d
    if r * 2 >= d:
        q += 1
    return -q if neg else q
def _q_decimal(value: Decimal, places: str) -> str:
    return str(value.quantize(Decimal(places), rounding=ROUND_HALF_UP))
def _split_pipe(text: str) -> list[str]:
    if text == "":
        return []
    return text.split("|")
def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}
def _invalid(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}
def _wf_turn_budget(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["unit_id", "budget_cents", "target_days", "actual_days", "bills"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    unit_id = _as_text(fields["unit_id"])
    budget = fields["budget_cents"]
    target_days = fields["target_days"]
    actual_days = fields["actual_days"]
    bills_text = _as_text(fields["bills"])
    if unit_id is None or not _is_int(budget) or not _is_int(target_days) or not _is_int(actual_days) or bills_text is None:
        return _invalid(wf)
    if budget < 0 or target_days < 0 or actual_days < 0:
        return _invalid(wf)
    parts = _split_pipe(bills_text)
    bill_items: list[dict[str, Any]] = []
    total = 0
    for part in parts:
        if part.count(":") != 1:
            return _invalid(wf)
        name, amt_text = part.split(":")
        name = name.strip()
        if name == "" or name != name.strip() or not _is_signed_num_text(amt_text):
            return _invalid(wf)
        amt = int(amt_text)
        if amt < 0:
            return _invalid(wf)
        total += amt
        bill_items.append({"name": name, "amount_cents": amt})
    bill_items.sort(key=lambda x: (x["name"], x["amount_cents"]))
    variance = total - budget
    over_budget = total > budget
    return {
        "task_id": wf,
        "status": "valid",
        "unit_id": unit_id,
        "total_cents": total,
        "budget_cents": budget,
        "variance_cents": variance,
        "over_budget": over_budget,
        "target_days": target_days,
        "actual_days": actual_days,
        "days_down_delta": actual_days - target_days,
        "bill_count": len(bill_items),
        "bills": bill_items,
    }
def _wf_tax_equity(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["subject_id", "subject_sqft", "subject_assessed_cents", "comps"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    subject_id = _as_text(fields["subject_id"])
    subject_sqft = fields["subject_sqft"]
    subject_assessed = fields["subject_assessed_cents"]
    comps_text = _as_text(fields["comps"])
    if subject_id is None or not _is_int(subject_sqft) or not _is_int(subject_assessed) or comps_text is None:
        return _invalid(wf)
    if subject_sqft <= 0 or subject_assessed < 0:
        return _invalid(wf)
    subject_rate = _q_money_cents(subject_assessed * 100, subject_sqft)  # cents per sqft *100? no
    subject_cps = (Decimal(subject_assessed) / Decimal(subject_sqft))
    subject_cps_s = _q_decimal(subject_cps, "0.01")
    comps: list[dict[str, Any]] = []
    for part in _split_pipe(comps_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        cid, sqft_t, assessed_t = [p.strip() for p in pieces]
        if cid == "" or not _is_num_text(sqft_t) or not _is_num_text(assessed_t):
            return _invalid(wf)
        sqft = int(sqft_t)
        assessed = int(assessed_t)
        if sqft <= 0:
            return _invalid(wf)
        cps = Decimal(assessed) / Decimal(sqft)
        comps.append({
            "comp_id": cid,
            "sqft": sqft,
            "assessed_cents": assessed,
            "cents_per_sqft": _q_decimal(cps, "0.01"),
        })
    comps.sort(key=lambda x: (x["comp_id"], x["assessed_cents"]))
    comp_vals = [Decimal(c["cents_per_sqft"]) for c in comps]
    median_cps = "0.00"
    if comp_vals:
        comp_vals_sorted = sorted(comp_vals)
        n = len(comp_vals_sorted)
        mid = n // 2
        if n % 2 == 1:
            median = comp_vals_sorted[mid]
        else:
            median = (comp_vals_sorted[mid - 1] + comp_vals_sorted[mid]) / Decimal(2)
        median_cps = _q_decimal(median, "0.01")
    suggested = subject_assessed
    if comp_vals:
        median_dec = Decimal(median_cps)
        suggested = int((median_dec * Decimal(subject_sqft)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    reduction = subject_assessed - suggested
    if reduction < 0:
        reduction = 0
    return {
        "task_id": wf,
        "status": "valid",
        "subject_id": subject_id,
        "subject_sqft": subject_sqft,
        "subject_assessed_cents": subject_assessed,
        "subject_cents_per_sqft": subject_cps_s,
        "comp_median_cents_per_sqft": median_cps,
        "suggested_assessed_cents": suggested,
        "suggested_reduction_cents": reduction,
        "comp_count": len(comps),
        "comps": comps,
    }
def _wf_workorder_sla(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["report_date", "tickets", "sla_days"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    report_date = _as_date(fields["report_date"])
    tickets_text = _as_text(fields["tickets"])
    sla_text = _as_text(fields["sla_days"])
    if report_date is None or tickets_text is None or sla_text is None:
        return _invalid(wf)
    sla_map: dict[str, int] = {}
    for part in _split_pipe(sla_text):
        if part.count(":") != 1:
            return _invalid(wf)
        prio, days_t = part.split(":")
        prio = prio.strip().lower()
        if prio not in ("high", "medium", "low") or not _is_num_text(days_t):
            return _invalid(wf)
        sla_map[prio] = int(days_t)
    if set(sla_map.keys()) != {"high", "medium", "low"}:
        return _invalid(wf)
    rows: list[dict[str, Any]] = []
    breached = 0
    open_count = 0
    for part in _split_pipe(tickets_text):
        pieces = part.split(":")
        if len(pieces) != 4:
            return _invalid(wf)
        tid, opened, prio, state = [p.strip() for p in pieces]
        opened_d = _as_date(opened)
        prio_n = prio.lower()
        state_n = state.lower()
        if tid == "" or opened_d is None or prio_n not in sla_map or state_n not in ("open", "closed"):
            return _invalid(wf)
        age = _day_diff(report_date, opened_d)
        if age < 0:
            return _invalid(wf)
        limit = sla_map[prio_n]
        is_breached = (state_n == "open" and age > limit)
        if is_breached:
            breached += 1
        if state_n == "open":
            open_count += 1
        rows.append({
            "ticket_id": tid,
            "opened_date": opened_d,
            "priority": prio_n,
            "state": state_n,
            "age_days": age,
            "sla_days": limit,
            "breached": is_breached,
        })
    rows.sort(key=lambda x: (x["ticket_id"], x["opened_date"]))
    return {
        "task_id": wf,
        "status": "valid",
        "report_date": report_date,
        "ticket_count": len(rows),
        "open_count": open_count,
        "breached_count": breached,
        "tickets": rows,
    }
def _wf_vendor_coi(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["as_of_date", "vendors"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    as_of = _as_date(fields["as_of_date"])
    vendors_text = _as_text(fields["vendors"])
    if as_of is None or vendors_text is None:
        return _invalid(wf)
    rows: list[dict[str, Any]] = []
    blocked = 0
    for part in _split_pipe(vendors_text):
        pieces = part.split(":")
        if len(pieces) != 4:
            return _invalid(wf)
        vid, coi_exp, w9, lic = [p.strip() for p in pieces]
        coi = _as_date(coi_exp)
        w9_n = w9.lower()
        lic_n = lic.lower()
        if vid == "" or coi is None or w9_n not in ("yes", "no") or lic_n not in ("active", "expired", "missing"):
            return _invalid(wf)
        coi_valid = _day_diff(coi, as_of) >= 0
        dispatch_allowed = coi_valid and (w9_n == "yes") and (lic_n == "active")
        reasons: list[str] = []
        if not coi_valid:
            reasons.append("coi_expired")
        if w9_n != "yes":
            reasons.append("missing_w9")
        if lic_n != "active":
            reasons.append("license_" + lic_n)
        if not dispatch_allowed:
            blocked += 1
        rows.append({
            "vendor_id": vid,
            "coi_expiry": coi,
            "coi_valid": coi_valid,
            "w9_on_file": w9_n == "yes",
            "license_status": lic_n,
            "dispatch_allowed": dispatch_allowed,
            "block_reasons": reasons,
        })
    rows.sort(key=lambda x: x["vendor_id"])
    return {
        "task_id": wf,
        "status": "valid",
        "as_of_date": as_of,
        "vendor_count": len(rows),
        "blocked_count": blocked,
        "vendors": rows,
    }
def _wf_winterization(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["freeze_alert", "units"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    freeze_alert = fields["freeze_alert"]
    units_text = _as_text(fields["units"])
    if type(freeze_alert) is not bool or units_text is None:
        return _invalid(wf)
    rows: list[dict[str, Any]] = []
    noncompliant = 0
    for part in _split_pipe(units_text):
        pieces = part.split(":")
        if len(pieces) != 4:
            return _invalid(wf)
        uid, vacant_s, heat_s, drip_s = [p.strip() for p in pieces]
        vacant_n = vacant_s.lower()
        heat_n = heat_s.lower()
        drip_n = drip_s.lower()
        if uid == "" or vacant_n not in ("yes", "no") or heat_n not in ("on", "off") or drip_n not in ("yes", "no"):
            return _invalid(wf)
        vacant = vacant_n == "yes"
        heat_on = heat_n == "on"
        drip = drip_n == "yes"
        compliant = True
        issues: list[str] = []
        if freeze_alert and vacant:
            if not heat_on:
                compliant = False
                issues.append("heat_off")
            if not drip:
                compliant = False
                issues.append("no_drip")
        if not compliant:
            noncompliant += 1
        rows.append({
            "unit_id": uid,
            "vacant": vacant,
            "heat_on": heat_on,
            "drip_set": drip,
            "compliant": compliant,
            "issues": issues,
        })
    rows.sort(key=lambda x: x["unit_id"])
    return {
        "task_id": wf,
        "status": "valid",
        "freeze_alert": freeze_alert,
        "unit_count": len(rows),
        "noncompliant_count": noncompliant,
        "units": rows,
    }
def _wf_wc_ttd(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["claimant_id", "min_weekly_cents", "max_weekly_cents", "comp_rate_bp", "wages"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    claimant = _as_text(fields["claimant_id"])
    min_w = fields["min_weekly_cents"]
    max_w = fields["max_weekly_cents"]
    rate_bp = fields["comp_rate_bp"]
    wages_text = _as_text(fields["wages"])
    if claimant is None or not _is_int(min_w) or not _is_int(max_w) or not _is_int(rate_bp) or wages_text is None:
        return _invalid(wf)
    if min_w < 0 or max_w < min_w or rate_bp < 0 or rate_bp > 10000:
        return _invalid(wf)
    wage_rows: list[dict[str, Any]] = []
    total = 0
    for part in _split_pipe(wages_text):
        if part.count(":") != 1:
            return _invalid(wf)
        week, amt_t = part.split(":")
        week = week.strip()
        if not _is_num_text(week) or not _is_num_text(amt_t):
            return _invalid(wf)
        wk = int(week)
        amt = int(amt_t)
        if wk < 1 or wk > 52 or amt < 0:
            return _invalid(wf)
        total += amt
        wage_rows.append({"week": wk, "gross_cents": amt})
    wage_rows.sort(key=lambda x: x["week"])
    if len(wage_rows) == 0:
        return _invalid(wf)
    aww = _q_money_cents(total, 52)
    raw_ttd = _q_money_cents(aww * rate_bp, 10000)
    capped_ttd = raw_ttd
    if capped_ttd < min_w:
        capped_ttd = min_w
    if capped_ttd > max_w:
        capped_ttd = max_w
    cap_applied = "none"
    if raw_ttd < min_w:
        cap_applied = "min"
    elif raw_ttd > max_w:
        cap_applied = "max"
    return {
        "task_id": wf,
        "status": "valid",
        "claimant_id": claimant,
        "weeks_count": len(wage_rows),
        "total_wages_cents": total,
        "aww_cents": aww,
        "comp_rate_bp": rate_bp,
        "raw_ttd_cents": raw_ttd,
        "weekly_ttd_cents": capped_ttd,
        "cap_applied": cap_applied,
        "wages": wage_rows,
    }
def _wf_xact_scope(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["claim_id", "items", "tax_rate_bp", "overhead_pct", "profit_pct"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    claim_id = _as_text(fields["claim_id"])
    items_text = _as_text(fields["items"])
    tax_bp = fields["tax_rate_bp"]
    oh = fields["overhead_pct"]
    profit = fields["profit_pct"]
    if claim_id is None or items_text is None or not _is_int(tax_bp) or not _is_int(oh) or not _is_int(profit):
        return _invalid(wf)
    if tax_bp < 0 or tax_bp > 5000 or oh not in (0, 10) or profit not in (0, 10):
        return _invalid(wf)
    rows = []
    rcv_total = 0
    dep_total = 0
    for part in _split_pipe(items_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        desc, rcv_t, dep_t = [p.strip() for p in pieces]
        if desc == "" or not _is_num_text(rcv_t) or not _is_num_text(dep_t):
            return _invalid(wf)
        rcv = int(rcv_t)
        dep = int(dep_t)
        if dep > rcv:
            return _invalid(wf)
        acv = rcv - dep
        rcv_total += rcv
        dep_total += dep
        rows.append({"description": desc, "rcv_cents": rcv, "depreciation_cents": dep, "acv_cents": acv})
    rows.sort(key=lambda x: (x["description"], x["rcv_cents"]))
    acv_total = rcv_total - dep_total
    tax_cents = _q_money_cents(acv_total * tax_bp, 10000)
    op_base = acv_total
    overhead_cents = _q_money_cents(op_base * oh, 100)
    profit_cents = _q_money_cents(op_base * profit, 100)
    net_claim = acv_total + tax_cents + overhead_cents + profit_cents
    return {
        "task_id": wf,
        "status": "valid",
        "claim_id": claim_id,
        "item_count": len(rows),
        "rcv_total_cents": rcv_total,
        "depreciation_total_cents": dep_total,
        "acv_total_cents": acv_total,
        "tax_cents": tax_cents,
        "overhead_cents": overhead_cents,
        "profit_cents": profit_cents,
        "net_claim_cents": net_claim,
        "items": rows,
    }
def _wf_producer_ce(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["producer_id", "cycle_hours_required", "ethics_required", "flood_required", "ltc_required", "courses"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    pid = _as_text(fields["producer_id"])
    req_total = fields["cycle_hours_required"]
    req_ethics = fields["ethics_required"]
    req_flood = fields["flood_required"]
    req_ltc = fields["ltc_required"]
    courses_text = _as_text(fields["courses"])
    vals = [req_total, req_ethics, req_flood, req_ltc]
    if pid is None or courses_text is None or any(not _is_int(v) or v < 0 or v > 200 for v in vals):
        return _invalid(wf)
    rows = []
    total = 0
    ethics = 0
    flood = 0
    ltc = 0
    for part in _split_pipe(courses_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        code, hrs_t, cat = [p.strip() for p in pieces]
        cat_n = cat.lower()
        if code == "" or not _is_num_text(hrs_t) or cat_n not in ("general", "ethics", "flood", "ltc"):
            return _invalid(wf)
        hrs = int(hrs_t)
        if hrs < 0 or hrs > 100:
            return _invalid(wf)
        total += hrs
        if cat_n == "ethics":
            ethics += hrs
        elif cat_n == "flood":
            flood += hrs
        elif cat_n == "ltc":
            ltc += hrs
        rows.append({"course_code": code, "hours": hrs, "category": cat_n})
    rows.sort(key=lambda x: (x["course_code"], x["category"]))
    deficits = {
        "total_hours_deficit": max(0, req_total - total),
        "ethics_hours_deficit": max(0, req_ethics - ethics),
        "flood_hours_deficit": max(0, req_flood - flood),
        "ltc_hours_deficit": max(0, req_ltc - ltc),
    }
    compliant = all(v == 0 for v in deficits.values())
    return {
        "task_id": wf,
        "status": "valid",
        "producer_id": pid,
        "completed_total_hours": total,
        "completed_ethics_hours": ethics,
        "completed_flood_hours": flood,
        "completed_ltc_hours": ltc,
        **deficits,
        "compliant": compliant,
        "courses": rows,
    }
def _wf_producer_renewal(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["producer_id", "new_rate_bp", "renewal_rate_bp", "receipts"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    pid = _as_text(fields["producer_id"])
    new_rate = fields["new_rate_bp"]
    ren_rate = fields["renewal_rate_bp"]
    receipts_text = _as_text(fields["receipts"])
    if pid is None or not _is_int(new_rate) or not _is_int(ren_rate) or receipts_text is None:
        return _invalid(wf)
    if new_rate < 0 or new_rate > 10000 or ren_rate < 0 or ren_rate > 10000:
        return _invalid(wf)
    rows = []
    new_premium = 0
    renewal_premium = 0
    for part in _split_pipe(receipts_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        pol, kind, prem_t = [p.strip() for p in pieces]
        kind_n = kind.lower()
        if pol == "" or kind_n not in ("new", "renewal") or not _is_num_text(prem_t):
            return _invalid(wf)
        prem = int(prem_t)
        if prem < 0:
            return _invalid(wf)
        comm_rate = new_rate if kind_n == "new" else ren_rate
        comm = _q_money_cents(prem * comm_rate, 10000)
        if kind_n == "new":
            new_premium += prem
        else:
            renewal_premium += prem
        rows.append({
            "policy_id": pol,
            "kind": kind_n,
            "premium_cents": prem,
            "commission_cents": comm,
        })
    rows.sort(key=lambda x: (x["policy_id"], x["kind"]))
    new_comm = _q_money_cents(new_premium * new_rate, 10000)
    ren_comm = _q_money_cents(renewal_premium * ren_rate, 10000)
    return {
        "task_id": wf,
        "status": "valid",
        "producer_id": pid,
        "new_premium_cents": new_premium,
        "renewal_premium_cents": renewal_premium,
        "new_commission_cents": new_comm,
        "renewal_commission_cents": ren_comm,
        "total_commission_cents": new_comm + ren_comm,
        "receipts": rows,
    }
def _wf_wc_posting(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["employer_id", "policies"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    employer = _as_text(fields["employer_id"])
    policies_text = _as_text(fields["policies"])
    if employer is None or policies_text is None:
        return _invalid(wf)
    rows = []
    missing_count = 0
    for part in _split_pipe(policies_text):
        pieces = part.split(":")
        if len(pieces) != 4:
            return _invalid(wf)
        state, poster, emr, lang = [p.strip() for p in pieces]
        state_n = state.upper()
        poster_n = poster.lower()
        emr_n = emr.lower()
        lang_n = lang.lower()
        if len(state_n) != 2 or not state_n.isalpha() or poster_n not in ("yes", "no") or emr_n not in ("yes", "no") or lang_n not in ("en", "es", "bi", "other"):
            return _invalid(wf)
        compliant = poster_n == "yes" and emr_n == "yes"
        gaps = []
        if poster_n != "yes":
            gaps.append("poster_missing")
        if emr_n != "yes":
            gaps.append("emr_missing")
        if not compliant:
            missing_count += 1
        rows.append({
            "state": state_n,
            "poster_posted": poster_n == "yes",
            "emr_packet_delivered": emr_n == "yes",
            "language": lang_n,
            "compliant": compliant,
            "gaps": gaps,
        })
    rows.sort(key=lambda x: x["state"])
    return {
        "task_id": wf,
        "status": "valid",
        "employer_id": employer,
        "policy_count": len(rows),
        "noncompliant_count": missing_count,
        "policies": rows,
    }
def _wf_ctt_item(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["exam_id", "responses"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    exam_id = _as_text(fields["exam_id"])
    responses_text = _as_text(fields["responses"])
    if exam_id is None or responses_text is None:
        return _invalid(wf)
    rows = []
    totals = []
    for part in _split_pipe(responses_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        sid, total_t, items_t = [p.strip() for p in pieces]
        if sid == "" or not _is_num_text(total_t):
            return _invalid(wf)
        total = int(total_t)
        item_map = {}
        for item_part in items_t.split(","):
            if item_part == "":
                return _invalid(wf)
            if item_part.count("=") != 1:
                return _invalid(wf)
            qid, val_t = item_part.split("=")
            qid = qid.strip()
            val_t = val_t.strip()
            if qid == "" or val_t not in ("0", "1"):
                return _invalid(wf)
            if qid in item_map:
                return _invalid(wf)
            item_map[qid] = int(val_t)
        rows.append({"student_id": sid, "total": total, "items": item_map})
        totals.append(total)
    if not rows:
        return _invalid(wf)
    item_ids = sorted({qid for r in rows for qid in r["items"].keys()})
    for r in rows:
        if set(r["items"].keys()) != set(item_ids):
            return _invalid(wf)
    n = len(rows)
    mean_total = Decimal(sum(totals)) / Decimal(n)
    out_items = []
    flagged = 0
    for qid in item_ids:
        correct = sum(r["items"][qid] for r in rows)
        p = Decimal(correct) / Decimal(n)
        correct_totals = [r["total"] for r in rows if r["items"][qid] == 1]
        incorrect_totals = [r["total"] for r in rows if r["items"][qid] == 0]
        pbi = Decimal("0.00")
        if correct_totals and incorrect_totals:
            mean_c = Decimal(sum(correct_totals)) / Decimal(len(correct_totals))
            mean_i = Decimal(sum(incorrect_totals)) / Decimal(len(incorrect_totals))
            var = sum((Decimal(t) - mean_total) * (Decimal(t) - mean_total) for t in totals) / Decimal(n)
            if var > 0:
                sd = var.sqrt()
                q = Decimal(1) - p
                if p > 0 and q > 0:
                    pq = p * q
                    sqrt_pq = pq.sqrt()
                    pbi_val = ((mean_c - mean_i) / sd) * sqrt_pq
                    pbi = pbi_val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                else:
                    pbi = Decimal("0.00")
            else:
                pbi = Decimal("0.00")
        flag = (p < Decimal("0.2") or p > Decimal("0.9") or Decimal(str(pbi)) < Decimal("0.1"))
        if flag:
            flagged += 1
        out_items.append({
            "item_id": qid,
            "p_value": _q_decimal(p, "0.01"),
            "point_biserial": str(pbi),
            "flagged": flag,
        })
    out_items.sort(key=lambda x: x["item_id"])
    return {
        "task_id": wf,
        "status": "valid",
        "exam_id": exam_id,
        "student_count": n,
        "item_count": len(out_items),
        "flagged_count": flagged,
        "items": out_items,
    }
def _wf_weighted_drop(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["student_id", "categories"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    student_id = _as_text(fields["student_id"])
    cats_text = _as_text(fields["categories"])
    if student_id is None or cats_text is None:
        return _invalid(wf)
    rows = []
    total_weight = 0
    for part in _split_pipe(cats_text):
        pieces = part.split(":")
        if len(pieces) != 4:
            return _invalid(wf)
        name, weight_t, drop_t, scores_t = [p.strip() for p in pieces]
        if name == "" or not _is_num_text(weight_t) or not _is_num_text(drop_t):
            return _invalid(wf)
        weight = int(weight_t)
        drop_n = int(drop_t)
        if weight < 0 or weight > 10000 or drop_n < 0:
            return _invalid(wf)
        scores = []
        if scores_t != "":
            for s in scores_t.split(","):
                s = s.strip()
                if not _is_num_text(s):
                    return _invalid(wf)
                sv = int(s)
                if sv < 0 or sv > 1000:
                    return _invalid(wf)
                scores.append(sv)
        if drop_n >= len(scores) and len(scores) > 0:
            drop_n = len(scores) - 1
        kept = sorted(scores, reverse=True)[:len(scores) - drop_n] if scores else []
        avg = Decimal(0)
        if kept:
            avg = (Decimal(sum(kept)) / Decimal(len(kept)))
        contribution = (avg * Decimal(weight) / Decimal(10000))
        total_weight += weight
        rows.append({
            "category": name,
            "weight_bp": weight,
            "drop_lowest": int(pieces[2].strip()),
            "scores": scores,
            "kept_count": len(kept),
            "average": _q_decimal(avg, "0.01"),
            "contribution": _q_decimal(contribution, "0.01"),
        })
    rows.sort(key=lambda x: x["category"])
    if total_weight != 10000:
        return _invalid(wf)
    final_pct = sum(Decimal(r["contribution"]) for r in rows)
    return {
        "task_id": wf,
        "status": "valid",
        "student_id": student_id,
        "category_count": len(rows),
        "final_percent": _q_decimal(final_pct, "0.01"),
        "categories": rows,
    }
def _wf_exam_curve(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["exam_id", "target_mean", "target_sd", "min_score", "max_score", "scores"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    exam_id = _as_text(fields["exam_id"])
    t_mean = fields["target_mean"]
    t_sd = fields["target_sd"]
    min_score = fields["min_score"]
    max_score = fields["max_score"]
    scores_text = _as_text(fields["scores"])
    if exam_id is None or not _is_int(t_mean) or not _is_int(t_sd) or not _is_int(min_score) or not _is_int(max_score) or scores_text is None:
        return _invalid(wf)
    if t_sd <= 0 or min_score < 0 or max_score <= min_score or max_score > 1000:
        return _invalid(wf)
    rows = []
    raw_vals = []
    for part in _split_pipe(scores_text):
        if part.count(":") != 1:
            return _invalid(wf)
        sid, st = part.split(":")
        sid = sid.strip()
        if sid == "" or not _is_num_text(st):
            return _invalid(wf)
        sv = int(st)
        if sv < 0 or sv > 1000:
            return _invalid(wf)
        rows.append({"student_id": sid, "raw_score": sv})
        raw_vals.append(sv)
    if not rows:
        return _invalid(wf)
    n = len(raw_vals)
    mean = Decimal(sum(raw_vals)) / Decimal(n)
    var = sum((Decimal(v) - mean) * (Decimal(v) - mean) for v in raw_vals) / Decimal(n)
    sd = var.sqrt() if var > 0 else Decimal(0)
    out = []
    for r in rows:
        if sd == 0:
            curved = Decimal(t_mean)
        else:
            z = (Decimal(r["raw_score"]) - mean) / sd
            curved = Decimal(t_mean) + z * Decimal(t_sd)
        curved_i = int(curved.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if curved_i < min_score:
            curved_i = min_score
        if curved_i > max_score:
            curved_i = max_score
        out.append({
            "student_id": r["student_id"],
            "raw_score": r["raw_score"],
            "curved_score": curved_i,
        })
    out.sort(key=lambda x: (x["student_id"], x["raw_score"]))
    return {
        "task_id": wf,
        "status": "valid",
        "exam_id": exam_id,
        "student_count": len(out),
        "raw_mean": _q_decimal(mean, "0.01"),
        "raw_sd": _q_decimal(sd, "0.01"),
        "scores": out,
    }
def _wf_interrater(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["assignment_id", "threshold", "scores"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    aid = _as_text(fields["assignment_id"])
    threshold = fields["threshold"]
    scores_text = _as_text(fields["scores"])
    if aid is None or not _is_int(threshold) or scores_text is None:
        return _invalid(wf)
    if threshold < 0 or threshold > 1000:
        return _invalid(wf)
    rows = []
    agree = 0
    adjudicate = 0
    for part in _split_pipe(scores_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        sid, g1t, g2t = [p.strip() for p in pieces]
        if sid == "" or not _is_num_text(g1t) or not _is_num_text(g2t):
            return _invalid(wf)
        g1 = int(g1t)
        g2 = int(g2t)
        if g1 < 0 or g2 < 0 or g1 > 10000 or g2 > 10000:
            return _invalid(wf)
        diff = abs(g1 - g2)
        needs = diff > threshold
        if needs:
            adjudicate += 1
        else:
            agree += 1
        final = _q_money_cents(g1 + g2, 2)
        rows.append({
            "student_id": sid,
            "grader1": g1,
            "grader2": g2,
            "difference": diff,
            "needs_adjudication": needs,
            "final_score": final,
        })
    rows.sort(key=lambda x: x["student_id"])
    n = len(rows)
    rate = Decimal(agree * 100) / Decimal(n) if n else Decimal(0)
    return {
        "task_id": wf,
        "status": "valid",
        "assignment_id": aid,
        "threshold": threshold,
        "submission_count": n,
        "agreement_count": agree,
        "adjudication_count": adjudicate,
        "agreement_rate_percent": _q_decimal(rate, "0.01"),
        "submissions": rows,
    }
def _wf_bloom_align(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["course_id", "objectives", "items"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    course_id = _as_text(fields["course_id"])
    objectives_text = _as_text(fields["objectives"])
    items_text = _as_text(fields["items"])
    if course_id is None or objectives_text is None or items_text is None:
        return _invalid(wf)
    valid_levels = {"remember", "understand", "apply", "analyze", "evaluate", "create"}
    obj_map: dict[str, str] = {}
    for part in _split_pipe(objectives_text):
        if part.count(":") != 1:
            return _invalid(wf)
        oid, level = part.split(":")
        oid = oid.strip()
        level_n = level.strip().lower()
        if oid == "" or level_n not in valid_levels:
            return _invalid(wf)
        if oid in obj_map:
            return _invalid(wf)
        obj_map[oid] = level_n
    rows = []
    covered: set[str] = set()
    level_counts = {k: 0 for k in ["remember", "understand", "apply", "analyze", "evaluate", "create"]}
    unmapped = 0
    for part in _split_pipe(items_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        item_id, oid, pts_t = [p.strip() for p in pieces]
        if item_id == "" or oid == "" or not _is_num_text(pts_t):
            return _invalid(wf)
        pts = int(pts_t)
        if pts <= 0 or pts > 1000:
            return _invalid(wf)
        level = obj_map.get(oid)
        is_mapped = level is not None
        if is_mapped:
            covered.add(oid)
            level_counts[level] += pts
        else:
            unmapped += 1
        rows.append({
            "item_id": item_id,
            "objective_id": oid,
            "points": pts,
            "bloom_level": level if level is not None else "unmapped",
            "mapped": is_mapped,
        })
    rows.sort(key=lambda x: x["item_id"])
    objectives_rows = []
    for oid in sorted(obj_map.keys()):
        objectives_rows.append({
            "objective_id": oid,
            "bloom_level": obj_map[oid],
            "covered": oid in covered,
        })
    coverage_pct = Decimal(len(covered) * 100) / Decimal(len(obj_map)) if obj_map else Decimal(0)
    return {
        "task_id": wf,
        "status": "valid",
        "course_id": course_id,
        "objective_count": len(obj_map),
        "covered_objective_count": len(covered),
        "coverage_percent": _q_decimal(coverage_pct, "0.01"),
        "unmapped_item_count": unmapped,
        "level_point_totals": level_counts,
        "objectives": objectives_rows,
        "items": rows,
    }
def _wf_excused_rebalance(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["student_id", "components"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    student_id = _as_text(fields["student_id"])
    comp_text = _as_text(fields["components"])
    if student_id is None or comp_text is None:
        return _invalid(wf)
    rows = []
    active_weight = 0
    for part in _split_pipe(comp_text):
        pieces = part.split(":")
        if len(pieces) != 4:
            return _invalid(wf)
        name, weight_t, score_t, excused_t = [p.strip() for p in pieces]
        excused_n = excused_t.lower()
        if name == "" or not _is_num_text(weight_t) or not _is_num_text(score_t) or excused_n not in ("yes", "no"):
            return _invalid(wf)
        weight = int(weight_t)
        score = int(score_t)
        if weight < 0 or weight > 10000 or score < 0 or score > 1000:
            return _invalid(wf)
        excused = excused_n == "yes"
        if not excused:
            active_weight += weight
        rows.append({
            "component": name,
            "original_weight_bp": weight,
            "score": score,
            "excused": excused,
        })
    if active_weight == 0:
        return _invalid(wf)
    out = []
    final = Decimal(0)
    for r in rows:
        if r["excused"]:
            adjusted = 0
            contrib = Decimal(0)
        else:
            adjusted = _q_money_cents(r["original_weight_bp"] * 10000, active_weight)
            contrib = Decimal(r["score"]) * Decimal(adjusted) / Decimal(10000)
            final += contrib
        out.append({
            "component": r["component"],
            "original_weight_bp": r["original_weight_bp"],
            "adjusted_weight_bp": adjusted,
            "score": r["score"],
            "excused": r["excused"],
            "contribution": _q_decimal(contrib, "0.01"),
        })
    adj_sum = sum(r["adjusted_weight_bp"] for r in out)
    if adj_sum != 10000:
        active_rows = [r for r in out if not r["excused"]]
        active_rows.sort(key=lambda x: (-x["adjusted_weight_bp"], x["component"]))
        if active_rows:
            active_rows[0]["adjusted_weight_bp"] += (10000 - adj_sum)
            final = Decimal(0)
            for r in out:
                contrib = Decimal(0)
                if not r["excused"]:
                    contrib = Decimal(r["score"]) * Decimal(r["adjusted_weight_bp"]) / Decimal(10000)
                r["contribution"] = _q_decimal(contrib, "0.01")
                final += contrib
    out.sort(key=lambda x: x["component"])
    return {
        "task_id": wf,
        "status": "valid",
        "student_id": student_id,
        "component_count": len(out),
        "active_weight_bp": active_weight,
        "final_percent": _q_decimal(final, "0.01"),
        "components": out,
    }
def _wf_grad_time(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["student_id", "program", "start_date", "candidacy_date", "as_of_date", "milestones"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    student_id = _as_text(fields["student_id"])
    program = _as_text(fields["program"])
    start_date = _as_date(fields["start_date"])
    candidacy_date = _as_date(fields["candidacy_date"])
    as_of_date = _as_date(fields["as_of_date"])
    miles_text = _as_text(fields["milestones"])
    if student_id is None or program is None or start_date is None or candidacy_date is None or as_of_date is None or miles_text is None:
        return _invalid(wf)
    program_n = program.lower()
    if program_n not in ("phd", "ms"):
        return _invalid(wf)
    if _day_diff(candidacy_date, start_date) < 0 or _day_diff(as_of_date, start_date) < 0:
        return _invalid(wf)
    limit_years = 7 if program_n == "phd" else 5
    deadline = _add_years(start_date, limit_years)
    days_to_degree = _day_diff(as_of_date, start_date)
    years_elapsed = Decimal(days_to_degree) / Decimal(365)
    rows = []
    for part in _split_pipe(miles_text):
        if part.count(":") != 1:
            return _invalid(wf)
        name, dt = part.split(":")
        name = name.strip()
        dt = _as_date(dt.strip())
        if name == "" or dt is None:
            return _invalid(wf)
        rows.append({"milestone": name, "date": dt, "days_from_start": _day_diff(dt, start_date)})
    rows.sort(key=lambda x: (x["date"], x["milestone"]))
    over_limit = _day_diff(as_of_date, deadline) > 0
    return {
        "task_id": wf,
        "status": "valid",
        "student_id": student_id,
        "program": program_n,
        "start_date": start_date,
        "candidacy_date": candidacy_date,
        "as_of_date": as_of_date,
        "deadline_date": deadline,
        "days_elapsed": days_to_degree,
        "years_elapsed": _q_decimal(years_elapsed, "0.01"),
        "over_time_limit": over_limit,
        "milestones": rows,
    }
def _wf_admissions_rubric(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["applicant_id", "checklist", "scores"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    aid = _as_text(fields["applicant_id"])
    checklist_text = _as_text(fields["checklist"])
    scores_text = _as_text(fields["scores"])
    if aid is None or checklist_text is None or scores_text is None:
        return _invalid(wf)
    checklist = []
    missing_docs = 0
    for part in _split_pipe(checklist_text):
        if part.count(":") != 1:
            return _invalid(wf)
        doc, present_t = part.split(":")
        doc = doc.strip()
        present_n = present_t.strip().lower()
        if doc == "" or present_n not in ("yes", "no"):
            return _invalid(wf)
        present = present_n == "yes"
        if not present:
            missing_docs += 1
        checklist.append({"document": doc, "present": present})
    checklist.sort(key=lambda x: x["document"])
    score_rows = []
    total = 0
    for part in _split_pipe(scores_text):
        if part.count(":") != 1:
            return _invalid(wf)
        reader, score_t = part.split(":")
        reader = reader.strip()
        if reader == "" or not _is_num_text(score_t):
            return _invalid(wf)
        score = int(score_t)
        if score < 0 or score > 100:
            return _invalid(wf)
        total += score
        score_rows.append({"reader": reader, "score": score})
    score_rows.sort(key=lambda x: x["reader"])
    avg = Decimal(total) / Decimal(len(score_rows)) if score_rows else Decimal(0)
    complete = missing_docs == 0
    return {
        "task_id": wf,
        "status": "valid",
        "applicant_id": aid,
        "complete": complete,
        "missing_document_count": missing_docs,
        "average_score": _q_decimal(avg, "0.01"),
        "reader_count": len(score_rows),
        "checklist": checklist,
        "scores": score_rows,
    }
def _wf_study_pomodoro(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["student_id", "week_start", "goal_hours", "logs"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    student_id = _as_text(fields["student_id"])
    week_start = _as_date(fields["week_start"])
    goal_hours = fields["goal_hours"]
    logs_text = _as_text(fields["logs"])
    if student_id is None or week_start is None or not _is_int(goal_hours) or logs_text is None:
        return _invalid(wf)
    if goal_hours < 0 or goal_hours > 200:
        return _invalid(wf)
    rows = []
    totals: dict[str, int] = {}
    total_minutes = 0
    for part in _split_pipe(logs_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        subject, date_t, minutes_t = [p.strip() for p in pieces]
        dt = _as_date(date_t)
        if subject == "" or dt is None or not _is_num_text(minutes_t):
            return _invalid(wf)
        minutes = int(minutes_t)
        if minutes < 0 or minutes > 1440:
            return _invalid(wf)
        total_minutes += minutes
        totals[subject] = totals.get(subject, 0) + minutes
        rows.append({"subject": subject, "date": dt, "minutes": minutes})
    rows.sort(key=lambda x: (x["date"], x["subject"], x["minutes"]))
    by_subject = [{"subject": k, "minutes": totals[k], "hours": _q_decimal(Decimal(totals[k]) / Decimal(60), "0.01")} for k in sorted(totals.keys())]
    total_hours = Decimal(total_minutes) / Decimal(60)
    goal_minutes = goal_hours * 60
    delta_minutes = total_minutes - goal_minutes
    return {
        "task_id": wf,
        "status": "valid",
        "student_id": student_id,
        "week_start": week_start,
        "goal_hours": goal_hours,
        "total_minutes": total_minutes,
        "total_hours": _q_decimal(total_hours, "0.01"),
        "goal_delta_minutes": delta_minutes,
        "met_goal": total_minutes >= goal_minutes,
        "by_subject": by_subject,
        "logs": rows,
    }
def _wf_error_log(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    required = ["student_id", "exam_type", "test_date", "misses"]
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing)
    if set(fields.keys()) != set(required):
        return _invalid(wf, "bad_shape")
    student_id = _as_text(fields["student_id"])
    exam_type = _as_text(fields["exam_type"])
    test_date = _as_date(fields["test_date"])
    misses_text = _as_text(fields["misses"])
    if student_id is None or exam_type is None or test_date is None or misses_text is None:
        return _invalid(wf)
    exam_n = exam_type.upper()
    if exam_n not in ("MCAT", "LSAT", "BAR", "STEM"):
        return _invalid(wf)
    rows = []
    topic_counts: dict[str, int] = {}
    for part in _split_pipe(misses_text):
        pieces = part.split(":")
        if len(pieces) != 3:
            return _invalid(wf)
        qid, topic, reason = [p.strip() for p in pieces]
        if qid == "" or topic == "" or reason == "":
            return _invalid(wf)
        topic_n = topic.lower()
        reason_n = reason.lower()
        if reason_n not in ("concept", "timing", "careless", "content"):
            return _invalid(wf)
        topic_counts[topic_n] = topic_counts.get(topic_n, 0) + 1
        rows.append({"question_id": qid, "topic": topic_n, "reason": reason_n})
    rows.sort(key=lambda x: (x["question_id"], x["topic"]))
    weaknesses = [{"topic": k, "miss_count": topic_counts[k]} for k in sorted(topic_counts.keys(), key=lambda x: (-topic_counts[x], x))]
    schedule = []
    offsets = [3, 7, 14]
    for i, w_item in enumerate(weaknesses[:3]):
        schedule.append({
            "topic": w_item["topic"],
            "retest_date": _add_days(test_date, offsets[i]),
            "offset_days": offsets[i],
        })
    return {
        "task_id": wf,
        "status": "valid",
        "student_id": student_id,
        "exam_type": exam_n,
        "test_date": test_date,
        "miss_count": len(rows),
        "weaknesses": weaknesses,
        "retest_schedule": schedule,
        "misses": rows,
    }
HANDLERS = {
    "gov-re-unit-turn-budget-variance": _wf_turn_budget,
    "gov-re-tax-appeal-equity-grid": _wf_tax_equity,
    "gov-re-workorder-sla-countdown": _wf_workorder_sla,
    "gov-re-vendor-coi-w9-dispatch": _wf_vendor_coi,
    "gov-re-vacant-winterization-log": _wf_winterization,
    "gov-ins-wc-ttd-aww-weekly-cap": _wf_wc_ttd,
    "gov-ins-xact-scope-op-tieout": _wf_xact_scope,
    "gov-ins-producer-ce-deficit-chk": _wf_producer_ce,
    "gov-ins-producer-new-renew-tier": _wf_producer_renewal,
    "gov-ins-wc-posting-mod-delivery": _wf_wc_posting,
    "gov-edu-ctt-item-discrimination": _wf_ctt_item,
    "gov-edu-weighted-drop-lowest-calc": _wf_weighted_drop,
    "gov-edu-exam-curve-zscore-clamp": _wf_exam_curve,
    "gov-edu-interrater-calibration": _wf_interrater,
    "gov-edu-bloom-objective-align": _wf_bloom_align,
    "gov-edu-excused-weight-rebalance": _wf_excused_rebalance,
    "gov-edu-grad-time-to-degree-clock": _wf_grad_time,
    "gov-edu-admissions-file-rubric": _wf_admissions_rubric,
    "gov-edu-study-pomodoro-hour-tie": _wf_study_pomodoro,
    "gov-edu-error-log-retest-sched": _wf_error_log,
}
def render(raw: str) -> str:
    obj = _parse_json(raw.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("bad_shape")
    wf = obj["workflow"]
    fields = obj["fields"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("bad_input")
    if type(fields) is not dict:
        return json.dumps({"task_id": wf, "status": "invalid", "error": "bad_shape"}, separators=(",", ":"), sort_keys=True)
    out = HANDLERS[wf](wf, fields)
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
