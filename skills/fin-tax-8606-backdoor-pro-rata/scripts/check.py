#!/usr/bin/env python3
"""Clean-room independent verifier for fin-tax-8606-backdoor-pro-rata."""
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


def _c_fin_tax_8606_backdoor_pro_rata(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    need = ("basis_cents", "conversion_cents", "dec31_ira_balance_cents")
    gone = [f for f in need if f not in d or d[f] is None]
    if gone:
        return u.need(tid, gone)
    ok = {"basis_cents", "conversion_cents", "dec31_ira_balance_cents"}
    if any(f not in ok for f in d):
        return u.inv(tid, "unknown_field")
    b = u.int_in(d["basis_cents"], 0, 10**15)
    c = u.int_in(d["conversion_cents"], 1, 10**15)
    e = u.int_in(d["dec31_ira_balance_cents"], 0, 10**15)
    if b is None or c is None or e is None:
        return u.inv(tid, "bad_field")
    den = e + c
    if b > den:
        return u.inv(tid, "bad_field")
    free = u.div_he(c * b, den)
    if free > c:
        free = c
    return {
        "task_id": tid,
        "status": "valid",
        "total_ira_for_prorata_cents": den,
        "nontaxable_conversion_cents": free,
        "taxable_conversion_cents": c - free,
        "basis_remaining_cents": b - free,
    }

def _c_fin_tax_8615_kiddie_tax_calc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    need = ("unearned_income_cents", "std_deduction_cents", "ten_pct_band_cents", "parent_rate_bp")
    gone = [f for f in need if f not in d or d[f] is None]
    if gone:
        return u.need(tid, gone)
    ok = {"unearned_income_cents", "std_deduction_cents", "ten_pct_band_cents", "parent_rate_bp"}
    if any(f not in ok for f in d):
        return u.inv(tid, "unknown_field")
    x = u.int_in(d["unearned_income_cents"], 0, 10**15)
    s = u.int_in(d["std_deduction_cents"], 0, 10**15)
    w = u.int_in(d["ten_pct_band_cents"], 0, 10**15)
    r = u.int_in(d["parent_rate_bp"], 0, 10000)
    if x is None or s is None or w is None or r is None:
        return u.inv(tid, "bad_field")
    net = x - s if x > s else 0
    low = w if w < net else net
    high = net - low
    tchild = u.div_he(low * 1000, 10000)
    tparent = u.div_he(high * r, 10000)
    return {
        "task_id": tid,
        "status": "valid",
        "tax_free_unearned_cents": x if x < s else s,
        "child_10pct_tax_cents": tchild,
        "net_unearned_above_threshold_cents": high,
        "parent_rate_tax_cents": tparent,
        "total_tax_cents": tchild + tparent,
    }

def _c_fin_tax_8812_ctc_actc_phaseout(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    need = ("qualifying_children", "other_dependents", "magi_cents", "earned_income_cents", "married_filing_jointly")
    gone = [f for f in need if f not in d or d[f] is None]
    if gone:
        return u.need(tid, gone)
    ok = {"qualifying_children", "other_dependents", "magi_cents", "earned_income_cents", "married_filing_jointly"}
    if any(f not in ok for f in d):
        return u.inv(tid, "unknown_field")
    k = u.int_in(d["qualifying_children"], 0, 30)
    o = u.int_in(d["other_dependents"], 0, 30)
    m = u.int_in(d["magi_cents"], 0, 10**15)
    e = u.int_in(d["earned_income_cents"], 0, 10**15)
    joint = d["married_filing_jointly"]
    if k is None or o is None or m is None or e is None or type(joint) is not bool:
        return u.inv(tid, "bad_field")
    raw = k * 200000 + o * 50000
    cut = 40000000 if joint else 20000000
    over = m - cut if m > cut else 0
    steps = (over + 99999) // 100000 if over else 0
    drop = steps * 5000
    kept = raw - drop if raw > drop else 0
    refund_potential = u.div_he((e - 250000) * 15, 100) if e > 250000 else 0
    child_cap = k * 200000
    if kept < child_cap:
        child_cap = kept
    refund = refund_potential if refund_potential < child_cap else child_cap
    return {
        "task_id": tid,
        "status": "valid",
        "initial_ctc_cents": raw,
        "phaseout_reduction_cents": drop,
        "allowed_ctc_cents": kept,
        "refundable_actc_cents": refund,
        "nonrefundable_ctc_cents": kept - refund,
    }

def _c_fin_tax_8829_home_office_calc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    need = ("office_sqft", "home_sqft", "gross_sched_c_income_cents", "indirect_expenses_cents", "direct_expenses_cents", "home_basis_cents")
    gone = [f for f in need if f not in d or d[f] is None]
    if gone:
        return u.need(tid, gone)
    ok = {"office_sqft", "home_sqft", "gross_sched_c_income_cents", "indirect_expenses_cents", "direct_expenses_cents", "home_basis_cents"}
    if any(f not in ok for f in d):
        return u.inv(tid, "unknown_field")
    a = u.int_in(d["office_sqft"], 1, 50000)
    h = u.int_in(d["home_sqft"], 1, 1000000)
    g = u.int_in(d["gross_sched_c_income_cents"], 0, 10**15)
    i = u.int_in(d["indirect_expenses_cents"], 0, 10**15)
    dr = u.int_in(d["direct_expenses_cents"], 0, 10**15)
    b = u.int_in(d["home_basis_cents"], 0, 10**15)
    if a is None or h is None or g is None or i is None or dr is None or b is None or a > h:
        return u.inv(tid, "bad_field")
    share = u.div_he(i * a, h)
    dep = u.div_he(b * a, h * 39)
    total = dr + share + dep
    ded = g if total > g else total
    safe = (a if a < 300 else 300) * 500
    safe_used = g if safe > g else safe
    best = ded if ded > safe_used else safe_used
    return {
        "task_id": tid,
        "status": "valid",
        "indirect_allocated_cents": share,
        "depreciation_cents": dep,
        "actual_expense_total_cents": total,
        "actual_deduction_cents": ded,
        "actual_carryover_cents": total - ded,
        "safe_harbor_max_cents": safe,
        "safe_harbor_deduction_cents": safe_used,
        "best_deduction_cents": best,
    }

def _c_fin_tax_8863_aotc_llc_no_dip(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    need = ("tuition_cents", "books_cents", "scholarships_cents", "qtp_529_cents", "magi_cents", "married_filing_jointly", "aotc_eligible")
    gone = [f for f in need if f not in d or d[f] is None]
    if gone:
        return u.need(tid, gone)
    ok = {"tuition_cents", "books_cents", "scholarships_cents", "qtp_529_cents", "magi_cents", "married_filing_jointly", "aotc_eligible"}
    if any(f not in ok for f in d):
        return u.inv(tid, "unknown_field")
    tu = u.int_in(d["tuition_cents"], 0, 10**15)
    bo = u.int_in(d["books_cents"], 0, 10**15)
    sc = u.int_in(d["scholarships_cents"], 0, 10**15)
    qp = u.int_in(d["qtp_529_cents"], 0, 10**15)
    mg = u.int_in(d["magi_cents"], 0, 10**15)
    joint = d["married_filing_jointly"]
    aok = d["aotc_eligible"]
    if tu is None or bo is None or sc is None or qp is None or mg is None or type(joint) is not bool or type(aok) is not bool:
        return u.inv(tid, "bad_field")
    exp = tu + bo
    help_amt = sc + qp
    used = help_amt if help_amt < exp else exp
    net = exp - used
    aexp = net if net < 400000 else 400000
    araw = aexp if aexp < 200000 else 200000 + u.div_he((aexp - 200000) * 25, 100)
    lbase = net if net < 1000000 else 1000000
    lraw = u.div_he(lbase * 20, 100)
    low = 16000000 if joint else 8000000
    high = 18000000 if joint else 9000000
    if not aok:
        acr = 0
    elif mg <= low:
        acr = araw
    elif mg >= high:
        acr = 0
    else:
        acr = u.div_he(araw * (high - mg), high - low)
    if mg <= low:
        lcr = lraw
    elif mg >= high:
        lcr = 0
    else:
        lcr = u.div_he(lraw * (high - mg), high - low)
    return {
        "task_id": tid,
        "status": "valid",
        "taxfree_aid_applied_cents": used,
        "qualified_expenses_after_aid_cents": net,
        "aotc_credit_cents": acr,
        "llc_credit_cents": lcr,
        "selected_credit_cents": acr if acr > lcr else lcr,
        "recommended_credit_is_aotc": acr >= lcr,
    }

def _c_fin_tax_8889_hsa_lastmonth_rule(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("coverage", "tax_year", "months", "last_month", "box12w_cents", "qual_cents", "total_cents")
    miss = sorted([k for k in req if k not in d or d[k] is None])
    if miss:
        return u.need(tid, miss)
    cov = d["coverage"]
    if not isinstance(cov, str) or (cov != "self" and cov != "family"):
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
    table = {2024: (415000, 830000), 2025: (430000, 855000), 2026: (440000, 875000)}
    annual = table[yr][0 if cov == "self" else 1]
    applied = annual if lm else u.div_he(annual * months, 12)
    excess = 0 if box <= applied else box - applied
    unqual = total - qual
    penalty = u.div_he(unqual * 20, 100)
    return {"task_id": tid, "status": "valid", "annual_limit_cents": annual, "applied_limit_cents": applied,
            "excess_contrib_cents": excess, "unqualified_dist_cents": unqual, "penalty_20pct_cents": penalty, "last_month_applied": lm}

def _c_fin_tax_8936_clean_vehicle_ev(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("vin", "vtype", "fstatus", "msrp", "battery_ok", "magi_y1", "magi_y0", "pos")
    miss = sorted([k for k in req if k not in d or d[k] is None])
    if miss:
        return u.need(tid, miss)
    vin = d["vin"]
    if not isinstance(vin, str) or len(vin) != 17:
        return u.inv(tid, "bad_vin")
    for c in vin:
        if c in "IOQ" or not (("0" <= c <= "9") or ("A" <= c <= "Z")):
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
    cap = 55000 if vt == "car" else 80000
    mcap = {"single": 150000, "hoh": 225000, "joint": 300000}[fs]
    used = min(y1, y0)
    vok = bat and msrp <= cap
    mok = used <= mcap
    elig = vok and mok
    base = 7500 if vok else 0
    ret = 0 if pos else (7500 if elig else 0)
    rec = 7500 if (pos and vok and not mok) else 0
    return {"task_id": tid, "status": "valid", "eligible": elig, "vehicle_ok": vok, "magi_ok": mok,
            "msrp_cap": cap, "magi_cap": mcap, "magi_used": used, "base_credit": base,
            "return_credit": ret, "pos_recapture": rec, "net_credit": ret - rec}

def _c_fin_tax_8959_addl_medicare_09(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("fstatus", "medicare_wages_cents", "se_net_cents", "box6_withheld_cents")
    miss = sorted([k for k in req if k not in d or d[k] is None])
    if miss:
        return u.need(tid, miss)
    fs = d["fstatus"]
    if not isinstance(fs, str) or fs not in ("single", "joint"):
        return u.inv(tid, "bad_fstatus")
    wages = u.int_in(d["medicare_wages_cents"], 0, 1000000000000)
    if wages is None:
        return u.inv(tid, "bad_medicare_wages_cents")
    se = u.int_in(d["se_net_cents"], 0, 1000000000000)
    if se is None:
        return u.inv(tid, "bad_se_net_cents")
    wh = u.int_in(d["box6_withheld_cents"], 0, 1000000000000)
    if wh is None:
        return u.inv(tid, "bad_box6_withheld_cents")
    thr = 20000000 if fs == "single" else 25000000
    base = max(0, wages + se - thr)
    add = u.div_he(base * 9, 1000)
    reg = u.div_he(wages * 145, 10000)
    over = max(0, wh - reg)
    return {"task_id": tid, "status": "valid", "threshold_cents": thr, "base_cents": base,
            "additional_tax_cents": add, "regular_medicare_cents": reg, "over_withheld_cents": over,
            "balance_due_cents": max(0, add - over), "credit_cents": max(0, over - add)}

def _c_fin_tax_8960_niit_3_8pct_calc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("fstatus", "magi_cents", "nii_cents", "active_biz_cents", "ira_cents")
    miss = sorted([k for k in req if k not in d or d[k] is None])
    if miss:
        return u.need(tid, miss)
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
    thr = 20000000 if fs == "single" else 25000000
    adj = nii - active - ira
    over = max(0, magi - thr)
    base = min(adj, over)
    return {"task_id": tid, "status": "valid", "threshold_cents": thr, "magi_over_threshold_cents": over,
            "adjusted_nii_cents": adj, "niit_base_cents": base, "niit_tax_cents": u.div_he(base * 38, 1000)}

def _c_fin_tax_crypto_airdrop_hardfork(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "payload_not_object")
    req = ("event_type", "dominion_ts", "units", "fmv_cents", "sale_ts", "sale_fmv_cents")
    miss = sorted([k for k in req if k not in d or d[k] is None])
    if miss:
        return u.need(tid, miss)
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
    if sts == 0 and sfmv != 0:
        return u.inv(tid, "sale_fmv_without_sale")
    if sts != 0 and sts < dom:
        return u.inv(tid, "sale_before_dominion")
    income = units * fmv
    sold = sts != 0
    proceeds = units * sfmv if sold else 0
    gain = proceeds - income if sold else 0
    held = sts - dom if sold else 0
    return {"task_id": tid, "status": "valid", "event_type": et, "ordinary_income_cents": income,
            "cost_basis_cents": income, "acquired_ts": dom, "sold": sold,
            "sale_proceeds_cents": proceeds, "gain_loss_cents": gain, "holding_seconds": held}

def _c_fin_tax_crypto_defi_lp_swap(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    lacking = [k for k in ("et", "fmv", "basis", "gas") if k not in d or d[k] is None]
    if lacking:
        return u.need(tid, lacking)
    ev = u.str_id(d["et"], 16)
    if ev not in frozenset(("swap", "lp_add", "lp_remove", "yield_claim")):
        return u.inv(tid, "bad_et")
    fmv_c = u.int_in(d["fmv"], 0, 10**15)
    if fmv_c is None:
        return u.inv(tid, "bad_fmv")
    bas_c = u.int_in(d["basis"], 0, 10**15)
    if bas_c is None:
        return u.inv(tid, "bad_basis")
    gas_c = u.int_in(d["gas"], 0, 10**15)
    if gas_c is None:
        return u.inv(tid, "bad_gas")
    if ev == "yield_claim":
        return {
            "task_id": tid, "status": "valid", "event_type": ev,
            "taxable_disposition": False, "proceeds_cents": 0, "basis_cents": 0,
            "gain_cents": 0, "ordinary_income_cents": fmv_c,
            "gas_rolled_cents": gas_c, "basis_after_cents": fmv_c + gas_c,
        }
    adj_basis = bas_c + gas_c
    carry_basis = fmv_c if ev != "lp_remove" else 0
    return {
        "task_id": tid, "status": "valid", "event_type": ev,
        "taxable_disposition": True, "proceeds_cents": fmv_c, "basis_cents": adj_basis,
        "gain_cents": fmv_c - adj_basis, "ordinary_income_cents": 0,
        "gas_rolled_cents": 0, "basis_after_cents": carry_basis,
    }

def _c_fin_tax_crypto_nft_collectible(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req_k = ("act", "eth_fmv", "eth_basis", "nft_basis", "gas", "days", "royalty")
    lacking = [k for k in req_k if k not in d or d[k] is None]
    if lacking:
        return u.need(tid, lacking)
    side = u.str_id(d["act"], 16)
    if side not in frozenset(("buy", "sell")):
        return u.inv(tid, "bad_action")
    parsed = {}
    for k, hi, err in (
        ("eth_fmv", 10**15, "bad_eth_fmv"), ("eth_basis", 10**15, "bad_eth_basis"),
        ("nft_basis", 10**15, "bad_nft_basis"), ("gas", 10**15, "bad_gas"),
        ("days", 100000, "bad_days"), ("royalty", 10**15, "bad_royalty"),
    ):
        val = u.int_in(d[k], 0, hi)
        if val is None:
            return u.inv(tid, err)
        parsed[k] = val
    is_lt = parsed["days"] > 365
    if side == "buy":
        return {
            "task_id": tid, "status": "valid", "action": side,
            "eth_disposal_gain_cents": parsed["eth_fmv"] - parsed["eth_basis"],
            "eth_acquisition_basis_cents": 0, "nft_gain_cents": 0,
            "nft_basis_after_cents": parsed["nft_basis"] + parsed["eth_fmv"] + parsed["gas"],
            "schedule_c_royalty_cents": 0, "collectible_28pct_flag": False, "long_term": is_lt,
        }
    return {
        "task_id": tid, "status": "valid", "action": side,
        "eth_disposal_gain_cents": 0, "eth_acquisition_basis_cents": parsed["eth_fmv"],
        "nft_gain_cents": parsed["eth_fmv"] - parsed["gas"] - parsed["nft_basis"],
        "nft_basis_after_cents": 0, "schedule_c_royalty_cents": parsed["royalty"],
        "collectible_28pct_flag": is_lt, "long_term": is_lt,
    }

def _c_fin_tax_crypto_revproc_2024_28(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req_k = ("w", "lot_w", "proc", "basis", "gas", "acq", "sold")
    lacking = [k for k in req_k if k not in d or d[k] is None]
    if lacking:
        return u.need(tid, lacking)
    wal = u.str_id(d["w"], 80)
    if wal is None:
        return u.inv(tid, "bad_wallet")
    lwal = u.str_id(d["lot_w"], 80)
    if lwal is None:
        return u.inv(tid, "bad_lot_wallet")
    if wal != lwal:
        return u.inv(tid, "cross_wallet_lot")
    proc_c = u.int_in(d["proc"], 0, 10**15)
    if proc_c is None:
        return u.inv(tid, "bad_proc")
    bas_c = u.int_in(d["basis"], 0, 10**15)
    if bas_c is None:
        return u.inv(tid, "bad_basis")
    gas_c = u.int_in(d["gas"], 0, 10**15)
    if gas_c is None:
        return u.inv(tid, "bad_gas")
    dt_acq = u.parse_date(d["acq"])
    if dt_acq is None:
        return u.inv(tid, "bad_acq")
    dt_sold = u.parse_date(d["sold"])
    if dt_sold is None:
        return u.inv(tid, "bad_sold")
    held = (dt_sold - dt_acq).days
    if held < 0:
        return u.inv(tid, "bad_dates")
    is_lt = held > 365
    net_proc = proc_c - gas_c
    return {
        "task_id": tid, "status": "valid", "wallet_id": wal, "lot_wallet_id": lwal,
        "term": "long" if is_lt else "short", "form_8949_part": "II" if is_lt else "I",
        "proceeds_cents": proc_c, "net_proceeds_cents": net_proc, "basis_cents": bas_c,
        "gain_cents": net_proc - bas_c, "holding_days": held,
    }

def _c_fin_tax_crypto_self_transfer_map(tid, d, u):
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
            if rows[i][0] == rows[j][0] and abs(rows[i][1] - rows[j][1]) <= 3600:
                diff = rows[i][2] - rows[j][2]
                if 0 <= diff <= rows[i][3] + rows[j][3]:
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

def _c_fin_tax_espp_qual_disqual_3922(tid, d, u):
    import calendar as _cal
    import datetime as _dt
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req_k = ("off_dt", "pur_dt", "sale_dt", "off_fmv", "pur_fmv", "price", "sale_px", "shares")
    lacking = [k for k in req_k if k not in d or d[k] is None]
    if lacking:
        return u.need(tid, lacking)
    dt_off = u.parse_date(d["off_dt"])
    if dt_off is None:
        return u.inv(tid, "bad_off_dt")
    dt_pur = u.parse_date(d["pur_dt"])
    if dt_pur is None:
        return u.inv(tid, "bad_pur_dt")
    dt_sale = u.parse_date(d["sale_dt"])
    if dt_sale is None:
        return u.inv(tid, "bad_sale_dt")
    if dt_pur < dt_off or dt_sale < dt_pur:
        return u.inv(tid, "bad_dates")
    nums = {}
    for k, lo, hi, err in (
        ("off_fmv", 0, 10**15, "bad_off_fmv"), ("pur_fmv", 0, 10**15, "bad_pur_fmv"),
        ("price", 0, 10**15, "bad_price"), ("sale_px", 0, 10**15, "bad_sale_px"),
        ("shares", 1, 10**12, "bad_shares"),
    ):
        val = u.int_in(d[k], lo, hi)
        if val is None:
            return u.inv(tid, err)
        nums[k] = val

    def add_yrs(dt_v, delta):
        y = dt_v.year + delta
        return _dt.date(y, dt_v.month, min(dt_v.day, _cal.monthrange(y, dt_v.month)[1]))

    is_qual = (dt_sale > add_yrs(dt_off, 2)) and (dt_sale > add_yrs(dt_pur, 1))
    if is_qual:
        ord_unit = max(0, min(nums["off_fmv"] - nums["price"], nums["sale_px"] - nums["price"]))
    else:
        ord_unit = max(0, nums["pur_fmv"] - nums["price"])
    ord_cents = ord_unit * nums["shares"]
    adj_basis = nums["price"] * nums["shares"] + ord_cents
    sale_proc = nums["sale_px"] * nums["shares"]
    return {
        "task_id": tid, "status": "valid",
        "classification": "qualifying" if is_qual else "disqualifying",
        "qualifying": is_qual, "holding_grant_days": (dt_sale - dt_off).days,
        "holding_purchase_days": (dt_sale - dt_pur).days,
        "ordinary_compensation_cents": ord_cents, "w2_income_cents": ord_cents,
        "form_8949_proceeds_cents": sale_proc, "form_8949_basis_cents": adj_basis,
        "capital_gain_cents": sale_proc - adj_basis,
    }

def _c_fin_tax_excess_ss_sched3_line11(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("tax_year", "wages_cents", "oasdi_withheld_cents")
    miss = []
    for f in req:
        if f not in d or d[f] is None:
            miss.append(f)
    if miss:
        return u.need(tid, miss)
    year = u.int_in(d["tax_year"], 2020, 2030)
    if year is None:
        return u.inv(tid, "bad_year")
    cap_map = {2024: 16860000, 2025: 17610000, 2026: 18450000}
    if year not in cap_map:
        return u.inv(tid, "unsupported_year")
    wl = d["wages_cents"]
    hl = d["oasdi_withheld_cents"]
    if type(wl) is not list or type(hl) is not list or len(wl) != len(hl) or len(wl) == 0:
        return u.inv(tid, "bad_arrays")
    sum_w = 0
    sum_h = 0
    for j in range(len(wl)):
        a = u.int_in(wl[j], 0, 10 ** 15)
        b = u.int_in(hl[j], 0, 10 ** 15)
        if a is None or b is None:
            return u.inv(tid, "bad_entry")
        sum_w = sum_w + a
        sum_h = sum_h + b
    base = cap_map[year]
    maxh = u.div_he(base * 62, 1000)
    ok = sum_w > base and sum_h > maxh
    cred = sum_h - maxh if ok else 0
    return {
        "task_id": tid,
        "status": "valid",
        "tax_year": year,
        "wage_base_cents": base,
        "max_oasdi_cents": maxh,
        "total_wages_cents": sum_w,
        "total_oasdi_withheld_cents": sum_h,
        "excess_oasdi_credit_cents": cred,
        "eligible": ok,
        "schedule": "Schedule 3 line 11",
    }

def _c_fin_tax_fbar_114_fatca_8938(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_input")
    req = ("filing_status", "living_abroad", "accounts")
    miss = [f for f in req if f not in d or d[f] is None]
    if len(miss) > 0:
        return u.need(tid, miss)
    status = d["filing_status"]
    if not isinstance(status, str) or status not in ("single", "mfj", "mfs", "hoh", "qss"):
        return u.inv(tid, "bad_filing_status")
    abroad = d["living_abroad"]
    if not isinstance(abroad, bool):
        return u.inv(tid, "bad_living_abroad")
    arr = d["accounts"]
    if type(arr) is not list or len(arr) == 0:
        return u.inv(tid, "bad_accounts")
    agg = 0
    for item in arr:
        if type(item) is not dict:
            return u.inv(tid, "bad_account")
        if "balance_cents" not in item or "rate_micros" not in item:
            return u.inv(tid, "bad_account_fields")
        b = u.int_in(item["balance_cents"], 0, 10 ** 15)
        r = u.int_in(item["rate_micros"], 1, 10 ** 12)
        if b is None or r is None:
            return u.inv(tid, "bad_account_value")
        agg = agg + u.div_he(b * 1000000, r)
    mfj_like = status == "mfj" or status == "qss"
    if abroad:
        threshold = 40000000 if mfj_like else 20000000
    else:
        threshold = 10000000 if mfj_like else 5000000
    return {
        "task_id": tid,
        "status": "valid",
        "aggregate_usd_cents": agg,
        "fbar_threshold_cents": 1000000,
        "fbar_required": agg > 1000000,
        "form_8938_threshold_cents": threshold,
        "form_8938_required": agg > threshold,
    }

def _c_fin_tax_inherited_ira_10yr_rule(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("beneficiary_class", "death_after_rbd", "life_expectancy_years", "balance_cents")
    miss = []
    for f in req:
        if f not in d or d[f] is None:
            miss.append(f)
    if miss:
        return u.need(tid, miss)
    cls = d["beneficiary_class"]
    allowed = ("spouse", "eligible_designated", "non_eligible_designated", "non_designated")
    if not isinstance(cls, str) or cls not in allowed:
        return u.inv(tid, "bad_beneficiary_class")
    post = d["death_after_rbd"]
    if not isinstance(post, bool):
        return u.inv(tid, "bad_death_after_rbd")
    yrs = u.int_in(d["life_expectancy_years"], 1, 120)
    bal = u.int_in(d["balance_cents"], 0, 10 ** 15)
    if yrs is None or bal is None:
        return u.inv(tid, "bad_numbers")
    floor = 0
    deadline = None
    elig = False
    if cls == "spouse":
        rule = "spouse_rollover_or_deferral"
        if post:
            floor = u.div_he(bal, yrs)
    elif cls == "eligible_designated":
        elig = True
        rule = "stretch_life_expectancy"
        floor = u.div_he(bal, yrs)
    elif cls == "non_eligible_designated":
        rule = "ten_year"
        deadline = 10
        if post:
            floor = u.div_he(bal, yrs)
    elif post:
        rule = "ghost_life_expectancy"
        floor = u.div_he(bal, yrs)
    else:
        rule = "five_year"
        deadline = 5
    return {
        "task_id": tid,
        "status": "valid",
        "beneficiary_class": cls,
        "death_after_rbd": post,
        "rule": rule,
        "eligible_designated_beneficiary": elig,
        "annual_rmd_floor_cents": floor,
        "zero_balance_deadline_years": deadline,
        "year10_zero_required": deadline == 10,
    }

def _c_fin_tax_irmaa_medicare_2yr_cliff(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("tax_year", "filing_status", "magi_cents")
    miss = [f for f in req if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    year = u.int_in(d["tax_year"], 2024, 2025)
    if year is None:
        return u.inv(tid, "bad_year")
    fs = d["filing_status"]
    if not isinstance(fs, str) or fs not in ("single", "mfj", "mfs"):
        return u.inv(tid, "bad_filing_status")
    magi = u.int_in(d["magi_cents"], 0, 10 ** 15)
    if magi is None:
        return u.inv(tid, "bad_magi")
    if year == 2024:
        st = (10300000, 12900000, 16100000, 19300000, 50000000)
        jt = (20600000, 25800000, 32200000, 38600000, 75000000)
        pb_arr = (0, 6990, 17470, 27950, 38430, 41930)
        pd_arr = (0, 1290, 3330, 5380, 7420, 8100)
    else:
        st = (10600000, 13300000, 16700000, 20000000, 50000000)
        jt = (21200000, 26600000, 33400000, 40000000, 75000000)
        pb_arr = (0, 7400, 18500, 29590, 40690, 44390)
        pd_arr = (0, 1370, 3530, 5700, 7860, 8580)
    thrs = jt if fs == "mfj" else st
    idx = 0
    while idx < 5 and magi > thrs[idx]:
        idx += 1
    pb = pb_arr[idx]
    pd = pd_arr[idx]
    buffer = thrs[idx] - magi if idx < 5 else None
    return {
        "task_id": tid,
        "status": "valid",
        "tax_year": year,
        "filing_status": fs,
        "magi_cents": magi,
        "tier": idx,
        "monthly_part_b_surcharge_cents": pb,
        "annual_part_b_surcharge_cents": pb * 12,
        "monthly_part_d_surcharge_cents": pd,
        "annual_part_d_surcharge_cents": pd * 12,
        "total_annual_surcharge_cents": (pb + pd) * 12,
        "next_cliff_buffer_cents": buffer,
    }

def _c_fin_tax_iso_amt_dual_basis_8949(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    if "lots" not in d or d["lots"] is None:
        return u.need(tid, ["lots"])
    lots = d["lots"]
    if type(lots) is not list or len(lots) == 0:
        return u.inv(tid, "bad_lots")
    rows = []
    srb = 0
    sab = 0
    srg = 0
    sag = 0
    sw2 = 0
    sadj = 0
    req = ("shares", "exercise_price_cents", "fmv_exercise_cents", "sale_price_cents", "sale_type")
    for item in lots:
        if type(item) is not dict:
            return u.inv(tid, "bad_lot")
        ok = True
        for k in req:
            if k not in item:
                ok = False
        if not ok:
            return u.inv(tid, "bad_lot_fields")
        shares = u.int_in(item["shares"], 1, 10 ** 7)
        ep = u.int_in(item["exercise_price_cents"], 0, 10 ** 12)
        fmv = u.int_in(item["fmv_exercise_cents"], 0, 10 ** 12)
        sale = u.int_in(item["sale_price_cents"], 0, 10 ** 12)
        kind = item["sale_type"]
        if shares is None or ep is None or fmv is None or sale is None:
            return u.inv(tid, "bad_lot_value")
        if not isinstance(kind, str) or kind not in ("qualifying", "disqualifying"):
            return u.inv(tid, "bad_sale_type")
        rb = shares * ep
        ab = shares * fmv
        spread = shares * (fmv - ep)
        if spread < 0:
            spread = 0
        proceeds = shares * sale
        ag = proceeds - ab
        if kind == "qualifying":
            w2 = 0
            adj = -spread
            b8949 = rb
        else:
            w2 = max(0, min(fmv - ep, sale - ep)) * shares
            adj = 0
            b8949 = rb + w2
        rg = proceeds - b8949
        rows.append({
            "regular_basis_cents": rb,
            "amt_basis_cents": ab,
            "regular_gain_cents": rg,
            "amt_gain_cents": ag,
            "w2_income_cents": w2,
            "form_6251_adjustment_cents": adj,
            "form_8949_basis_cents": b8949,
        })
        srb = srb + rb
        sab = sab + ab
        srg = srg + rg
        sag = sag + ag
        sw2 = sw2 + w2
        sadj = sadj + adj
    return {
        "task_id": tid,
        "status": "valid",
        "lots": rows,
        "total_regular_basis_cents": srb,
        "total_amt_basis_cents": sab,
        "total_regular_gain_cents": srg,
        "total_amt_gain_cents": sag,
        "total_w2_income_cents": sw2,
        "total_form_6251_adjustment_cents": sadj,
    }

VERIFIERS = {
    "fin-tax-8606-backdoor-pro-rata": _c_fin_tax_8606_backdoor_pro_rata,
    "fin-tax-8615-kiddie-tax-calc": _c_fin_tax_8615_kiddie_tax_calc,
    "fin-tax-8812-ctc-actc-phaseout": _c_fin_tax_8812_ctc_actc_phaseout,
    "fin-tax-8829-home-office-calc": _c_fin_tax_8829_home_office_calc,
    "fin-tax-8863-aotc-llc-no-dip": _c_fin_tax_8863_aotc_llc_no_dip,
    "fin-tax-8889-hsa-lastmonth-rule": _c_fin_tax_8889_hsa_lastmonth_rule,
    "fin-tax-8936-clean-vehicle-ev": _c_fin_tax_8936_clean_vehicle_ev,
    "fin-tax-8959-addl-medicare-09": _c_fin_tax_8959_addl_medicare_09,
    "fin-tax-8960-niit-3-8pct-calc": _c_fin_tax_8960_niit_3_8pct_calc,
    "fin-tax-crypto-airdrop-hardfork": _c_fin_tax_crypto_airdrop_hardfork,
    "fin-tax-crypto-defi-lp-swap": _c_fin_tax_crypto_defi_lp_swap,
    "fin-tax-crypto-nft-collectible": _c_fin_tax_crypto_nft_collectible,
    "fin-tax-crypto-revproc-2024-28": _c_fin_tax_crypto_revproc_2024_28,
    "fin-tax-crypto-self-transfer-map": _c_fin_tax_crypto_self_transfer_map,
    "fin-tax-espp-qual-disqual-3922": _c_fin_tax_espp_qual_disqual_3922,
    "fin-tax-excess-ss-sched3-line11": _c_fin_tax_excess_ss_sched3_line11,
    "fin-tax-fbar-114-fatca-8938": _c_fin_tax_fbar_114_fatca_8938,
    "fin-tax-inherited-ira-10yr-rule": _c_fin_tax_inherited_ira_10yr_rule,
    "fin-tax-irmaa-medicare-2yr-cliff": _c_fin_tax_irmaa_medicare_2yr_cliff,
    "fin-tax-iso-amt-dual-basis-8949": _c_fin_tax_iso_amt_dual_basis_8949,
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
