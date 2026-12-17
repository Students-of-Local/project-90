#!/usr/bin/env python3
"""Clean-room independent verifier for med-radiation-tx-77xxx-weekly-calc."""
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
    def fn_check_radonc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("delivery_cpts", "77427_units", "77336_units")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        arr = d["delivery_cpts"]
        if not isinstance(arr, list) or len(arr) > 500:
            return u.inv(tid, "bad_input")
        for item in arr:
            if u.int_in(item, 77385, 77412) is None:
                return u.inv(tid, "bad_input")
        a27 = u.int_in(d["77427_units"], 0, 1000)
        a36 = u.int_in(d["77336_units"], 0, 1000)
        if a27 is None or a36 is None:
            return u.inv(tid, "bad_input")
        count = len(arr)
        expected = (count + 4) // 5 if count > 0 else 0
        remainder = count % 5
        ok_final = (remainder in (0, 3, 4)) if count > 0 else True
        return {
            "task_id": tid,
            "status": "valid",
            "fractions": count,
            "expected_77427": expected,
            "expected_77336": expected,
            "final_ok": ok_final,
            "units_77427_ok": a27 == expected,
            "units_77336_ok": a36 == expected,
        }

    def fn_check_rcm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("rows", "q3", "ar", "days")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        log = d["rows"]
        if not isinstance(log, list) or len(log) < 1 or len(log) > 200:
            return u.inv(tid, "bad_input")
        tot_c = tot_p = tot_a = n_clean = n_first = n_den = 0
        for entry in log:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_input")
            cv = u.int_in(entry.get("c"), 0, 10**12)
            pv = u.int_in(entry.get("p"), 0, 10**12)
            av = u.int_in(entry.get("a"), 0, 10**12)
            dv = u.int_in(entry.get("d"), 0, 1)
            fv = u.int_in(entry.get("f"), 0, 1)
            if cv is None or pv is None or av is None or dv is None or fv is None:
                return u.inv(tid, "bad_input")
            tot_c += cv
            tot_p += pv
            tot_a += av
            if dv == 0:
                n_clean += 1
            else:
                n_den += 1
            if fv == 1:
                n_first += 1
        q3list = d["q3"]
        if not isinstance(q3list, list) or len(q3list) != 3:
            return u.inv(tid, "bad_input")
        q3sum = 0
        for qv in q3list:
            val = u.int_in(qv, 0, 10**15)
            if val is None:
                return u.inv(tid, "bad_input")
            q3sum += val
        ar_val = u.int_in(d["ar"], 0, 10**15)
        days_val = u.int_in(d["days"], 1, 366)
        if ar_val is None or days_val is None:
            return u.inv(tid, "bad_input")
        if tot_c <= 0 or tot_a >= tot_c or q3sum <= 0:
            return u.inv(tid, "bad_input")
        n = len(log)
        return {
            "task_id": tid,
            "status": "valid",
            "claims": n,
            "total_charge_cents": tot_c,
            "total_paid_cents": tot_p,
            "total_adj_cents": tot_a,
            "clean_claim_bps": u.div_he(n_clean * 10000, n),
            "first_pass_bps": u.div_he(n_first * 10000, n),
            "gross_collection_bps": u.div_he(tot_p * 10000, tot_c),
            "net_collection_bps": u.div_he(tot_p * 10000, tot_c - tot_a),
            "denial_bps": u.div_he(n_den * 10000, n),
            "adgc_cents": u.div_he(q3sum, days_val),
            "days_in_ar": u.div_he(ar_val * days_val, q3sum),
        }

    def fn_check_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("as_of", "refs")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        if not isinstance(d["as_of"], str):
            return u.inv(tid, "bad_input")
        as_of_dt = u.parse_date(d["as_of"])
        if as_of_dt is None:
            return u.inv(tid, "bad_input")
        refs = d["refs"]
        if not isinstance(refs, list) or len(refs) > 200:
            return u.inv(tid, "bad_input")
        results = []
        cnt_u = 0
        cnt_m = 0
        for row in refs:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            if "order" not in row or "auth" not in row or "sched" not in row or "report" not in row:
                return u.inv(tid, "bad_input")
            if not isinstance(row["order"], str):
                return u.inv(tid, "bad_input")
            d_order = u.parse_date(row["order"])
            if d_order is None:
                return u.inv(tid, "bad_input")
            d_auth = None
            d_sched = None
            d_report = None
            av = row["auth"]
            if av is not None and av != "":
                if not isinstance(av, str):
                    return u.inv(tid, "bad_input")
                d_auth = u.parse_date(av)
                if d_auth is None:
                    return u.inv(tid, "bad_input")
            sv = row["sched"]
            if sv is not None and sv != "":
                if not isinstance(sv, str):
                    return u.inv(tid, "bad_input")
                d_sched = u.parse_date(sv)
                if d_sched is None:
                    return u.inv(tid, "bad_input")
            rv = row["report"]
            if rv is not None and rv != "":
                if not isinstance(rv, str):
                    return u.inv(tid, "bad_input")
                d_report = u.parse_date(rv)
                if d_report is None:
                    return u.inv(tid, "bad_input")
            chain = [x for x in (d_auth, d_sched, d_report) if x is not None]
            last_dt = d_order
            for dt in chain:
                if dt < last_dt:
                    return u.inv(tid, "bad_input")
                last_dt = dt
            if d_order > as_of_dt or last_dt > as_of_dt:
                return u.inv(tid, "bad_input")
            total = (as_of_dt - d_order).days
            stage = (as_of_dt - last_dt).days
            flag_u = d_sched is None and total > 14
            flag_m = d_report is None and total > 30
            if flag_u:
                cnt_u += 1
            if flag_m:
                cnt_m += 1
            results.append({
                "order_days": total,
                "stage_days": stage,
                "unscheduled_over_14d": flag_u,
                "missing_report_over_30d": flag_m,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(results),
            "unscheduled_over_14d": cnt_u,
            "missing_report_over_30d": cnt_m,
            "items": results,
        }

    def fn_check_visits(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("referral", "ref_npi", "spec_npi", "start", "end", "auth_visits", "done_visits", "as_of")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        if not isinstance(d["referral"], str):
            return u.inv(tid, "bad_input")
        rid = u.str_id(d["referral"], 80)
        if rid is None or rid == "":
            return u.inv(tid, "bad_input")
        for nkey in ("ref_npi", "spec_npi"):
            nv = d[nkey]
            if not isinstance(nv, str):
                return u.inv(tid, "bad_input")
            ns = u.str_id(nv, 80)
            if ns is None or len(ns) != 10:
                return u.inv(tid, "bad_input")
            for digit in ns:
                if digit < "0" or digit > "9":
                    return u.inv(tid, "bad_input")
        sv = d["start"]
        if not isinstance(sv, str):
            return u.inv(tid, "bad_input")
        start_dt = u.parse_date(sv)
        if start_dt is None:
            return u.inv(tid, "bad_input")
        ev = d["end"]
        if not isinstance(ev, str):
            return u.inv(tid, "bad_input")
        end_dt = u.parse_date(ev)
        if end_dt is None:
            return u.inv(tid, "bad_input")
        asv = d["as_of"]
        if not isinstance(asv, str):
            return u.inv(tid, "bad_input")
        asof_dt = u.parse_date(asv)
        if asof_dt is None:
            return u.inv(tid, "bad_input")
        if start_dt > end_dt:
            return u.inv(tid, "bad_input")
        auth_v = u.int_in(d["auth_visits"], 0, 10000)
        done_v = u.int_in(d["done_visits"], 0, 10000)
        if auth_v is None or done_v is None:
            return u.inv(tid, "bad_input")
        rem = auth_v - done_v
        if rem < 0:
            rem = 0
        exp_flag = asof_dt > end_dt
        yet_flag = asof_dt < start_dt
        exh_flag = done_v >= auth_v
        return {
            "task_id": tid,
            "status": "valid",
            "auth_visits": auth_v,
            "done_visits": done_v,
            "remaining": rem,
            "expired": exp_flag,
            "exhausted": exh_flag,
            "not_yet_effective": yet_flag,
            "pre_checkin_block": exp_flag or exh_flag or yet_flag,
            "days_to_expiry": (end_dt - asof_dt).days,
        }

    def fn_check_irf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cmg_code", "tier", "los", "interrupt_days", "rural", "lip_bps", "dsh_bps")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        if not isinstance(d["cmg_code"], str):
            return u.inv(tid, "bad_input")
        code = u.str_id(d["cmg_code"], 8)
        if code is None:
            return u.inv(tid, "bad_input")
        base_map = {"0101": 1200000, "0102": 1350000, "0103": 1500000, "0201": 1650000, "0202": 1800000, "0301": 2000000}
        base_c = base_map.get(code)
        if base_c is None:
            return u.inv(tid, "bad_input")
        if not isinstance(d["tier"], str):
            return u.inv(tid, "bad_input")
        tier_s = u.str_id(d["tier"], 16)
        if tier_s is None:
            return u.inv(tid, "bad_input")
        add_map = {"None": 0, "Tier1": 600, "Tier2": 1200, "Tier3": 1800}
        add_bps = add_map.get(tier_s)
        if add_bps is None:
            return u.inv(tid, "bad_input")
        los_v = u.int_in(d["los"], 0, 365)
        gap_v = u.int_in(d["interrupt_days"], 0, 60)
        rural_v = u.int_in(d["rural"], 0, 1)
        lip_v = u.int_in(d["lip_bps"], 0, 10000)
        dsh_v = u.int_in(d["dsh_bps"], 0, 10000)
        if los_v is None or gap_v is None or rural_v is None or lip_v is None or dsh_v is None:
            return u.inv(tid, "bad_input")
        if gap_v > los_v:
            return u.inv(tid, "bad_input")
        amount = u.div_he(base_c * (10000 + add_bps), 10000)
        if rural_v == 1:
            amount = u.div_he(amount * 15000, 10000)
        amount = u.div_he(amount * (10000 + lip_v), 10000)
        amount = u.div_he(amount * (10000 + dsh_v), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_cents": base_c,
            "tier_add_bps": add_bps,
            "los": los_v,
            "short_stay": los_v < 3,
            "interrupted_le3": gap_v > 0 and gap_v <= 3,
            "payment_cents": amount,
            "rural_applied": rural_v == 1,
            "lip_bps": lip_v,
            "dsh_bps": dsh_v,
        }

    CHECK_FNS = {
        "med-radiation-tx-77xxx-weekly-calc": fn_check_radonc,
        "med-rcm-kpi-monthly-rollup": fn_check_rcm,
        "med-referral-closed-loop-sla-audit": fn_check_sla,
        "med-referral-visit-counter-audit": fn_check_visits,
        "med-rehab-irf-cmg-tier-payment": fn_check_irf,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_mail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = ("days_supply", "qty", "retail30_copay_cents", "mail_tier", "deductible_rem_cents", "oop_rem_cents")
        missing = []
        for key in need_keys:
            if d.get(key) is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        ds = u.int_in(d.get("days_supply"), 30, 90)
        if ds != 30 and ds != 90:
            return u.inv(tid, "bad_days_supply")
        units = u.int_in(d.get("qty"), 1, 1000)
        if units is None:
            return u.inv(tid, "bad_qty")
        copay30 = u.int_in(d.get("retail30_copay_cents"), 0, 100000000)
        if copay30 is None:
            return u.inv(tid, "bad_retail_copay")
        tier_val = d.get("mail_tier")
        if not isinstance(tier_val, str) or tier_val not in ("2x", "2.5x", "3x"):
            return u.inv(tid, "bad_mail_tier")
        ded_rem = u.int_in(d.get("deductible_rem_cents"), 0, 100000000)
        if ded_rem is None:
            return u.inv(tid, "bad_deductible")
        oop_rem = u.int_in(d.get("oop_rem_cents"), 0, 100000000)
        if oop_rem is None:
            return u.inv(tid, "bad_oop")
        mult_packs = ds // 30
        tdays = units * mult_packs
        retail_total = copay30 * tdays
        raw_base = copay30 * units
        if ds == 30:
            mail_total = raw_base
        elif tier_val == "2x":
            mail_total = raw_base * 2
        elif tier_val == "3x":
            mail_total = raw_base * 3
        else:
            mail_total = u.div_he(raw_base * 5, 2)
        ded_used = min(ded_rem, retail_total)
        payable_before_oop = mail_total + ded_used
        final_pay = min(payable_before_oop, oop_rem)
        saved = max(0, retail_total - final_pay)
        return {
            "task_id": tid,
            "status": "valid",
            "days_supply": ds,
            "qty": units,
            "thirty_day_units": tdays,
            "retail_cost_cents": retail_total,
            "mail_copay_cents": mail_total,
            "deductible_applied_cents": ded_used,
            "patient_pay_cents": final_pay,
            "savings_cents": saved,
        }

    def fn_check_pap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = ("lot_id", "lot_type", "action", "qty", "patient_id", "bill_to_insurance")
        missing = [k for k in need_keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        lot_val = u.str_id(d.get("lot_id"))
        if lot_val is None:
            return u.inv(tid, "bad_lot_id")
        kind = d.get("lot_type")
        if not isinstance(kind, str) or kind not in ("pap", "commercial"):
            return u.inv(tid, "bad_lot_type")
        op = d.get("action")
        if not isinstance(op, str) or op not in ("dispense", "return", "bill"):
            return u.inv(tid, "bad_action")
        amount = u.int_in(d.get("qty"), 1, 10000)
        if amount is None:
            return u.inv(tid, "bad_qty")
        pat = u.str_id(d.get("patient_id"))
        if pat is None:
            return u.inv(tid, "bad_patient_id")
        billed = d.get("bill_to_insurance")
        if type(billed) is not bool:
            return u.inv(tid, "bad_bill_flag")
        if kind == "pap" and (billed or op == "bill"):
            return u.inv(tid, "pap_billing_forbidden")
        if op == "bill" and not billed:
            return u.inv(tid, "bill_flag_mismatch")
        allow_bill = (kind == "commercial") and billed
        return {
            "task_id": tid,
            "status": "valid",
            "lot_type": kind,
            "action": op,
            "qty": amount,
            "segregated": True,
            "bill_allowed": allow_bill,
        }

    def fn_check_otp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = ("attendance_days", "tenure_months", "takehome_bottles", "weekly_gcode")
        missing = [k for k in need_keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        days_att = u.int_in(d.get("attendance_days"), 1, 7)
        if days_att is None:
            return u.inv(tid, "bad_attendance")
        months = u.int_in(d.get("tenure_months"), 0, 600)
        if months is None:
            return u.inv(tid, "bad_tenure")
        bottles = u.int_in(d.get("takehome_bottles"), 0, 27)
        if bottles is None:
            return u.inv(tid, "bad_takehome")
        gcode = d.get("weekly_gcode")
        codes = ("G2067", "G2068", "G2069", "G2070", "G2071", "G2072", "G2073", "G2074", "G2075")
        if not isinstance(gcode, str) or gcode not in codes:
            return u.inv(tid, "bad_gcode")
        if months < 3:
            tier_cap = 0
        elif months < 12:
            tier_cap = 6
        elif months < 24:
            tier_cap = 14
        else:
            tier_cap = 27
        slot_limit = 7 - days_att
        allowed_take = min(tier_cap, slot_limit)
        if bottles > allowed_take:
            return u.inv(tid, "takehome_exceeds_cap")
        if months < 3:
            want = "G2067"
        elif months < 6:
            want = "G2068"
        elif months < 12:
            want = "G2069"
        elif months < 24:
            want = "G2070"
        elif months < 36:
            want = "G2071"
        else:
            want = "G2072"
        if gcode != want:
            return u.inv(tid, "gcode_tenure_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "weekly_gcode": gcode,
            "tier_cap": tier_cap,
            "max_takehome": allowed_take,
            "attendance_days": days_att,
            "takehome_bottles": bottles,
            "tenure_months": months,
        }

    def fn_check_compound(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = ("ingredients", "complexity")
        missing = [k for k in need_keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        level = d.get("complexity")
        if not isinstance(level, str) or level not in ("simple", "moderate", "complex"):
            return u.inv(tid, "bad_complexity")
        rows = d.get("ingredients")
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 12:
            return u.inv(tid, "bad_ingredients")
        subtotal = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_ingredient")
            raw_ndc = row.get("ndc")
            if not isinstance(raw_ndc, str):
                return u.inv(tid, "bad_ndc")
            clean_ndc = u.str_id(raw_ndc, cap=20)
            if clean_ndc is None or len(clean_ndc) != 11:
                return u.inv(tid, "bad_ndc")
            bad_char = False
            for digit in clean_ndc:
                if digit < "0" or digit > "9":
                    bad_char = True
                    break
            if bad_char:
                return u.inv(tid, "bad_ndc")
            cost = u.int_in(row.get("unit_cost_cents"), 0, 100000000)
            if cost is None:
                return u.inv(tid, "bad_unit_cost")
            mass = u.int_in(row.get("qty_grams"), 1, 100000)
            if mass is None:
                return u.inv(tid, "bad_qty_grams")
            subtotal += cost * mass
        fee_table = {"simple": 0, "moderate": 500, "complex": 1000}
        disp_fee = fee_table[level]
        grand = subtotal + disp_fee
        return {
            "task_id": tid,
            "status": "valid",
            "complexity": level,
            "ingredient_count": len(rows),
            "ingredient_total_cents": subtotal,
            "fee_cents": disp_fee,
            "total_cents": grand,
            "compound_line_total_cents": grand,
        }

    def fn_check_eye(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = ("bottle_ml", "drops_per_ml", "drops_per_dose", "eyes", "daily_freq")
        missing = [k for k in need_keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        bottle = u.int_in(d.get("bottle_ml"), 1, 1000)
        if bottle is None:
            return u.inv(tid, "bad_bottle_ml")
        density = u.int_in(d.get("drops_per_ml"), 1, 200)
        if density is None:
            return u.inv(tid, "bad_drops_per_ml")
        dose = u.int_in(d.get("drops_per_dose"), 1, 10)
        if dose is None:
            return u.inv(tid, "bad_drops_per_dose")
        side = d.get("eyes")
        if not isinstance(side, str) or side not in ("OD", "OS", "OU"):
            return u.inv(tid, "bad_eyes")
        times = u.int_in(d.get("daily_freq"), 1, 24)
        if times is None:
            return u.inv(tid, "bad_daily_freq")
        n_eyes = 2 if side == "OU" else 1
        available = bottle * density
        daily = dose * n_eyes * times
        result_days = available // daily
        return {
            "task_id": tid,
            "status": "valid",
            "eyes": side,
            "eyes_count": n_eyes,
            "bottle_ml": bottle,
            "total_drops": available,
            "drops_per_day": daily,
            "days_supply": result_days,
        }

    CHECK_FNS = {
        "med-rx-mail-order-90day-split-calc": fn_check_mail,
        "med-rx-manufacturer-pap-vouchers-tie": fn_check_pap,
        "med-rx-methadone-otp-takehome-sched": fn_check_otp,
        "med-rx-multi-ingredient-compound-bill": fn_check_compound,
        "med-rx-ophthalmic-drop-days-supply": fn_check_eye,
    }
    return CHECK_FNS


def _init_b2():
    def chk_rx_liquid_bottle(tid, d, u):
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
        raw = d.get("bottle_sizes_mL")
        if dose is None or dpd is None or days is None or stab is None:
            return u.inv(tid, "bad_value")
        if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 12:
            return u.inv(tid, "bad_value")
        nums = []
        for item in raw:
            val = u.int_in(item, 1, 10000)
            if val is None:
                return u.inv(tid, "bad_value")
            nums.append(val)
        total = dose * dpd * days
        cands = []
        for s in nums:
            cnt = -(-total // s)
            cap = cnt * s
            cands.append((cap - total, cnt, s, cap))
        waste, cnt, size, cap = min(cands)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mL": total,
            "bottle_size_mL": size,
            "bottle_count": cnt,
            "total_capacity_mL": cap,
            "waste_mL": waste,
            "stability_days": stab,
            "stability_ok": days <= stab,
            "stability_shortfall_days": days - stab if days > stab else 0,
        }

    def chk_rx_taper_schedule(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [k for k in ("tablet_mg", "steps") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        tab = u.int_in(d.get("tablet_mg"), 1, 1000)
        raw = d.get("steps")
        if tab is None or not isinstance(raw, list) or len(raw) < 1 or len(raw) > 24:
            return u.inv(tid, "bad_value")
        schedule = []
        day = 0
        total_tabs = 0
        total_days = 0
        for entry in raw:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_value")
            dm = u.int_in(entry.get("dose_mg"), 1, 5000)
            dd = u.int_in(entry.get("days"), 1, 365)
            if dm is None or dd is None or dm % tab != 0:
                return u.inv(tid, "bad_value")
            if total_days + dd > 730:
                return u.inv(tid, "bad_value")
            q = dm // tab
            total_days = total_days + dd
            total_tabs = total_tabs + q * dd
            idx = 0
            while idx < dd:
                day = day + 1
                schedule.append({"day": day, "dose_mg": dm, "tablets": q})
                idx += 1
        return {"task_id": tid, "status": "valid", "total_days": total_days, "total_tablets": total_tabs, "schedule": schedule}

    def chk_rx_pediatric_mg_kg(tid, d, u):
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
        aa = daily
        bb = den
        while bb:
            aa, bb = bb, aa % bb
        return {
            "task_id": tid,
            "status": "valid",
            "total_daily_mg": daily,
            "per_dose_mg_milli": u.div_he(daily * 1000, dpd),
            "computed_mL_per_dose_milli": comp,
            "exact_mL_num": daily // aa,
            "exact_mL_den": den // aa,
            "printed_mL_per_dose_milli": printed,
            "matches_printed": printed == comp,
            "ten_x_high": comp > 0 and printed == comp * 10,
            "ten_x_low": printed > 0 and comp == printed * 10,
        }

    def chk_rx_verify_tat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        if "orders" not in d or d.get("orders") is None:
            return u.need(tid, ["orders"])
        raw = d.get("orders")
        if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 60:
            return u.inv(tid, "bad_value")
        sla = {"STAT": 15, "First-Dose": 30, "Routine": 60}
        tats = {"STAT": [], "First-Dose": [], "Routine": []}
        for row in raw:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_value")
            pr = row.get("priority")
            if not isinstance(pr, str):
                return u.inv(tid, "bad_value")
            if pr != "STAT" and pr != "First-Dose" and pr != "Routine":
                return u.inv(tid, "bad_value")
            a = u.int_in(row.get("ordered_min"), 0, 1439)
            b = u.int_in(row.get("verified_min"), 0, 1439)
            if a is None or b is None or b < a:
                return u.inv(tid, "bad_value")
            tats[pr].append(b - a)
        by_priority = {}
        total_count = 0
        total_within = 0
        total_tat = 0
        for pr in ("STAT", "First-Dose", "Routine"):
            arr = tats[pr]
            cnt = len(arr)
            tt = 0
            ww = 0
            for val in arr:
                tt += val
                if val < sla[pr]:
                    ww += 1
            by_priority[pr] = {
                "count": cnt,
                "within_sla": ww,
                "total_tat_min": tt,
                "avg_tat_min_hundredths": u.div_he(tt * 100, cnt) if cnt > 0 else 0,
                "sla_pct_hundredths": u.div_he(ww * 10000, cnt) if cnt > 0 else 0,
            }
            total_count += cnt
            total_within += ww
            total_tat += tt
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

    def chk_rx_refill_rts(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [k for k in ("prior_fill", "days_supply", "rule") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        prior = u.parse_date(d.get("prior_fill"))
        days = u.int_in(d.get("days_supply"), 1, 365)
        rule = d.get("rule")
        if prior is None or days is None or not isinstance(rule, str):
            return u.inv(tid, "bad_value")
        if rule == "commercial":
            pct = 75
        elif rule == "controlled_85":
            pct = 85
        elif rule == "controlled_90":
            pct = 90
        else:
            return u.inv(tid, "bad_value")
        wait = (days * pct + 99) // 100
        out_date = prior + datetime.timedelta(days=wait)
        return {
            "task_id": tid,
            "status": "valid",
            "prior_fill": prior.isoformat(),
            "days_supply": days,
            "rule": rule,
            "threshold_pct": pct,
            "days_to_wait": wait,
            "earliest_fill_date": out_date.isoformat(),
        }

    CHECK_FNS = {
        "med-rx-oral-liquid-bottle-waste": chk_rx_liquid_bottle,
        "med-rx-oral-taper-schedule-count": chk_rx_taper_schedule,
        "med-rx-pediatric-mg-kg-math-verify": chk_rx_pediatric_mg_kg,
        "med-rx-pharmacist-verification-tat": chk_rx_verify_tat,
        "med-rx-refill-too-soon-rts-calc": chk_rx_refill_rts,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_rems(tid, d, u):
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

    def fn_check_renal(tid, d, u):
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

    def fn_check_sig(tid, d, u):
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

    def fn_check_ftu(tid, d, u):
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

    def fn_check_vax(tid, d, u):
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

    CHECK_FNS = {
        "med-rx-rems-cert-dispense-gate": fn_check_rems,
        "med-rx-renal-order-crcl-verify-queue": fn_check_renal,
        "med-rx-sig-quantity-days-supply": fn_check_sig,
        "med-rx-topical-ftu-gram-days-calc": fn_check_ftu,
        "med-rx-vaccines-lot-exp-iis-reconcile": fn_check_vax,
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
