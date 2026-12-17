#!/usr/bin/env python3
"""Clean-room independent verifier for fin-tax-4684-fema-disaster-loss."""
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
  "fin-tax-4684-fema-disaster-loss": "fin-tax-4684-fema-disaster-loss",
  "fin-tax-475f-trader-mtm-4797": "fin-tax-475f-trader-mtm-4797",
  "fin-tax-5329-excess-contrib-nia": "fin-tax-5329-excess-contrib-nia",
  "fin-tax-5695-energy-25c-25d": "fin-tax-5695-energy-25c-25d",
  "fin-tax-6251-amt-iso-exemption": "fin-tax-6251-amt-iso-exemption",
  "fin-tax-k1-1065-outside-basis": "fin-tax-k1-1065-outside-basis",
  "fin-tax-lot-method-fifo-lifo-avg": "fin-tax-lot-method-fifo-lifo-avg",
  "fin-tax-ltcg-0-15-20-stacking": "fin-tax-ltcg-0-15-20-stacking",
  "fin-tax-marginal-vs-eff-rate": "fin-tax-marginal-vs-eff-rate",
  "fin-tax-mlp-k1-751-ubti-basis": "fin-tax-mlp-k1-751-ubti-basis",
  "fin-tax-nol-80pct-carryforward": "fin-tax-nol-80pct-carryforward",
  "fin-tax-pfic-8621-sec1291-tax": "fin-tax-pfic-8621-sec1291-tax",
  "fin-tax-qbi-199a-form-8995": "fin-tax-qbi-199a-form-8995",
  "fin-tax-reit-199a-roc-1099div": "fin-tax-reit-199a-roc-1099div",
  "fin-tax-rmd-uniform-joint-life": "fin-tax-rmd-uniform-joint-life",
  "fin-tax-roth-conv-bracket-fill": "fin-tax-roth-conv-bracket-fill",
  "fin-tax-rsu-sell-to-cover-8949": "fin-tax-rsu-sell-to-cover-8949",
  "fin-tax-sched-a-salt-mort-cap": "fin-tax-sched-a-salt-mort-cap",
  "fin-tax-sched-c-auto-vs-std": "fin-tax-sched-c-auto-vs-std",
  "fin-tax-sched-d-loss-carryover": "fin-tax-sched-d-loss-carryover"
}
REQ_FIELDS = {
  "fin-tax-4684-fema-disaster-loss": [
    "basis",
    "fmv_b",
    "fmv_a",
    "ins",
    "agi",
    "qual"
  ],
  "fin-tax-475f-trader-mtm-4797": [
    "real",
    "ob",
    "ofmv"
  ],
  "fin-tax-5329-excess-contrib-nia": [
    "excess",
    "open_b",
    "close_b",
    "contrib",
    "timely"
  ],
  "fin-tax-5695-energy-25c-25d": [
    "gen",
    "hp",
    "solar",
    "tax"
  ],
  "fin-tax-6251-amt-iso-exemption": [
    "ti",
    "salt",
    "iso",
    "regtax",
    "fstat"
  ],
  "fin-tax-k1-1065-outside-basis": [
    "begin_basis",
    "ordinary_income",
    "capital_gain",
    "debt_increase",
    "cash_distributions",
    "nondeductible",
    "loss_allocated"
  ],
  "fin-tax-lot-method-fifo-lifo-avg": [
    "sell_units",
    "sale_price",
    "l1_units",
    "l1_basis",
    "l1_long",
    "l2_units",
    "l2_basis",
    "l2_long",
    "l3_units",
    "l3_basis",
    "l3_long"
  ],
  "fin-tax-ltcg-0-15-20-stacking": [
    "filing_status",
    "ordinary_taxable",
    "qualified_divs",
    "ltcg"
  ],
  "fin-tax-marginal-vs-eff-rate": [
    "filing_status",
    "wage_income",
    "pre_tax_deferral",
    "investment_income",
    "ss_benefits",
    "children",
    "state_rate_bps"
  ],
  "fin-tax-mlp-k1-751-ubti-basis": [
    "begin_basis",
    "cash_distributions",
    "ordinary_loss",
    "sale_proceeds",
    "sec751_hot",
    "ubti"
  ],
  "fin-tax-nol-80pct-carryforward": [
    "taxable_income",
    "pre_nol",
    "post_nol"
  ],
  "fin-tax-pfic-8621-sec1291-tax": [
    "dist",
    "prior1",
    "prior2",
    "prior3",
    "hold_days",
    "prior_days",
    "ord_rate_bps",
    "int_rate_bps"
  ],
  "fin-tax-qbi-199a-form-8995": [
    "taxable_income",
    "qbi",
    "w2_wages",
    "ubia",
    "is_sstb",
    "threshold",
    "phase_range"
  ],
  "fin-tax-reit-199a-roc-1099div": [
    "ordinary_div",
    "cap_gain_div",
    "roc",
    "sec199a_div",
    "basis",
    "ord_rate_bps",
    "cap_rate_bps"
  ],
  "fin-tax-rmd-uniform-joint-life": [
    "prior_balance",
    "owner_dob",
    "rmd_year",
    "amount_distributed",
    "corrected_timely"
  ],
  "fin-tax-roth-conv-bracket-fill": [
    "baseline_taxable_income",
    "bracket_top"
  ],
  "fin-tax-rsu-sell-to-cover-8949": [
    "shares_vested",
    "vest_fmv_cents",
    "shares_sold",
    "sale_px_cents",
    "reported_basis_cents"
  ],
  "fin-tax-sched-a-salt-mort-cap": [
    "mfs",
    "agi",
    "medical_expenses",
    "state_local_taxes",
    "mortgage_interest",
    "acquisition_debt",
    "charity_cash"
  ],
  "fin-tax-sched-c-auto-vs-std": [
    "business_miles",
    "total_miles",
    "rate_cents",
    "fuel_cents",
    "insurance_cents",
    "repairs_cents",
    "depreciation_cents"
  ],
  "fin-tax-sched-d-loss-carryover": [
    "short_term_gain",
    "long_term_gain",
    "mfs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-tax-4684-fema-disaster-loss": [
    "agi",
    "basis",
    "fmv_a",
    "fmv_b",
    "ins",
    "qual"
  ],
  "fin-tax-475f-trader-mtm-4797": [
    "ob",
    "ofmv",
    "real"
  ],
  "fin-tax-5329-excess-contrib-nia": [
    "close_b",
    "contrib",
    "excess",
    "open_b",
    "timely"
  ],
  "fin-tax-5695-energy-25c-25d": [
    "gen",
    "hp",
    "solar",
    "tax"
  ],
  "fin-tax-6251-amt-iso-exemption": [
    "fstat",
    "iso",
    "regtax",
    "salt",
    "ti"
  ],
  "fin-tax-k1-1065-outside-basis": [
    "begin_basis",
    "capital_gain",
    "cash_distributions",
    "debt_increase",
    "loss_allocated",
    "nondeductible",
    "ordinary_income"
  ],
  "fin-tax-lot-method-fifo-lifo-avg": [
    "l1_basis",
    "l1_long",
    "l1_units",
    "l2_basis",
    "l2_long",
    "l2_units",
    "l3_basis",
    "l3_long",
    "l3_units",
    "sale_price",
    "sell_units"
  ],
  "fin-tax-ltcg-0-15-20-stacking": [
    "filing_status",
    "ltcg",
    "ordinary_taxable",
    "qualified_divs"
  ],
  "fin-tax-marginal-vs-eff-rate": [
    "children",
    "filing_status",
    "investment_income",
    "pre_tax_deferral",
    "ss_benefits",
    "state_rate_bps",
    "wage_income"
  ],
  "fin-tax-mlp-k1-751-ubti-basis": [
    "begin_basis",
    "cash_distributions",
    "ordinary_loss",
    "sale_proceeds",
    "sec751_hot",
    "ubti"
  ],
  "fin-tax-nol-80pct-carryforward": [
    "post_nol",
    "pre_nol",
    "taxable_income"
  ],
  "fin-tax-pfic-8621-sec1291-tax": [
    "dist",
    "hold_days",
    "int_rate_bps",
    "ord_rate_bps",
    "prior1",
    "prior2",
    "prior3",
    "prior_days"
  ],
  "fin-tax-qbi-199a-form-8995": [
    "is_sstb",
    "phase_range",
    "qbi",
    "taxable_income",
    "threshold",
    "ubia",
    "w2_wages"
  ],
  "fin-tax-reit-199a-roc-1099div": [
    "basis",
    "cap_gain_div",
    "cap_rate_bps",
    "ord_rate_bps",
    "ordinary_div",
    "roc",
    "sec199a_div"
  ],
  "fin-tax-rmd-uniform-joint-life": [
    "amount_distributed",
    "corrected_timely",
    "owner_dob",
    "prior_balance",
    "rmd_year",
    "spouse_dob"
  ],
  "fin-tax-roth-conv-bracket-fill": [
    "baseline_taxable_income",
    "bracket_top",
    "irmaa_cliff",
    "niit_cliff"
  ],
  "fin-tax-rsu-sell-to-cover-8949": [
    "reported_basis_cents",
    "sale_px_cents",
    "shares_sold",
    "shares_vested",
    "vest_fmv_cents"
  ],
  "fin-tax-sched-a-salt-mort-cap": [
    "acquisition_debt",
    "agi",
    "charity_cash",
    "charity_property",
    "medical_expenses",
    "mfs",
    "mortgage_interest",
    "state_local_taxes"
  ],
  "fin-tax-sched-c-auto-vs-std": [
    "business_miles",
    "depreciation_cents",
    "fuel_cents",
    "insurance_cents",
    "rate_cents",
    "repairs_cents",
    "total_miles"
  ],
  "fin-tax-sched-d-loss-carryover": [
    "long_term_gain",
    "mfs",
    "prior_lt_loss",
    "prior_st_loss",
    "short_term_gain"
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
    def fn_check_4684(tid, d, u):
        req = ("basis", "fmv_b", "fmv_a", "ins", "agi", "qual")
        if type(d) is not dict or any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        M = 10 ** 12
        basis = u.int_in(d["basis"], 0, M)
        fmv_b = u.int_in(d["fmv_b"], 0, M)
        fmv_a = u.int_in(d["fmv_a"], 0, M)
        ins = u.int_in(d["ins"], 0, M)
        agi = u.int_in(d["agi"], 0, M)
        qual = d["qual"]
        if basis is None or fmv_b is None or fmv_a is None or ins is None or agi is None:
            return u.inv(tid, "bad_int")
        if type(qual) is not bool:
            return u.inv(tid, "bad_bool")
        decline = max(0, fmv_b - fmv_a)
        net = max(0, min(basis, decline) - ins)
        floor = 500 if qual else 100
        agi_floor = 0 if qual else u.div_he(agi * 10, 100)
        deduct = max(0, net - floor - agi_floor)
        return {"task_id": tid, "status": "valid", "decline": decline, "net_loss": net,
                "event_floor": floor, "agi_floor": agi_floor, "deduction": deduct, "qualified": qual}

    def fn_check_475f(tid, d, u):
        req = ("real", "ob", "ofmv")
        if type(d) is not dict or any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        M = 10 ** 12
        real = u.int_in(d["real"], -M, M)
        ob = u.int_in(d["ob"], 0, M)
        ofmv = u.int_in(d["ofmv"], 0, M)
        if None in (real, ob, ofmv):
            return u.inv(tid, "bad_int")
        ordinary = real + (ofmv - ob)
        return {"task_id": tid, "status": "valid", "unrealized": ofmv - ob,
                "ordinary": ordinary, "reset_basis": ofmv, "wash_sales": 0}

    def fn_check_5329(tid, d, u):
        req = ("excess", "open_b", "close_b", "contrib", "timely")
        if type(d) is not dict or any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        M = 10 ** 12
        excess = u.int_in(d["excess"], 0, M)
        open_b = u.int_in(d["open_b"], 0, M)
        close_b = u.int_in(d["close_b"], 0, M)
        contrib = u.int_in(d["contrib"], 0, M)
        timely = d["timely"]
        if excess is None or open_b is None or close_b is None or contrib is None:
            return u.inv(tid, "bad_int")
        if type(timely) is not bool:
            return u.inv(tid, "bad_bool")
        base = open_b + contrib
        if base <= 0:
            return u.inv(tid, "bad_base")
        nia = u.div_he(excess * (close_b - base), base)
        penalty = 0 if timely else u.div_he(excess * 6, 100)
        removal = (excess + nia) if timely else 0
        return {"task_id": tid, "status": "valid", "nia": nia, "removal": removal,
                "penalty": penalty, "timely": timely}

    def fn_check_5695(tid, d, u):
        req = ("gen", "hp", "solar", "tax")
        if type(d) is not dict or any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        M = 10 ** 12
        gen = u.int_in(d["gen"], 0, M)
        hp = u.int_in(d["hp"], 0, M)
        solar = u.int_in(d["solar"], 0, M)
        tax = u.int_in(d["tax"], 0, M)
        if gen is None or hp is None or solar is None or tax is None:
            return u.inv(tid, "bad_int")
        c25c = min(u.div_he(gen * 30, 100), 1200) + min(u.div_he(hp * 30, 100), 2000)
        c25d = u.div_he(solar * 30, 100)
        used_c = min(c25c, tax)
        used_d = min(c25d, tax - used_c)
        return {"task_id": tid, "status": "valid", "credit_25c": c25c, "credit_25d": c25d,
                "credit_used": used_c + used_d, "carry_25d": c25d - used_d}

    def fn_check_6251(tid, d, u):
        req = ("ti", "salt", "iso", "regtax", "fstat")
        if type(d) is not dict or any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        M = 10 ** 12
        ti = u.int_in(d["ti"], 0, M)
        salt = u.int_in(d["salt"], 0, M)
        iso = u.int_in(d["iso"], 0, M)
        regtax = u.int_in(d["regtax"], 0, M)
        fstat = u.str_id(d["fstat"], 8)
        if ti is None or salt is None or iso is None or regtax is None:
            return u.inv(tid, "bad_int")
        if fstat is None or fstat not in ("single", "mfj"):
            return u.inv(tid, "bad_fstat")
        amti = ti + salt + iso
        if fstat == "single":
            ex, ph, b28 = 85700, 609350, 232600
        else:
            ex, ph, b28 = 133300, 1218700, 232600
        def _tmt(a):
            em = max(0, ex - u.div_he(max(0, a - ph) * 25, 100))
            b = max(0, a - em)
            lo = min(b, b28)
            return em, u.div_he(lo * 26, 100) + u.div_he((b - lo) * 28, 100)
        exemption, tentative = _tmt(amti)
        amt = max(0, tentative - regtax)
        _, tent_excl = _tmt(ti + salt)
        credit = max(0, amt - max(0, tent_excl - regtax))
        return {"task_id": tid, "status": "valid", "amti": amti, "exemption": exemption,
                "tentative": tentative, "amt": amt, "credit": credit}

    CHECK_FNS = {
        "fin-tax-4684-fema-disaster-loss": fn_check_4684,
        "fin-tax-475f-trader-mtm-4797": fn_check_475f,
        "fin-tax-5329-excess-contrib-nia": fn_check_5329,
        "fin-tax-5695-energy-25c-25d": fn_check_5695,
        "fin-tax-6251-amt-iso-exemption": fn_check_6251,
    }
    return CHECK_FNS


def _init_b1():
    def chk_k1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("begin_basis", "ordinary_income", "capital_gain", "debt_increase", "cash_distributions", "nondeductible", "loss_allocated")
        missing = []
        for name in req:
            if name not in d or d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        got = []
        for name in req:
            x = u.int_in(d.get(name), 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_input")
            got.append(x)
        begin = got[0]
        plus = got[1] + got[2] + got[3]
        minus = got[4] + got[5]
        before = begin + plus - minus
        if before < 0:
            return u.inv(tid, "bad_input")
        loss = got[6]
        allowed = min(loss, before)
        return {"task_id": tid, "status": "valid", "basis_before_loss": before, "allowed_loss": allowed, "ending_basis": before - allowed, "suspended_loss": loss - allowed}

    def chk_lots(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sell_units", "sale_price", "l1_units", "l1_basis", "l1_long", "l2_units", "l2_basis", "l2_long", "l3_units", "l3_basis", "l3_long")
        missing = []
        for name in req:
            if name not in d or d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        sell = u.int_in(d.get("sell_units"), 1, 10**12)
        if sell is None:
            return u.inv(tid, "bad_input")
        price = u.int_in(d.get("sale_price"), 0, 10**12)
        if price is None:
            return u.inv(tid, "bad_input")
        vals = {}
        for name in ("l1_units", "l1_basis", "l2_units", "l2_basis", "l3_units", "l3_basis"):
            x = u.int_in(d.get(name), 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_input")
            vals[name] = x
        lots = []
        for j in (1, 2, 3):
            flag = d.get("l%d_long" % j)
            if not isinstance(flag, bool):
                return u.inv(tid, "bad_input")
            un = vals["l%d_units" % j]
            ba = vals["l%d_basis" % j]
            if un == 0 and ba != 0:
                return u.inv(tid, "bad_input")
            lots.append((un, ba, flag))
        total = lots[0][0] + lots[1][0] + lots[2][0]
        if sell > total:
            return u.inv(tid, "bad_input")
        def run(seq):
            need = sell
            ltu = stu = ltg = stg = 0
            for idx in seq:
                if need <= 0:
                    break
                un, ba, lng = lots[idx]
                if un == 0:
                    continue
                qt = need if need < un else un
                cb = ba if qt == un else u.div_he(ba * qt, un)
                g = price * qt - cb
                if lng:
                    ltu += qt
                    ltg += g
                else:
                    stu += qt
                    stg += g
                need -= qt
            return ltu, stu, ltg, stg
        out = {"task_id": tid, "status": "valid"}
        a = run((0, 1, 2))
        out["fifo_lt_units"], out["fifo_st_units"], out["fifo_lt_gain"], out["fifo_st_gain"] = a
        b = run((2, 1, 0))
        out["lifo_lt_units"], out["lifo_st_units"], out["lifo_lt_gain"], out["lifo_st_gain"] = b
        order = []
        used = []
        for i in (0, 1, 2):
            if lots[i][0] > 0:
                used.append(i)
        while used:
            pick = used[0]
            for i in used[1:]:
                if lots[i][1] * lots[pick][0] > lots[pick][1] * lots[i][0]:
                    pick = i
            order.append(pick)
            used.remove(pick)
        c = run(order)
        out["hifo_lt_units"], out["hifo_st_units"], out["hifo_lt_gain"], out["hifo_st_gain"] = c
        need = sell
        al = as_ = 0
        for i in (0, 1, 2):
            if need <= 0:
                break
            qt = need if need < lots[i][0] else lots[i][0]
            if lots[i][2]:
                al += qt
            else:
                as_ += qt
            need -= qt
        tb = lots[0][1] + lots[1][1] + lots[2][1]
        tc = u.div_he(tb * sell, total)
        lc = u.div_he(tb * al, total)
        sc = tc - lc
        out["avg_lt_units"] = al
        out["avg_st_units"] = as_
        out["avg_lt_gain"] = price * al - lc
        out["avg_st_gain"] = price * as_ - sc
        out["units_conserved"] = (a[0] + a[1] == sell and b[0] + b[1] == sell and c[0] + c[1] == sell and al + as_ == sell)
        return out

    def chk_ltcg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("filing_status", "ordinary_taxable", "qualified_divs", "ltcg")
        missing = []
        for name in req:
            if name not in d or d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        status = d.get("filing_status")
        if not isinstance(status, str) or status not in ("single", "mfj"):
            return u.inv(tid, "bad_input")
        got = []
        for name in ("ordinary_taxable", "qualified_divs", "ltcg"):
            x = u.int_in(d.get(name), 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_input")
            got.append(x)
        base = got[0]
        pref = got[1] + got[2]
        top = base + pref
        if status == "single":
            zline, fline = 47025, 518900
        else:
            zline, fline = 94050, 583750
        z = max(0, min(top, zline) - base)
        f = max(0, min(top, fline) - max(base, zline))
        t = max(0, top - max(base, fline))
        tax = u.div_he(f * 15, 100) + u.div_he(t * 20, 100)
        return {"task_id": tid, "status": "valid", "total_taxable": top, "preferential_income": pref, "zero_rate_amount": z, "fifteen_rate_amount": f, "twenty_rate_amount": t, "cap_gain_tax": tax}

    def chk_rates(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("filing_status", "wage_income", "pre_tax_deferral", "investment_income", "ss_benefits", "children", "state_rate_bps")
        missing = []
        for name in req:
            if name not in d or d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        status = d.get("filing_status")
        if not isinstance(status, str) or status not in ("single", "mfj"):
            return u.inv(tid, "bad_input")
        wage = u.int_in(d.get("wage_income"), 0, 10**12)
        defer = u.int_in(d.get("pre_tax_deferral"), 0, 10**12)
        inv = u.int_in(d.get("investment_income"), 0, 10**12)
        ss = u.int_in(d.get("ss_benefits"), 0, 10**12)
        kids = u.int_in(d.get("children"), 0, 20)
        sbps = u.int_in(d.get("state_rate_bps"), 0, 2000)
        if wage is None or defer is None or inv is None or ss is None or kids is None or sbps is None or defer > wage:
            return u.inv(tid, "bad_input")
        if status == "single":
            th1, th2, ded, cthr, nhr, mhr = 25000, 34000, 14600, 200000, 200000, 200000
            rows = ((11600, 10), (47150, 12), (100525, 22), (191950, 24), (243725, 32), (609350, 35), (10**18, 37))
        else:
            th1, th2, ded, cthr, nhr, mhr = 32000, 44000, 29200, 400000, 250000, 250000
            rows = ((23200, 10), (94300, 12), (201050, 22), (383900, 24), (487450, 32), (731200, 35), (10**18, 37))
        def calc(w, sc=1):
            dwork = w - defer * sc if w > defer * sc else 0
            invs = inv * sc
            sss = ss * sc
            th1s, th2s, deds = th1 * sc, th2 * sc, ded * sc
            cthrs, nhrs, mhrs = cthr * sc, nhr * sc, mhr * sc
            prov = dwork + invs + u.div_he(sss, 2)
            if prov <= th1s:
                sst = 0
            else:
                lo = prov if prov < th2s else th2s
                b = u.div_he((lo - th1s) * 5, 10)
                hcap = u.div_he(sss * 5, 10)
                if b > hcap:
                    b = hcap
                if prov > th2s:
                    b += u.div_he((prov - th2s) * 85, 100)
                cap = u.div_he(sss * 85, 100)
                sst = b if b < cap else cap
            agi = dwork + invs + sst
            ti = agi - deds if agi > deds else 0
            fed = 0
            low = 0
            for high, rate in rows:
                highs = high * sc
                if ti > low:
                    seg = (ti if ti < highs else highs) - low
                    if seg > 0:
                        fed += u.div_he(seg * rate, 100)
                low = highs
                if ti <= highs:
                    break
            raw = kids * 2000 * sc
            cut = u.div_he((agi - cthrs) * 5, 100) if agi > cthrs else 0
            credit = raw - cut
            if credit < 0:
                credit = 0
            fed2 = fed - credit
            if fed2 < 0:
                fed2 = 0
            extra = agi - nhrs if agi > nhrs else 0
            nbase = invs if invs < extra else extra
            niit = u.div_he(nbase * 38, 1000)
            sw = w if w < 168600 * sc else 168600 * sc
            fica = u.div_he(sw * 62, 1000) + u.div_he(w * 145, 10000)
            if w > mhrs:
                fica += u.div_he((w - mhrs) * 9, 1000)
            stax = u.div_he(agi * sbps, 10000)
            return (fed2 + niit + fica + stax, fed2, credit, niit, fica, stax, agi, sst)
        a = calc(wage, 1)
        total = a[0]
        mbps = calc(wage * 10000 + 10000, 10000)[0] - calc(wage * 10000, 10000)[0]
        diff = u.div_he(mbps, 10000)
        gross = wage + ss + inv
        eff = u.div_he(total * 10000, gross) if gross > 0 else 0
        return {"task_id": tid, "status": "valid", "total_tax": total, "next_dollar_tax": diff, "marginal_rate_bps": mbps, "effective_rate_bps": eff, "federal_tax": a[1], "ctc": a[2], "niit": a[3], "fica": a[4], "state_tax": a[5], "agi": a[6], "taxable_ss": a[7]}

    def chk_mlp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("begin_basis", "cash_distributions", "ordinary_loss", "sale_proceeds", "sec751_hot", "ubti")
        missing = []
        for name in req:
            if name not in d or d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        got = []
        for name in req:
            x = u.int_in(d.get(name), 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_input")
            got.append(x)
        begin, cash, loss, proceeds, hot, ubti = got
        over = cash - begin
        if over > 0:
            after = 0
            excess = over
        else:
            after = begin - cash
            excess = 0
        allowed = min(loss, after)
        adj = after - allowed
        gain = proceeds - adj
        ordn = hot
        ubt = ubti - 1000 if ubti > 1000 else 0
        return {"task_id": tid, "status": "valid", "adjusted_basis": adj, "excess_distribution": excess, "allowed_loss": allowed, "suspended_loss": loss - allowed, "total_gain": gain, "ordinary_751": ordn, "lt_gain": gain - ordn, "ubti_taxable": ubt, "ubti_tax": u.div_he(ubt * 21, 100)}

    CHECK_FNS = {
        "fin-tax-k1-1065-outside-basis": chk_k1,
        "fin-tax-lot-method-fifo-lifo-avg": chk_lots,
        "fin-tax-ltcg-0-15-20-stacking": chk_ltcg,
        "fin-tax-marginal-vs-eff-rate": chk_rates,
        "fin-tax-mlp-k1-751-ubti-basis": chk_mlp,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_nol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("taxable_income", "pre_nol", "post_nol")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ti = u.int_in(d.get("taxable_income"), 0, 10**15)
        pre = u.int_in(d.get("pre_nol"), 0, 10**15)
        post = u.int_in(d.get("post_nol"), 0, 10**15)
        if ti is None or pre is None or post is None:
            return u.inv(tid, "bad_input")
        pu = min(pre, ti)
        rem = ti - pu
        cap = u.div_he(rem * 4, 5)
        qu = min(post, cap)
        return {"task_id": tid, "status": "valid", "pre_used": pu, "post_used": qu,
                "total_deduction": pu + qu, "taxable_after": rem - qu,
                "pre_carry": pre - pu, "post_carry": post - qu}

    def fn_check_pfic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dist", "prior1", "prior2", "prior3", "hold_days", "prior_days", "ord_rate_bps", "int_rate_bps")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        dist = u.int_in(d.get("dist"), 0, 10**12)
        p1 = u.int_in(d.get("prior1"), 0, 10**12)
        p2 = u.int_in(d.get("prior2"), 0, 10**12)
        p3 = u.int_in(d.get("prior3"), 0, 10**12)
        hd = u.int_in(d.get("hold_days"), 1, 100000)
        pd = u.int_in(d.get("prior_days"), 0, 100000)
        orb = u.int_in(d.get("ord_rate_bps"), 0, 10000)
        irb = u.int_in(d.get("int_rate_bps"), 0, 10000)
        if None in (dist, p1, p2, p3, hd, pd, orb, irb) or pd > hd:
            return u.inv(tid, "bad_input")
        total = p1 + p2 + p3
        avg = u.div_he(total, 3)
        thr = u.div_he(total * 5, 12)
        exc = dist - thr
        if exc < 0:
            exc = 0
        pa = u.div_he(exc * pd, hd) if pd else 0
        ca = exc - pa
        ctax = u.div_he(ca * orb, 10000)
        ptax = u.div_he(pa * orb, 10000)
        dint = u.div_he(ptax * irb * pd, 10000 * 365)
        return {"task_id": tid, "status": "valid", "avg_prior": avg, "threshold_125": thr,
                "excess": exc, "prior_allocated": pa, "current_allocated": ca,
                "current_tax": ctax, "prior_tax": ptax, "deferred_interest": dint, "total_tax": ctax + ptax + dint}

    def fn_check_qbi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = (("taxable_income", 0, 10**15), ("qbi", 0, 10**15), ("w2_wages", 0, 10**15), ("ubia", 0, 10**15), ("is_sstb", 0, 1), ("threshold", 0, 10**15), ("phase_range", 1, 10**15))
        miss = [k for k, _, _ in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        v = {k: u.int_in(d.get(k), lo, hi) for k, lo, hi in fields}
        if any(x is None for x in v.values()):
            return u.inv(tid, "bad_input")
        def wcap(w, ub):
            return max(u.div_he(w * 50, 100), u.div_he(w * 25, 100) + u.div_he(ub * 25, 1000))
        ti, qbi, w2, ubia, sstb, thr, rng = v["taxable_income"], v["qbi"], v["w2_wages"], v["ubia"], v["is_sstb"], v["threshold"], v["phase_range"]
        tent = u.div_he(qbi * 20, 100)
        wl = wcap(w2, ubia)
        if ti <= thr:
            comp = tent
        elif ti >= thr + rng:
            comp = 0 if sstb else min(tent, wl)
        else:
            excess = ti - thr
            if sstb:
                keep = thr + rng - ti
                t2 = u.div_he(u.div_he(qbi * keep, rng) * 20, 100)
                w2_lim = wcap(u.div_he(w2 * keep, rng), u.div_he(ubia * keep, rng))
                comp = max(0, t2 - u.div_he(max(0, t2 - w2_lim) * excess, rng))
            else:
                comp = max(0, tent - u.div_he(max(0, tent - wl) * excess, rng))
        cap_all = u.div_he(ti * 20, 100)
        return {"task_id": tid, "status": "valid", "qbi_component": comp, "wage_limit": wl, "overall_cap": cap_all, "qbi_deduction": min(comp, cap_all)}

    def fn_check_reit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        specs = (("ordinary_div", 10**15), ("cap_gain_div", 10**15), ("roc", 10**15), ("sec199a_div", 10**15), ("basis", 10**15), ("ord_rate_bps", 10000), ("cap_rate_bps", 10000))
        miss = [k for k, _ in specs if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        v = {k: u.int_in(d.get(k), 0, hi) for k, hi in specs}
        if any(x is None for x in v.values()):
            return u.inv(tid, "bad_input")
        ded199a = u.div_he(v["sec199a_div"] * 20, 100)
        roc_gain = max(0, v["roc"] - v["basis"])
        end_basis = max(0, v["basis"] - v["roc"])
        ord_taxable = max(0, v["ordinary_div"] - ded199a)
        ord_tax = u.div_he(ord_taxable * v["ord_rate_bps"], 10000)
        cap_tax = u.div_he((v["cap_gain_div"] + roc_gain) * v["cap_rate_bps"], 10000)
        return {"task_id": tid, "status": "valid", "sec199a_deduction": ded199a, "ending_basis": end_basis, "roc_capital_gain": roc_gain, "ordinary_taxable": ord_taxable, "ordinary_tax": ord_tax, "capital_gain_tax": cap_tax, "total_tax": ord_tax + cap_tax}

    def fn_check_rmd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("prior_balance", "owner_dob", "rmd_year", "amount_distributed", "corrected_timely")
        miss = [k for k in keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        bal = u.int_in(d.get("prior_balance"), 0, 10**15)
        yr = u.int_in(d.get("rmd_year"), 2000, 2100)
        dist = u.int_in(d.get("amount_distributed"), 0, 10**15)
        timely = u.int_in(d.get("corrected_timely"), 0, 1)
        owner_dt = u.parse_date(d.get("owner_dob"))
        sp_raw = d.get("spouse_dob")
        sp_dt = None if sp_raw in (None, "") else u.parse_date(sp_raw)
        if None in (bal, yr, dist, timely, owner_dt) or (sp_raw not in (None, "") and sp_dt is None):
            return u.inv(tid, "bad_input")
        # IRS Pub 590-B Uniform Lifetime Table III factors x10 for ages 72..120
        factors = (274,265,255,246,237,229,220,211,202,194,185,177,168,160,152,144,137,129,122,115,108,101,95,89,84,78,73,68,64,60,56,52,49,46,43,41,39,37,35,34,33,31,30,29,28,27,25,23,20)
        o_age = yr - owner_dt.year
        s_age = -1 if sp_dt is None else yr - sp_dt.year
        if not (72 <= o_age <= 120) or s_age > 120 or (sp_dt is not None and s_age < 0):
            return u.inv(tid, "bad_input")
        fac = factors[o_age - 72] + (max(0, o_age - s_age - 10) * 5 if sp_dt is not None else 0)
        req_rmd = u.div_he(bal * 10, fac)
        shortfall = max(0, req_rmd - dist)
        penalty = u.div_he(shortfall * (1000 if timely else 2500), 10000)
        return {"task_id": tid, "status": "valid", "owner_age": o_age, "spouse_age": s_age, "factor_tenths": fac, "rmd_required": req_rmd, "shortfall": shortfall, "penalty": penalty}

    CHECK_FNS = {
        "fin-tax-nol-80pct-carryforward": fn_check_nol,
        "fin-tax-pfic-8621-sec1291-tax": fn_check_pfic,
        "fin-tax-qbi-199a-form-8995": fn_check_qbi,
        "fin-tax-reit-199a-roc-1099div": fn_check_reit,
        "fin-tax-rmd-uniform-joint-life": fn_check_rmd,
    }
    return CHECK_FNS


def _init_b3():
    MAX = 1000000000000

    def fn_check_roth(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        allowed = {"baseline_taxable_income", "bracket_top", "irmaa_cliff", "niit_cliff"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        req = ("baseline_taxable_income", "bracket_top")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in req:
            raw = d[k]
            n = u.int_in(raw, 0, MAX) if type(raw) is int else None
            if n is None:
                return u.inv(tid, "bad_input")
            vals[k] = n
        for k in ("irmaa_cliff", "niit_cliff"):
            raw = d.get(k)
            if raw is not None:
                n = u.int_in(raw, 0, MAX) if type(raw) is int else None
                if n is None:
                    return u.inv(tid, "bad_input")
                vals[k] = n
        base = vals["baseline_taxable_income"]
        room = max(0, vals["bracket_top"] - base)
        caps = [room]
        for k in ("irmaa_cliff", "niit_cliff"):
            if k in vals:
                caps.append(max(0, vals[k] - base - 1))
        return {"task_id": tid, "status": "valid", "bracket_room": room, "max_conversion": min(caps)}

    def fn_check_rsu(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        req = ("shares_vested", "vest_fmv_cents", "shares_sold", "sale_px_cents", "reported_basis_cents")
        allowed = {"shares_vested", "vest_fmv_cents", "shares_sold", "sale_px_cents", "reported_basis_cents"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in req:
            raw = d[k]
            n = u.int_in(raw, 0, MAX) if type(raw) is int else None
            if n is None:
                return u.inv(tid, "bad_input")
            vals[k] = n
        if vals["shares_vested"] < 1 or vals["shares_sold"] > vals["shares_vested"]:
            return u.inv(tid, "bad_input")
        w2 = vals["shares_vested"] * vals["vest_fmv_cents"]
        proceeds = vals["shares_sold"] * vals["sale_px_cents"]
        corrected = vals["shares_sold"] * vals["vest_fmv_cents"]
        adj = vals["reported_basis_cents"] - corrected
        return {"task_id": tid, "status": "valid", "w2_box1_cents": w2, "proceeds_cents": proceeds, "corrected_basis_cents": corrected, "code_b_adjustment_cents": adj, "corrected_gain_cents": proceeds - corrected}

    def fn_check_sched_a(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        req = ("mfs", "agi", "medical_expenses", "state_local_taxes", "mortgage_interest", "acquisition_debt", "charity_cash")
        allowed = {"mfs", "agi", "medical_expenses", "state_local_taxes", "mortgage_interest", "acquisition_debt", "charity_cash", "charity_property"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if type(d["mfs"]) is not bool:
            return u.inv(tid, "bad_input")
        mfs = d["mfs"]
        vals = {}
        for k in ("agi", "medical_expenses", "state_local_taxes", "mortgage_interest", "acquisition_debt", "charity_cash"):
            raw = d[k]
            n = u.int_in(raw, 0, MAX) if type(raw) is int else None
            if n is None:
                return u.inv(tid, "bad_input")
            vals[k] = n
        prop = 0
        raw = d.get("charity_property")
        if raw is not None:
            n = u.int_in(raw, 0, MAX) if type(raw) is int else None
            if n is None:
                return u.inv(tid, "bad_input")
            prop = n
        salt = min(vals["state_local_taxes"], 5000 if mfs else 10000)
        debt = vals["acquisition_debt"]
        mcap = 375000 if mfs else 750000
        mort = u.div_he(vals["mortgage_interest"] * mcap, debt) if debt > mcap else vals["mortgage_interest"]
        med = max(0, vals["medical_expenses"] - u.div_he(vals["agi"] * 75, 1000))
        prop_ded = min(prop, u.div_he(vals["agi"] * 30, 100))
        cash_ded = min(vals["charity_cash"], max(0, u.div_he(vals["agi"] * 60, 100) - prop_ded))
        charity = cash_ded + prop_ded
        return {"task_id": tid, "status": "valid", "salt_deduction": salt, "mortgage_deduction": mort, "medical_deduction": med, "charity_deduction": charity, "itemized_total": salt + mort + med + charity}

    def fn_check_sched_c(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        req = ("business_miles", "total_miles", "rate_cents", "fuel_cents", "insurance_cents", "repairs_cents", "depreciation_cents")
        allowed = {"business_miles", "total_miles", "rate_cents", "fuel_cents", "insurance_cents", "repairs_cents", "depreciation_cents"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in req:
            raw = d[k]
            n = u.int_in(raw, 0, MAX) if type(raw) is int else None
            if n is None:
                return u.inv(tid, "bad_input")
            vals[k] = n
        if vals["total_miles"] < 1 or vals["business_miles"] > vals["total_miles"]:
            return u.inv(tid, "bad_input")
        std = vals["business_miles"] * vals["rate_cents"]
        bills = vals["fuel_cents"] + vals["insurance_cents"] + vals["repairs_cents"] + vals["depreciation_cents"]
        actual = u.div_he(bills * vals["business_miles"], vals["total_miles"])
        use_std = std >= actual
        return {"task_id": tid, "status": "valid", "standard_deduction_cents": std, "actual_deduction_cents": actual, "chosen_deduction_cents": std if use_std else actual, "use_standard": use_std}

    def fn_check_sched_d(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        req = ("short_term_gain", "long_term_gain", "mfs")
        allowed = {"short_term_gain", "long_term_gain", "prior_st_loss", "prior_lt_loss", "mfs"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if type(d["mfs"]) is not bool:
            return u.inv(tid, "bad_input")
        mfs = d["mfs"]
        vals = {}
        for k in ("short_term_gain", "long_term_gain"):
            raw = d[k]
            n = u.int_in(raw, -MAX, MAX) if type(raw) is int else None
            if n is None:
                return u.inv(tid, "bad_input")
            vals[k] = n
        prior = {}
        for k in ("prior_st_loss", "prior_lt_loss"):
            n = 0
            raw = d.get(k)
            if raw is not None:
                n = u.int_in(raw, 0, MAX) if type(raw) is int else None
                if n is None:
                    return u.inv(tid, "bad_input")
            prior[k] = n
        ns = vals["short_term_gain"] - prior["prior_st_loss"]
        nl = vals["long_term_gain"] - prior["prior_lt_loss"]
        net = ns + nl
        ded = 0
        carry = 0
        if net < 0:
            loss = -net
            lim = 1500 if mfs else 3000
            ded = loss if loss < lim else lim
            carry = loss - ded
        return {"task_id": tid, "status": "valid", "net_short_term": ns, "net_long_term": nl, "net_capital": net, "ordinary_deduction": ded, "carryover_loss": carry}

    CHECK_FNS = {
        "fin-tax-roth-conv-bracket-fill": fn_check_roth,
        "fin-tax-rsu-sell-to-cover-8949": fn_check_rsu,
        "fin-tax-sched-a-salt-mort-cap": fn_check_sched_a,
        "fin-tax-sched-c-auto-vs-std": fn_check_sched_c,
        "fin-tax-sched-d-loss-carryover": fn_check_sched_d,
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
