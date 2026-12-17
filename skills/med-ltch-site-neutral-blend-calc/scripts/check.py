#!/usr/bin/env python3
"""Clean-room independent verifier for med-ltch-site-neutral-blend-calc."""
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
  "med-ltch-site-neutral-blend-calc": "med-ltch-site-neutral-blend-calc",
  "med-ma-mao002-mao004-reconcile": "med-ma-mao002-mao004-reconcile",
  "med-medicaid-dual-qmb-balance-ban": "med-medicaid-dual-qmb-balance-ban",
  "med-medicaid-spenddown-patient-math": "med-medicaid-spenddown-patient-math",
  "med-medicaid-tmsis-extract-lint": "med-medicaid-tmsis-extract-lint",
  "med-medicare-abn-modifier-audit": "med-medicare-abn-modifier-audit",
  "med-medicare-mbi-format-validator": "med-medicare-mbi-format-validator",
  "med-medicare-part-a-benefit-period": "med-medicare-part-a-benefit-period",
  "med-medicare-part-b-deductible-calc": "med-medicare-part-b-deductible-calc",
  "med-medicare-part-d-troop-stage": "med-medicare-part-d-troop-stage",
  "med-ncci-mue-dme-outpatient-audit": "med-ncci-mue-dme-outpatient-audit",
  "med-ncci-mue-practitioner-audit": "med-ncci-mue-practitioner-audit",
  "med-ncci-ptp-hospital-outpt-audit": "med-ncci-ptp-hospital-outpt-audit",
  "med-ncci-ptp-practitioner-audit": "med-ncci-ptp-practitioner-audit",
  "med-ncpdp-provider-id-7digit-luhn": "med-ncpdp-provider-id-7digit-luhn",
  "med-nucc-taxonomy-10char-hierarchy": "med-nucc-taxonomy-10char-hierarchy",
  "med-nurse-staffing-ratio-census-check": "med-nurse-staffing-ratio-census-check",
  "med-observation-g0378-hours-calc": "med-observation-g0378-hours-calc",
  "med-occ-health-n95-tb-clearance-log": "med-occ-health-n95-tb-clearance-log",
  "med-onc-ht1-b10-ehi-export-package": "med-onc-ht1-b10-ehi-export-package"
}
REQ_FIELDS = {
  "med-ltch-site-neutral-blend-calc": [
    "icu_days",
    "vent_hours",
    "drg_cents",
    "sn_cents",
    "los_days",
    "alos_days"
  ],
  "med-ma-mao002-mao004-reconcile": [
    "outbound",
    "mao002",
    "mao004"
  ],
  "med-medicaid-dual-qmb-balance-ban": [
    "qmb",
    "pr1_cents",
    "pr2_cents",
    "pr3_cents"
  ],
  "med-medicaid-spenddown-patient-math": [
    "liability_cents",
    "bills"
  ],
  "med-medicaid-tmsis-extract-lint": [
    "records"
  ],
  "med-medicare-abn-modifier-audit": [
    "signed_date",
    "dos",
    "estimated_cost_cents",
    "modifier"
  ],
  "med-medicare-mbi-format-validator": [
    "mbi"
  ],
  "med-medicare-part-a-benefit-period": [
    "admit_date",
    "discharge_date",
    "prior_benefit_day",
    "prior_lifetime_reserve_used"
  ],
  "med-medicare-part-b-deductible-calc": [
    "approved_cents",
    "deductible_remaining_cents"
  ],
  "med-medicare-part-d-troop-stage": [
    "fills"
  ],
  "med-ncci-mue-dme-outpatient-audit": [
    "claim_id",
    "hcpcs",
    "dos",
    "billed_units",
    "mue_max",
    "effective_date",
    "termination_date"
  ],
  "med-ncci-mue-practitioner-audit": [
    "claim_id",
    "cpt",
    "dos",
    "billed_units",
    "mue_max",
    "mai",
    "prior_units"
  ],
  "med-ncci-ptp-hospital-outpt-audit": [
    "claim_id",
    "col1",
    "col2",
    "dos",
    "effective_date",
    "deletion_date",
    "modifier_indicator",
    "modifier"
  ],
  "med-ncci-ptp-practitioner-audit": [
    "patient_id",
    "dos",
    "lines",
    "edits"
  ],
  "med-ncpdp-provider-id-7digit-luhn": [
    "ncpdp_id",
    "state",
    "directory_state"
  ],
  "med-nucc-taxonomy-10char-hierarchy": [
    "code"
  ],
  "med-nurse-staffing-ratio-census-check": [
    "unit",
    "census",
    "rn_count"
  ],
  "med-observation-g0378-hours-calc": [
    "start",
    "stop"
  ],
  "med-occ-health-n95-tb-clearance-log": [
    "as_of",
    "employees"
  ],
  "med-onc-ht1-b10-ehi-export-package": [
    "dict_format",
    "files",
    "target_ids",
    "export_ids"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-ltch-site-neutral-blend-calc": [
    "alos_days",
    "drg_cents",
    "icu_days",
    "los_days",
    "sn_cents",
    "vent_hours"
  ],
  "med-ma-mao002-mao004-reconcile": [
    "mao002",
    "mao004",
    "outbound"
  ],
  "med-medicaid-dual-qmb-balance-ban": [
    "pr1_cents",
    "pr2_cents",
    "pr3_cents",
    "qmb"
  ],
  "med-medicaid-spenddown-patient-math": [
    "bills",
    "liability_cents"
  ],
  "med-medicaid-tmsis-extract-lint": [
    "records"
  ],
  "med-medicare-abn-modifier-audit": [
    "dos",
    "estimated_cost_cents",
    "modifier",
    "signed_date"
  ],
  "med-medicare-mbi-format-validator": [
    "mbi"
  ],
  "med-medicare-part-a-benefit-period": [
    "admit_date",
    "discharge_date",
    "prior_benefit_day",
    "prior_discharge_date",
    "prior_lifetime_reserve_used"
  ],
  "med-medicare-part-b-deductible-calc": [
    "approved_cents",
    "deductible_remaining_cents"
  ],
  "med-medicare-part-d-troop-stage": [
    "fills"
  ],
  "med-ncci-mue-dme-outpatient-audit": [
    "billed_units",
    "claim_id",
    "dos",
    "effective_date",
    "hcpcs",
    "mue_max",
    "termination_date"
  ],
  "med-ncci-mue-practitioner-audit": [
    "billed_units",
    "claim_id",
    "cpt",
    "dos",
    "mai",
    "mue_max",
    "prior_units"
  ],
  "med-ncci-ptp-hospital-outpt-audit": [
    "claim_id",
    "col1",
    "col2",
    "deletion_date",
    "dos",
    "effective_date",
    "modifier",
    "modifier_indicator"
  ],
  "med-ncci-ptp-practitioner-audit": [
    "dos",
    "edits",
    "lines",
    "patient_id"
  ],
  "med-ncpdp-provider-id-7digit-luhn": [
    "directory_state",
    "ncpdp_id",
    "state"
  ],
  "med-nucc-taxonomy-10char-hierarchy": [
    "classification",
    "code",
    "grouping",
    "specialization"
  ],
  "med-nurse-staffing-ratio-census-check": [
    "census",
    "rn_count",
    "shift",
    "unit"
  ],
  "med-observation-g0378-hours-calc": [
    "carveout_min",
    "start",
    "stop"
  ],
  "med-occ-health-n95-tb-clearance-log": [
    "as_of",
    "employees"
  ],
  "med-onc-ht1-b10-ehi-export-package": [
    "dict_format",
    "export_ids",
    "files",
    "target_ids"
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    import datetime

    def fn_check_ltch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        keys = ("icu_days", "vent_hours", "drg_cents", "sn_cents", "los_days", "alos_days")
        absent = [k for k in keys if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        vals = []
        limits = ((0, 3650, "bad_icu_days"), (0, 87840, "bad_vent_hours"), (0, 10**12, "bad_drg_cents"), (0, 10**12, "bad_sn_cents"), (0, 3650, "bad_los_days"), (1, 3650, "bad_alos_days"))
        for k, (lo, hi, code) in zip(keys, limits):
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, code)
            vals.append(v)
        icu, vent, drg, sn, los, alos = vals
        full = icu >= 3 or vent >= 96
        if full:
            route, sso, payable = "full_ms_ltc_drg", False, drg
        else:
            sso = los < alos
            route = "site_neutral_ipps"
            payable = u.div_he(sn * los, alos) if sso else sn
        return {"task_id": tid, "status": "valid", "qualifies_full": full, "rate_route": route, "sso_applied": sso, "payable_cents": payable}

    def fn_check_mao(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        for k in ("outbound", "mao002", "mao004"):
            if d.get(k) is None:
                return u.need(tid, [k for k in ("outbound", "mao002", "mao004") if d.get(k) is None])
        out, m2, m4 = d["outbound"], d["mao002"], d["mao004"]
        for v, code in ((out, "bad_outbound"), (m2, "bad_mao002"), (m4, "bad_mao004")):
            if not isinstance(v, str) or len(v) > 2000:
                return u.inv(tid, code)
        def valid_id(x):
            if not x or len(x) > 40 or not x.isascii():
                return False
            return all(ch.isalnum() or ch in "_-" for ch in x)
        olist = out.split(",")
        if any(not valid_id(x) for x in olist) or len(set(olist)) != len(olist):
            return u.inv(tid, "bad_outbound")
        sets = []
        for s, codes, code in ((m2, ("A", "R"), "bad_mao002"), (m4, ("P", "F"), "bad_mao004")):
            mp = {}
            for part in s.split(","):
                if part.count(":") != 1:
                    return u.inv(tid, code)
                k, c = part.split(":")
                if not valid_id(k) or c not in codes or k in mp:
                    return u.inv(tid, code)
                mp[k] = c
            sets.append(mp)
        p2, p4 = sets
        rej = sorted(k for k, v in p2.items() if v == "R")
        flt = sorted(k for k, v in p4.items() if v == "F")
        resub = sorted(set(rej + flt).intersection(set(olist)))
        return {"task_id": tid, "status": "valid", "accepted": sorted(k for k, v in p2.items() if v == "A"), "rejected": rej, "filtered": flt, "resubmit": resub}

    def fn_check_qmb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        ks = ("qmb", "pr1_cents", "pr2_cents", "pr3_cents")
        missing = [k for k in ks if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        q = u.csv_bool(d["qmb"])
        if q is None:
            return u.inv(tid, "bad_qmb")
        a = u.int_in(d["pr1_cents"], 0, 10**10)
        if a is None:
            return u.inv(tid, "bad_pr1_cents")
        b = u.int_in(d["pr2_cents"], 0, 10**10)
        if b is None:
            return u.inv(tid, "bad_pr2_cents")
        c = u.int_in(d["pr3_cents"], 0, 10**10)
        if c is None:
            return u.inv(tid, "bad_pr3_cents")
        if q:
            return {"task_id": tid, "status": "valid", "qmb": True, "patient_transfer_cents": 0, "state_medicaid_cents": a + b, "qmb_writeoff_cents": c}
        return {"task_id": tid, "status": "valid", "qmb": False, "patient_transfer_cents": a + b + c, "state_medicaid_cents": 0, "qmb_writeoff_cents": 0}

    def fn_check_spenddown(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        ks = ("liability_cents", "bills")
        lacking = [k for k in ks if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        liab = u.int_in(d["liability_cents"], 1, 10**12)
        if liab is None:
            return u.inv(tid, "bad_liability_cents")
        bl = d["bills"]
        if not isinstance(bl, list) or len(bl) > 200:
            return u.inv(tid, "bad_bills")
        rows = []
        for idx in range(len(bl)):
            item = bl[idx]
            if not isinstance(item, dict) or item.get("date") is None or item.get("cents") is None:
                return u.inv(tid, "bad_bill")
            raw_date = item["date"]
            if not isinstance(raw_date, str):
                return u.inv(tid, "bad_bill_date")
            parsed_date = u.parse_date(raw_date)
            if parsed_date is None:
                return u.inv(tid, "bad_bill_date")
            cents = u.int_in(item["cents"], 0, 10**12)
            if cents is None:
                return u.inv(tid, "bad_bill_cents")
            rows.append((parsed_date, idx, cents))
        rows.sort(key=lambda t: (t[0], t[1]))
        total = 0
        hit = None
        for day, _idx, cents in rows:
            total += cents
            if total >= liab:
                hit = day.isoformat()
                break
        if hit is not None:
            return {"task_id": tid, "status": "valid", "activated": True, "activation_date": hit, "spent_cents": total, "remaining_cents": 0}
        return {"task_id": tid, "status": "valid", "activated": False, "activation_date": None, "spent_cents": total, "remaining_cents": liab - total}

    def fn_check_tmsis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        if d.get("records") is None:
            return u.need(tid, ["records"])
        recs = d["records"]
        if not isinstance(recs, list) or len(recs) < 1 or len(recs) > 200:
            return u.inv(tid, "bad_records")
        for r in recs:
            if not isinstance(r, str):
                return u.inv(tid, "bad_records")
        if not recs[-1].startswith("CTL"):
            return u.inv(tid, "missing_control")
        rows = recs[:-1]
        if len(rows) == 0:
            return u.inv(tid, "missing_data")
        total = 0
        fips0 = None
        seen = []
        for rec in rows:
            if len(rec) != 33:
                return u.inv(tid, "bad_record_len")
            typ = rec[:3]
            if typ not in ("ELG", "CIP", "CLT", "COT", "CRX"):
                return u.inv(tid, "bad_record_type")
            fips = rec[3:5]
            if not (fips.isascii() and fips.isdigit()) or not (1 <= int(fips) <= 56):
                return u.inv(tid, "bad_fips")
            if fips0 is None:
                fips0 = fips
            elif fips0 != fips:
                return u.inv(tid, "mixed_fips")
            msis = rec[5:25]
            body = msis.rstrip(" ")
            if len(body) == 0:
                return u.inv(tid, "bad_msis_id")
            ok = True
            for ch in body:
                if not (ch.isascii() and ch.isalnum()):
                    ok = False
                    break
            if not ok:
                return u.inv(tid, "bad_msis_id")
            if msis != body + " " * (20 - len(body)):
                return u.inv(tid, "bad_msis_padding")
            amount = rec[25:33]
            if not (amount.isascii() and amount.isdigit()):
                return u.inv(tid, "bad_amount")
            total += int(amount)
            if typ not in seen:
                seen.append(typ)
        ctl = recs[-1]
        if len(ctl) != 21:
            return u.inv(tid, "bad_control")
        cf, cc, cs = ctl[3:5], ctl[5:9], ctl[9:21]
        if not (cf.isascii() and cf.isdigit() and cc.isascii() and cc.isdigit() and cs.isascii() and cs.isdigit()):
            return u.inv(tid, "bad_control")
        if cf != fips0:
            return u.inv(tid, "control_fips_mismatch")
        if int(cc) != len(rows):
            return u.inv(tid, "control_count_mismatch")
        if int(cs) != total:
            return u.inv(tid, "control_total_mismatch")
        return {"task_id": tid, "status": "valid", "record_count": len(rows), "total_cents": total, "types": sorted(seen), "state_fips": fips0}

    CHECK_FNS = {
        "med-ltch-site-neutral-blend-calc": fn_check_ltch,
        "med-ma-mao002-mao004-reconcile": fn_check_mao,
        "med-medicaid-dual-qmb-balance-ban": fn_check_qmb,
        "med-medicaid-spenddown-patient-math": fn_check_spenddown,
        "med-medicaid-tmsis-extract-lint": fn_check_tmsis,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_abn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("signed_date", "dos", "estimated_cost_cents", "modifier"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        signed = u.parse_date(d["signed_date"])
        if signed is None:
            return u.inv(tid, "bad_signed_date")
        dos = u.parse_date(d["dos"])
        if dos is None:
            return u.inv(tid, "bad_dos")
        cents = u.int_in(d["estimated_cost_cents"], 0, 1000000000)
        if cents is None:
            return u.inv(tid, "bad_estimated_cost_cents")
        if cents == 0:
            return u.inv(tid, "estimated_cost_not_populated")
        modifier = d["modifier"]
        if not isinstance(modifier, str):
            return u.inv(tid, "bad_modifier")
        if modifier != "GA" and modifier != "GX" and modifier != "GY" and modifier != "GZ":
            return u.inv(tid, "bad_modifier")
        if signed > dos:
            return u.inv(tid, "abn_signed_after_dos")
        return {"task_id": tid, "status": "valid", "signed_date": signed.isoformat(), "dos": dos.isoformat(), "estimated_cost_cents": cents, "modifier": modifier, "abn_valid": modifier == "GA"}

    def fn_check_mbi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "mbi" not in d or d["mbi"] is None:
            return u.need(tid, ["mbi"])
        s = d["mbi"]
        if not isinstance(s, str):
            return u.inv(tid, "bad_mbi_type")
        nums = "0123456789"
        okletters = "ACDEFGHJKLMNPQRTUVWXY"
        allowed = nums + okletters
        stripped = s.replace("-", "")
        if len(stripped) == 9 and all(ch in nums for ch in stripped):
            return u.inv(tid, "legacy_hicn")
        if len(stripped) == 10 and all(ch in nums for ch in stripped[:9]) and stripped[9] in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            return u.inv(tid, "legacy_hicn")
        if len(s) != 11:
            return u.inv(tid, "mbi_length")
        for ch in s:
            if ch not in allowed:
                return u.inv(tid, "mbi_charset")
        roles = "NAXNAXNXAXN"
        for idx in range(11):
            ch = s[idx]
            role = roles[idx]
            if role == "N":
                if ch not in nums or (idx == 0 and ch == "0"):
                    return u.inv(tid, "mbi_position")
            elif role == "A":
                if ch not in okletters:
                    return u.inv(tid, "mbi_position")
        return {"task_id": tid, "status": "valid", "mbi": s, "mbi_valid": True}

    def fn_check_parta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("admit_date", "discharge_date", "prior_benefit_day", "prior_lifetime_reserve_used"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        admit = u.parse_date(d["admit_date"])
        if admit is None:
            return u.inv(tid, "bad_admit_date")
        discharge = u.parse_date(d["discharge_date"])
        if discharge is None:
            return u.inv(tid, "bad_discharge_date")
        prior_day = u.int_in(d["prior_benefit_day"], 0, 90)
        if prior_day is None:
            return u.inv(tid, "bad_prior_benefit_day")
        prior_lrd = u.int_in(d["prior_lifetime_reserve_used"], 0, 60)
        if prior_lrd is None:
            return u.inv(tid, "bad_prior_lifetime_reserve_used")
        if discharge < admit:
            return u.inv(tid, "discharge_before_admit")
        prior_dc = None
        if "prior_discharge_date" in d and d["prior_discharge_date"] is not None:
            prior_dc = u.parse_date(d["prior_discharge_date"])
            if prior_dc is None:
                return u.inv(tid, "bad_prior_discharge_date")
            if prior_dc > admit:
                return u.inv(tid, "prior_discharge_after_admit")
        effective = prior_day
        reset = False
        if prior_dc is not None and prior_day > 0 and (admit - prior_dc).days > 60:
            effective = 0
            reset = True
        length = (discharge - admit).days + 1
        first = effective + 1
        last = effective + length
        full_days = 0
        if first <= 60:
            cap60 = last if last < 60 else 60
            full_days = cap60 - first + 1
            if full_days < 0:
                full_days = 0
        coin_days = 0
        c_lo = first if first > 61 else 61
        c_hi = last if last < 90 else 90
        if c_lo <= c_hi:
            coin_days = c_hi - c_lo + 1
        reserve_days = 0
        if last >= 91:
            r_lo = first if first > 91 else 91
            reserve_days = last - r_lo + 1
        if prior_lrd + reserve_days > 60:
            return u.inv(tid, "lifetime_reserve_exhausted")
        deductible = 167600 if effective == 0 else 0
        hospital_coins = coin_days * 41900
        reserve_coins = reserve_days * 83800
        return {"task_id": tid, "status": "valid", "benefit_start_day": first, "benefit_end_day": last, "full_coverage_days": full_days, "coinsurance_days": coin_days, "lifetime_reserve_days": reserve_days, "reset_applied": reset, "deductible_cents": deductible, "hospital_coinsurance_cents": hospital_coins, "lifetime_reserve_coinsurance_cents": reserve_coins, "patient_total_cents": deductible + hospital_coins + reserve_coins}

    def fn_check_partb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("approved_cents", "deductible_remaining_cents"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        amount = u.int_in(d["approved_cents"], 0, 100000000000)
        if amount is None:
            return u.inv(tid, "bad_approved_cents")
        rem = u.int_in(d["deductible_remaining_cents"], 0, 100000000000)
        if rem is None:
            return u.inv(tid, "bad_deductible_remaining_cents")
        used = amount if amount < rem else rem
        rest = amount - used
        medicare = u.div_he(rest * 80, 100)
        beneficiary_coins = rest - medicare
        return {"task_id": tid, "status": "valid", "approved_cents": amount, "deductible_applied_cents": used, "deductible_remaining_after_cents": rem - used, "medicare_pay_cents": medicare, "beneficiary_coinsurance_cents": beneficiary_coins, "beneficiary_total_cents": used + beneficiary_coins}

    def fn_check_partd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "fills" not in d or d["fills"] is None:
            return u.need(tid, ["fills"])
        fills = d["fills"]
        if not isinstance(fills, list):
            return u.inv(tid, "bad_fills")
        if len(fills) == 0:
            return u.inv(tid, "no_fills")
        if len(fills) > 50:
            return u.inv(tid, "too_many_fills")
        gross = 0
        out_of_pocket = 0
        deductible = 0
        coins = 0
        catastrophic = False
        for item in fills:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_fill")
            if "gross_cents" not in item or item["gross_cents"] is None:
                return u.inv(tid, "invalid_fill")
            price = u.int_in(item["gross_cents"], 0, 1000000000)
            if price is None:
                return u.inv(tid, "invalid_fill")
            gross += price
            if out_of_pocket >= 200000:
                catastrophic = True
                continue
            ded_room = 59000 - deductible
            if ded_room < 0:
                ded_room = 0
            ded_part = price if price < ded_room else ded_room
            coverage_part = price - ded_part
            coin_part = u.div_he(coverage_part * 25, 100)
            needed = ded_part + coin_part
            space = 200000 - out_of_pocket
            paid = needed if needed <= space else space
            ded_paid = ded_part if ded_part <= paid else paid
            deductible += ded_paid
            coins += paid - ded_paid
            out_of_pocket += paid
            if out_of_pocket >= 200000:
                catastrophic = True
        return {"task_id": tid, "status": "valid", "total_gross_cents": gross, "total_beneficiary_cents": out_of_pocket, "deductible_used_cents": deductible, "coinsurance_cents": coins, "plan_pay_cents": gross - out_of_pocket, "catastrophic_reached": catastrophic}

    CHECK_FNS = {
        "med-medicare-abn-modifier-audit": fn_check_abn,
        "med-medicare-mbi-format-validator": fn_check_mbi,
        "med-medicare-part-a-benefit-period": fn_check_parta,
        "med-medicare-part-b-deductible-calc": fn_check_partb,
        "med-medicare-part-d-troop-stage": fn_check_partd,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_mue_dme(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("claim_id", "hcpcs", "dos", "billed_units", "mue_max", "effective_date", "termination_date")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        c = u.str_id(d.get("claim_id"), 80)
        h = u.str_id(d.get("hcpcs"), 16)
        ds = u.parse_date(d.get("dos"))
        e = u.parse_date(d.get("effective_date"))
        t = u.parse_date(d.get("termination_date"))
        b = u.int_in(d.get("billed_units"), 1, 999999)
        m = u.int_in(d.get("mue_max"), 1, 999999)
        if None in (c, h, ds, e, t, b, m):
            return u.inv(tid, "bad_field")
        okw = e <= ds and ds <= t
        okc = b <= m
        return {
            "task_id": tid, "status": "valid", "claim_id": c, "hcpcs": h,
            "in_window": okw, "within_cap": okc,
            "compliant": okw and okc, "allowed_units": m if b > m else b,
        }

    def fn_check_mue_prac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("claim_id", "cpt", "dos", "billed_units", "mue_max", "mai", "prior_units")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        c = u.str_id(d.get("claim_id"), 80)
        p = u.str_id(d.get("cpt"), 16)
        ds = u.parse_date(d.get("dos"))
        b = u.int_in(d.get("billed_units"), 1, 999999)
        m = u.int_in(d.get("mue_max"), 1, 999999)
        mi = u.int_in(d.get("mai"), 1, 3)
        pr = u.int_in(d.get("prior_units"), 0, 999999)
        if None in (c, p, ds, b, m, mi, pr):
            return u.inv(tid, "bad_field")
        if mi == 1:
            tot = b
        else:
            tot = pr + b
        ok = tot <= m
        return {
            "task_id": tid, "status": "valid", "claim_id": c, "cpt": p,
            "dos": ds.isoformat(), "mai": mi, "total_units": tot,
            "within_cap": ok, "compliant": ok,
        }

    def fn_check_ptp_hosp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("claim_id", "col1", "col2", "dos", "effective_date", "deletion_date", "modifier_indicator", "modifier")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        c = u.str_id(d.get("claim_id"), 80)
        a = u.str_id(d.get("col1"), 16)
        b = u.str_id(d.get("col2"), 16)
        ds = u.parse_date(d.get("dos"))
        e = u.parse_date(d.get("effective_date"))
        de = u.parse_date(d.get("deletion_date"))
        mi = u.int_in(d.get("modifier_indicator"), 0, 9)
        md = u.str_id(d.get("modifier"), 16)
        if None in (c, a, b, ds, e, de, mi, md):
            return u.inv(tid, "bad_field")
        if mi not in (0, 1, 9):
            return u.inv(tid, "bad_field")
        act = e <= ds and ds <= de
        bun = False
        byp = False
        if act:
            if mi == 0:
                bun = True
            elif mi == 1:
                if md in ("59", "XE", "XS", "XP", "XU", "LT", "RT"):
                    byp = True
                else:
                    bun = True
        return {
            "task_id": tid, "status": "valid", "claim_id": c,
            "active_edit": act, "bundled": bun,
            "bypassed": byp, "compliant": not bun,
        }

    def fn_check_ptp_prac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("patient_id", "dos", "lines", "edits")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("patient_id"), 80)
        dos = u.parse_date(d.get("dos"))
        if pid is None or dos is None:
            return u.inv(tid, "bad_field")
        lraw = d.get("lines")
        eraw = d.get("edits")
        if not isinstance(lraw, list) or not isinstance(eraw, list):
            return u.inv(tid, "bad_field")
        if len(lraw) < 1 or len(lraw) > 25 or len(eraw) < 1 or len(eraw) > 25:
            return u.inv(tid, "bad_field")
        ls = []
        for row in lraw:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            x = u.str_id(row.get("cpt"), 16)
            y = u.str_id(row.get("mod"), 16)
            if x is None or y is None:
                return u.inv(tid, "bad_field")
            ls.append({"cpt": x, "mod": y})
        ed = []
        for row in eraw:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            x = u.str_id(row.get("col1"), 16)
            y = u.str_id(row.get("col2"), 16)
            z = u.int_in(row.get("mi"), 0, 9)
            if x is None or y is None or z is None:
                return u.inv(tid, "bad_field")
            if not (z == 0 or z == 1 or z == 9):
                return u.inv(tid, "bad_field")
            ed.append({"col1": x, "col2": y, "mi": z})
        checked = 0
        bad = 0
        ai = 0
        while ai < len(ed):
            e = ed[ai]
            li = 0
            while li < len(ls):
                if ls[li]["cpt"] == e["col1"]:
                    lj = 0
                    while lj < len(ls):
                        if lj != li and ls[lj]["cpt"] == e["col2"]:
                            checked += 1
                            if e["mi"] == 0:
                                bad += 1
                            elif e["mi"] == 1:
                                mm = ls[lj]["mod"]
                                if mm != "59" and mm != "XE" and mm != "XS" and mm != "XP" and mm != "XU":
                                    bad += 1
                        lj += 1
                li += 1
            ai += 1
        return {
            "task_id": tid, "status": "valid", "patient_id": pid,
            "dos": dos.isoformat(), "checked_pairs": checked,
            "violations": bad, "compliant": bad == 0,
        }

    def fn_check_ncpdp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ncpdp_id", "state", "directory_state")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        nid = u.str_id(d.get("ncpdp_id"), 16)
        st = u.str_id(d.get("state"), 8)
        dst = u.str_id(d.get("directory_state"), 8)
        if nid is None or st is None or dst is None:
            return u.inv(tid, "bad_field")
        if len(nid) != 7 or not nid.isdigit():
            return u.inv(tid, "bad_field")
        codes = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(" ")
        pi = int(nid[0:2])
        pst = codes[pi - 1] if 1 <= pi <= 51 else None
        poke = pst is not None and pst == st
        sm = 0
        pos = 0
        for ch in reversed(nid):
            val = ord(ch) - 48
            if pos % 2 == 1:
                val = val + val
                if val > 9:
                    val = val - 9
            sm += val
            pos += 1
        lok = (sm % 10) == 0
        dok = st == dst
        return {
            "task_id": tid, "status": "valid", "ncpdp_id": nid, "state": st,
            "prefix_state": pst, "prefix_ok": poke, "luhn_ok": lok,
            "directory_match": dok, "compliant": poke and lok and dok,
        }

    CHECK_FNS = {
        "med-ncci-mue-dme-outpatient-audit": fn_check_mue_dme,
        "med-ncci-mue-practitioner-audit": fn_check_mue_prac,
        "med-ncci-ptp-hospital-outpt-audit": fn_check_ptp_hosp,
        "med-ncci-ptp-practitioner-audit": fn_check_ptp_prac,
        "med-ncpdp-provider-id-7digit-luhn": fn_check_ncpdp,
    }
    return CHECK_FNS


def _init_b3():
    import datetime

    def fn_check_nucc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "code" not in d:
            return u.need(tid, ["code"])
        val = d.get("code")
        if not isinstance(val, str):
            return u.inv(tid, "bad_input")
        if len(val) != 10 or val[9] != "X":
            return u.inv(tid, "bad_input")
        allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        for ch in val:
            if ch not in allowed:
                return u.inv(tid, "bad_input")
        known = {
            "207Q00000X": ("Allopathic & Osteopathic Physicians", "Family Medicine", "Family Medicine"),
            "208000000X": ("Allopathic & Osteopathic Physicians", "Pediatrics", "Pediatrics"),
            "207R00000X": ("Allopathic & Osteopathic Physicians", "Internal Medicine", "Internal Medicine"),
            "163W00000X": ("Nursing Service Related Providers", "Registered Nurse", "General Practice"),
        }
        hit = known.get(val)
        if hit is None:
            return u.inv(tid, "bad_input")
        g, c, s = hit
        if "grouping" in d and (not isinstance(d["grouping"], str) or d["grouping"] != g):
            return u.inv(tid, "bad_input")
        if "classification" in d and (not isinstance(d["classification"], str) or d["classification"] != c):
            return u.inv(tid, "bad_input")
        if "specialization" in d and (not isinstance(d["specialization"], str) or d["specialization"] != s):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "code": val, "grouping": g,
                "classification": c, "specialization": s}

    def fn_check_nurse(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("unit", "census", "rn_count")
        miss = []
        for f in req:
            if f not in d:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        unit = d.get("unit")
        if not isinstance(unit, str):
            return u.inv(tid, "bad_input")
        table = {"ICU": 2, "Stepdown": 3, "MedSurg": 5}
        if unit not in table:
            return u.inv(tid, "bad_input")
        census = u.int_in(d.get("census"), 0, 1000)
        rn = u.int_in(d.get("rn_count"), 0, 1000)
        if census is None or rn is None:
            return u.inv(tid, "bad_input")
        if "shift" in d:
            sh = d["shift"]
            if not isinstance(sh, str) or len(sh) < 1 or len(sh) > 40:
                return u.inv(tid, "bad_input")
        mp = table[unit]
        need_rns = (census + mp - 1) // mp
        return {"task_id": tid, "status": "valid", "required_rns": need_rns,
                "compliant": rn >= need_rns, "patient_count": census,
                "rn_count": rn, "max_patients_per_rn": mp}

    def fn_check_obs(tid, d, u):
        from datetime import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if "start" not in d:
            miss.append("start")
        if "stop" not in d:
            miss.append("stop")
        if miss:
            return u.need(tid, miss)

        def parse(s):
            if type(s) is not str or len(s) != 16:
                return None
            if s[4] != "-" or s[7] != "-" or s[10] != "T" or s[13] != ":":
                return None
            digits = (0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15)
            for j in digits:
                if s[j] < "0" or s[j] > "9":
                    return None
            try:
                return datetime.strptime(s, "%Y-%m-%dT%H:%M")
            except Exception:
                return None

        a = parse(d.get("start"))
        b = parse(d.get("stop"))
        if a is None or b is None or b < a:
            return u.inv(tid, "bad_input")
        carve = 0
        if "carveout_min" in d:
            c = u.int_in(d.get("carveout_min"), 0, 100000)
            if c is None:
                return u.inv(tid, "bad_input")
            carve = c
        diff = b - a
        mins = diff.days * 1440 + diff.seconds // 60
        active = mins - carve
        if active < 0:
            active = 0
        units = (active + 30) // 60
        return {"task_id": tid, "status": "valid", "active_minutes": active,
                "g0378_units": units, "eight_hour_apc": units >= 8}

    def fn_check_occ(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("as_of", "employees") if k not in d]
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_input")
        emps = d.get("employees")
        if type(emps) is not list or len(emps) < 1 or len(emps) > 50:
            return u.inv(tid, "bad_input")
        total = 0
        ok_count = 0
        for item in emps:
            if type(item) is not dict:
                return u.inv(tid, "bad_input")
            if u.str_id(item.get("id"), 80) is None:
                return u.inv(tid, "bad_input")
            tb = u.parse_date(item.get("tb"))
            flu = u.parse_date(item.get("flu"))
            model = u.str_id(item.get("model"), 80)
            size = u.str_id(item.get("size"), 80)
            passed = item.get("pass")
            if tb is None or flu is None or model is None or size is None:
                return u.inv(tid, "bad_input")
            if type(passed) is not bool:
                return u.inv(tid, "bad_input")
            d1 = (as_of - tb).days
            d2 = (as_of - flu).days
            total += 1
            if 0 <= d1 <= 365 and 0 <= d2 <= 365 and passed:
                ok_count += 1
        pct = u.div_he(ok_count * 100, total)
        return {"task_id": tid, "status": "valid", "total": total,
                "compliant": ok_count, "compliance_pct": pct,
                "all_compliant": ok_count == total}

    def fn_check_ehi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need_keys = ("dict_format", "files", "target_ids", "export_ids")
        absent = []
        for k in need_keys:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        df = d.get("dict_format")
        ok_formats = ("csv", "json", "fhir")
        if not isinstance(df, str) or df not in ok_formats:
            return u.inv(tid, "bad_input")
        fs = d.get("files")
        if type(fs) is not list or len(fs) < 1 or len(fs) > 50:
            return u.inv(tid, "bad_input")
        for row in fs:
            if type(row) is not dict:
                return u.inv(tid, "bad_input")
            nm = u.str_id(row.get("n"), 120)
            ft = row.get("f")
            valid_flag = row.get("ok")
            if nm is None or not isinstance(ft, str) or ft not in ok_formats:
                return u.inv(tid, "bad_input")
            if type(valid_flag) is not bool or not valid_flag:
                return u.inv(tid, "bad_input")
            low = nm.lower()
            if ft == "csv" and not low.endswith(".csv"):
                return u.inv(tid, "bad_input")
            if ft == "json" and not low.endswith(".json"):
                return u.inv(tid, "bad_input")
            if ft == "fhir" and not (low.endswith(".json") or low.endswith(".xml")):
                return u.inv(tid, "bad_input")

        def make_set(arr, cap):
            if type(arr) is not list or len(arr) < 1 or len(arr) > 100:
                return None
            out = set()
            for item in arr:
                if u.str_id(item, cap) is None:
                    return None
                if item in out:
                    return None
                out.add(item)
            return out

        tset = make_set(d.get("target_ids"), 80)
        eset = make_set(d.get("export_ids"), 80)
        if tset is None or eset is None or tset != eset:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_pct": 100,
                "patient_count": len(tset), "file_count": len(fs),
                "complete": True}

    CHECK_FNS = {
        "med-nucc-taxonomy-10char-hierarchy": fn_check_nucc,
        "med-nurse-staffing-ratio-census-check": fn_check_nurse,
        "med-observation-g0378-hours-calc": fn_check_obs,
        "med-occ-health-n95-tb-clearance-log": fn_check_occ,
        "med-onc-ht1-b10-ehi-export-package": fn_check_ehi,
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
