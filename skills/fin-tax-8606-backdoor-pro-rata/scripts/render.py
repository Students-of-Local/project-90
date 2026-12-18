#!/usr/bin/env python3
"""Deterministic renderer for fin-tax-8606-backdoor-pro-rata."""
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
  "fin-tax-8606-backdoor-pro-rata": "fin-tax-8606-backdoor-pro-rata",
  "fin-tax-8615-kiddie-tax-calc": "fin-tax-8615-kiddie-tax-calc",
  "fin-tax-8812-ctc-actc-phaseout": "fin-tax-8812-ctc-actc-phaseout",
  "fin-tax-8829-home-office-calc": "fin-tax-8829-home-office-calc",
  "fin-tax-8863-aotc-llc-no-dip": "fin-tax-8863-aotc-llc-no-dip",
  "fin-tax-8889-hsa-lastmonth-rule": "fin-tax-8889-hsa-lastmonth-rule",
  "fin-tax-8936-clean-vehicle-ev": "fin-tax-8936-clean-vehicle-ev",
  "fin-tax-8959-addl-medicare-09": "fin-tax-8959-addl-medicare-09",
  "fin-tax-8960-niit-3-8pct-calc": "fin-tax-8960-niit-3-8pct-calc",
  "fin-tax-crypto-airdrop-hardfork": "fin-tax-crypto-airdrop-hardfork",
  "fin-tax-crypto-defi-lp-swap": "fin-tax-crypto-defi-lp-swap",
  "fin-tax-crypto-nft-collectible": "fin-tax-crypto-nft-collectible",
  "fin-tax-crypto-revproc-2024-28": "fin-tax-crypto-revproc-2024-28",
  "fin-tax-crypto-self-transfer-map": "fin-tax-crypto-self-transfer-map",
  "fin-tax-espp-qual-disqual-3922": "fin-tax-espp-qual-disqual-3922",
  "fin-tax-excess-ss-sched3-line11": "fin-tax-excess-ss-sched3-line11",
  "fin-tax-fbar-114-fatca-8938": "fin-tax-fbar-114-fatca-8938",
  "fin-tax-inherited-ira-10yr-rule": "fin-tax-inherited-ira-10yr-rule",
  "fin-tax-irmaa-medicare-2yr-cliff": "fin-tax-irmaa-medicare-2yr-cliff",
  "fin-tax-iso-amt-dual-basis-8949": "fin-tax-iso-amt-dual-basis-8949"
}
REQ_FIELDS = {
  "fin-tax-8606-backdoor-pro-rata": [
    "basis_cents",
    "conversion_cents",
    "dec31_ira_balance_cents"
  ],
  "fin-tax-8615-kiddie-tax-calc": [
    "unearned_income_cents",
    "std_deduction_cents",
    "ten_pct_band_cents",
    "parent_rate_bp"
  ],
  "fin-tax-8812-ctc-actc-phaseout": [
    "qualifying_children",
    "other_dependents",
    "magi_cents",
    "earned_income_cents",
    "married_filing_jointly"
  ],
  "fin-tax-8829-home-office-calc": [
    "office_sqft",
    "home_sqft",
    "gross_sched_c_income_cents",
    "indirect_expenses_cents",
    "direct_expenses_cents",
    "home_basis_cents"
  ],
  "fin-tax-8863-aotc-llc-no-dip": [
    "tuition_cents",
    "books_cents",
    "scholarships_cents",
    "qtp_529_cents",
    "magi_cents",
    "married_filing_jointly",
    "aotc_eligible"
  ],
  "fin-tax-8889-hsa-lastmonth-rule": [
    "coverage",
    "tax_year",
    "months",
    "last_month",
    "box12w_cents",
    "qual_cents",
    "total_cents"
  ],
  "fin-tax-8936-clean-vehicle-ev": [
    "vin",
    "vtype",
    "fstatus",
    "msrp",
    "battery_ok",
    "magi_y1",
    "magi_y0",
    "pos"
  ],
  "fin-tax-8959-addl-medicare-09": [
    "fstatus",
    "medicare_wages_cents",
    "se_net_cents",
    "box6_withheld_cents"
  ],
  "fin-tax-8960-niit-3-8pct-calc": [
    "fstatus",
    "magi_cents",
    "nii_cents",
    "active_biz_cents",
    "ira_cents"
  ],
  "fin-tax-crypto-airdrop-hardfork": [
    "event_type",
    "dominion_ts",
    "units",
    "fmv_cents",
    "sale_ts",
    "sale_fmv_cents"
  ],
  "fin-tax-crypto-defi-lp-swap": [
    "et",
    "fmv",
    "basis",
    "gas"
  ],
  "fin-tax-crypto-nft-collectible": [
    "act",
    "eth_fmv",
    "eth_basis",
    "nft_basis",
    "gas",
    "days",
    "royalty"
  ],
  "fin-tax-crypto-revproc-2024-28": [
    "w",
    "lot_w",
    "proc",
    "basis",
    "gas",
    "acq",
    "sold"
  ],
  "fin-tax-crypto-self-transfer-map": [
    "transfers_csv"
  ],
  "fin-tax-espp-qual-disqual-3922": [
    "off_dt",
    "pur_dt",
    "sale_dt",
    "off_fmv",
    "pur_fmv",
    "price",
    "sale_px",
    "shares"
  ],
  "fin-tax-excess-ss-sched3-line11": [
    "tax_year",
    "wages_cents",
    "oasdi_withheld_cents"
  ],
  "fin-tax-fbar-114-fatca-8938": [
    "filing_status",
    "living_abroad",
    "accounts"
  ],
  "fin-tax-inherited-ira-10yr-rule": [
    "beneficiary_class",
    "death_after_rbd",
    "life_expectancy_years",
    "balance_cents"
  ],
  "fin-tax-irmaa-medicare-2yr-cliff": [
    "tax_year",
    "filing_status",
    "magi_cents"
  ],
  "fin-tax-iso-amt-dual-basis-8949": [
    "lots"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-tax-8606-backdoor-pro-rata": [
    "basis_cents",
    "conversion_cents",
    "dec31_ira_balance_cents"
  ],
  "fin-tax-8615-kiddie-tax-calc": [
    "parent_rate_bp",
    "std_deduction_cents",
    "ten_pct_band_cents",
    "unearned_income_cents"
  ],
  "fin-tax-8812-ctc-actc-phaseout": [
    "earned_income_cents",
    "magi_cents",
    "married_filing_jointly",
    "other_dependents",
    "qualifying_children"
  ],
  "fin-tax-8829-home-office-calc": [
    "direct_expenses_cents",
    "gross_sched_c_income_cents",
    "home_basis_cents",
    "home_sqft",
    "indirect_expenses_cents",
    "office_sqft"
  ],
  "fin-tax-8863-aotc-llc-no-dip": [
    "aotc_eligible",
    "books_cents",
    "magi_cents",
    "married_filing_jointly",
    "qtp_529_cents",
    "scholarships_cents",
    "tuition_cents"
  ],
  "fin-tax-8889-hsa-lastmonth-rule": [
    "box12w_cents",
    "coverage",
    "last_month",
    "months",
    "qual_cents",
    "tax_year",
    "total_cents"
  ],
  "fin-tax-8936-clean-vehicle-ev": [
    "battery_ok",
    "fstatus",
    "magi_y0",
    "magi_y1",
    "msrp",
    "pos",
    "vin",
    "vtype"
  ],
  "fin-tax-8959-addl-medicare-09": [
    "box6_withheld_cents",
    "fstatus",
    "medicare_wages_cents",
    "se_net_cents"
  ],
  "fin-tax-8960-niit-3-8pct-calc": [
    "active_biz_cents",
    "fstatus",
    "ira_cents",
    "magi_cents",
    "nii_cents"
  ],
  "fin-tax-crypto-airdrop-hardfork": [
    "dominion_ts",
    "event_type",
    "fmv_cents",
    "sale_fmv_cents",
    "sale_ts",
    "units"
  ],
  "fin-tax-crypto-defi-lp-swap": [
    "basis",
    "et",
    "fmv",
    "gas"
  ],
  "fin-tax-crypto-nft-collectible": [
    "act",
    "days",
    "eth_basis",
    "eth_fmv",
    "gas",
    "nft_basis",
    "royalty"
  ],
  "fin-tax-crypto-revproc-2024-28": [
    "acq",
    "basis",
    "gas",
    "lot_w",
    "proc",
    "sold",
    "w"
  ],
  "fin-tax-crypto-self-transfer-map": [
    "transfers",
    "transfers_csv"
  ],
  "fin-tax-espp-qual-disqual-3922": [
    "off_dt",
    "off_fmv",
    "price",
    "pur_dt",
    "pur_fmv",
    "sale_dt",
    "sale_px",
    "shares"
  ],
  "fin-tax-excess-ss-sched3-line11": [
    "oasdi_withheld_cents",
    "tax_year",
    "wages_cents"
  ],
  "fin-tax-fbar-114-fatca-8938": [
    "accounts",
    "filing_status",
    "living_abroad"
  ],
  "fin-tax-inherited-ira-10yr-rule": [
    "balance_cents",
    "beneficiary_class",
    "death_after_rbd",
    "life_expectancy_years"
  ],
  "fin-tax-irmaa-medicare-2yr-cliff": [
    "filing_status",
    "magi_cents",
    "tax_year"
  ],
  "fin-tax-iso-amt-dual-basis-8949": [
    "lots"
  ]
}.items()}
CSV_MODES = {
  "fin-tax-crypto-self-transfer-map": [
    "transfers",
    "transfers_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _r_fin_tax_8606_backdoor_pro_rata(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("basis_cents", "conversion_cents", "dec31_ira_balance_cents")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    allowed = {"basis_cents", "conversion_cents", "dec31_ira_balance_cents"}
    if any(k not in allowed for k in d):
        return u.inv(tid, "unknown_field")
    basis = u.int_in(d["basis_cents"], 0, 10**15)
    conv = u.int_in(d["conversion_cents"], 1, 10**15)
    bal = u.int_in(d["dec31_ira_balance_cents"], 0, 10**15)
    if basis is None or conv is None or bal is None:
        return u.inv(tid, "bad_field")
    total = bal + conv
    if basis > total:
        return u.inv(tid, "bad_field")
    nontax = u.div_he(conv * basis, total)
    if nontax > conv:
        nontax = conv
    return {
        "task_id": tid,
        "status": "valid",
        "total_ira_for_prorata_cents": total,
        "nontaxable_conversion_cents": nontax,
        "taxable_conversion_cents": conv - nontax,
        "basis_remaining_cents": basis - nontax,
    }

def _r_fin_tax_8615_kiddie_tax_calc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("unearned_income_cents", "std_deduction_cents", "ten_pct_band_cents", "parent_rate_bp")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    allowed = {"unearned_income_cents", "std_deduction_cents", "ten_pct_band_cents", "parent_rate_bp"}
    if any(k not in allowed for k in d):
        return u.inv(tid, "unknown_field")
    une = u.int_in(d["unearned_income_cents"], 0, 10**15)
    ded = u.int_in(d["std_deduction_cents"], 0, 10**15)
    band = u.int_in(d["ten_pct_band_cents"], 0, 10**15)
    rate = u.int_in(d["parent_rate_bp"], 0, 10000)
    if une is None or ded is None or band is None or rate is None:
        return u.inv(tid, "bad_field")
    taxable = une - ded if une > ded else 0
    ten = band if band < taxable else taxable
    above = taxable - ten
    ctax = u.div_he(ten * 1000, 10000)
    ptax = u.div_he(above * rate, 10000)
    return {
        "task_id": tid,
        "status": "valid",
        "tax_free_unearned_cents": une if une < ded else ded,
        "child_10pct_tax_cents": ctax,
        "net_unearned_above_threshold_cents": above,
        "parent_rate_tax_cents": ptax,
        "total_tax_cents": ctax + ptax,
    }

def _r_fin_tax_8812_ctc_actc_phaseout(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("qualifying_children", "other_dependents", "magi_cents", "earned_income_cents", "married_filing_jointly")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    allowed = {"qualifying_children", "other_dependents", "magi_cents", "earned_income_cents", "married_filing_jointly"}
    if any(k not in allowed for k in d):
        return u.inv(tid, "unknown_field")
    kids = u.int_in(d["qualifying_children"], 0, 30)
    other = u.int_in(d["other_dependents"], 0, 30)
    magi = u.int_in(d["magi_cents"], 0, 10**15)
    earned = u.int_in(d["earned_income_cents"], 0, 10**15)
    mfj = d["married_filing_jointly"]
    if kids is None or other is None or magi is None or earned is None or type(mfj) is not bool:
        return u.inv(tid, "bad_field")
    initial = kids * 200000 + other * 50000
    threshold = 40000000 if mfj else 20000000
    excess = magi - threshold if magi > threshold else 0
    inc = (excess + 99999) // 100000 if excess else 0
    reduction = inc * 5000
    allowable = initial - reduction if initial > reduction else 0
    potential = u.div_he((earned - 250000) * 15, 100) if earned > 250000 else 0
    child_part = kids * 200000
    if allowable < child_part:
        child_part = allowable
    actc = potential if potential < child_part else child_part
    return {
        "task_id": tid,
        "status": "valid",
        "initial_ctc_cents": initial,
        "phaseout_reduction_cents": reduction,
        "allowed_ctc_cents": allowable,
        "refundable_actc_cents": actc,
        "nonrefundable_ctc_cents": allowable - actc,
    }

def _r_fin_tax_8829_home_office_calc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("office_sqft", "home_sqft", "gross_sched_c_income_cents", "indirect_expenses_cents", "direct_expenses_cents", "home_basis_cents")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    allowed = {"office_sqft", "home_sqft", "gross_sched_c_income_cents", "indirect_expenses_cents", "direct_expenses_cents", "home_basis_cents"}
    if any(k not in allowed for k in d):
        return u.inv(tid, "unknown_field")
    off = u.int_in(d["office_sqft"], 1, 50000)
    home = u.int_in(d["home_sqft"], 1, 1000000)
    gross = u.int_in(d["gross_sched_c_income_cents"], 0, 10**15)
    ind = u.int_in(d["indirect_expenses_cents"], 0, 10**15)
    direct = u.int_in(d["direct_expenses_cents"], 0, 10**15)
    basis = u.int_in(d["home_basis_cents"], 0, 10**15)
    if off is None or home is None or gross is None or ind is None or direct is None or basis is None or off > home:
        return u.inv(tid, "bad_field")
    ind_alloc = u.div_he(ind * off, home)
    dep = u.div_he(basis * off, home * 39)
    actual_total = direct + ind_alloc + dep
    actual_ded = gross if actual_total > gross else actual_total
    safe_max = (off if off < 300 else 300) * 500
    safe_ded = gross if safe_max > gross else safe_max
    best = actual_ded if actual_ded > safe_ded else safe_ded
    return {
        "task_id": tid,
        "status": "valid",
        "indirect_allocated_cents": ind_alloc,
        "depreciation_cents": dep,
        "actual_expense_total_cents": actual_total,
        "actual_deduction_cents": actual_ded,
        "actual_carryover_cents": actual_total - actual_ded,
        "safe_harbor_max_cents": safe_max,
        "safe_harbor_deduction_cents": safe_ded,
        "best_deduction_cents": best,
    }

def _r_fin_tax_8863_aotc_llc_no_dip(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("tuition_cents", "books_cents", "scholarships_cents", "qtp_529_cents", "magi_cents", "married_filing_jointly", "aotc_eligible")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    allowed = {"tuition_cents", "books_cents", "scholarships_cents", "qtp_529_cents", "magi_cents", "married_filing_jointly", "aotc_eligible"}
    if any(k not in allowed for k in d):
        return u.inv(tid, "unknown_field")
    tuit = u.int_in(d["tuition_cents"], 0, 10**15)
    books = u.int_in(d["books_cents"], 0, 10**15)
    schol = u.int_in(d["scholarships_cents"], 0, 10**15)
    qtp = u.int_in(d["qtp_529_cents"], 0, 10**15)
    magi = u.int_in(d["magi_cents"], 0, 10**15)
    mfj = d["married_filing_jointly"]
    aok = d["aotc_eligible"]
    if tuit is None or books is None or schol is None or qtp is None or magi is None or type(mfj) is not bool or type(aok) is not bool:
        return u.inv(tid, "bad_field")
    total_exp = tuit + books
    aid = schol + qtp
    applied = aid if aid < total_exp else total_exp
    avail = total_exp - applied
    aotc_exp = avail if avail < 400000 else 400000
    aotc_raw = aotc_exp if aotc_exp < 200000 else 200000 + u.div_he((aotc_exp - 200000) * 25, 100)
    llc_base = avail if avail < 1000000 else 1000000
    llc_raw = u.div_he(llc_base * 20, 100)
    lo = 16000000 if mfj else 8000000
    hi = 18000000 if mfj else 9000000
    if not aok:
        aotc = 0
    elif magi <= lo:
        aotc = aotc_raw
    elif magi >= hi:
        aotc = 0
    else:
        aotc = u.div_he(aotc_raw * (hi - magi), hi - lo)
    if magi <= lo:
        llc = llc_raw
    elif magi >= hi:
        llc = 0
    else:
        llc = u.div_he(llc_raw * (hi - magi), hi - lo)
    return {
        "task_id": tid,
        "status": "valid",
        "taxfree_aid_applied_cents": applied,
        "qualified_expenses_after_aid_cents": avail,
        "aotc_credit_cents": aotc,
        "llc_credit_cents": llc,
        "selected_credit_cents": aotc if aotc > llc else llc,
        "recommended_credit_is_aotc": aotc >= llc,
    }

def _r_fin_tax_8889_hsa_lastmonth_rule(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("coverage", "tax_year", "months", "last_month", "box12w_cents", "qual_cents", "total_cents")
    missing = sorted([k for k in req if k not in d or d[k] is None])
    if missing:
        return u.need(tid, missing)
    cov = d["coverage"]
    if not isinstance(cov, str) or cov not in ("self", "family"):
        return u.inv(tid, "bad_coverage")
    yr = u.int_in(d["tax_year"], 2024, 2026)
    if yr is None:
        return u.inv(tid, "bad_tax_year")
    months = u.int_in(d["months"], 1, 12)
    if months is None:
        return u.inv(tid, "bad_months")
    lm = d["last_month"]
    if type(lm) is not bool:
        return u.inv(tid, "bad_last_month")
    box = u.int_in(d["box12w_cents"], 0, 100000000000)
    if box is None:
        return u.inv(tid, "bad_box12w_cents")
    qual = u.int_in(d["qual_cents"], 0, 100000000000)
    if qual is None:
        return u.inv(tid, "bad_qual_cents")
    total = u.int_in(d["total_cents"], 0, 100000000000)
    if total is None:
        return u.inv(tid, "bad_total_cents")
    if qual > total:
        return u.inv(tid, "qual_gt_total")
    annual = {2024: (415000, 830000), 2025: (430000, 855000), 2026: (440000, 875000)}[yr][0 if cov == "self" else 1]
    applied = annual if lm else u.div_he(annual * months, 12)
    excess = box - applied if box > applied else 0
    unqual = total - qual
    penalty = u.div_he(unqual * 20, 100)
    return {"task_id": tid, "status": "valid", "annual_limit_cents": annual, "applied_limit_cents": applied,
            "excess_contrib_cents": excess, "unqualified_dist_cents": unqual, "penalty_20pct_cents": penalty, "last_month_applied": lm}

def _r_fin_tax_8936_clean_vehicle_ev(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("vin", "vtype", "fstatus", "msrp", "battery_ok", "magi_y1", "magi_y0", "pos")
    missing = sorted([k for k in req if k not in d or d[k] is None])
    if missing:
        return u.need(tid, missing)
    vin = d["vin"]
    if (not isinstance(vin, str) or len(vin) != 17 or any(c in "IOQ" or not (("0" <= c <= "9") or ("A" <= c <= "Z")) for c in vin)):
        return u.inv(tid, "bad_vin")
    vt = d["vtype"]
    if not isinstance(vt, str) or vt not in ("car", "suv", "van", "truck"):
        return u.inv(tid, "bad_vtype")
    fs = d["fstatus"]
    if not isinstance(fs, str) or fs not in ("single", "hoh", "joint"):
        return u.inv(tid, "bad_fstatus")
    msrp = u.int_in(d["msrp"], 0, 100000000)
    if msrp is None:
        return u.inv(tid, "bad_msrp")
    bat = d["battery_ok"]
    if type(bat) is not bool:
        return u.inv(tid, "bad_battery_ok")
    y1 = u.int_in(d["magi_y1"], 0, 10000000000)
    if y1 is None:
        return u.inv(tid, "bad_magi_y1")
    y0 = u.int_in(d["magi_y0"], 0, 10000000000)
    if y0 is None:
        return u.inv(tid, "bad_magi_y0")
    pos = d["pos"]
    if type(pos) is not bool:
        return u.inv(tid, "bad_pos")
    msrp_cap = 55000 if vt == "car" else 80000
    magi_cap = {"single": 150000, "hoh": 225000, "joint": 300000}[fs]
    used = y1 if y1 < y0 else y0
    vehicle_ok = bat and msrp <= msrp_cap
    magi_ok = used <= magi_cap
    eligible = vehicle_ok and magi_ok
    base = 7500 if vehicle_ok else 0
    if pos:
        ret = 0
        recapture = 7500 if (vehicle_ok and not magi_ok) else 0
    else:
        ret = 7500 if eligible else 0
        recapture = 0
    return {"task_id": tid, "status": "valid", "eligible": eligible, "vehicle_ok": vehicle_ok, "magi_ok": magi_ok,
            "msrp_cap": msrp_cap, "magi_cap": magi_cap, "magi_used": used, "base_credit": base,
            "return_credit": ret, "pos_recapture": recapture, "net_credit": ret - recapture}

def _r_fin_tax_8959_addl_medicare_09(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("fstatus", "medicare_wages_cents", "se_net_cents", "box6_withheld_cents")
    missing = sorted([k for k in req if k not in d or d[k] is None])
    if missing:
        return u.need(tid, missing)
    fs = d["fstatus"]
    if not isinstance(fs, str) or fs not in ("single", "joint"):
        return u.inv(tid, "bad_fstatus")
    wages = u.int_in(d["medicare_wages_cents"], 0, 1000000000000)
    if wages is None:
        return u.inv(tid, "bad_medicare_wages_cents")
    se = u.int_in(d["se_net_cents"], 0, 1000000000000)
    if se is None:
        return u.inv(tid, "bad_se_net_cents")
    withheld = u.int_in(d["box6_withheld_cents"], 0, 1000000000000)
    if withheld is None:
        return u.inv(tid, "bad_box6_withheld_cents")
    threshold = 20000000 if fs == "single" else 25000000
    base = wages + se - threshold
    if base < 0:
        base = 0
    add_tax = u.div_he(base * 9, 1000)
    regular = u.div_he(wages * 145, 10000)
    over = withheld - regular if withheld > regular else 0
    due = add_tax - over if add_tax > over else 0
    credit = over - add_tax if over > add_tax else 0
    return {"task_id": tid, "status": "valid", "threshold_cents": threshold, "base_cents": base,
            "additional_tax_cents": add_tax, "regular_medicare_cents": regular, "over_withheld_cents": over,
            "balance_due_cents": due, "credit_cents": credit}

def _r_fin_tax_8960_niit_3_8pct_calc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("fstatus", "magi_cents", "nii_cents", "active_biz_cents", "ira_cents")
    missing = sorted([k for k in req if k not in d or d[k] is None])
    if missing:
        return u.need(tid, missing)
    fs = d["fstatus"]
    if not isinstance(fs, str) or fs not in ("single", "joint"):
        return u.inv(tid, "bad_fstatus")
    magi = u.int_in(d["magi_cents"], 0, 1000000000000)
    if magi is None:
        return u.inv(tid, "bad_magi_cents")
    nii = u.int_in(d["nii_cents"], 0, 1000000000000)
    if nii is None:
        return u.inv(tid, "bad_nii_cents")
    active = u.int_in(d["active_biz_cents"], 0, 1000000000000)
    if active is None:
        return u.inv(tid, "bad_active_biz_cents")
    ira = u.int_in(d["ira_cents"], 0, 1000000000000)
    if ira is None:
        return u.inv(tid, "bad_ira_cents")
    if active + ira > nii:
        return u.inv(tid, "exclusions_gt_nii")
    threshold = 20000000 if fs == "single" else 25000000
    adj = nii - active - ira
    over = magi - threshold if magi > threshold else 0
    base = adj if adj < over else over
    tax = u.div_he(base * 38, 1000)
    return {"task_id": tid, "status": "valid", "threshold_cents": threshold, "magi_over_threshold_cents": over,
            "adjusted_nii_cents": adj, "niit_base_cents": base, "niit_tax_cents": tax}

def _r_fin_tax_crypto_airdrop_hardfork(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("event_type", "dominion_ts", "units", "fmv_cents", "sale_ts", "sale_fmv_cents")
    missing = sorted([k for k in req if k not in d or d[k] is None])
    if missing:
        return u.need(tid, missing)
    et = d["event_type"]
    if not isinstance(et, str) or et not in ("airdrop", "hard_fork"):
        return u.inv(tid, "bad_event_type")
    dom = u.int_in(d["dominion_ts"], 0, 4102444800)
    if dom is None:
        return u.inv(tid, "bad_dominion_ts")
    units = u.int_in(d["units"], 1, 1000000000)
    if units is None:
        return u.inv(tid, "bad_units")
    fmv = u.int_in(d["fmv_cents"], 0, 1000000000000)
    if fmv is None:
        return u.inv(tid, "bad_fmv_cents")
    sts = u.int_in(d["sale_ts"], 0, 4102444800)
    if sts is None:
        return u.inv(tid, "bad_sale_ts")
    sfmv = u.int_in(d["sale_fmv_cents"], 0, 1000000000000)
    if sfmv is None:
        return u.inv(tid, "bad_sale_fmv_cents")
    if sts == 0:
        if sfmv != 0:
            return u.inv(tid, "sale_fmv_without_sale")
        proceeds = 0
        gain = 0
        held = 0
        sold = False
    else:
        if sts < dom:
            return u.inv(tid, "sale_before_dominion")
        proceeds = units * sfmv
        gain = proceeds - units * fmv
        held = sts - dom
        sold = True
    income = units * fmv
    return {"task_id": tid, "status": "valid", "event_type": et, "ordinary_income_cents": income,
            "cost_basis_cents": income, "acquired_ts": dom, "sold": sold,
            "sale_proceeds_cents": proceeds, "gain_loss_cents": gain, "holding_seconds": held}

def _r_fin_tax_crypto_defi_lp_swap(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [f for f in ("et", "fmv", "basis", "gas") if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    et = u.str_id(d["et"], 16)
    if et not in ("swap", "lp_add", "lp_remove", "yield_claim"):
        return u.inv(tid, "bad_et")
    fmv = u.int_in(d["fmv"], 0, 10**15)
    if fmv is None:
        return u.inv(tid, "bad_fmv")
    basis = u.int_in(d["basis"], 0, 10**15)
    if basis is None:
        return u.inv(tid, "bad_basis")
    gas = u.int_in(d["gas"], 0, 10**15)
    if gas is None:
        return u.inv(tid, "bad_gas")
    if et == "yield_claim":
        return {"task_id": tid, "status": "valid", "event_type": et, "taxable_disposition": False,
                "proceeds_cents": 0, "basis_cents": 0, "gain_cents": 0,
                "ordinary_income_cents": fmv, "gas_rolled_cents": gas, "basis_after_cents": fmv + gas}
    cb = basis + gas
    return {"task_id": tid, "status": "valid", "event_type": et, "taxable_disposition": True,
            "proceeds_cents": fmv, "basis_cents": cb, "gain_cents": fmv - cb,
            "ordinary_income_cents": 0, "gas_rolled_cents": 0,
            "basis_after_cents": fmv if et in ("swap", "lp_add") else 0}

def _r_fin_tax_crypto_nft_collectible(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [f for f in ("act", "eth_fmv", "eth_basis", "nft_basis", "gas", "days", "royalty") if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    act = u.str_id(d["act"], 16)
    if act not in ("buy", "sell"):
        return u.inv(tid, "bad_action")
    ef = u.int_in(d["eth_fmv"], 0, 10**15)
    if ef is None:
        return u.inv(tid, "bad_eth_fmv")
    eb = u.int_in(d["eth_basis"], 0, 10**15)
    if eb is None:
        return u.inv(tid, "bad_eth_basis")
    nb = u.int_in(d["nft_basis"], 0, 10**15)
    if nb is None:
        return u.inv(tid, "bad_nft_basis")
    gas = u.int_in(d["gas"], 0, 10**15)
    if gas is None:
        return u.inv(tid, "bad_gas")
    days = u.int_in(d["days"], 0, 100000)
    if days is None:
        return u.inv(tid, "bad_days")
    roy = u.int_in(d["royalty"], 0, 10**15)
    if roy is None:
        return u.inv(tid, "bad_royalty")
    lt = days > 365
    if act == "buy":
        return {"task_id": tid, "status": "valid", "action": act, "eth_disposal_gain_cents": ef - eb,
                "eth_acquisition_basis_cents": 0, "nft_gain_cents": 0,
                "nft_basis_after_cents": nb + ef + gas, "schedule_c_royalty_cents": 0,
                "collectible_28pct_flag": False, "long_term": lt}
    return {"task_id": tid, "status": "valid", "action": act, "eth_disposal_gain_cents": 0,
            "eth_acquisition_basis_cents": ef, "nft_gain_cents": ef - gas - nb,
            "nft_basis_after_cents": 0, "schedule_c_royalty_cents": roy,
            "collectible_28pct_flag": lt, "long_term": lt}

def _r_fin_tax_crypto_revproc_2024_28(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [f for f in ("w", "lot_w", "proc", "basis", "gas", "acq", "sold") if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    w = u.str_id(d["w"], 80)
    if w is None:
        return u.inv(tid, "bad_wallet")
    lw = u.str_id(d["lot_w"], 80)
    if lw is None:
        return u.inv(tid, "bad_lot_wallet")
    if w != lw:
        return u.inv(tid, "cross_wallet_lot")
    proc = u.int_in(d["proc"], 0, 10**15)
    if proc is None:
        return u.inv(tid, "bad_proc")
    basis = u.int_in(d["basis"], 0, 10**15)
    if basis is None:
        return u.inv(tid, "bad_basis")
    gas = u.int_in(d["gas"], 0, 10**15)
    if gas is None:
        return u.inv(tid, "bad_gas")
    acq = u.parse_date(d["acq"])
    if acq is None:
        return u.inv(tid, "bad_acq")
    sold = u.parse_date(d["sold"])
    if sold is None:
        return u.inv(tid, "bad_sold")
    hd = (sold - acq).days
    if hd < 0:
        return u.inv(tid, "bad_dates")
    lt = hd > 365
    net = proc - gas
    return {"task_id": tid, "status": "valid", "wallet_id": w, "lot_wallet_id": lw,
            "term": "long" if lt else "short", "form_8949_part": "II" if lt else "I",
            "proceeds_cents": proc, "net_proceeds_cents": net, "basis_cents": basis,
            "gain_cents": net - basis, "holding_days": hd}

def _r_fin_tax_crypto_self_transfer_map(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    has_csv = "transfers_csv" in d and d["transfers_csv"] is not None
    has_json = "transfers" in d and d["transfers"] is not None
    if not has_csv and not has_json:
        return u.need(tid, ["transfers_csv"])
    rows = []
    if has_csv:
        raw = d["transfers_csv"]
        if not isinstance(raw, str):
            return u.inv(tid, "bad_transfers")
        csv_rows = u.parse_csv(raw, ("tx", "ts", "amt", "fee", "kind", "intl"), max_rows=50)
        if csv_rows is None:
            return u.inv(tid, "bad_transfers")
        for r in csv_rows:
            if not isinstance(r, (list, tuple)) or len(r) < 6:
                return u.inv(tid, "bad_transfers")
            tx = u.str_id(r[0], 80)
            ts = u.csv_int(r[1], 0, 10**12)
            amt = u.csv_int(r[2], 0, 10**15)
            fee = u.csv_int(r[3], 0, 10**15)
            kind = u.str_id(r[4], 16)
            intl = u.csv_bool(r[5])
            if tx is None or ts is None or amt is None or fee is None or kind is None or intl is None:
                return u.inv(tid, "bad_transfers")
            if kind not in ("withdraw", "deposit"):
                return u.inv(tid, "bad_transfers")
            rows.append((tx, ts, amt, fee, kind, intl))
    else:
        arr = d["transfers"]
        if not isinstance(arr, list):
            return u.inv(tid, "bad_transfers")
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_transfers")
            tx = u.str_id(item.get("tx"), 80)
            ts = u.int_in(item.get("ts"), 0, 10**12)
            amt = u.int_in(item.get("amt"), 0, 10**15)
            fee = u.int_in(item.get("fee"), 0, 10**15)
            kind = u.str_id(item.get("kind"), 16)
            intl = item.get("intl")
            if tx is None or ts is None or amt is None or fee is None or kind is None:
                return u.inv(tid, "bad_transfers")
            if not isinstance(intl, bool) or kind not in ("withdraw", "deposit"):
                return u.inv(tid, "bad_transfers")
            rows.append((tx, ts, amt, fee, kind, intl))
    used = set()
    matched = 0
    internal = 0
    for i in range(len(rows)):
        if i in used or rows[i][4] != "withdraw":
            continue
        for j in range(len(rows)):
            if j in used or j == i or rows[j][4] != "deposit":
                continue
            if rows[i][0] != rows[j][0]:
                continue
            if abs(rows[i][1] - rows[j][1]) > 3600:
                continue
            diff = rows[i][2] - rows[j][2]
            if diff < 0 or diff > rows[i][3] + rows[j][3]:
                continue
            used.add(i)
            used.add(j)
            matched += 1
            if rows[i][5] and rows[j][5]:
                internal += 1
            break
    wd = sum(1 for r in rows if r[4] == "withdraw")
    dp = sum(1 for r in rows if r[4] == "deposit")
    ow = sum(1 for i, r in enumerate(rows) if r[4] == "withdraw" and i not in used)
    od = sum(1 for i, r in enumerate(rows) if r[4] == "deposit" and i not in used)
    return {"task_id": tid, "status": "valid", "withdrawals": wd, "deposits": dp,
            "matched_pairs": matched, "internal_pairs": internal,
            "orphan_withdrawals": ow, "orphan_deposits": od}

def _r_fin_tax_espp_qual_disqual_3922(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    fields = ("off_dt", "pur_dt", "sale_dt", "off_fmv", "pur_fmv", "price", "sale_px", "shares")
    miss = [f for f in fields if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    od = u.parse_date(d["off_dt"])
    if od is None:
        return u.inv(tid, "bad_off_dt")
    pd = u.parse_date(d["pur_dt"])
    if pd is None:
        return u.inv(tid, "bad_pur_dt")
    sd = u.parse_date(d["sale_dt"])
    if sd is None:
        return u.inv(tid, "bad_sale_dt")
    if pd < od or sd < pd:
        return u.inv(tid, "bad_dates")
    of = u.int_in(d["off_fmv"], 0, 10**15)
    if of is None:
        return u.inv(tid, "bad_off_fmv")
    pf = u.int_in(d["pur_fmv"], 0, 10**15)
    if pf is None:
        return u.inv(tid, "bad_pur_fmv")
    price = u.int_in(d["price"], 0, 10**15)
    if price is None:
        return u.inv(tid, "bad_price")
    sp = u.int_in(d["sale_px"], 0, 10**15)
    if sp is None:
        return u.inv(tid, "bad_sale_px")
    sh = u.int_in(d["shares"], 1, 10**12)
    if sh is None:
        return u.inv(tid, "bad_shares")
    def plus_years(dt, n):
        try:
            return dt.replace(year=dt.year + n)
        except ValueError:
            return dt.replace(year=dt.year + n, day=28)
    qual = sd > plus_years(od, 2) and sd > plus_years(pd, 1)
    if qual:
        a = of - price
        b = sp - price
        ord_ps = a if a < b else b
    else:
        ord_ps = pf - price
    if ord_ps < 0:
        ord_ps = 0
    ord_total = ord_ps * sh
    basis_total = price * sh + ord_total
    proceeds = sp * sh
    return {"task_id": tid, "status": "valid",
            "classification": "qualifying" if qual else "disqualifying",
            "qualifying": qual, "holding_grant_days": (sd - od).days,
            "holding_purchase_days": (sd - pd).days,
            "ordinary_compensation_cents": ord_total, "w2_income_cents": ord_total,
            "form_8949_proceeds_cents": proceeds, "form_8949_basis_cents": basis_total,
            "capital_gain_cents": proceeds - basis_total}

def _r_fin_tax_excess_ss_sched3_line11(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    missing = [f for f in ("tax_year", "wages_cents", "oasdi_withheld_cents") if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    ty = u.int_in(d["tax_year"], 2020, 2030)
    if ty is None:
        return u.inv(tid, "bad_year")
    caps = {2024: 16860000, 2025: 17610000, 2026: 18450000}
    if ty not in caps:
        return u.inv(tid, "unsupported_year")
    wages = d["wages_cents"]
    withheld = d["oasdi_withheld_cents"]
    if not isinstance(wages, list) or not isinstance(withheld, list) or len(wages) != len(withheld) or len(wages) < 1:
        return u.inv(tid, "bad_arrays")
    tw = 0
    th = 0
    for i in range(len(wages)):
        w = u.int_in(wages[i], 0, 10 ** 15)
        h = u.int_in(withheld[i], 0, 10 ** 15)
        if w is None or h is None:
            return u.inv(tid, "bad_entry")
        tw += w
        th += h
    wage_base_cents = caps[ty]
    max_oasdi_cents = (wage_base_cents * 62) // 1000
    eligible = tw > wage_base_cents and th > max_oasdi_cents
    excess = th - max_oasdi_cents if eligible else 0
    return {
        "task_id": tid,
        "status": "valid",
        "tax_year": ty,
        "wage_base_cents": wage_base_cents,
        "max_oasdi_cents": max_oasdi_cents,
        "total_wages_cents": tw,
        "total_oasdi_withheld_cents": th,
        "excess_oasdi_credit_cents": excess,
        "eligible": eligible,
        "schedule": "Schedule 3 line 11",
    }

def _r_fin_tax_fbar_114_fatca_8938(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    missing = [f for f in ("filing_status", "living_abroad", "accounts") if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    fs = d["filing_status"]
    if fs not in ("single", "mfj", "mfs", "hoh", "qss"):
        return u.inv(tid, "bad_filing_status")
    la = d["living_abroad"]
    if type(la) is not bool:
        return u.inv(tid, "bad_living_abroad")
    accts = d["accounts"]
    if not isinstance(accts, list) or len(accts) < 1:
        return u.inv(tid, "bad_accounts")
    total = 0
    for a in accts:
        if not isinstance(a, dict):
            return u.inv(tid, "bad_account")
        if "balance_cents" not in a or "rate_micros" not in a:
            return u.inv(tid, "bad_account_fields")
        bal = u.int_in(a["balance_cents"], 0, 10 ** 15)
        rate = u.int_in(a["rate_micros"], 1, 10 ** 12)
        if bal is None or rate is None:
            return u.inv(tid, "bad_account_value")
        total += u.div_he(bal * 1000000, rate)
    fbar_thr = 1000000
    married = fs in ("mfj", "qss")
    if la:
        thr = 40000000 if married else 20000000
    else:
        thr = 10000000 if married else 5000000
    return {
        "task_id": tid,
        "status": "valid",
        "aggregate_usd_cents": total,
        "fbar_threshold_cents": fbar_thr,
        "fbar_required": total > fbar_thr,
        "form_8938_threshold_cents": thr,
        "form_8938_required": total > thr,
    }

def _r_fin_tax_inherited_ira_10yr_rule(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    missing = [f for f in ("beneficiary_class", "death_after_rbd", "life_expectancy_years", "balance_cents") if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    bc = d["beneficiary_class"]
    if bc not in ("spouse", "eligible_designated", "non_eligible_designated", "non_designated"):
        return u.inv(tid, "bad_beneficiary_class")
    post = d["death_after_rbd"]
    if type(post) is not bool:
        return u.inv(tid, "bad_death_after_rbd")
    life = u.int_in(d["life_expectancy_years"], 1, 120)
    bal = u.int_in(d["balance_cents"], 0, 10 ** 15)
    if life is None or bal is None:
        return u.inv(tid, "bad_numbers")
    floor = 0
    zero_year = None
    eligible = False
    if bc == "spouse":
        rule = "spouse_rollover_or_deferral"
        if post:
            floor = u.div_he(bal, life)
    elif bc == "eligible_designated":
        eligible = True
        rule = "stretch_life_expectancy"
        floor = u.div_he(bal, life)
    elif bc == "non_eligible_designated":
        rule = "ten_year"
        zero_year = 10
        if post:
            floor = u.div_he(bal, life)
    else:
        if post:
            rule = "ghost_life_expectancy"
            floor = u.div_he(bal, life)
        else:
            rule = "five_year"
            zero_year = 5
    return {
        "task_id": tid,
        "status": "valid",
        "beneficiary_class": bc,
        "death_after_rbd": post,
        "rule": rule,
        "eligible_designated_beneficiary": eligible,
        "annual_rmd_floor_cents": floor,
        "zero_balance_deadline_years": zero_year,
        "year10_zero_required": zero_year == 10,
    }

def _r_fin_tax_irmaa_medicare_2yr_cliff(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    missing = [f for f in ("tax_year", "filing_status", "magi_cents") if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    ty = u.int_in(d["tax_year"], 2024, 2025)
    if ty is None:
        return u.inv(tid, "bad_year")
    fs = d["filing_status"]
    if fs not in ("single", "mfj", "mfs"):
        return u.inv(tid, "bad_filing_status")
    magi = u.int_in(d["magi_cents"], 0, 10 ** 15)
    if magi is None:
        return u.inv(tid, "bad_magi")
    tables = {
        2024: {
            "single": (10300000, 12900000, 16100000, 19300000, 50000000),
            "mfj": (20600000, 25800000, 32200000, 38600000, 75000000),
            "mfs": (10300000, 12900000, 16100000, 19300000, 50000000),
            "b": (0, 6990, 17470, 27950, 38430, 41930),
            "d": (0, 1290, 3330, 5380, 7420, 8100),
        },
        2025: {
            "single": (10600000, 13300000, 16700000, 20000000, 50000000),
            "mfj": (21200000, 26600000, 33400000, 40000000, 75000000),
            "mfs": (10600000, 13300000, 16700000, 20000000, 50000000),
            "b": (0, 7400, 18500, 29590, 40690, 44390),
            "d": (0, 1370, 3530, 5700, 7860, 8580),
        },
    }
    t = tables[ty]
    thrs = t[fs]
    tier = 0
    for x in thrs:
        if magi > x:
            tier += 1
        else:
            break
    pb = t["b"][tier]
    pd = t["d"][tier]
    nxt = thrs[tier] if tier < 5 else None
    buf = nxt - magi if nxt is not None else None
    return {
        "task_id": tid,
        "status": "valid",
        "tax_year": ty,
        "filing_status": fs,
        "magi_cents": magi,
        "tier": tier,
        "monthly_part_b_surcharge_cents": pb,
        "annual_part_b_surcharge_cents": pb * 12,
        "monthly_part_d_surcharge_cents": pd,
        "annual_part_d_surcharge_cents": pd * 12,
        "total_annual_surcharge_cents": (pb + pd) * 12,
        "next_cliff_buffer_cents": buf,
    }

def _r_fin_tax_iso_amt_dual_basis_8949(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    missing = [f for f in ("lots",) if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    lots = d["lots"]
    if not isinstance(lots, list) or len(lots) < 1:
        return u.inv(tid, "bad_lots")
    out_lots = []
    trb = 0
    tab = 0
    trg = 0
    tag = 0
    tw2 = 0
    tadj = 0
    for lot in lots:
        if not isinstance(lot, dict):
            return u.inv(tid, "bad_lot")
        keys = ("shares", "exercise_price_cents", "fmv_exercise_cents", "sale_price_cents", "sale_type")
        for k in keys:
            if k not in lot:
                return u.inv(tid, "bad_lot_fields")
        sh = u.int_in(lot["shares"], 1, 10 ** 7)
        ep = u.int_in(lot["exercise_price_cents"], 0, 10 ** 12)
        fm = u.int_in(lot["fmv_exercise_cents"], 0, 10 ** 12)
        sp = u.int_in(lot["sale_price_cents"], 0, 10 ** 12)
        st = lot["sale_type"]
        if sh is None or ep is None or fm is None or sp is None:
            return u.inv(tid, "bad_lot_value")
        if st not in ("qualifying", "disqualifying"):
            return u.inv(tid, "bad_sale_type")
        rb = sh * ep
        ab = sh * fm
        spread = sh * (fm - ep)
        if spread < 0:
            spread = 0
        proceeds = sh * sp
        ag = proceeds - ab
        if st == "qualifying":
            w2 = 0
            adj = -spread
            basis8949 = rb
            rg = proceeds - rb
        else:
            unit_w2 = fm - ep if (fm - ep) < (sp - ep) else (sp - ep)
            w2 = (unit_w2 if unit_w2 > 0 else 0) * sh
            adj = 0
            basis8949 = rb + w2
            rg = proceeds - basis8949
        out_lots.append({
            "regular_basis_cents": rb,
            "amt_basis_cents": ab,
            "regular_gain_cents": rg,
            "amt_gain_cents": ag,
            "w2_income_cents": w2,
            "form_6251_adjustment_cents": adj,
            "form_8949_basis_cents": basis8949,
        })
        trb += rb
        tab += ab
        trg += rg
        tag += ag
        tw2 += w2
        tadj += adj
    return {
        "task_id": tid,
        "status": "valid",
        "lots": out_lots,
        "total_regular_basis_cents": trb,
        "total_amt_basis_cents": tab,
        "total_regular_gain_cents": trg,
        "total_amt_gain_cents": tag,
        "total_w2_income_cents": tw2,
        "total_form_6251_adjustment_cents": tadj,
    }

HANDLERS = {
    "fin-tax-8606-backdoor-pro-rata": _r_fin_tax_8606_backdoor_pro_rata,
    "fin-tax-8615-kiddie-tax-calc": _r_fin_tax_8615_kiddie_tax_calc,
    "fin-tax-8812-ctc-actc-phaseout": _r_fin_tax_8812_ctc_actc_phaseout,
    "fin-tax-8829-home-office-calc": _r_fin_tax_8829_home_office_calc,
    "fin-tax-8863-aotc-llc-no-dip": _r_fin_tax_8863_aotc_llc_no_dip,
    "fin-tax-8889-hsa-lastmonth-rule": _r_fin_tax_8889_hsa_lastmonth_rule,
    "fin-tax-8936-clean-vehicle-ev": _r_fin_tax_8936_clean_vehicle_ev,
    "fin-tax-8959-addl-medicare-09": _r_fin_tax_8959_addl_medicare_09,
    "fin-tax-8960-niit-3-8pct-calc": _r_fin_tax_8960_niit_3_8pct_calc,
    "fin-tax-crypto-airdrop-hardfork": _r_fin_tax_crypto_airdrop_hardfork,
    "fin-tax-crypto-defi-lp-swap": _r_fin_tax_crypto_defi_lp_swap,
    "fin-tax-crypto-nft-collectible": _r_fin_tax_crypto_nft_collectible,
    "fin-tax-crypto-revproc-2024-28": _r_fin_tax_crypto_revproc_2024_28,
    "fin-tax-crypto-self-transfer-map": _r_fin_tax_crypto_self_transfer_map,
    "fin-tax-espp-qual-disqual-3922": _r_fin_tax_espp_qual_disqual_3922,
    "fin-tax-excess-ss-sched3-line11": _r_fin_tax_excess_ss_sched3_line11,
    "fin-tax-fbar-114-fatca-8938": _r_fin_tax_fbar_114_fatca_8938,
    "fin-tax-inherited-ira-10yr-rule": _r_fin_tax_inherited_ira_10yr_rule,
    "fin-tax-irmaa-medicare-2yr-cliff": _r_fin_tax_irmaa_medicare_2yr_cliff,
    "fin-tax-iso-amt-dual-basis-8949": _r_fin_tax_iso_amt_dual_basis_8949,
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict:
        raise ValueError("input must be a JSON object")
    if len(inp) == 1:
        rk = next(iter(inp))
        if rk in KEY_TO_TASK:
            if KEY_TO_TASK[rk] != handler:
                raise ValueError("handler does not match input route key")
            payload = inp[rk]
        else:
            payload = inp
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
