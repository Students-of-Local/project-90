#!/usr/bin/env python3
"""Deterministic renderer for med-ltch-site-neutral-blend-calc."""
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

    def fn_render_ltch(tid, d, u):
        req = REQ_FIELDS["med-ltch-site-neutral-blend-calc"]
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        icu = u.int_in(d["icu_days"], 0, 3650)
        if icu is None:
            return u.inv(tid, "bad_icu_days")
        vent = u.int_in(d["vent_hours"], 0, 87840)
        if vent is None:
            return u.inv(tid, "bad_vent_hours")
        drg = u.int_in(d["drg_cents"], 0, 10**12)
        if drg is None:
            return u.inv(tid, "bad_drg_cents")
        sn = u.int_in(d["sn_cents"], 0, 10**12)
        if sn is None:
            return u.inv(tid, "bad_sn_cents")
        los = u.int_in(d["los_days"], 0, 3650)
        if los is None:
            return u.inv(tid, "bad_los_days")
        alos = u.int_in(d["alos_days"], 1, 3650)
        if alos is None:
            return u.inv(tid, "bad_alos_days")
        full = icu >= 3 or vent >= 96
        if full:
            route, sso, payable = "full_ms_ltc_drg", False, drg
        else:
            route = "site_neutral_ipps"
            sso = los < alos
            payable = u.div_he(sn * los, alos) if sso else sn
        return {"task_id": tid, "status": "valid", "qualifies_full": full, "rate_route": route, "sso_applied": sso, "payable_cents": payable}

    def fn_render_mao(tid, d, u):
        req = REQ_FIELDS["med-ma-mao002-mao004-reconcile"]
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        def parse_ids(s):
            ids = set()
            for p in s.split(","):
                if not p or len(p) > 40 or not p.isascii():
                    return None
                for ch in p:
                    if not (ch.isalnum() or ch in "_-"):
                        return None
                if p in ids:
                    return None
                ids.add(p)
            return ids
        def parse_pairs(s, codes):
            out = {}
            for part in s.split(","):
                if not part or part.count(":") != 1:
                    return None
                k, c = part.split(":")
                if not k or len(k) > 40 or not k.isascii() or c not in codes:
                    return None
                for ch in k:
                    if not (ch.isalnum() or ch in "_-"):
                        return None
                if k in out:
                    return None
                out[k] = c
            return out
        out = d["outbound"]
        m2 = d["mao002"]
        m4 = d["mao004"]
        if not isinstance(out, str) or len(out) > 2000:
            return u.inv(tid, "bad_outbound")
        if not isinstance(m2, str) or len(m2) > 2000:
            return u.inv(tid, "bad_mao002")
        if not isinstance(m4, str) or len(m4) > 2000:
            return u.inv(tid, "bad_mao004")
        oids = parse_ids(out)
        if oids is None:
            return u.inv(tid, "bad_outbound")
        p2 = parse_pairs(m2, ("A", "R"))
        if p2 is None:
            return u.inv(tid, "bad_mao002")
        p4 = parse_pairs(m4, ("P", "F"))
        if p4 is None:
            return u.inv(tid, "bad_mao004")
        acc = sorted(k for k in p2 if p2[k] == "A")
        rej = sorted(k for k in p2 if p2[k] == "R")
        flt = sorted(k for k in p4 if p4[k] == "F")
        resub = sorted((set(rej) | set(flt)) & oids)
        return {"task_id": tid, "status": "valid", "accepted": acc, "rejected": rej, "filtered": flt, "resubmit": resub}

    def fn_render_qmb(tid, d, u):
        req = REQ_FIELDS["med-medicaid-dual-qmb-balance-ban"]
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        q = u.csv_bool(d["qmb"])
        if q is None:
            return u.inv(tid, "bad_qmb")
        vals = []
        for k, code in (("pr1_cents", "bad_pr1_cents"), ("pr2_cents", "bad_pr2_cents"), ("pr3_cents", "bad_pr3_cents")):
            v = u.int_in(d[k], 0, 10**10)
            if v is None:
                return u.inv(tid, code)
            vals.append(v)
        a, b, c = vals
        if q:
            return {"task_id": tid, "status": "valid", "qmb": True, "patient_transfer_cents": 0, "state_medicaid_cents": a + b, "qmb_writeoff_cents": c}
        return {"task_id": tid, "status": "valid", "qmb": False, "patient_transfer_cents": a + b + c, "state_medicaid_cents": 0, "qmb_writeoff_cents": 0}

    def fn_render_spenddown(tid, d, u):
        req = REQ_FIELDS["med-medicaid-spenddown-patient-math"]
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        liab = u.int_in(d["liability_cents"], 1, 10**12)
        if liab is None:
            return u.inv(tid, "bad_liability_cents")
        bills = d["bills"]
        if not isinstance(bills, list) or len(bills) > 200:
            return u.inv(tid, "bad_bills")
        parsed = []
        for i, b in enumerate(bills):
            if not isinstance(b, dict) or b.get("date") is None or b.get("cents") is None:
                return u.inv(tid, "bad_bill")
            bd = b["date"]
            if not isinstance(bd, str):
                return u.inv(tid, "bad_bill_date")
            dt = u.parse_date(bd)
            if dt is None:
                return u.inv(tid, "bad_bill_date")
            c = u.int_in(b["cents"], 0, 10**12)
            if c is None:
                return u.inv(tid, "bad_bill_cents")
            parsed.append((dt, i, c))
        parsed.sort(key=lambda x: (x[0], x[1]))
        cum = 0
        act = None
        for dt, i, c in parsed:
            cum += c
            if cum >= liab:
                act = dt.isoformat()
                break
        if act is not None:
            return {"task_id": tid, "status": "valid", "activated": True, "activation_date": act, "spent_cents": cum, "remaining_cents": 0}
        return {"task_id": tid, "status": "valid", "activated": False, "activation_date": None, "spent_cents": cum, "remaining_cents": liab - cum}

    def fn_render_tmsis(tid, d, u):
        req = REQ_FIELDS["med-medicaid-tmsis-extract-lint"]
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        recs = d["records"]
        if not isinstance(recs, list) or len(recs) == 0 or len(recs) > 200:
            return u.inv(tid, "bad_records")
        for r in recs:
            if not isinstance(r, str):
                return u.inv(tid, "bad_records")
        if not recs[-1].startswith("CTL"):
            return u.inv(tid, "missing_control")
        data = recs[:-1]
        if not data:
            return u.inv(tid, "missing_data")
        total = 0
        fips0 = None
        types = []
        for rec in data:
            if len(rec) != 33:
                return u.inv(tid, "bad_record_len")
            rtype = rec[0:3]
            if rtype not in ("ELG", "CIP", "CLT", "COT", "CRX"):
                return u.inv(tid, "bad_record_type")
            fips = rec[3:5]
            if not (fips.isascii() and fips.isdigit()) or not (1 <= int(fips) <= 56):
                return u.inv(tid, "bad_fips")
            if fips0 is None:
                fips0 = fips
            elif fips0 != fips:
                return u.inv(tid, "mixed_fips")
            msis = rec[5:25]
            stripped = msis.rstrip(" ")
            if not (1 <= len(stripped) <= 20):
                return u.inv(tid, "bad_msis_id")
            for ch in stripped:
                if not (ch.isascii() and ch.isalnum()):
                    return u.inv(tid, "bad_msis_id")
            if msis != stripped + " " * (20 - len(stripped)):
                return u.inv(tid, "bad_msis_padding")
            amt = rec[25:33]
            if not (amt.isascii() and amt.isdigit()):
                return u.inv(tid, "bad_amount")
            total += int(amt)
            if rtype not in types:
                types.append(rtype)
        ct = recs[-1]
        if len(ct) != 21:
            return u.inv(tid, "bad_control")
        cfips, ccount, ctotal = ct[3:5], ct[5:9], ct[9:21]
        if not (cfips.isascii() and cfips.isdigit() and ccount.isascii() and ccount.isdigit() and ctotal.isascii() and ctotal.isdigit()):
            return u.inv(tid, "bad_control")
        if cfips != fips0:
            return u.inv(tid, "control_fips_mismatch")
        if int(ccount) != len(data):
            return u.inv(tid, "control_count_mismatch")
        if int(ctotal) != total:
            return u.inv(tid, "control_total_mismatch")
        return {"task_id": tid, "status": "valid", "record_count": len(data), "total_cents": total, "types": sorted(types), "state_fips": fips0}

    RENDER_FNS = {
        "med-ltch-site-neutral-blend-calc": fn_render_ltch,
        "med-ma-mao002-mao004-reconcile": fn_render_mao,
        "med-medicaid-dual-qmb-balance-ban": fn_render_qmb,
        "med-medicaid-spenddown-patient-math": fn_render_spenddown,
        "med-medicaid-tmsis-extract-lint": fn_render_tmsis,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_abn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("signed_date", "dos", "estimated_cost_cents", "modifier") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sd = u.parse_date(d["signed_date"])
        if sd is None:
            return u.inv(tid, "bad_signed_date")
        dd = u.parse_date(d["dos"])
        if dd is None:
            return u.inv(tid, "bad_dos")
        cost = u.int_in(d["estimated_cost_cents"], 0, 1000000000)
        if cost is None:
            return u.inv(tid, "bad_estimated_cost_cents")
        if cost == 0:
            return u.inv(tid, "estimated_cost_not_populated")
        mod = d["modifier"]
        if not isinstance(mod, str) or mod not in ("GA", "GX", "GY", "GZ"):
            return u.inv(tid, "bad_modifier")
        if sd > dd:
            return u.inv(tid, "abn_signed_after_dos")
        return {"task_id": tid, "status": "valid", "signed_date": sd.isoformat(), "dos": dd.isoformat(), "estimated_cost_cents": cost, "modifier": mod, "abn_valid": mod == "GA"}

    def fn_render_mbi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "mbi" not in d or d["mbi"] is None:
            return u.need(tid, ["mbi"])
        v = d["mbi"]
        if not isinstance(v, str):
            return u.inv(tid, "bad_mbi_type")
        digits = "0123456789"
        letters = "ACDEFGHJKLMNPQRTUVWXY"
        alnum = digits + letters
        compact = v.replace("-", "")
        legacy = False
        if len(compact) == 9 and all(c in digits for c in compact):
            legacy = True
        if len(compact) == 10 and all(c in digits for c in compact[:9]) and compact[9] in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            legacy = True
        if legacy:
            return u.inv(tid, "legacy_hicn")
        if len(v) != 11:
            return u.inv(tid, "mbi_length")
        for c in v:
            if c not in alnum:
                return u.inv(tid, "mbi_charset")
        pattern = "NAXNAXNXAXN"
        for i, c in enumerate(v):
            p = pattern[i]
            if p == "N":
                if c not in digits:
                    return u.inv(tid, "mbi_position")
                if i == 0 and c == "0":
                    return u.inv(tid, "mbi_position")
            elif p == "A":
                if c not in letters:
                    return u.inv(tid, "mbi_position")
        return {"task_id": tid, "status": "valid", "mbi": v, "mbi_valid": True}

    def fn_render_parta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("admit_date", "discharge_date", "prior_benefit_day", "prior_lifetime_reserve_used") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        adm = u.parse_date(d["admit_date"])
        if adm is None:
            return u.inv(tid, "bad_admit_date")
        dis = u.parse_date(d["discharge_date"])
        if dis is None:
            return u.inv(tid, "bad_discharge_date")
        pbd = u.int_in(d["prior_benefit_day"], 0, 90)
        if pbd is None:
            return u.inv(tid, "bad_prior_benefit_day")
        lru = u.int_in(d["prior_lifetime_reserve_used"], 0, 60)
        if lru is None:
            return u.inv(tid, "bad_prior_lifetime_reserve_used")
        if dis < adm:
            return u.inv(tid, "discharge_before_admit")
        pdd = None
        if "prior_discharge_date" in d and d["prior_discharge_date"] is not None:
            pdd = u.parse_date(d["prior_discharge_date"])
            if pdd is None:
                return u.inv(tid, "bad_prior_discharge_date")
            if pdd > adm:
                return u.inv(tid, "prior_discharge_after_admit")
        eff = pbd
        reset = False
        if pdd is not None and pbd > 0 and (adm - pdd).days > 60:
            eff = 0
            reset = True
        stay = (dis - adm).days + 1
        start = eff + 1
        end = eff + stay
        full = 0
        if start <= 60:
            hi = end if end < 60 else 60
            full = hi - start + 1
            if full < 0:
                full = 0
        coins = 0
        lo = start if start > 61 else 61
        hi = end if end < 90 else 90
        if lo <= hi:
            coins = hi - lo + 1
        lrd = 0
        if end >= 91:
            lo2 = start if start > 91 else 91
            lrd = end - lo2 + 1
        if lru + lrd > 60:
            return u.inv(tid, "lifetime_reserve_exhausted")
        ded_cents = 167600 if eff == 0 else 0
        hosp_coins = coins * 41900
        lrd_coins = lrd * 83800
        return {"task_id": tid, "status": "valid", "benefit_start_day": start, "benefit_end_day": end, "full_coverage_days": full, "coinsurance_days": coins, "lifetime_reserve_days": lrd, "reset_applied": reset, "deductible_cents": ded_cents, "hospital_coinsurance_cents": hosp_coins, "lifetime_reserve_coinsurance_cents": lrd_coins, "patient_total_cents": ded_cents + hosp_coins + lrd_coins}

    def fn_render_partb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("approved_cents", "deductible_remaining_cents") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        approved = u.int_in(d["approved_cents"], 0, 100000000000)
        if approved is None:
            return u.inv(tid, "bad_approved_cents")
        remaining = u.int_in(d["deductible_remaining_cents"], 0, 100000000000)
        if remaining is None:
            return u.inv(tid, "bad_deductible_remaining_cents")
        applied = approved if approved < remaining else remaining
        after = approved - applied
        medicare = u.div_he(after * 80, 100)
        coins = after - medicare
        return {"task_id": tid, "status": "valid", "approved_cents": approved, "deductible_applied_cents": applied, "deductible_remaining_after_cents": remaining - applied, "medicare_pay_cents": medicare, "beneficiary_coinsurance_cents": coins, "beneficiary_total_cents": applied + coins}

    def fn_render_partd(tid, d, u):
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
        gross_total = 0
        troop = 0
        ded_used = 0
        coins_total = 0
        catastrophic = False
        for f in fills:
            if not isinstance(f, dict):
                return u.inv(tid, "invalid_fill")
            if "gross_cents" not in f or f["gross_cents"] is None:
                return u.inv(tid, "invalid_fill")
            g = u.int_in(f["gross_cents"], 0, 1000000000)
            if g is None:
                return u.inv(tid, "invalid_fill")
            gross_total += g
            if troop >= 200000:
                catastrophic = True
                continue
            rem_ded = 59000 - ded_used
            if rem_ded < 0:
                rem_ded = 0
            ded_cand = g if g < rem_ded else rem_ded
            after = g - ded_cand
            coin = u.div_he(after * 25, 100)
            raw = ded_cand + coin
            room = 200000 - troop
            pay = raw if raw <= room else room
            ded_paid = ded_cand if ded_cand <= pay else pay
            ded_used += ded_paid
            coins_total += pay - ded_paid
            troop += pay
            if troop >= 200000:
                catastrophic = True
        return {"task_id": tid, "status": "valid", "total_gross_cents": gross_total, "total_beneficiary_cents": troop, "deductible_used_cents": ded_used, "coinsurance_cents": coins_total, "plan_pay_cents": gross_total - troop, "catastrophic_reached": catastrophic}

    RENDER_FNS = {
        "med-medicare-abn-modifier-audit": fn_render_abn,
        "med-medicare-mbi-format-validator": fn_render_mbi,
        "med-medicare-part-a-benefit-period": fn_render_parta,
        "med-medicare-part-b-deductible-calc": fn_render_partb,
        "med-medicare-part-d-troop-stage": fn_render_partd,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_mue_dme(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("claim_id", "hcpcs", "dos", "billed_units", "mue_max", "effective_date", "termination_date")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        claim = u.str_id(d.get("claim_id"), 80)
        code = u.str_id(d.get("hcpcs"), 16)
        dos = u.parse_date(d.get("dos"))
        eff = u.parse_date(d.get("effective_date"))
        term = u.parse_date(d.get("termination_date"))
        billed = u.int_in(d.get("billed_units"), 1, 999999)
        mx = u.int_in(d.get("mue_max"), 1, 999999)
        if claim is None or code is None or dos is None or eff is None or term is None or billed is None or mx is None:
            return u.inv(tid, "bad_field")
        in_window = eff <= dos and dos <= term
        within = billed <= mx
        allowed = mx if billed > mx else billed
        return {
            "task_id": tid, "status": "valid", "claim_id": claim, "hcpcs": code,
            "in_window": in_window, "within_cap": within,
            "compliant": in_window and within, "allowed_units": allowed,
        }

    def fn_render_mue_prac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("claim_id", "cpt", "dos", "billed_units", "mue_max", "mai", "prior_units")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        claim = u.str_id(d.get("claim_id"), 80)
        cpt = u.str_id(d.get("cpt"), 16)
        dos = u.parse_date(d.get("dos"))
        billed = u.int_in(d.get("billed_units"), 1, 999999)
        mx = u.int_in(d.get("mue_max"), 1, 999999)
        mai = u.int_in(d.get("mai"), 1, 3)
        prior = u.int_in(d.get("prior_units"), 0, 999999)
        if claim is None or cpt is None or dos is None or billed is None or mx is None or mai is None or prior is None:
            return u.inv(tid, "bad_field")
        total = billed if mai == 1 else prior + billed
        within = total <= mx
        return {
            "task_id": tid, "status": "valid", "claim_id": claim, "cpt": cpt,
            "dos": dos.isoformat(), "mai": mai, "total_units": total,
            "within_cap": within, "compliant": within,
        }

    def fn_render_ptp_hosp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("claim_id", "col1", "col2", "dos", "effective_date", "deletion_date", "modifier_indicator", "modifier")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        claim = u.str_id(d.get("claim_id"), 80)
        c1 = u.str_id(d.get("col1"), 16)
        c2 = u.str_id(d.get("col2"), 16)
        dos = u.parse_date(d.get("dos"))
        eff = u.parse_date(d.get("effective_date"))
        dele = u.parse_date(d.get("deletion_date"))
        mi = u.int_in(d.get("modifier_indicator"), 0, 9)
        mod = u.str_id(d.get("modifier"), 16)
        if claim is None or c1 is None or c2 is None or dos is None or eff is None or dele is None or mi is None or mod is None:
            return u.inv(tid, "bad_field")
        if mi != 0 and mi != 1 and mi != 9:
            return u.inv(tid, "bad_field")
        active = eff <= dos and dos <= dele
        bundled = False
        bypassed = False
        if active and mi == 0:
            bundled = True
        elif active and mi == 1:
            if mod == "59" or mod == "XE" or mod == "XS" or mod == "XP" or mod == "XU" or mod == "LT" or mod == "RT":
                bypassed = True
            else:
                bundled = True
        return {
            "task_id": tid, "status": "valid", "claim_id": claim,
            "active_edit": active, "bundled": bundled,
            "bypassed": bypassed, "compliant": not bundled,
        }

    def fn_render_ptp_prac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("patient_id", "dos", "lines", "edits")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("patient_id"), 80)
        dos = u.parse_date(d.get("dos"))
        if pid is None or dos is None:
            return u.inv(tid, "bad_field")
        lines_raw = d.get("lines")
        edits_raw = d.get("edits")
        if not isinstance(lines_raw, list) or not isinstance(edits_raw, list):
            return u.inv(tid, "bad_field")
        if len(lines_raw) < 1 or len(lines_raw) > 25 or len(edits_raw) < 1 or len(edits_raw) > 25:
            return u.inv(tid, "bad_field")
        lines = []
        for item in lines_raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            lc = u.str_id(item.get("cpt"), 16)
            lm = u.str_id(item.get("mod"), 16)
            if lc is None or lm is None:
                return u.inv(tid, "bad_field")
            lines.append((lc, lm))
        edits = []
        for item in edits_raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            ec1 = u.str_id(item.get("col1"), 16)
            ec2 = u.str_id(item.get("col2"), 16)
            emi = u.int_in(item.get("mi"), 0, 9)
            if ec1 is None or ec2 is None or emi is None:
                return u.inv(tid, "bad_field")
            if emi != 0 and emi != 1 and emi != 9:
                return u.inv(tid, "bad_field")
            edits.append((ec1, ec2, emi))
        checked = 0
        bad = 0
        for ec1, ec2, emi in edits:
            for i in range(len(lines)):
                if lines[i][0] != ec1:
                    continue
                for j in range(len(lines)):
                    if i == j:
                        continue
                    if lines[j][0] != ec2:
                        continue
                    checked += 1
                    if emi == 0:
                        bad += 1
                    elif emi == 1:
                        lm = lines[j][1]
                        if lm != "59" and lm != "XE" and lm != "XS" and lm != "XP" and lm != "XU":
                            bad += 1
        return {
            "task_id": tid, "status": "valid", "patient_id": pid,
            "dos": dos.isoformat(), "checked_pairs": checked,
            "violations": bad, "compliant": bad == 0,
        }

    def fn_render_ncpdp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ncpdp_id", "state", "directory_state")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        nid = u.str_id(d.get("ncpdp_id"), 16)
        st = u.str_id(d.get("state"), 8)
        dst = u.str_id(d.get("directory_state"), 8)
        if nid is None or st is None or dst is None:
            return u.inv(tid, "bad_field")
        if len(nid) != 7 or not nid.isdigit():
            return u.inv(tid, "bad_field")
        codes = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(" ")
        pnum = int(nid[:2])
        pst = codes[pnum - 1] if 1 <= pnum <= 51 else None
        poke = pst is not None and pst == st
        tot = 0
        for i in range(7):
            dg = int(nid[i])
            if i == 1 or i == 3 or i == 5:
                dg = dg * 2
                if dg > 9:
                    dg = dg - 9
            tot += dg
        lok = (tot % 10) == 0
        dok = st == dst
        return {
            "task_id": tid, "status": "valid", "ncpdp_id": nid, "state": st,
            "prefix_state": pst, "prefix_ok": poke, "luhn_ok": lok,
            "directory_match": dok, "compliant": poke and lok and dok,
        }

    RENDER_FNS = {
        "med-ncci-mue-dme-outpatient-audit": fn_render_mue_dme,
        "med-ncci-mue-practitioner-audit": fn_render_mue_prac,
        "med-ncci-ptp-hospital-outpt-audit": fn_render_ptp_hosp,
        "med-ncci-ptp-practitioner-audit": fn_render_ptp_prac,
        "med-ncpdp-provider-id-7digit-luhn": fn_render_ncpdp,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    def fn_render_nucc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "code" not in d:
            return u.need(tid, ["code"])
        code = d.get("code")
        if not isinstance(code, str) or len(code) != 10 or code[-1] != "X":
            return u.inv(tid, "bad_input")
        if any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for ch in code):
            return u.inv(tid, "bad_input")
        table = {
            "207Q00000X": ("Allopathic & Osteopathic Physicians", "Family Medicine", "Family Medicine"),
            "208000000X": ("Allopathic & Osteopathic Physicians", "Pediatrics", "Pediatrics"),
            "207R00000X": ("Allopathic & Osteopathic Physicians", "Internal Medicine", "Internal Medicine"),
            "163W00000X": ("Nursing Service Related Providers", "Registered Nurse", "General Practice"),
        }
        row = table.get(code)
        if row is None:
            return u.inv(tid, "bad_input")
        grouping, classification, specialization = row
        for key, expected in (("grouping", grouping), ("classification", classification), ("specialization", specialization)):
            if key in d:
                val = d[key]
                if not isinstance(val, str) or val != expected:
                    return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "code": code, "grouping": grouping,
                "classification": classification, "specialization": specialization}

    def fn_render_nurse(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("unit", "census", "rn_count") if f not in d]
        if missing:
            return u.need(tid, missing)
        unit = d.get("unit")
        if not isinstance(unit, str):
            return u.inv(tid, "bad_input")
        ratios = {"ICU": 2, "Stepdown": 3, "MedSurg": 5}
        if unit not in ratios:
            return u.inv(tid, "bad_input")
        census = u.int_in(d.get("census"), 0, 1000)
        rn_count = u.int_in(d.get("rn_count"), 0, 1000)
        if census is None or rn_count is None:
            return u.inv(tid, "bad_input")
        if "shift" in d and (not isinstance(d["shift"], str) or not (1 <= len(d["shift"]) <= 40)):
            return u.inv(tid, "bad_input")
        max_pat = ratios[unit]
        required = (census + max_pat - 1) // max_pat
        return {"task_id": tid, "status": "valid", "required_rns": required,
                "compliant": rn_count >= required, "patient_count": census,
                "rn_count": rn_count, "max_patients_per_rn": max_pat}

    def fn_render_obs(tid, d, u):
        from datetime import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("start", "stop") if f not in d]
        if missing:
            return u.need(tid, missing)

        def parse_ts(s):
            if not isinstance(s, str) or len(s) != 16:
                return None
            if s[4] != "-" or s[7] != "-" or s[10] != "T" or s[13] != ":":
                return None
            for i in (0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15):
                if s[i] not in "0123456789":
                    return None
            try:
                return datetime.strptime(s, "%Y-%m-%dT%H:%M")
            except Exception:
                return None

        start = parse_ts(d.get("start"))
        stop = parse_ts(d.get("stop"))
        if start is None or stop is None or stop < start:
            return u.inv(tid, "bad_input")
        carve = 0
        if "carveout_min" in d:
            carve = u.int_in(d.get("carveout_min"), 0, 100000)
            if carve is None:
                return u.inv(tid, "bad_input")
        delta = stop - start
        elapsed = delta.days * 1440 + delta.seconds // 60
        active = elapsed - carve
        if active < 0:
            active = 0
        units = (active + 30) // 60
        return {"task_id": tid, "status": "valid", "active_minutes": active,
                "g0378_units": units, "eight_hour_apc": units >= 8}

    def fn_render_occ(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("as_of", "employees") if f not in d]
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_input")
        rows = d.get("employees")
        if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
            return u.inv(tid, "bad_input")
        total = 0
        compliant = 0
        for rec in rows:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_input")
            if u.str_id(rec.get("id"), 80) is None:
                return u.inv(tid, "bad_input")
            tb = u.parse_date(rec.get("tb"))
            flu = u.parse_date(rec.get("flu"))
            model = u.str_id(rec.get("model"), 80)
            size = u.str_id(rec.get("size"), 80)
            passed = rec.get("pass")
            if tb is None or flu is None or model is None or size is None:
                return u.inv(tid, "bad_input")
            if type(passed) is not bool:
                return u.inv(tid, "bad_input")
            tb_days = (as_of - tb).days
            flu_days = (as_of - flu).days
            tb_ok = 0 <= tb_days <= 365
            flu_ok = 0 <= flu_days <= 365
            fit_ok = passed
            total += 1
            if tb_ok and flu_ok and fit_ok:
                compliant += 1
        pct = u.div_he(compliant * 100, total)
        return {"task_id": tid, "status": "valid", "total": total,
                "compliant": compliant, "compliance_pct": pct,
                "all_compliant": compliant == total}

    def fn_render_ehi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dict_format", "files", "target_ids", "export_ids")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        df = d.get("dict_format")
        formats = ("csv", "json", "fhir")
        if not isinstance(df, str) or df not in formats:
            return u.inv(tid, "bad_input")
        files = d.get("files")
        if not isinstance(files, list) or not (1 <= len(files) <= 50):
            return u.inv(tid, "bad_input")
        for item in files:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            name = u.str_id(item.get("n"), 120)
            fmt = item.get("f")
            good = item.get("ok")
            if name is None or not isinstance(fmt, str) or fmt not in formats:
                return u.inv(tid, "bad_input")
            if type(good) is not bool or not good:
                return u.inv(tid, "bad_input")
            low = name.lower()
            if fmt == "csv" and not low.endswith(".csv"):
                return u.inv(tid, "bad_input")
            if fmt == "json" and not low.endswith(".json"):
                return u.inv(tid, "bad_input")
            if fmt == "fhir" and not (low.endswith(".json") or low.endswith(".xml")):
                return u.inv(tid, "bad_input")

        def idset(v, cap):
            if not isinstance(v, list) or not (1 <= len(v) <= 100):
                return None
            seen = set()
            for x in v:
                if u.str_id(x, cap) is None:
                    return None
                if x in seen:
                    return None
                seen.add(x)
            return seen

        target = idset(d.get("target_ids"), 80)
        export = idset(d.get("export_ids"), 80)
        if target is None or export is None or target != export:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_pct": 100,
                "patient_count": len(target), "file_count": len(files),
                "complete": True}

    RENDER_FNS = {
        "med-nucc-taxonomy-10char-hierarchy": fn_render_nucc,
        "med-nurse-staffing-ratio-census-check": fn_render_nurse,
        "med-observation-g0378-hours-calc": fn_render_obs,
        "med-occ-health-n95-tb-clearance-log": fn_render_occ,
        "med-onc-ht1-b10-ehi-export-package": fn_render_ehi,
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
