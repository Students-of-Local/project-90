#!/usr/bin/env python3
"""Deterministic renderer for fin-tax-4684-fema-disaster-loss."""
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
    def fn_render_4684(tid, d, u):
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
        if None in (basis, fmv_b, fmv_a, ins, agi):
            return u.inv(tid, "bad_int")
        qual = d["qual"]
        if type(qual) is not bool:
            return u.inv(tid, "bad_bool")
        decline = fmv_b - fmv_a
        if decline < 0:
            decline = 0
        loss = basis if basis < decline else decline
        net = loss - ins
        if net < 0:
            net = 0
        if qual:
            floor = 500
            agi_floor = 0
        else:
            floor = 100
            agi_floor = u.div_he(agi, 10)
        deduct = net - floor - agi_floor
        if deduct < 0:
            deduct = 0
        return {"task_id": tid, "status": "valid", "decline": decline, "net_loss": net,
                "event_floor": floor, "agi_floor": agi_floor, "deduction": deduct, "qualified": qual}

    def fn_render_475f(tid, d, u):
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
        if real is None or ob is None or ofmv is None:
            return u.inv(tid, "bad_int")
        unreal = ofmv - ob
        ordinary = real + unreal
        return {"task_id": tid, "status": "valid", "unrealized": unreal,
                "ordinary": ordinary, "reset_basis": ofmv, "wash_sales": 0}

    def fn_render_5329(tid, d, u):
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
        if None in (excess, open_b, close_b, contrib):
            return u.inv(tid, "bad_int")
        timely = d["timely"]
        if type(timely) is not bool:
            return u.inv(tid, "bad_bool")
        adj_open = open_b + contrib
        if adj_open <= 0:
            return u.inv(tid, "bad_base")
        nia = u.div_he(excess * (close_b - adj_open), adj_open)
        if timely:
            penalty = 0
            removal = excess + nia
        else:
            penalty = u.div_he(excess * 6, 100)
            removal = 0
        return {"task_id": tid, "status": "valid", "nia": nia, "removal": removal,
                "penalty": penalty, "timely": timely}

    def fn_render_5695(tid, d, u):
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
        if None in (gen, hp, solar, tax):
            return u.inv(tid, "bad_int")
        c_gen = u.div_he(gen * 30, 100)
        if c_gen > 1200:
            c_gen = 1200
        c_hp = u.div_he(hp * 30, 100)
        if c_hp > 2000:
            c_hp = 2000
        c25c = c_gen + c_hp
        c25d = u.div_he(solar * 30, 100)
        used_c = c25c if c25c < tax else tax
        rem = tax - used_c
        used_d = c25d if c25d < rem else rem
        carry = c25d - used_d
        return {"task_id": tid, "status": "valid", "credit_25c": c25c, "credit_25d": c25d,
                "credit_used": used_c + used_d, "carry_25d": carry}

    def fn_render_6251(tid, d, u):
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
        if None in (ti, salt, iso, regtax):
            return u.inv(tid, "bad_int")
        fstat = u.str_id(d["fstat"], 8)
        if fstat not in ("single", "mfj"):
            return u.inv(tid, "bad_fstat")
        amti = ti + salt + iso
        if fstat == "single":
            ex, ph, b28 = 85700, 609350, 232600
        else:
            ex, ph, b28 = 133300, 1218700, 232600
        def _tent(a):
            ov = a - ph if a > ph else 0
            em = ex - u.div_he(ov * 25, 100)
            if em < 0:
                em = 0
            b = a - em if a > em else 0
            t = u.div_he(b * 26, 100) if b <= b28 else u.div_he(b28 * 26, 100) + u.div_he((b - b28) * 28, 100)
            return em, t
        exemption, tentative = _tent(amti)
        amt = max(0, tentative - regtax)
        _, tent_excl = _tent(ti + salt)
        credit = max(0, amt - max(0, tent_excl - regtax))
        return {"task_id": tid, "status": "valid", "amti": amti, "exemption": exemption,
                "tentative": tentative, "amt": amt, "credit": credit}

    RENDER_FNS = {
        "fin-tax-4684-fema-disaster-loss": fn_render_4684,
        "fin-tax-475f-trader-mtm-4797": fn_render_475f,
        "fin-tax-5329-excess-contrib-nia": fn_render_5329,
        "fin-tax-5695-energy-25c-25d": fn_render_5695,
        "fin-tax-6251-amt-iso-exemption": fn_render_6251,
    }
    return RENDER_FNS


def _init_b1():
    def fn_k1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("begin_basis", "ordinary_income", "capital_gain", "debt_increase", "cash_distributions", "nondeductible", "loss_allocated")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in req:
            v = u.int_in(d.get(k), 0, 10**12)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        begin, ordinary, cap, debt, cash, nonded, loss = vals
        before = begin + ordinary + cap + debt - cash - nonded
        if before < 0:
            return u.inv(tid, "bad_input")
        allowed = loss if loss < before else before
        return {"task_id": tid, "status": "valid", "basis_before_loss": before, "allowed_loss": allowed, "ending_basis": before - allowed, "suspended_loss": loss - allowed}

    def fn_lots(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sell_units", "sale_price", "l1_units", "l1_basis", "l1_long", "l2_units", "l2_basis", "l2_long", "l3_units", "l3_basis", "l3_long")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        sell = u.int_in(d.get("sell_units"), 1, 10**12)
        if sell is None:
            return u.inv(tid, "bad_input")
        price = u.int_in(d.get("sale_price"), 0, 10**12)
        if price is None:
            return u.inv(tid, "bad_input")
        ints = ("l1_units", "l1_basis", "l2_units", "l2_basis", "l3_units", "l3_basis")
        iv = {}
        for k in ints:
            v = u.int_in(d.get(k), 0, 10**12)
            if v is None:
                return u.inv(tid, "bad_input")
            iv[k] = v
        lb = []
        for j in (1, 2, 3):
            lv = d.get("l%d_long" % j)
            if not isinstance(lv, bool):
                return u.inv(tid, "bad_input")
            lu = iv["l%d_units" % j]
            lbas = iv["l%d_basis" % j]
            if lu == 0 and lbas != 0:
                return u.inv(tid, "bad_input")
            lb.append([lu, lbas, lv])
        total_u = lb[0][0] + lb[1][0] + lb[2][0]
        if sell > total_u:
            return u.inv(tid, "bad_input")
        def match(order):
            rem = sell
            ltu = 0
            stu = 0
            ltg = 0
            stg = 0
            for i in order:
                if rem <= 0:
                    break
                lu, lbas, is_long = lb[i]
                if lu <= 0:
                    continue
                take = rem if rem < lu else lu
                cost = lbas if take == lu else u.div_he(lbas * take, lu)
                gain = price * take - cost
                if is_long:
                    ltu += take
                    ltg += gain
                else:
                    stu += take
                    stg += gain
                rem -= take
            return ltu, stu, ltg, stg
        out = {"task_id": tid, "status": "valid"}
        for name, order in (("fifo", [0, 1, 2]), ("lifo", [2, 1, 0])):
            ltu, stu, ltg, stg = match(order)
            out[name + "_lt_units"] = ltu
            out[name + "_st_units"] = stu
            out[name + "_lt_gain"] = ltg
            out[name + "_st_gain"] = stg
        avail = [i for i in (0, 1, 2) if lb[i][0] > 0]
        horder = []
        while avail:
            best = avail[0]
            for i in avail[1:]:
                if lb[i][1] * lb[best][0] > lb[best][1] * lb[i][0]:
                    best = i
            horder.append(best)
            avail.remove(best)
        ltu, stu, ltg, stg = match(horder)
        out["hifo_lt_units"] = ltu
        out["hifo_st_units"] = stu
        out["hifo_lt_gain"] = ltg
        out["hifo_st_gain"] = stg
        rem = sell
        altu = 0
        astu = 0
        for i in (0, 1, 2):
            if rem <= 0:
                break
            take = rem if rem < lb[i][0] else lb[i][0]
            if lb[i][2]:
                altu += take
            else:
                astu += take
            rem -= take
        total_b = lb[0][1] + lb[1][1] + lb[2][1]
        tcost = u.div_he(total_b * sell, total_u)
        lcost = u.div_he(total_b * altu, total_u)
        scost = tcost - lcost
        out["avg_lt_units"] = altu
        out["avg_st_units"] = astu
        out["avg_lt_gain"] = price * altu - lcost
        out["avg_st_gain"] = price * astu - scost
        out["units_conserved"] = (out["fifo_lt_units"] + out["fifo_st_units"] == sell and out["lifo_lt_units"] + out["lifo_st_units"] == sell and out["hifo_lt_units"] + out["hifo_st_units"] == sell and altu + astu == sell)
        return out

    def fn_ltcg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("filing_status", "ordinary_taxable", "qualified_divs", "ltcg")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        st = d.get("filing_status")
        if not isinstance(st, str) or st not in ("single", "mfj"):
            return u.inv(tid, "bad_input")
        vals = []
        for k in ("ordinary_taxable", "qualified_divs", "ltcg"):
            v = u.int_in(d.get(k), 0, 10**12)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        ordinary, qd, lt = vals
        if st == "single":
            ztop, ftop = 47025, 518900
        else:
            ztop, ftop = 94050, 583750
        pref = qd + lt
        end = ordinary + pref
        zero = min(end, ztop) - ordinary
        if zero < 0:
            zero = 0
        fifteen = min(end, ftop) - max(ordinary, ztop)
        if fifteen < 0:
            fifteen = 0
        twenty = end - max(ordinary, ftop)
        if twenty < 0:
            twenty = 0
        tax = u.div_he(fifteen * 15, 100) + u.div_he(twenty * 20, 100)
        return {"task_id": tid, "status": "valid", "total_taxable": end, "preferential_income": pref, "zero_rate_amount": zero, "fifteen_rate_amount": fifteen, "twenty_rate_amount": twenty, "cap_gain_tax": tax}

    def fn_rates(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("filing_status", "wage_income", "pre_tax_deferral", "investment_income", "ss_benefits", "children", "state_rate_bps")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        st = d.get("filing_status")
        if not isinstance(st, str) or st not in ("single", "mfj"):
            return u.inv(tid, "bad_input")
        wage = u.int_in(d.get("wage_income"), 0, 10**12)
        defer = u.int_in(d.get("pre_tax_deferral"), 0, 10**12)
        inv = u.int_in(d.get("investment_income"), 0, 10**12)
        ss = u.int_in(d.get("ss_benefits"), 0, 10**12)
        kids = u.int_in(d.get("children"), 0, 20)
        sbps = u.int_in(d.get("state_rate_bps"), 0, 2000)
        if wage is None or defer is None or inv is None or ss is None or kids is None or sbps is None or defer > wage:
            return u.inv(tid, "bad_input")
        if st == "single":
            t1, t2, std, cthr, nhr, mhr = 25000, 34000, 14600, 200000, 200000, 200000
            brackets = ((11600, 10), (47150, 12), (100525, 22), (191950, 24), (243725, 32), (609350, 35), (10**18, 37))
        else:
            t1, t2, std, cthr, nhr, mhr = 32000, 44000, 29200, 400000, 250000, 250000
            brackets = ((23200, 10), (94300, 12), (201050, 22), (383900, 24), (487450, 32), (731200, 35), (10**18, 37))
        def compute(w, sc=1):
            dw = w - defer * sc if w > defer * sc else 0
            invs = inv * sc
            sss = ss * sc
            t1s, t2s, stds = t1 * sc, t2 * sc, std * sc
            cthrs, nhrs, mhrs = cthr * sc, nhr * sc, mhr * sc
            prov = dw + invs + u.div_he(sss, 2)
            if prov <= t1s:
                sst = 0
            else:
                low = prov if prov < t2s else t2s
                base = u.div_he((low - t1s) * 5, 10)
                half = u.div_he(sss * 5, 10)
                if base > half:
                    base = half
                if prov > t2s:
                    base += u.div_he((prov - t2s) * 85, 100)
                max85 = u.div_he(sss * 85, 100)
                sst = base if base < max85 else max85
            agi = dw + invs + sst
            taxable = agi - stds if agi > stds else 0
            fed = 0
            prev = 0
            for top, rate in brackets:
                tops = top * sc
                if taxable > prev:
                    upper = taxable if taxable < tops else tops
                    amt = upper - prev
                    if amt > 0:
                        fed += u.div_he(amt * rate, 100)
                prev = tops
                if taxable <= tops:
                    break
            raw = kids * 2000 * sc
            phase = u.div_he((agi - cthrs) * 5, 100) if agi > cthrs else 0
            ctc = raw - phase
            if ctc < 0:
                ctc = 0
            fed_after = fed - ctc
            if fed_after < 0:
                fed_after = 0
            nb = 0
            if agi > nhrs:
                ex = agi - nhrs
                nb = invs if invs < ex else ex
            niit = u.div_he(nb * 38, 1000)
            ssw = w if w < 168600 * sc else 168600 * sc
            fica = u.div_he(ssw * 62, 1000) + u.div_he(w * 145, 10000)
            if w > mhrs:
                fica += u.div_he((w - mhrs) * 9, 1000)
            state = u.div_he(agi * sbps, 10000)
            return (fed_after + niit + fica + state, fed_after, ctc, niit, fica, state, agi, sst)
        base = compute(wage, 1)
        total = base[0]
        mbps = compute(wage * 10000 + 10000, 10000)[0] - compute(wage * 10000, 10000)[0]
        diff = u.div_he(mbps, 10000)
        gross = wage + ss + inv
        eff = u.div_he(total * 10000, gross) if gross > 0 else 0
        return {"task_id": tid, "status": "valid", "total_tax": total, "next_dollar_tax": diff, "marginal_rate_bps": mbps, "effective_rate_bps": eff, "federal_tax": base[1], "ctc": base[2], "niit": base[3], "fica": base[4], "state_tax": base[5], "agi": base[6], "taxable_ss": base[7]}

    def fn_mlp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("begin_basis", "cash_distributions", "ordinary_loss", "sale_proceeds", "sec751_hot", "ubti")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in req:
            v = u.int_in(d.get(k), 0, 10**12)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        begin, cash, loss, proceeds, hot, ubti = vals
        after = begin - cash
        if after < 0:
            excess = -after
            after = 0
        else:
            excess = 0
        allowed = loss if loss < after else after
        adj = after - allowed
        gain = proceeds - adj
        ord751 = hot
        lt = gain - ord751
        ubt = ubti - 1000 if ubti > 1000 else 0
        return {"task_id": tid, "status": "valid", "adjusted_basis": adj, "excess_distribution": excess, "allowed_loss": allowed, "suspended_loss": loss - allowed, "total_gain": gain, "ordinary_751": ord751, "lt_gain": lt, "ubti_taxable": ubt, "ubti_tax": u.div_he(ubt * 21, 100)}

    RENDER_FNS = {
        "fin-tax-k1-1065-outside-basis": fn_k1,
        "fin-tax-lot-method-fifo-lifo-avg": fn_lots,
        "fin-tax-ltcg-0-15-20-stacking": fn_ltcg,
        "fin-tax-marginal-vs-eff-rate": fn_rates,
        "fin-tax-mlp-k1-751-ubti-basis": fn_mlp,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_nol(tid, d, u):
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
        pre_used = min(pre, ti)
        rem = ti - pre_used
        cap = u.div_he(rem * 4, 5)
        post_used = min(post, cap)
        return {"task_id": tid, "status": "valid", "pre_used": pre_used, "post_used": post_used,
                "total_deduction": pre_used + post_used, "taxable_after": rem - post_used,
                "pre_carry": pre - pre_used, "post_carry": post - post_used}

    def fn_render_pfic(tid, d, u):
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
        tp = p1 + p2 + p3
        avg = u.div_he(tp, 3)
        thr = u.div_he(tp * 5, 12)
        exc = dist - thr
        if exc < 0:
            exc = 0
        pa = u.div_he(exc * pd, hd) if pd else 0
        ca = exc - pa
        ct = u.div_he(ca * orb, 10000)
        pt = u.div_he(pa * orb, 10000)
        di = u.div_he(pt * irb * pd, 10000 * 365)
        return {"task_id": tid, "status": "valid", "avg_prior": avg, "threshold_125": thr,
                "excess": exc, "prior_allocated": pa, "current_allocated": ca,
                "current_tax": ct, "prior_tax": pt, "deferred_interest": di, "total_tax": ct + pt + di}

    def fn_render_qbi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("taxable_income", "qbi", "w2_wages", "ubia", "is_sstb", "threshold", "phase_range")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ti = u.int_in(d.get("taxable_income"), 0, 10**15)
        qbi = u.int_in(d.get("qbi"), 0, 10**15)
        w2 = u.int_in(d.get("w2_wages"), 0, 10**15)
        ubia = u.int_in(d.get("ubia"), 0, 10**15)
        sstb = u.int_in(d.get("is_sstb"), 0, 1)
        thr = u.int_in(d.get("threshold"), 0, 10**15)
        rng = u.int_in(d.get("phase_range"), 1, 10**15)
        if None in (ti, qbi, w2, ubia, sstb, thr, rng):
            return u.inv(tid, "bad_input")
        base = u.div_he(qbi * 20, 100)
        wl = max(u.div_he(w2 * 50, 100), u.div_he(w2 * 25, 100) + u.div_he(ubia * 25, 1000))
        if ti <= thr:
            comp = base
        elif ti >= thr + rng:
            comp = 0 if sstb == 1 else min(base, wl)
        else:
            rnum = ti - thr
            if sstb == 1:
                anum = thr + rng - ti
                q2 = u.div_he(qbi * anum, rng)
                w2s = u.div_he(w2 * anum, rng)
                ub2 = u.div_he(ubia * anum, rng)
                b2 = u.div_he(q2 * 20, 100)
                wl2 = max(u.div_he(w2s * 50, 100), u.div_he(w2s * 25, 100) + u.div_he(ub2 * 25, 1000))
                diff = b2 - wl2
                if diff < 0:
                    diff = 0
                comp = b2 - u.div_he(diff * rnum, rng)
            else:
                diff = base - wl
                if diff < 0:
                    diff = 0
                comp = base - u.div_he(diff * rnum, rng)
            if comp < 0:
                comp = 0
        overall = u.div_he(ti * 20, 100)
        return {"task_id": tid, "status": "valid", "qbi_component": comp, "wage_limit": wl,
                "overall_cap": overall, "qbi_deduction": min(comp, overall)}

    def fn_render_reit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ordinary_div", "cap_gain_div", "roc", "sec199a_div", "basis", "ord_rate_bps", "cap_rate_bps")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        od = u.int_in(d.get("ordinary_div"), 0, 10**15)
        cg = u.int_in(d.get("cap_gain_div"), 0, 10**15)
        roc = u.int_in(d.get("roc"), 0, 10**15)
        s199 = u.int_in(d.get("sec199a_div"), 0, 10**15)
        basis = u.int_in(d.get("basis"), 0, 10**15)
        orb = u.int_in(d.get("ord_rate_bps"), 0, 10000)
        crb = u.int_in(d.get("cap_rate_bps"), 0, 10000)
        if None in (od, cg, roc, s199, basis, orb, crb):
            return u.inv(tid, "bad_input")
        ded = u.div_he(s199 * 20, 100)
        used = min(roc, basis)
        ending = basis - used
        rg = roc - used
        to = od - ded
        if to < 0:
            to = 0
        otax = u.div_he(to * orb, 10000)
        ctax = u.div_he((cg + rg) * crb, 10000)
        return {"task_id": tid, "status": "valid", "sec199a_deduction": ded, "ending_basis": ending,
                "roc_capital_gain": rg, "ordinary_taxable": to, "ordinary_tax": otax,
                "capital_gain_tax": ctax, "total_tax": otax + ctax}

    def fn_render_rmd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("prior_balance", "owner_dob", "rmd_year", "amount_distributed", "corrected_timely")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        bal = u.int_in(d.get("prior_balance"), 0, 10**15)
        yr = u.int_in(d.get("rmd_year"), 2000, 2100)
        dist = u.int_in(d.get("amount_distributed"), 0, 10**15)
        timely = u.int_in(d.get("corrected_timely"), 0, 1)
        odob = u.parse_date(d.get("owner_dob"))
        sdob = d.get("spouse_dob")
        if odob is None or yr is None or bal is None or dist is None or timely is None:
            return u.inv(tid, "bad_input")
        if sdob == "":
            sdob = None
        elif sdob is not None:
            sdob = u.parse_date(sdob)
            if sdob is None:
                return u.inv(tid, "bad_input")
        ut = {72:274,73:265,74:255,75:246,76:237,77:229,78:220,79:211,80:202,81:194,82:185,83:177,84:168,85:160,86:152,87:144,88:137,89:129,90:122,91:115,92:108,93:101,94:95,95:89,96:84,97:78,98:73,99:68,100:64,101:60,102:56,103:52,104:49,105:46,106:43,107:41,108:39,109:37,110:35,111:34,112:33,113:31,114:30,115:29,116:28,117:27,118:25,119:23,120:20}
        oage = yr - odob.year
        sage = yr - sdob.year if sdob is not None else -1
        if oage not in ut or sage > 120 or (sdob is not None and sage < 0):
            return u.inv(tid, "bad_input")
        ft = ut[oage]
        if sdob is not None and oage - sage > 10:
            ft = ft + (oage - sage - 10) * 5
        rmd = u.div_he(bal * 10, ft)
        short = rmd - dist
        if short < 0:
            short = 0
        rate = 1000 if timely == 1 else 2500
        pen = u.div_he(short * rate, 10000)
        return {"task_id": tid, "status": "valid", "owner_age": oage, "spouse_age": sage,
                "factor_tenths": ft, "rmd_required": rmd, "shortfall": short, "penalty": pen}

    RENDER_FNS = {
        "fin-tax-nol-80pct-carryforward": fn_render_nol,
        "fin-tax-pfic-8621-sec1291-tax": fn_render_pfic,
        "fin-tax-qbi-199a-form-8995": fn_render_qbi,
        "fin-tax-reit-199a-roc-1099div": fn_render_reit,
        "fin-tax-rmd-uniform-joint-life": fn_render_rmd,
    }
    return RENDER_FNS


def _init_b3():
    MAX = 1000000000000

    def fn_render_roth(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        allowed = {"baseline_taxable_income", "bracket_top", "irmaa_cliff", "niit_cliff"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        req = ("baseline_taxable_income", "bracket_top")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        val = {}
        for k in req:
            v = d[k]
            x = u.int_in(v, 0, MAX) if type(v) is int else None
            if x is None:
                return u.inv(tid, "bad_input")
            val[k] = x
        for k in ("irmaa_cliff", "niit_cliff"):
            if k in d and d[k] is not None:
                v = d[k]
                x = u.int_in(v, 0, MAX) if type(v) is int else None
                if x is None:
                    return u.inv(tid, "bad_input")
                val[k] = x
        base = val["baseline_taxable_income"]
        room = val["bracket_top"] - base
        if room < 0:
            room = 0
        cap = room
        for k in ("irmaa_cliff", "niit_cliff"):
            if k in val:
                c = val[k] - base - 1
                if c < 0:
                    c = 0
                if c < cap:
                    cap = c
        return {"task_id": tid, "status": "valid", "bracket_room": room, "max_conversion": cap}

    def fn_render_rsu(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        req = ("shares_vested", "vest_fmv_cents", "shares_sold", "sale_px_cents", "reported_basis_cents")
        allowed = {"shares_vested", "vest_fmv_cents", "shares_sold", "sale_px_cents", "reported_basis_cents"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        val = {}
        for k in req:
            v = d[k]
            x = u.int_in(v, 0, MAX) if type(v) is int else None
            if x is None:
                return u.inv(tid, "bad_input")
            val[k] = x
        if val["shares_vested"] < 1 or val["shares_sold"] > val["shares_vested"]:
            return u.inv(tid, "bad_input")
        w2 = val["shares_vested"] * val["vest_fmv_cents"]
        proceeds = val["shares_sold"] * val["sale_px_cents"]
        corrected = val["shares_sold"] * val["vest_fmv_cents"]
        adj = val["reported_basis_cents"] - corrected
        return {"task_id": tid, "status": "valid", "w2_box1_cents": w2, "proceeds_cents": proceeds, "corrected_basis_cents": corrected, "code_b_adjustment_cents": adj, "corrected_gain_cents": proceeds - corrected}

    def fn_render_sched_a(tid, d, u):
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
        val = {}
        for k in ("agi", "medical_expenses", "state_local_taxes", "mortgage_interest", "acquisition_debt", "charity_cash"):
            v = d[k]
            x = u.int_in(v, 0, MAX) if type(v) is int else None
            if x is None:
                return u.inv(tid, "bad_input")
            val[k] = x
        prop = 0
        if "charity_property" in d and d["charity_property"] is not None:
            v = d["charity_property"]
            x = u.int_in(v, 0, MAX) if type(v) is int else None
            if x is None:
                return u.inv(tid, "bad_input")
            prop = x
        salt = min(val["state_local_taxes"], 5000 if mfs else 10000)
        debt = val["acquisition_debt"]
        mcap = 375000 if mfs else 750000
        mort = u.div_he(val["mortgage_interest"] * mcap, debt) if debt > mcap else val["mortgage_interest"]
        med = max(0, val["medical_expenses"] - u.div_he(val["agi"] * 75, 1000))
        prop_ded = min(prop, u.div_he(val["agi"] * 30, 100))
        cash_ded = min(val["charity_cash"], max(0, u.div_he(val["agi"] * 60, 100) - prop_ded))
        charity = cash_ded + prop_ded
        total = salt + mort + med + charity
        return {"task_id": tid, "status": "valid", "salt_deduction": salt, "mortgage_deduction": mort, "medical_deduction": med, "charity_deduction": charity, "itemized_total": total}

    def fn_render_sched_c(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        req = ("business_miles", "total_miles", "rate_cents", "fuel_cents", "insurance_cents", "repairs_cents", "depreciation_cents")
        allowed = {"business_miles", "total_miles", "rate_cents", "fuel_cents", "insurance_cents", "repairs_cents", "depreciation_cents"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        val = {}
        for k in req:
            v = d[k]
            x = u.int_in(v, 0, MAX) if type(v) is int else None
            if x is None:
                return u.inv(tid, "bad_input")
            val[k] = x
        if val["total_miles"] < 1 or val["business_miles"] > val["total_miles"]:
            return u.inv(tid, "bad_input")
        std = val["business_miles"] * val["rate_cents"]
        bills = val["fuel_cents"] + val["insurance_cents"] + val["repairs_cents"] + val["depreciation_cents"]
        actual = u.div_he(bills * val["business_miles"], val["total_miles"])
        use_std = std >= actual
        return {"task_id": tid, "status": "valid", "standard_deduction_cents": std, "actual_deduction_cents": actual, "chosen_deduction_cents": std if use_std else actual, "use_standard": use_std}

    def fn_render_sched_d(tid, d, u):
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
        val = {}
        for k in ("short_term_gain", "long_term_gain"):
            v = d[k]
            x = u.int_in(v, -MAX, MAX) if type(v) is int else None
            if x is None:
                return u.inv(tid, "bad_input")
            val[k] = x
        prior = {}
        for k in ("prior_st_loss", "prior_lt_loss"):
            x = 0
            if k in d and d[k] is not None:
                v = d[k]
                x = u.int_in(v, 0, MAX) if type(v) is int else None
                if x is None:
                    return u.inv(tid, "bad_input")
            prior[k] = x
        ns = val["short_term_gain"] - prior["prior_st_loss"]
        nl = val["long_term_gain"] - prior["prior_lt_loss"]
        net = ns + nl
        ded = 0
        carry = 0
        if net < 0:
            loss = -net
            lim = 1500 if mfs else 3000
            ded = min(loss, lim)
            carry = loss - ded
        return {"task_id": tid, "status": "valid", "net_short_term": ns, "net_long_term": nl, "net_capital": net, "ordinary_deduction": ded, "carryover_loss": carry}

    RENDER_FNS = {
        "fin-tax-roth-conv-bracket-fill": fn_render_roth,
        "fin-tax-rsu-sell-to-cover-8949": fn_render_rsu,
        "fin-tax-sched-a-salt-mort-cap": fn_render_sched_a,
        "fin-tax-sched-c-auto-vs-std": fn_render_sched_c,
        "fin-tax-sched-d-loss-carryover": fn_render_sched_d,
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
