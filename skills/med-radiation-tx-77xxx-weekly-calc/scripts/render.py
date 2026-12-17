#!/usr/bin/env python3
"""Deterministic renderer for med-radiation-tx-77xxx-weekly-calc."""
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
  "med-radiation-tx-77xxx-weekly-calc": "med-radiation-tx-77xxx-weekly-calc",
  "med-rcm-kpi-monthly-rollup": "med-rcm-kpi-monthly-rollup",
  "med-referral-closed-loop-sla-audit": "med-referral-closed-loop-sla-audit",
  "med-referral-visit-counter-audit": "med-referral-visit-counter-audit",
  "med-rehab-irf-cmg-tier-payment": "med-rehab-irf-cmg-tier-payment",
  "med-rx-mail-order-90day-split-calc": "med-rx-mail-order-90day-split-calc",
  "med-rx-manufacturer-pap-vouchers-tie": "med-rx-manufacturer-pap-vouchers-tie",
  "med-rx-methadone-otp-takehome-sched": "med-rx-methadone-otp-takehome-sched",
  "med-rx-multi-ingredient-compound-bill": "med-rx-multi-ingredient-compound-bill",
  "med-rx-ophthalmic-drop-days-supply": "med-rx-ophthalmic-drop-days-supply",
  "med-rx-oral-liquid-bottle-waste": "med-rx-oral-liquid-bottle-waste",
  "med-rx-oral-taper-schedule-count": "med-rx-oral-taper-schedule-count",
  "med-rx-pediatric-mg-kg-math-verify": "med-rx-pediatric-mg-kg-math-verify",
  "med-rx-pharmacist-verification-tat": "med-rx-pharmacist-verification-tat",
  "med-rx-refill-too-soon-rts-calc": "med-rx-refill-too-soon-rts-calc",
  "med-rx-rems-cert-dispense-gate": "med-rx-rems-cert-dispense-gate",
  "med-rx-renal-order-crcl-verify-queue": "med-rx-renal-order-crcl-verify-queue",
  "med-rx-sig-quantity-days-supply": "med-rx-sig-quantity-days-supply",
  "med-rx-topical-ftu-gram-days-calc": "med-rx-topical-ftu-gram-days-calc",
  "med-rx-vaccines-lot-exp-iis-reconcile": "med-rx-vaccines-lot-exp-iis-reconcile"
}
REQ_FIELDS = {
  "med-radiation-tx-77xxx-weekly-calc": [
    "delivery_cpts",
    "77427_units",
    "77336_units"
  ],
  "med-rcm-kpi-monthly-rollup": [
    "rows",
    "q3",
    "ar",
    "days"
  ],
  "med-referral-closed-loop-sla-audit": [
    "as_of",
    "refs"
  ],
  "med-referral-visit-counter-audit": [
    "referral",
    "ref_npi",
    "spec_npi",
    "start",
    "end",
    "auth_visits",
    "done_visits",
    "as_of"
  ],
  "med-rehab-irf-cmg-tier-payment": [
    "cmg_code",
    "tier",
    "los",
    "interrupt_days",
    "rural",
    "lip_bps",
    "dsh_bps"
  ],
  "med-rx-mail-order-90day-split-calc": [
    "days_supply",
    "qty",
    "retail30_copay_cents",
    "mail_tier",
    "deductible_rem_cents",
    "oop_rem_cents"
  ],
  "med-rx-manufacturer-pap-vouchers-tie": [
    "lot_id",
    "lot_type",
    "action",
    "qty",
    "patient_id",
    "bill_to_insurance"
  ],
  "med-rx-methadone-otp-takehome-sched": [
    "attendance_days",
    "tenure_months",
    "takehome_bottles",
    "weekly_gcode"
  ],
  "med-rx-multi-ingredient-compound-bill": [
    "ingredients",
    "complexity"
  ],
  "med-rx-ophthalmic-drop-days-supply": [
    "bottle_ml",
    "drops_per_ml",
    "drops_per_dose",
    "eyes",
    "daily_freq"
  ],
  "med-rx-oral-liquid-bottle-waste": [
    "dose_mL_per_dose",
    "doses_per_day",
    "course_days",
    "bottle_sizes_mL",
    "stability_days"
  ],
  "med-rx-oral-taper-schedule-count": [
    "tablet_mg",
    "steps"
  ],
  "med-rx-pediatric-mg-kg-math-verify": [
    "ordered_mg_per_kg_day",
    "weight_kg",
    "doses_per_day",
    "concentration_mg_per_mL",
    "printed_mL_per_dose_milli"
  ],
  "med-rx-pharmacist-verification-tat": [
    "orders"
  ],
  "med-rx-refill-too-soon-rts-calc": [
    "prior_fill",
    "days_supply",
    "rule"
  ],
  "med-rx-rems-cert-dispense-gate": [
    "prescriber_id",
    "pharmacy_id",
    "prescriber_cert_date",
    "pharmacy_cert_date",
    "lab_auth_date",
    "dispense_date"
  ],
  "med-rx-renal-order-crcl-verify-queue": [
    "rxcui",
    "crcl_ml_min",
    "pt_cutoff_ml_min",
    "order_active"
  ],
  "med-rx-sig-quantity-days-supply": [
    "dose_units",
    "daily_frequency",
    "prn_max_daily",
    "duration_days",
    "days_supply"
  ],
  "med-rx-topical-ftu-gram-days-calc": [
    "ftu_count",
    "doses_per_day",
    "days_supply",
    "tube_size_g",
    "tubes_dispensed"
  ],
  "med-rx-vaccines-lot-exp-iis-reconcile": [
    "stream",
    "cvx",
    "ndc",
    "lot",
    "opening_doses",
    "received_doses",
    "administered_doses",
    "wasted_doses",
    "closing_doses"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-radiation-tx-77xxx-weekly-calc": [
    "77336_units",
    "77427_units",
    "delivery_cpts"
  ],
  "med-rcm-kpi-monthly-rollup": [
    "ar",
    "days",
    "q3",
    "rows"
  ],
  "med-referral-closed-loop-sla-audit": [
    "as_of",
    "refs"
  ],
  "med-referral-visit-counter-audit": [
    "as_of",
    "auth_visits",
    "done_visits",
    "end",
    "ref_npi",
    "referral",
    "spec_npi",
    "start"
  ],
  "med-rehab-irf-cmg-tier-payment": [
    "cmg_code",
    "dsh_bps",
    "interrupt_days",
    "lip_bps",
    "los",
    "rural",
    "tier"
  ],
  "med-rx-mail-order-90day-split-calc": [
    "days_supply",
    "deductible_rem_cents",
    "mail_tier",
    "oop_rem_cents",
    "qty",
    "retail30_copay_cents"
  ],
  "med-rx-manufacturer-pap-vouchers-tie": [
    "action",
    "bill_to_insurance",
    "lot_id",
    "lot_type",
    "patient_id",
    "qty"
  ],
  "med-rx-methadone-otp-takehome-sched": [
    "attendance_days",
    "takehome_bottles",
    "tenure_months",
    "weekly_gcode"
  ],
  "med-rx-multi-ingredient-compound-bill": [
    "complexity",
    "ingredients"
  ],
  "med-rx-ophthalmic-drop-days-supply": [
    "bottle_ml",
    "daily_freq",
    "drops_per_dose",
    "drops_per_ml",
    "eyes"
  ],
  "med-rx-oral-liquid-bottle-waste": [
    "bottle_sizes_mL",
    "course_days",
    "dose_mL_per_dose",
    "doses_per_day",
    "stability_days"
  ],
  "med-rx-oral-taper-schedule-count": [
    "steps",
    "tablet_mg"
  ],
  "med-rx-pediatric-mg-kg-math-verify": [
    "concentration_mg_per_mL",
    "doses_per_day",
    "ordered_mg_per_kg_day",
    "printed_mL_per_dose_milli",
    "weight_kg"
  ],
  "med-rx-pharmacist-verification-tat": [
    "orders"
  ],
  "med-rx-refill-too-soon-rts-calc": [
    "days_supply",
    "prior_fill",
    "rule"
  ],
  "med-rx-rems-cert-dispense-gate": [
    "dispense_date",
    "lab_auth_date",
    "pharmacy_cert_date",
    "pharmacy_id",
    "prescriber_cert_date",
    "prescriber_id"
  ],
  "med-rx-renal-order-crcl-verify-queue": [
    "crcl_ml_min",
    "order_active",
    "pt_cutoff_ml_min",
    "rxcui"
  ],
  "med-rx-sig-quantity-days-supply": [
    "daily_frequency",
    "days_supply",
    "dose_units",
    "duration_days",
    "prn_max_daily"
  ],
  "med-rx-topical-ftu-gram-days-calc": [
    "days_supply",
    "doses_per_day",
    "ftu_count",
    "tube_size_g",
    "tubes_dispensed"
  ],
  "med-rx-vaccines-lot-exp-iis-reconcile": [
    "administered_doses",
    "closing_doses",
    "cvx",
    "lot",
    "ndc",
    "opening_doses",
    "received_doses",
    "stream",
    "wasted_doses"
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
    def fn_render_radonc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("delivery_cpts", "77427_units", "77336_units")
        miss = [k for k in need if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        cpts = d["delivery_cpts"]
        if not isinstance(cpts, list) or len(cpts) > 500:
            return u.inv(tid, "bad_input")
        for x in cpts:
            if u.int_in(x, 77385, 77412) is None:
                return u.inv(tid, "bad_input")
        u27 = u.int_in(d["77427_units"], 0, 1000)
        u36 = u.int_in(d["77336_units"], 0, 1000)
        if u27 is None or u36 is None:
            return u.inv(tid, "bad_input")
        n = len(cpts)
        exp = (n + 2) // 5 if n > 0 else 0
        rem = n % 5
        final_ok = (rem in (0, 3, 4)) if n > 0 else True
        return {
            "task_id": tid,
            "status": "valid",
            "fractions": n,
            "expected_77427": exp,
            "expected_77336": exp,
            "final_ok": final_ok,
            "units_77427_ok": u27 == exp,
            "units_77336_ok": u36 == exp,
        }

    def fn_render_rcm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("rows", "q3", "ar", "days")
        miss = [k for k in need if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        rows = d["rows"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_input")
        charge = paid = adj = clean = first = denied = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            c = u.int_in(row.get("c"), 0, 10**12)
            p = u.int_in(row.get("p"), 0, 10**12)
            a = u.int_in(row.get("a"), 0, 10**12)
            dn = u.int_in(row.get("d"), 0, 1)
            fp = u.int_in(row.get("f"), 0, 1)
            if c is None or p is None or a is None or dn is None or fp is None:
                return u.inv(tid, "bad_input")
            charge += c
            paid += p
            adj += a
            if dn == 0:
                clean += 1
            else:
                denied += 1
            if fp == 1:
                first += 1
        q3 = d["q3"]
        if not isinstance(q3, list) or len(q3) != 3:
            return u.inv(tid, "bad_input")
        q3_total = 0
        for x in q3:
            vx = u.int_in(x, 0, 10**15)
            if vx is None:
                return u.inv(tid, "bad_input")
            q3_total += vx
        ar = u.int_in(d["ar"], 0, 10**15)
        days = u.int_in(d["days"], 1, 366)
        if ar is None or days is None:
            return u.inv(tid, "bad_input")
        if charge <= 0 or adj >= charge or q3_total <= 0:
            return u.inv(tid, "bad_input")
        nt = len(rows)
        return {
            "task_id": tid,
            "status": "valid",
            "claims": nt,
            "total_charge_cents": charge,
            "total_paid_cents": paid,
            "total_adj_cents": adj,
            "clean_claim_bps": u.div_he(clean * 10000, nt),
            "first_pass_bps": u.div_he(first * 10000, nt),
            "gross_collection_bps": u.div_he(paid * 10000, charge),
            "net_collection_bps": u.div_he(paid * 10000, charge - adj),
            "denial_bps": u.div_he(denied * 10000, nt),
            "adgc_cents": u.div_he(q3_total, days),
            "days_in_ar": u.div_he(ar * days, q3_total),
        }

    def fn_render_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("as_of", "refs")
        miss = [k for k in need if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d["as_of"], str):
            return u.inv(tid, "bad_input")
        asof = u.parse_date(d["as_of"])
        if asof is None:
            return u.inv(tid, "bad_input")
        refs = d["refs"]
        if not isinstance(refs, list) or len(refs) > 200:
            return u.inv(tid, "bad_input")
        items = []
        overdue_sched = 0
        overdue_report = 0
        for row in refs:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            for key in ("order", "auth", "sched", "report"):
                if key not in row:
                    return u.inv(tid, "bad_input")
            if not isinstance(row["order"], str):
                return u.inv(tid, "bad_input")
            order_dt = u.parse_date(row["order"])
            if order_dt is None:
                return u.inv(tid, "bad_input")
            auth_dt = sched_dt = report_dt = None
            for key in ("auth", "sched", "report"):
                raw = row[key]
                if raw is not None and raw != "":
                    if not isinstance(raw, str):
                        return u.inv(tid, "bad_input")
                    parsed = u.parse_date(raw)
                    if parsed is None:
                        return u.inv(tid, "bad_input")
                    if key == "auth":
                        auth_dt = parsed
                    elif key == "sched":
                        sched_dt = parsed
                    else:
                        report_dt = parsed
            prev = order_dt
            for dt in (auth_dt, sched_dt, report_dt):
                if dt is not None:
                    if dt < prev:
                        return u.inv(tid, "bad_input")
                    prev = dt
            if order_dt > asof or prev > asof:
                return u.inv(tid, "bad_input")
            if report_dt is not None:
                last = report_dt
            elif sched_dt is not None:
                last = sched_dt
            elif auth_dt is not None:
                last = auth_dt
            else:
                last = order_dt
            total_days = (asof - order_dt).days
            stage_days = (asof - last).days
            u14 = sched_dt is None and total_days > 14
            m30 = report_dt is None and total_days > 30
            if u14:
                overdue_sched += 1
            if m30:
                overdue_report += 1
            items.append({
                "order_days": total_days,
                "stage_days": stage_days,
                "unscheduled_over_14d": u14,
                "missing_report_over_30d": m30,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(items),
            "unscheduled_over_14d": overdue_sched,
            "missing_report_over_30d": overdue_report,
            "items": items,
        }

    def fn_render_visits(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("referral", "ref_npi", "spec_npi", "start", "end", "auth_visits", "done_visits", "as_of")
        miss = [k for k in need if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d["referral"], str):
            return u.inv(tid, "bad_input")
        ref_id = u.str_id(d["referral"], 80)
        if ref_id is None or ref_id == "":
            return u.inv(tid, "bad_input")
        for key in ("ref_npi", "spec_npi"):
            raw = d[key]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            npi = u.str_id(raw, 80)
            if npi is None or len(npi) != 10:
                return u.inv(tid, "bad_input")
            for ch in npi:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_input")
        dates = {}
        for key in ("start", "end", "as_of"):
            raw = d[key]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_date(raw)
            if parsed is None:
                return u.inv(tid, "bad_input")
            dates[key] = parsed
        if dates["start"] > dates["end"]:
            return u.inv(tid, "bad_input")
        auth = u.int_in(d["auth_visits"], 0, 10000)
        done = u.int_in(d["done_visits"], 0, 10000)
        if auth is None or done is None:
            return u.inv(tid, "bad_input")
        remaining = auth - done
        if remaining < 0:
            remaining = 0
        expired = dates["as_of"] > dates["end"]
        not_yet = dates["as_of"] < dates["start"]
        exhausted = done >= auth
        return {
            "task_id": tid,
            "status": "valid",
            "auth_visits": auth,
            "done_visits": done,
            "remaining": remaining,
            "expired": expired,
            "exhausted": exhausted,
            "not_yet_effective": not_yet,
            "pre_checkin_block": expired or exhausted or not_yet,
            "days_to_expiry": (dates["end"] - dates["as_of"]).days,
        }

    def fn_render_irf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("cmg_code", "tier", "los", "interrupt_days", "rural", "lip_bps", "dsh_bps")
        miss = [k for k in need if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d["cmg_code"], str):
            return u.inv(tid, "bad_input")
        cmg = u.str_id(d["cmg_code"], 8)
        if cmg is None:
            return u.inv(tid, "bad_input")
        rates = {"0101": 1200000, "0102": 1350000, "0103": 1500000, "0201": 1650000, "0202": 1800000, "0301": 2000000}
        base = rates.get(cmg)
        if base is None:
            return u.inv(tid, "bad_input")
        if not isinstance(d["tier"], str):
            return u.inv(tid, "bad_input")
        tier = u.str_id(d["tier"], 16)
        if tier is None:
            return u.inv(tid, "bad_input")
        tier_map = {"None": 0, "Tier1": 600, "Tier2": 1200, "Tier3": 1800}
        tier_add = tier_map.get(tier)
        if tier_add is None:
            return u.inv(tid, "bad_input")
        los = u.int_in(d["los"], 0, 365)
        gap = u.int_in(d["interrupt_days"], 0, 60)
        rural = u.int_in(d["rural"], 0, 1)
        lip = u.int_in(d["lip_bps"], 0, 10000)
        dsh = u.int_in(d["dsh_bps"], 0, 10000)
        if los is None or gap is None or rural is None or lip is None or dsh is None:
            return u.inv(tid, "bad_input")
        if gap > los:
            return u.inv(tid, "bad_input")
        pay = u.div_he(base * (10000 + tier_add), 10000)
        if rural == 1:
            pay = u.div_he(pay * 15000, 10000)
        pay = u.div_he(pay * (10000 + lip), 10000)
        pay = u.div_he(pay * (10000 + dsh), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_cents": base,
            "tier_add_bps": tier_add,
            "los": los,
            "short_stay": los < 3,
            "interrupted_le3": gap > 0 and gap <= 3,
            "payment_cents": pay,
            "rural_applied": rural == 1,
            "lip_bps": lip,
            "dsh_bps": dsh,
        }

    RENDER_FNS = {
        "med-radiation-tx-77xxx-weekly-calc": fn_render_radonc,
        "med-rcm-kpi-monthly-rollup": fn_render_rcm,
        "med-referral-closed-loop-sla-audit": fn_render_sla,
        "med-referral-visit-counter-audit": fn_render_visits,
        "med-rehab-irf-cmg-tier-payment": fn_render_irf,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_mail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("days_supply", "qty", "retail30_copay_cents", "mail_tier", "deductible_rem_cents", "oop_rem_cents")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        days = u.int_in(d.get("days_supply"), 30, 90)
        if days not in (30, 90):
            return u.inv(tid, "bad_days_supply")
        qty = u.int_in(d.get("qty"), 1, 1000)
        if qty is None:
            return u.inv(tid, "bad_qty")
        retail = u.int_in(d.get("retail30_copay_cents"), 0, 100000000)
        if retail is None:
            return u.inv(tid, "bad_retail_copay")
        tier = d.get("mail_tier")
        if not isinstance(tier, str) or tier not in ("2x", "2.5x", "3x"):
            return u.inv(tid, "bad_mail_tier")
        ded = u.int_in(d.get("deductible_rem_cents"), 0, 100000000)
        if ded is None:
            return u.inv(tid, "bad_deductible")
        oop = u.int_in(d.get("oop_rem_cents"), 0, 100000000)
        if oop is None:
            return u.inv(tid, "bad_oop")
        packs = days // 30
        thirty_units = qty * packs
        retail_cost = retail * thirty_units
        base = retail * qty
        if days == 30:
            mail_copay = base
        elif tier == "2x":
            mail_copay = base * 2
        elif tier == "3x":
            mail_copay = base * 3
        else:
            mail_copay = u.div_he(base * 5, 2)
        ded_applied = ded if ded < retail_cost else retail_cost
        due = mail_copay + ded_applied
        patient_pay = due if due < oop else oop
        savings = retail_cost - patient_pay
        if savings < 0:
            savings = 0
        return {
            "task_id": tid,
            "status": "valid",
            "days_supply": days,
            "qty": qty,
            "thirty_day_units": thirty_units,
            "retail_cost_cents": retail_cost,
            "mail_copay_cents": mail_copay,
            "deductible_applied_cents": ded_applied,
            "patient_pay_cents": patient_pay,
            "savings_cents": savings,
        }

    def fn_render_pap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("lot_id", "lot_type", "action", "qty", "patient_id", "bill_to_insurance")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        lot = u.str_id(d.get("lot_id"))
        if lot is None:
            return u.inv(tid, "bad_lot_id")
        lt = d.get("lot_type")
        if not isinstance(lt, str) or lt not in ("pap", "commercial"):
            return u.inv(tid, "bad_lot_type")
        act = d.get("action")
        if not isinstance(act, str) or act not in ("dispense", "return", "bill"):
            return u.inv(tid, "bad_action")
        qty = u.int_in(d.get("qty"), 1, 10000)
        if qty is None:
            return u.inv(tid, "bad_qty")
        pid = u.str_id(d.get("patient_id"))
        if pid is None:
            return u.inv(tid, "bad_patient_id")
        bill = d.get("bill_to_insurance")
        if type(bill) is not bool:
            return u.inv(tid, "bad_bill_flag")
        if lt == "pap" and (bill or act == "bill"):
            return u.inv(tid, "pap_billing_forbidden")
        if act == "bill" and not bill:
            return u.inv(tid, "bill_flag_mismatch")
        bill_allowed = lt == "commercial" and bill
        return {
            "task_id": tid,
            "status": "valid",
            "lot_type": lt,
            "action": act,
            "qty": qty,
            "segregated": True,
            "bill_allowed": bill_allowed,
        }

    def fn_render_otp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("attendance_days", "tenure_months", "takehome_bottles", "weekly_gcode")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        att = u.int_in(d.get("attendance_days"), 1, 7)
        if att is None:
            return u.inv(tid, "bad_attendance")
        tenure = u.int_in(d.get("tenure_months"), 0, 600)
        if tenure is None:
            return u.inv(tid, "bad_tenure")
        bottles = u.int_in(d.get("takehome_bottles"), 0, 27)
        if bottles is None:
            return u.inv(tid, "bad_takehome")
        code = d.get("weekly_gcode")
        allowed_codes = ("G2067", "G2068", "G2069", "G2070", "G2071", "G2072", "G2073", "G2074", "G2075")
        if not isinstance(code, str) or code not in allowed_codes:
            return u.inv(tid, "bad_gcode")
        if tenure < 3:
            cap = 0
        elif tenure < 12:
            cap = 6
        elif tenure < 24:
            cap = 14
        else:
            cap = 27
        by_att = 7 - att
        max_take = cap if cap < by_att else by_att
        if bottles > max_take:
            return u.inv(tid, "takehome_exceeds_cap")
        if tenure < 3:
            expected = "G2067"
        elif tenure < 6:
            expected = "G2068"
        elif tenure < 12:
            expected = "G2069"
        elif tenure < 24:
            expected = "G2070"
        elif tenure < 36:
            expected = "G2071"
        else:
            expected = "G2072"
        if code != expected:
            return u.inv(tid, "gcode_tenure_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "weekly_gcode": code,
            "tier_cap": cap,
            "max_takehome": max_take,
            "attendance_days": att,
            "takehome_bottles": bottles,
            "tenure_months": tenure,
        }

    def fn_render_compound(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ingredients", "complexity")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        comp = d.get("complexity")
        if not isinstance(comp, str) or comp not in ("simple", "moderate", "complex"):
            return u.inv(tid, "bad_complexity")
        items = d.get("ingredients")
        if not isinstance(items, list) or len(items) < 1 or len(items) > 12:
            return u.inv(tid, "bad_ingredients")
        ing_total = 0
        for item in items:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_ingredient")
            ndc_raw = item.get("ndc")
            if not isinstance(ndc_raw, str):
                return u.inv(tid, "bad_ndc")
            ndc = u.str_id(ndc_raw, cap=20)
            if ndc is None or len(ndc) != 11:
                return u.inv(tid, "bad_ndc")
            for ch in ndc:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_ndc")
            unit = u.int_in(item.get("unit_cost_cents"), 0, 100000000)
            if unit is None:
                return u.inv(tid, "bad_unit_cost")
            grams = u.int_in(item.get("qty_grams"), 1, 100000)
            if grams is None:
                return u.inv(tid, "bad_qty_grams")
            ing_total += unit * grams
        if comp == "simple":
            fee = 0
        elif comp == "moderate":
            fee = 500
        else:
            fee = 1000
        total = ing_total + fee
        return {
            "task_id": tid,
            "status": "valid",
            "complexity": comp,
            "ingredient_count": len(items),
            "ingredient_total_cents": ing_total,
            "fee_cents": fee,
            "total_cents": total,
            "compound_line_total_cents": total,
        }

    def fn_render_eye(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("bottle_ml", "drops_per_ml", "drops_per_dose", "eyes", "daily_freq")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ml = u.int_in(d.get("bottle_ml"), 1, 1000)
        if ml is None:
            return u.inv(tid, "bad_bottle_ml")
        dpm = u.int_in(d.get("drops_per_ml"), 1, 200)
        if dpm is None:
            return u.inv(tid, "bad_drops_per_ml")
        dpd = u.int_in(d.get("drops_per_dose"), 1, 10)
        if dpd is None:
            return u.inv(tid, "bad_drops_per_dose")
        eyes = d.get("eyes")
        if not isinstance(eyes, str) or eyes not in ("OD", "OS", "OU"):
            return u.inv(tid, "bad_eyes")
        freq = u.int_in(d.get("daily_freq"), 1, 24)
        if freq is None:
            return u.inv(tid, "bad_daily_freq")
        eye_count = 2 if eyes == "OU" else 1
        total_drops = ml * dpm
        per_day = dpd * eye_count * freq
        days = total_drops // per_day
        return {
            "task_id": tid,
            "status": "valid",
            "eyes": eyes,
            "eyes_count": eye_count,
            "bottle_ml": ml,
            "total_drops": total_drops,
            "drops_per_day": per_day,
            "days_supply": days,
        }

    RENDER_FNS = {
        "med-rx-mail-order-90day-split-calc": fn_render_mail,
        "med-rx-manufacturer-pap-vouchers-tie": fn_render_pap,
        "med-rx-methadone-otp-takehome-sched": fn_render_otp,
        "med-rx-multi-ingredient-compound-bill": fn_render_compound,
        "med-rx-ophthalmic-drop-days-supply": fn_render_eye,
    }
    return RENDER_FNS


def _init_b2():
    def fn_rx_liquid_bottle(tid, d, u):
        req = ("dose_mL_per_dose", "doses_per_day", "course_days", "bottle_sizes_mL", "stability_days")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        dose = u.int_in(d.get("dose_mL_per_dose"), 1, 10000)
        dpd = u.int_in(d.get("doses_per_day"), 1, 24)
        days = u.int_in(d.get("course_days"), 1, 365)
        stab = u.int_in(d.get("stability_days"), 1, 365)
        sizes = d.get("bottle_sizes_mL")
        if dose is None or dpd is None or days is None or stab is None:
            return u.inv(tid, "bad_value")
        if not isinstance(sizes, list) or len(sizes) < 1 or len(sizes) > 12:
            return u.inv(tid, "bad_value")
        vals = []
        for s in sizes:
            v = u.int_in(s, 1, 10000)
            if v is None:
                return u.inv(tid, "bad_value")
            vals.append(v)
        total = dose * dpd * days
        best_size = None
        best_count = None
        best_waste = None
        for s in vals:
            count = (total + s - 1) // s
            waste = count * s - total
            if best_waste is None or waste < best_waste or (waste == best_waste and (count < best_count or (count == best_count and s < best_size))):
                best_size = s
                best_count = count
                best_waste = waste
        return {
            "task_id": tid,
            "status": "valid",
            "total_mL": total,
            "bottle_size_mL": best_size,
            "bottle_count": best_count,
            "total_capacity_mL": best_count * best_size,
            "waste_mL": best_waste,
            "stability_days": stab,
            "stability_ok": days <= stab,
            "stability_shortfall_days": days - stab if days > stab else 0,
        }

    def fn_rx_taper_schedule(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [k for k in ("tablet_mg", "steps") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        tab = u.int_in(d.get("tablet_mg"), 1, 1000)
        steps = d.get("steps")
        if tab is None or not isinstance(steps, list) or len(steps) < 1 or len(steps) > 24:
            return u.inv(tid, "bad_value")
        schedule = []
        total_tabs = 0
        total_days = 0
        day_no = 0
        for st in steps:
            if not isinstance(st, dict):
                return u.inv(tid, "bad_value")
            dm = u.int_in(st.get("dose_mg"), 1, 5000)
            dd = u.int_in(st.get("days"), 1, 365)
            if dm is None or dd is None or dm % tab != 0:
                return u.inv(tid, "bad_value")
            tpd = dm // tab
            total_days += dd
            if total_days > 730:
                return u.inv(tid, "bad_value")
            total_tabs += tpd * dd
            for _ in range(dd):
                day_no += 1
                schedule.append({"day": day_no, "dose_mg": dm, "tablets": tpd})
        return {"task_id": tid, "status": "valid", "total_days": total_days, "total_tablets": total_tabs, "schedule": schedule}

    def fn_rx_pediatric_mg_kg(tid, d, u):
        import math
        req = ("ordered_mg_per_kg_day", "weight_kg", "doses_per_day", "concentration_mg_per_mL", "printed_mL_per_dose_milli")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        order = u.int_in(d.get("ordered_mg_per_kg_day"), 1, 2000)
        kg = u.int_in(d.get("weight_kg"), 1, 300)
        dpd = u.int_in(d.get("doses_per_day"), 1, 24)
        conc = u.int_in(d.get("concentration_mg_per_mL"), 1, 1000)
        printed = u.int_in(d.get("printed_mL_per_dose_milli"), 0, 10000000)
        if order is None or kg is None or dpd is None or conc is None or printed is None:
            return u.inv(tid, "bad_value")
        daily = order * kg
        den = dpd * conc
        comp = u.div_he(daily * 1000, den)
        g = math.gcd(daily, den)
        return {
            "task_id": tid,
            "status": "valid",
            "total_daily_mg": daily,
            "per_dose_mg_milli": u.div_he(daily * 1000, dpd),
            "computed_mL_per_dose_milli": comp,
            "exact_mL_num": daily // g,
            "exact_mL_den": den // g,
            "printed_mL_per_dose_milli": printed,
            "matches_printed": printed == comp,
            "ten_x_high": comp > 0 and printed == comp * 10,
            "ten_x_low": printed > 0 and comp == printed * 10,
        }

    def fn_rx_verify_tat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        if "orders" not in d or d.get("orders") is None:
            return u.need(tid, ["orders"])
        orders = d.get("orders")
        if not isinstance(orders, list) or len(orders) < 1 or len(orders) > 60:
            return u.inv(tid, "bad_value")
        limits = {"STAT": 15, "First-Dose": 30, "Routine": 60}
        agg = {"STAT": [0, 0, 0], "First-Dose": [0, 0, 0], "Routine": [0, 0, 0]}
        total_count = 0
        total_within = 0
        total_tat = 0
        for item in orders:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_value")
            p = item.get("priority")
            if not isinstance(p, str) or p not in limits:
                return u.inv(tid, "bad_value")
            o = u.int_in(item.get("ordered_min"), 0, 1439)
            v = u.int_in(item.get("verified_min"), 0, 1439)
            if o is None or v is None or v < o:
                return u.inv(tid, "bad_value")
            tat = v - o
            agg[p][0] += 1
            agg[p][2] += tat
            if tat < limits[p]:
                agg[p][1] += 1
                total_within += 1
            total_count += 1
            total_tat += tat
        by_priority = {}
        for p in ("STAT", "First-Dose", "Routine"):
            cnt, w, tt = agg[p]
            by_priority[p] = {
                "count": cnt,
                "within_sla": w,
                "total_tat_min": tt,
                "avg_tat_min_hundredths": u.div_he(tt * 100, cnt) if cnt else 0,
                "sla_pct_hundredths": u.div_he(w * 10000, cnt) if cnt else 0,
            }
        return {
            "task_id": tid,
            "status": "valid",
            "total_orders": total_count,
            "total_within_sla": total_within,
            "total_tat_min": total_tat,
            "overall_avg_tat_min_hundredths": u.div_he(total_tat * 100, total_count),
            "overall_sla_pct_hundredths": u.div_he(total_within * 10000, total_count),
            "by_priority": by_priority,
        }

    def fn_rx_refill_rts(tid, d, u):
        import datetime
        req = ("prior_fill", "days_supply", "rule")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        prior = u.parse_date(d.get("prior_fill"))
        days = u.int_in(d.get("days_supply"), 1, 365)
        rule = d.get("rule")
        table = {"commercial": 75, "controlled_85": 85, "controlled_90": 90}
        if prior is None or days is None or not isinstance(rule, str) or rule not in table:
            return u.inv(tid, "bad_value")
        pct = table[rule]
        wait = (days * pct + 99) // 100
        earliest = prior + datetime.timedelta(days=wait)
        return {
            "task_id": tid,
            "status": "valid",
            "prior_fill": prior.isoformat(),
            "days_supply": days,
            "rule": rule,
            "threshold_pct": pct,
            "days_to_wait": wait,
            "earliest_fill_date": earliest.isoformat(),
        }

    RENDER_FNS = {
        "med-rx-oral-liquid-bottle-waste": fn_rx_liquid_bottle,
        "med-rx-oral-taper-schedule-count": fn_rx_taper_schedule,
        "med-rx-pediatric-mg-kg-math-verify": fn_rx_pediatric_mg_kg,
        "med-rx-pharmacist-verification-tat": fn_rx_verify_tat,
        "med-rx-refill-too-soon-rts-calc": fn_rx_refill_rts,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_rems(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("prescriber_id", "pharmacy_id", "prescriber_cert_date", "pharmacy_cert_date", "lab_auth_date", "dispense_date")
        missing = [f for f in req if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        for key in ("prescriber_id", "pharmacy_id"):
            if u.str_id(d.get(key)) is None:
                return u.inv(tid, "bad_" + key)
        dates = {}
        for key in ("prescriber_cert_date", "pharmacy_cert_date", "lab_auth_date", "dispense_date"):
            dt = u.parse_date(d.get(key))
            if dt is None:
                return u.inv(tid, "bad_" + key)
            dates[key] = dt
        disp = dates["dispense_date"]
        if dates["prescriber_cert_date"] > disp:
            return u.inv(tid, "prescriber_cert_after_dispense")
        if dates["pharmacy_cert_date"] > disp:
            return u.inv(tid, "pharmacy_cert_after_dispense")
        if dates["lab_auth_date"] > disp:
            return u.inv(tid, "lab_auth_after_dispense")
        return {"task_id": tid, "status": "valid", "days_prescriber_cert_to_dispense": (disp - dates["prescriber_cert_date"]).days, "days_pharmacy_cert_to_dispense": (disp - dates["pharmacy_cert_date"]).days, "days_lab_auth_to_dispense": (disp - dates["lab_auth_date"]).days, "rems_dispense_authorized": True}

    def fn_render_renal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("rxcui", "crcl_ml_min", "pt_cutoff_ml_min", "order_active")
        missing = [f for f in req if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("rxcui")) is None:
            return u.inv(tid, "bad_rxcui")
        crcl = u.int_in(d.get("crcl_ml_min"), 0, 300)
        if crcl is None:
            return u.inv(tid, "bad_crcl")
        cutoff = u.int_in(d.get("pt_cutoff_ml_min"), 1, 300)
        if cutoff is None:
            return u.inv(tid, "bad_pt_cutoff")
        active = d.get("order_active")
        if type(active) is not bool:
            return u.inv(tid, "bad_order_active")
        below = crcl < cutoff
        queue = bool(active and below)
        return {"task_id": tid, "status": "valid", "below_pt_cutoff": below, "review_queue": queue, "order_active": active}

    def fn_render_sig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dose_units", "daily_frequency", "prn_max_daily", "duration_days", "days_supply")
        missing = [f for f in req if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        specs = (("dose_units", 1, 100), ("daily_frequency", 1, 24), ("prn_max_daily", 1, 24), ("duration_days", 1, 365), ("days_supply", 1, 365))
        vals = {}
        for key, lo, hi in specs:
            val = u.int_in(d.get(key), lo, hi)
            if val is None:
                return u.inv(tid, "bad_" + key)
            vals[key] = val
        eff = vals["daily_frequency"] if vals["daily_frequency"] <= vals["prn_max_daily"] else vals["prn_max_daily"]
        daily_units = vals["dose_units"] * eff
        total_qty = daily_units * vals["duration_days"]
        if vals["days_supply"] != vals["duration_days"]:
            return u.inv(tid, "days_supply_mismatch")
        return {"task_id": tid, "status": "valid", "effective_daily_doses": eff, "daily_units": daily_units, "total_dispense_qty": total_qty, "days_supply": vals["days_supply"], "days_supply_verified": True}

    def fn_render_ftu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ftu_count", "doses_per_day", "days_supply", "tube_size_g", "tubes_dispensed")
        missing = [f for f in req if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        specs = (("ftu_count", 1, 100), ("doses_per_day", 1, 24), ("days_supply", 1, 365), ("tube_size_g", 1, 1000), ("tubes_dispensed", 1, 100))
        vals = {}
        for key, lo, hi in specs:
            val = u.int_in(d.get(key), lo, hi)
            if val is None:
                return u.inv(tid, "bad_" + key)
            vals[key] = val
        daily_mg = vals["ftu_count"] * vals["doses_per_day"] * 500
        tube_mg = vals["tube_size_g"] * 1000
        available_mg = tube_mg * vals["tubes_dispensed"]
        needed_mg = daily_mg * vals["days_supply"]
        covered_days = available_mg // daily_mg
        tubes_needed = (needed_mg + tube_mg - 1) // tube_mg
        if vals["tubes_dispensed"] != tubes_needed:
            return u.inv(tid, "tube_count_mismatch")
        if covered_days != vals["days_supply"]:
            return u.inv(tid, "days_supply_mismatch")
        return {"task_id": tid, "status": "valid", "daily_mg": daily_mg, "total_mg": needed_mg, "tubes_needed": tubes_needed, "covered_days": covered_days, "payer_days_verified": True}

    def fn_render_vax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("stream", "cvx", "ndc", "lot", "opening_doses", "received_doses", "administered_doses", "wasted_doses", "closing_doses")
        missing = [f for f in req if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        stream = u.str_id(d.get("stream"))
        if stream != "vfc" and stream != "private":
            return u.inv(tid, "bad_stream")
        for key in ("cvx", "ndc", "lot"):
            if u.str_id(d.get(key)) is None:
                return u.inv(tid, "bad_" + key)
        specs = (("opening_doses", 0, 100000), ("received_doses", 0, 100000), ("administered_doses", 0, 100000), ("wasted_doses", 0, 100000), ("closing_doses", 0, 100000))
        vals = {}
        for key, lo, hi in specs:
            val = u.int_in(d.get(key), lo, hi)
            if val is None:
                return u.inv(tid, "bad_" + key)
            vals[key] = val
        computed = vals["opening_doses"] + vals["received_doses"] - vals["administered_doses"] - vals["wasted_doses"]
        if computed != vals["closing_doses"]:
            return u.inv(tid, "inventory_mismatch")
        return {"task_id": tid, "status": "valid", "computed_closing_doses": computed, "doses_administered_and_wasted": vals["administered_doses"] + vals["wasted_doses"], "lot_conserved": True}

    RENDER_FNS = {
        "med-rx-rems-cert-dispense-gate": fn_render_rems,
        "med-rx-renal-order-crcl-verify-queue": fn_render_renal,
        "med-rx-sig-quantity-days-supply": fn_render_sig,
        "med-rx-topical-ftu-gram-days-calc": fn_render_ftu,
        "med-rx-vaccines-lot-exp-iis-reconcile": fn_render_vax,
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
