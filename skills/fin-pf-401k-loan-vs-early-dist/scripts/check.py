#!/usr/bin/env python3
"""Clean-room independent verifier for fin-pf-401k-loan-vs-early-dist."""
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
  "fin-pf-401k-loan-vs-early-dist": "fin-pf-401k-loan-vs-early-dist",
  "fin-pf-401k-mega-backdoor-room": "fin-pf-401k-mega-backdoor-room",
  "fin-pf-50-30-20-budget-diagnose": "fin-pf-50-30-20-budget-diagnose",
  "fin-pf-529-to-roth-35k-rollover": "fin-pf-529-to-roth-35k-rollover",
  "fin-pf-aca-slcsp-ptc-subsidy-opt": "fin-pf-aca-slcsp-ptc-subsidy-opt",
  "fin-pf-auto-deductible-breakeven": "fin-pf-auto-deductible-breakeven",
  "fin-pf-auto-loan-early-payoff-gap": "fin-pf-auto-loan-early-payoff-gap",
  "fin-pf-azeo-credit-util-plan": "fin-pf-azeo-credit-util-plan",
  "fin-pf-beneficiary-pod-tod-audit": "fin-pf-beneficiary-pod-tod-audit",
  "fin-pf-biweekly-26-paycheck-plan": "fin-pf-biweekly-26-paycheck-plan",
  "fin-pf-fafsa-sai-asset-strategy": "fin-pf-fafsa-sai-asset-strategy",
  "fin-pf-fire-swr-guardrails-sim": "fin-pf-fire-swr-guardrails-sim",
  "fin-pf-fsa-use-it-lose-it-plan": "fin-pf-fsa-use-it-lose-it-plan",
  "fin-pf-heloc-vs-cashout-blended": "fin-pf-heloc-vs-cashout-blended",
  "fin-pf-house-hack-duplex-net-cost": "fin-pf-house-hack-duplex-net-cost",
  "fin-pf-hsa-lpfsa-dcfsa-coord": "fin-pf-hsa-lpfsa-dcfsa-coord",
  "fin-pf-hysa-vs-tbill-state-tax": "fin-pf-hysa-vs-tbill-state-tax",
  "fin-pf-margin-call-drawdown-calc": "fin-pf-margin-call-drawdown-calc",
  "fin-pf-mortgage-biweekly-extra": "fin-pf-mortgage-biweekly-extra",
  "fin-pf-mortgage-dti-28-36-43": "fin-pf-mortgage-dti-28-36-43"
}
REQ_FIELDS = {
  "fin-pf-401k-loan-vs-early-dist": [
    "amt",
    "tax_bps",
    "loan_bps",
    "months",
    "mkt_bps"
  ],
  "fin-pf-401k-mega-backdoor-room": [
    "limit",
    "deferral",
    "match",
    "ps",
    "catchup"
  ],
  "fin-pf-50-30-20-budget-diagnose": [
    "net",
    "needs",
    "wants",
    "save"
  ],
  "fin-pf-529-to-roth-35k-rollover": [
    "open_date",
    "as_of",
    "balance",
    "recent",
    "used",
    "ira_cap"
  ],
  "fin-pf-aca-slcsp-ptc-subsidy-opt": [
    "size",
    "fpl",
    "magi",
    "slcsp",
    "deferral"
  ],
  "fin-pf-auto-deductible-breakeven": [
    "account_id",
    "deductible_current_cents",
    "deductible_new_cents",
    "annual_savings_cents"
  ],
  "fin-pf-auto-loan-early-payoff-gap": [
    "account_id",
    "start_date",
    "end_date",
    "principal_cents",
    "rate_bps",
    "payment_cents",
    "extra_principal_cents"
  ],
  "fin-pf-azeo-credit-util-plan": [
    "account_id",
    "balance_cents",
    "limit_cents"
  ],
  "fin-pf-beneficiary-pod-tod-audit": [
    "account_id",
    "balance_cents",
    "primary_pct",
    "contingent_pct",
    "pod_tod"
  ],
  "fin-pf-biweekly-26-paycheck-plan": [
    "account_id",
    "first_pay_date",
    "net_paycheck_cents",
    "monthly_bills_cents"
  ],
  "fin-pf-fafsa-sai-asset-strategy": [
    "age",
    "agi",
    "cash",
    "brokerage",
    "k529",
    "student",
    "retire"
  ],
  "fin-pf-fire-swr-guardrails-sim": [
    "balance",
    "spend",
    "infl",
    "rets",
    "mode"
  ],
  "fin-pf-fsa-use-it-lose-it-plan": [
    "plan",
    "balance_cents"
  ],
  "fin-pf-heloc-vs-cashout-blended": [
    "first_balance",
    "first_rate_bp",
    "cash",
    "heloc_rate_bp",
    "refi_rate_bp"
  ],
  "fin-pf-house-hack-duplex-net-cost": [
    "piti",
    "rent",
    "opex",
    "dep",
    "comp",
    "pct",
    "tax"
  ],
  "fin-pf-hsa-lpfsa-dcfsa-coord": [
    "hdhp",
    "med",
    "dent",
    "care",
    "hsa_lim",
    "lpf_lim",
    "dcf_lim"
  ],
  "fin-pf-hysa-vs-tbill-state-tax": [
    "hysa",
    "tbill",
    "fed",
    "state",
    "kind"
  ],
  "fin-pf-margin-call-drawdown-calc": [
    "mv",
    "loan",
    "maint",
    "drag"
  ],
  "fin-pf-mortgage-biweekly-extra": [
    "prin",
    "rate",
    "months",
    "extra",
    "mode"
  ],
  "fin-pf-mortgage-dti-28-36-43": [
    "income",
    "debts",
    "piti",
    "down",
    "rate",
    "months",
    "back"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-pf-401k-loan-vs-early-dist": [
    "amt",
    "loan_bps",
    "mkt_bps",
    "months",
    "tax_bps"
  ],
  "fin-pf-401k-mega-backdoor-room": [
    "catchup",
    "deferral",
    "limit",
    "match",
    "ps"
  ],
  "fin-pf-50-30-20-budget-diagnose": [
    "needs",
    "net",
    "save",
    "wants"
  ],
  "fin-pf-529-to-roth-35k-rollover": [
    "as_of",
    "balance",
    "ira_cap",
    "open_date",
    "recent",
    "used"
  ],
  "fin-pf-aca-slcsp-ptc-subsidy-opt": [
    "deferral",
    "fpl",
    "magi",
    "size",
    "slcsp"
  ],
  "fin-pf-auto-deductible-breakeven": [
    "account_id",
    "annual_savings_cents",
    "deductible_current_cents",
    "deductible_new_cents"
  ],
  "fin-pf-auto-loan-early-payoff-gap": [
    "account_id",
    "end_date",
    "extra_principal_cents",
    "payment_cents",
    "principal_cents",
    "rate_bps",
    "start_date"
  ],
  "fin-pf-azeo-credit-util-plan": [
    "account_id",
    "balance_cents",
    "limit_cents"
  ],
  "fin-pf-beneficiary-pod-tod-audit": [
    "account_id",
    "balance_cents",
    "contingent_pct",
    "pod_tod",
    "primary_pct"
  ],
  "fin-pf-biweekly-26-paycheck-plan": [
    "account_id",
    "first_pay_date",
    "monthly_bills_cents",
    "net_paycheck_cents"
  ],
  "fin-pf-fafsa-sai-asset-strategy": [
    "age",
    "agi",
    "brokerage",
    "cash",
    "k529",
    "retire",
    "student"
  ],
  "fin-pf-fire-swr-guardrails-sim": [
    "balance",
    "infl",
    "mode",
    "rets",
    "spend"
  ],
  "fin-pf-fsa-use-it-lose-it-plan": [
    "balance_cents",
    "plan"
  ],
  "fin-pf-heloc-vs-cashout-blended": [
    "cash",
    "first_balance",
    "first_rate_bp",
    "heloc_rate_bp",
    "refi_rate_bp"
  ],
  "fin-pf-house-hack-duplex-net-cost": [
    "comp",
    "dep",
    "opex",
    "pct",
    "piti",
    "rent",
    "tax"
  ],
  "fin-pf-hsa-lpfsa-dcfsa-coord": [
    "care",
    "dcf_lim",
    "dent",
    "hdhp",
    "hsa_lim",
    "lpf_lim",
    "med"
  ],
  "fin-pf-hysa-vs-tbill-state-tax": [
    "fed",
    "hysa",
    "kind",
    "state",
    "tbill"
  ],
  "fin-pf-margin-call-drawdown-calc": [
    "drag",
    "loan",
    "maint",
    "mv"
  ],
  "fin-pf-mortgage-biweekly-extra": [
    "extra",
    "mode",
    "months",
    "prin",
    "rate"
  ],
  "fin-pf-mortgage-dti-28-36-43": [
    "back",
    "debts",
    "down",
    "income",
    "months",
    "piti",
    "rate"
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
    def fn_check_401k_loan(tid, d, u):
        req = ("amt", "tax_bps", "loan_bps", "months", "mkt_bps")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        vals = []
        for k, lo, hi in (("amt", 1, 10000000), ("tax_bps", 0, 6000), ("loan_bps", 0, 3000),
                          ("months", 1, 120), ("mkt_bps", 0, 2000)):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "BAD_" + k.upper())
            vals.append(z)
        a, tax, lr, m, mk = vals
        interest = u.div_he(a * lr * m, 120000)
        lost = u.div_he(a * mk * m, 120000)
        dtax = u.div_he(interest * tax, 10000)
        ll = lost + dtax
        el = u.div_he(a * (1000 + tax), 10000)
        adv = el - ll
        verdict = 1 if adv > 0 else (-1 if adv < 0 else 0)
        return {"task_id": tid, "status": "valid", "interest": interest, "loan_loss": ll,
                "early_loss": el, "net_advantage": adv, "verdict": verdict}

    def fn_check_401k_mega(tid, d, u):
        req = ("limit", "deferral", "match", "ps", "catchup")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        out = {}
        for k, lo, hi in (("limit", 1, 100000), ("deferral", 0, 100000), ("match", 0, 100000),
                          ("ps", 0, 100000), ("catchup", 0, 20000)):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "BAD_" + k.upper())
            out[k] = z
        usage = out["deferral"] + out["match"] + out["ps"]
        room = max(0, out["limit"] - usage)
        excess = max(0, usage - out["limit"])
        return {"task_id": tid, "status": "valid", "usage": usage, "room": room,
                "excess": excess, "total": usage + out["catchup"]}

    def fn_check_budget(tid, d, u):
        req = ("net", "needs", "wants", "save")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        vals = []
        for k, lo, hi in (("net", 1, 1000000000), ("needs", 0, 1000000000),
                          ("wants", 0, 1000000000), ("save", 0, 1000000000)):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "BAD_" + k.upper())
            vals.append(z)
        net, needs, wants, save = vals
        if needs + wants + save != net:
            return u.inv(tid, "SUM_MISMATCH")
        nb = u.div_he(needs * 10000, net)
        wb = u.div_he(wants * 10000, net)
        sb = u.div_he(save * 10000, net)
        return {"task_id": tid, "status": "valid", "needs_bps": nb, "wants_bps": wb,
                "save_bps": sb, "dev_needs_bps": nb - 5000, "dev_wants_bps": wb - 3000,
                "dev_save_bps": sb - 2000}

    def fn_check_529(tid, d, u):
        req = ("open_date", "as_of", "balance", "recent", "used", "ira_cap")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        o = u.parse_date(d["open_date"])
        if o is None:
            return u.inv(tid, "BAD_OPEN_DATE")
        a = u.parse_date(d["as_of"])
        if a is None:
            return u.inv(tid, "BAD_AS_OF")
        if a < o:
            return u.inv(tid, "DATE_ORDER")
        vals = []
        for k, lo, hi in (("balance", 0, 10000000), ("recent", 0, 10000000),
                          ("used", 0, 35000), ("ira_cap", 1, 20000)):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "BAD_" + k.upper())
            vals.append(z)
        bal, recent, used, cap = vals
        ty = o.year + 15
        try:
            target = o.replace(year=ty)
        except ValueError:
            target = o.replace(year=ty, day=28)
        age_ok = 1 if a >= target else 0
        elig = max(0, bal - recent)
        rem = max(0, 35000 - used)
        roll = min(elig, rem) if age_ok else 0
        years = (roll + cap - 1) // cap if roll > 0 else 0
        return {"task_id": tid, "status": "valid", "age_ok": age_ok, "eligible_balance": elig,
                "remaining_cap": rem, "rollover_now": roll, "years_needed": years}

    def fn_check_aca(tid, d, u):
        req = ("size", "fpl", "magi", "slcsp", "deferral")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        vals = []
        for k, lo, hi in (("size", 1, 20), ("fpl", 1000, 200000), ("magi", 0, 10000000),
                          ("slcsp", 0, 1000000), ("deferral", 0, 200000)):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "BAD_" + k.upper())
            vals.append(z)
        def pct(x):
            if x <= 10000:
                return 200
            if x <= 15000:
                return 200 + u.div_he((x - 10000) * 200, 5000)
            if x <= 20000:
                return 400 + u.div_he((x - 15000) * 200, 5000)
            if x <= 30000:
                return 600 + u.div_he((x - 20000) * 250, 10000)
            return 850
        size, fpl, magi, slcsp, df = vals
        fb = u.div_he(magi * 10000, fpl)
        cbp = pct(fb)
        exp = u.div_he(magi * cbp, 10000)
        ptc = max(0, slcsp - exp) if fb <= 40000 else 0
        m2 = max(0, magi - df)
        fb2 = u.div_he(m2 * 10000, fpl)
        exp2 = u.div_he(m2 * pct(fb2), 10000)
        ptc2 = max(0, slcsp - exp2) if fb2 <= 40000 else 0
        gain = max(0, ptc2 - ptc)
        per = u.div_he(gain * 1000, df) if df > 0 else 0
        cliff = 1 if (fb > 40000 and fb2 <= 40000) else 0
        return {"task_id": tid, "status": "valid", "fpl_bps": fb, "contribution_bps": cbp,
                "expected_contribution": exp, "ptc": ptc, "ptc_after": ptc2,
                "ptc_gain": gain, "gain_per_1000": per, "cliff_crossed": cliff}

    CHECK_FNS = {
        "fin-pf-401k-loan-vs-early-dist": fn_check_401k_loan,
        "fin-pf-401k-mega-backdoor-room": fn_check_401k_mega,
        "fin-pf-50-30-20-budget-diagnose": fn_check_budget,
        "fin-pf-529-to-roth-35k-rollover": fn_check_529,
        "fin-pf-aca-slcsp-ptc-subsidy-opt": fn_check_aca,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_deductible(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("account_id", "deductible_current_cents", "deductible_new_cents", "annual_savings_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d.get("account_id"))
        cur = u.int_in(d.get("deductible_current_cents"), 0, 10**12)
        new = u.int_in(d.get("deductible_new_cents"), 0, 10**12)
        sav = u.int_in(d.get("annual_savings_cents"), 1, 10**12)
        if aid is None or cur is None or new is None or sav is None:
            return u.inv(tid, "invalid_input")
        if new <= cur:
            return u.inv(tid, "invalid_input")
        delta = new - cur
        yrs_x10000 = u.div_he(delta * 10000, sav)
        return {"task_id": tid, "status": "valid", "account_id": aid, "deductible_delta_cents": delta,
                "annual_savings_cents": sav, "breakeven_years_x10000": yrs_x10000}

    def fn_check_loan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("account_id", "start_date", "end_date", "principal_cents", "rate_bps", "payment_cents", "extra_principal_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d.get("account_id"))
        sd = u.parse_date(d.get("start_date"))
        ed = u.parse_date(d.get("end_date"))
        prin = u.int_in(d.get("principal_cents"), 1, 10**12)
        rate = u.int_in(d.get("rate_bps"), 0, 10000)
        pay = u.int_in(d.get("payment_cents"), 0, 10**12)
        extra = u.int_in(d.get("extra_principal_cents"), 0, 10**12)
        if aid is None or sd is None or ed is None or prin is None or rate is None or pay is None or extra is None:
            return u.inv(tid, "invalid_input")
        days = (ed - sd).days
        if days <= 0 or days > 3660:
            return u.inv(tid, "invalid_input")
        interest = u.div_he(prin * rate * days, 3650000)
        saved = u.div_he(extra * rate * days, 3650000)
        total = prin + interest
        if pay + extra > total:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "account_id": aid, "days": days,
                "interest_accrued_cents": interest, "interest_saved_cents": saved, "payoff_balance_cents": total - pay - extra}

    def fn_check_azeo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("account_id", "balance_cents", "limit_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d.get("account_id"))
        bal = u.int_in(d.get("balance_cents"), 0, 10**12)
        lim = u.int_in(d.get("limit_cents"), 1, 10**12)
        if aid is None or bal is None or lim is None:
            return u.inv(tid, "invalid_input")
        target = u.div_he(lim * 500, 10000)
        pay = bal - target if bal > target else 0
        remain = bal - pay
        util_bps = u.div_he(remain * 10000, lim)
        return {"task_id": tid, "status": "valid", "account_id": aid, "target_balance_cents": target,
                "preclose_payment_cents": pay, "remaining_balance_cents": remain, "utilization_after_bps": util_bps}

    def fn_check_beneficiary(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("account_id", "balance_cents", "primary_pct", "contingent_pct", "pod_tod")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d.get("account_id"))
        bal = u.int_in(d.get("balance_cents"), 0, 10**12)
        pp = u.int_in(d.get("primary_pct"), 0, 100)
        cp = u.int_in(d.get("contingent_pct"), 0, 100)
        pt = u.int_in(d.get("pod_tod"), 0, 1)
        if aid is None or bal is None or pp is None or cp is None or pt is None:
            return u.inv(tid, "invalid_input")
        total = pp + cp
        probate = bal if (pt == 0 and pp == 0) else 0
        return {"task_id": tid, "status": "valid", "account_id": aid, "beneficiary_sum_pct": total,
                "beneficiary_ok": total == 100, "probate_exposure_cents": probate}

    def fn_check_biweekly(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("account_id", "first_pay_date", "net_paycheck_cents", "monthly_bills_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        from datetime import timedelta
        aid = u.str_id(d.get("account_id"))
        fd = u.parse_date(d.get("first_pay_date"))
        net = u.int_in(d.get("net_paycheck_cents"), 0, 10**12)
        bills = u.int_in(d.get("monthly_bills_cents"), 0, 10**12)
        if aid is None or fd is None or net is None or bills is None:
            return u.inv(tid, "invalid_input")
        counts = {}
        for i in range(26):
            dd = fd + timedelta(days=14 * i)
            key = (dd.year, dd.month)
            counts[key] = counts.get(key, 0) + 1
        triple = 0
        extra = 0
        for c in counts.values():
            if c >= 3:
                triple += 1
            if c > 2:
                extra += c - 2
        gap = bills - 2 * net
        buf = gap if gap > 0 else 0
        return {"task_id": tid, "status": "valid", "account_id": aid, "months_spanned": len(counts),
                "triple_paycheck_months": triple, "extra_paychecks": extra, "extra_paychecks_cents": extra * net,
                "smoothing_buffer_cents": buf, "annual_surplus_cents": 26 * net - 12 * bills}

    CHECK_FNS = {
        "fin-pf-auto-deductible-breakeven": fn_check_deductible,
        "fin-pf-auto-loan-early-payoff-gap": fn_check_loan,
        "fin-pf-azeo-credit-util-plan": fn_check_azeo,
        "fin-pf-beneficiary-pod-tod-audit": fn_check_beneficiary,
        "fin-pf-biweekly-26-paycheck-plan": fn_check_biweekly,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_fafsa(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("age", "agi", "cash", "brokerage", "k529", "student", "retire")
        for k in d:
            if k not in keys: return u.inv(tid, "unknown_field")
        miss = [k for k in keys if k not in d]
        if miss: return u.need(tid, miss)
        age = u.int_in(d["age"], 18, 100)
        agi = u.int_in(d["agi"], 0, 1000000000)
        cash = u.int_in(d["cash"], 0, 1000000000)
        brok = u.int_in(d["brokerage"], 0, 1000000000)
        k529 = u.int_in(d["k529"], 0, 1000000000)
        stu = u.int_in(d["student"], 0, 1000000000)
        ret = u.int_in(d["retire"], 0, 1000000000)
        if None in (age, agi, cash, brok, k529, stu, ret): return u.inv(tid, "bad_value")
        allowance = min(40000, max(0, (age - 40) * 1000))
        parent_assets = cash + brok + k529
        parent_net = max(0, parent_assets - allowance)
        parent_sai = u.div_he(parent_net * 564, 10000)
        student_sai = u.div_he(stu * 2000, 10000)
        return {"task_id": tid, "status": "valid", "age": age, "agi": agi, "parent_assets": parent_assets, "allowance": allowance, "parent_net_assets": parent_net, "parent_sai": parent_sai, "student_sai": student_sai, "total_sai": parent_sai + student_sai, "retirement_excluded": ret}

    def fn_check_fire(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("balance", "spend", "infl", "rets", "mode")
        for k in d:
            if k not in keys: return u.inv(tid, "unknown_field")
        miss = [k for k in keys if k not in d]
        if miss: return u.need(tid, miss)
        bal = u.int_in(d["balance"], 1, 1000000000000)
        spd0 = u.int_in(d["spend"], 1, 1000000000)
        infl = u.int_in(d["infl"], 0, 2000)
        mode = u.str_id(d["mode"], 20)
        raw = d["rets"]
        if bal is None or spd0 is None or infl is None or mode not in ("fixed", "guardrails"): return u.inv(tid, "bad_value")
        if type(raw) is not str: return u.inv(tid, "bad_value")
        pieces = raw.split(",")
        if len(pieces) < 30 or len(pieces) > 50: return u.inv(tid, "bad_value")
        path = []
        for piece in pieces:
            if not piece or len(piece) > 4: return u.inv(tid, "bad_value")
            neg = piece[0] == "-"
            body = piece[1:] if neg else piece
            if not body or not body.isascii() or not body.isdigit(): return u.inv(tid, "bad_value")
            n = int(body)
            if neg: n = -n
            if n < -50 or n > 50: return u.inv(tid, "bad_value")
            path.append(n)
        wr0 = u.div_he(spd0 * 10000, bal)
        upper = u.div_he(wr0 * 120, 100)
        lower = u.div_he(wr0 * 80, 100)
        balance_now = bal
        spend_now = spd0
        failed = False
        fail_year = 0
        for idx in range(len(path)):
            if balance_now <= 0:
                failed = True
                fail_year = idx + 1
                balance_now = 0
                break
            if idx > 0:
                spend_now = u.div_he(spend_now * (10000 + infl), 10000)
            if mode == "guardrails":
                rate = u.div_he(spend_now * 10000, balance_now)
                if rate > upper:
                    spend_now = u.div_he(spend_now * 9000, 10000)
                elif rate < lower:
                    spend_now = u.div_he(spend_now * 11000, 10000)
            balance_now = balance_now - spend_now
            if balance_now < 0:
                failed = True
                fail_year = idx + 1
                balance_now = 0
                break
            balance_now = u.div_he(balance_now * (10000 + path[idx] * 100), 10000)
        return {"task_id": tid, "status": "valid", "mode": mode, "years": len(path), "terminal_balance": balance_now, "failed": failed, "fail_year": fail_year, "final_spend": spend_now}

    def fn_check_fsa(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("plan", "balance_cents")
        for k in d:
            if k not in keys: return u.inv(tid, "unknown_field")
        miss = [k for k in keys if k not in d]
        if miss: return u.need(tid, miss)
        plan = u.str_id(d["plan"], 20)
        bal = u.int_in(d["balance_cents"], 0, 1000000000000)
        if bal is None or plan not in ("carryover", "grace"): return u.inv(tid, "bad_value")
        carry = min(bal, 64000) if plan == "carryover" else 0
        forfeit = bal - carry
        month, day = (12, 31) if plan == "carryover" else (3, 15)
        return {"task_id": tid, "status": "valid", "balance_cents": bal, "carryover_cents": carry, "forfeit_cents": forfeit, "deadline_month": month, "deadline_day": day}

    def fn_check_heloc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("first_balance", "first_rate_bp", "cash", "heloc_rate_bp", "refi_rate_bp")
        for k in d:
            if k not in keys: return u.inv(tid, "unknown_field")
        miss = [k for k in keys if k not in d]
        if miss: return u.need(tid, miss)
        b1 = u.int_in(d["first_balance"], 0, 1000000000000)
        r1 = u.int_in(d["first_rate_bp"], 0, 3000)
        cash = u.int_in(d["cash"], 0, 1000000000000)
        rh = u.int_in(d["heloc_rate_bp"], 0, 3000)
        rr = u.int_in(d["refi_rate_bp"], 0, 3000)
        if None in (b1, r1, cash, rh, rr): return u.inv(tid, "bad_value")
        total = b1 + cash
        if total == 0: return u.inv(tid, "bad_value")
        weighted = b1 * r1 + cash * rh
        blended = u.div_he(weighted, total)
        keep = u.div_he(b1 * r1, 10000) + u.div_he(cash * rh, 10000)
        refi = u.div_he(total * rr, 10000)
        savings = refi - keep
        return {"task_id": tid, "status": "valid", "total_balance": total, "blended_rate_bp": blended, "keep_annual_interest": keep, "refi_annual_interest": refi, "annual_savings": savings, "keep_cheaper": savings > 0}

    def fn_check_duplex(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("piti", "rent", "opex", "dep", "comp", "pct", "tax")
        for k in d:
            if k not in keys: return u.inv(tid, "unknown_field")
        miss = [k for k in keys if k not in d]
        if miss: return u.need(tid, miss)
        piti = u.int_in(d["piti"], 0, 1000000000)
        rent = u.int_in(d["rent"], 0, 1000000000)
        opex = u.int_in(d["opex"], 0, 1000000000)
        dep = u.int_in(d["dep"], 0, 1000000000)
        comp = u.int_in(d["comp"], 0, 1000000000)
        pct = u.int_in(d["pct"], 0, 100)
        tax = u.int_in(d["tax"], 0, 10000)
        if None in (piti, rent, opex, dep, comp, pct, tax): return u.inv(tid, "bad_value")
        before = piti + opex - rent
        deduction = u.div_he(opex * 12 * pct, 100) + u.div_he(dep * pct, 100)
        monthly_tax = u.div_he(deduction * tax, 120000)
        net_cost = before - monthly_tax
        vs_rent = comp - net_cost
        return {"task_id": tid, "status": "valid", "net_before_tax_month": before, "annual_deduction": deduction, "monthly_tax_saving": monthly_tax, "net_cost_month": net_cost, "vs_rent_month": vs_rent, "cheaper_than_rent": vs_rent > 0}

    CHECK_FNS = {
        "fin-pf-fafsa-sai-asset-strategy": fn_check_fafsa,
        "fin-pf-fire-swr-guardrails-sim": fn_check_fire,
        "fin-pf-fsa-use-it-lose-it-plan": fn_check_fsa,
        "fin-pf-heloc-vs-cashout-blended": fn_check_heloc,
        "fin-pf-house-hack-duplex-net-cost": fn_check_duplex,
    }

    RET_DEV = "6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6"

    RET_HO = "5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5"
    return CHECK_FNS


def _init_b3():
    def fn_check_hsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("hdhp", "med", "dent", "care", "hsa_lim", "lpf_lim", "dcf_lim")
        missing = sorted([k for k in keys if (k not in d) or (d[k] is None)])
        if missing:
            return u.need(tid, missing)
        hdhp = u.str_id(d["hdhp"], 40)
        if hdhp != "eligible" and hdhp != "not_eligible":
            return u.inv(tid, "bad_hdhp")
        med = u.int_in(d["med"], 0, 10**14)
        dent = u.int_in(d["dent"], 0, 10**14)
        care = u.int_in(d["care"], 0, 10**14)
        hsa_lim = u.int_in(d["hsa_lim"], 1, 10**14)
        lpf_lim = u.int_in(d["lpf_lim"], 1, 10**14)
        dcf_lim = u.int_in(d["dcf_lim"], 1, 10**14)
        if med is None or dent is None or care is None or hsa_lim is None or lpf_lim is None or dcf_lim is None:
            return u.inv(tid, "bad_amount")
        hsa_amt = 0 if hdhp == "not_eligible" else min(med, hsa_lim)
        lpf_amt = dent if dent <= lpf_lim else lpf_lim
        dcf_amt = care if care <= dcf_lim else dcf_lim
        reimb = hsa_amt + lpf_amt + dcf_amt
        return {
            "task_id": tid,
            "status": "valid",
            "hsa_cents": hsa_amt,
            "lpfsa_cents": lpf_amt,
            "dcfsa_cents": dcf_amt,
            "total_reimbursed_cents": reimb,
            "unreimbursed_cents": med + dent + care - reimb,
        }

    def fn_check_yield(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("hysa", "tbill", "fed", "state", "kind")
        missing = sorted([k for k in keys if (k not in d) or (d[k] is None)])
        if missing:
            return u.need(tid, missing)
        hysa = u.int_in(d["hysa"], 0, 10000)
        tbill = u.int_in(d["tbill"], 0, 10000)
        fed = u.int_in(d["fed"], 0, 10000)
        state = u.int_in(d["state"], 0, 10000)
        kind = u.str_id(d["kind"], 40)
        if hysa is None or tbill is None or fed is None or state is None:
            return u.inv(tid, "bad_rate")
        if kind != "tbill" and kind != "muni":
            return u.inv(tid, "bad_kind")
        if fed + state > 10000:
            return u.inv(tid, "rates_exceed_100pct")
        after_hysa = u.div_he(hysa * (10000 - fed - state), 10000)
        exempt_bp = fed if kind == "tbill" else state
        after_inst = u.div_he(tbill * (10000 - exempt_bp), 10000)
        diff = after_inst - after_hysa
        winner = "instrument" if diff > 0 else ("hysa" if diff < 0 else "tie")
        return {
            "task_id": tid,
            "status": "valid",
            "after_tax_hysa_bp": after_hysa,
            "after_tax_instrument_bp": after_inst,
            "spread_bp": diff,
            "winner": winner,
        }

    def fn_check_margin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("mv", "loan", "maint", "drag")
        missing = sorted([k for k in keys if (k not in d) or (d[k] is None)])
        if missing:
            return u.need(tid, missing)
        mv = u.int_in(d["mv"], 1, 10**14)
        loan = u.int_in(d["loan"], 0, 10**14)
        maint = u.int_in(d["maint"], 1, 9999)
        drag = u.int_in(d["drag"], 0, 10**14)
        if mv is None or loan is None or maint is None or drag is None:
            return u.inv(tid, "bad_number")
        eff = loan + drag
        trigger = u.div_he(eff * 10000, 10000 - maint)
        already = trigger >= mv
        decline = 0 if already else u.div_he((mv - trigger) * 10000, mv)
        return {
            "task_id": tid,
            "status": "valid",
            "effective_loan_cents": eff,
            "call_price_cents": trigger,
            "trigger_decline_bp": decline,
            "already_in_call": already,
        }

    def fn_check_mort(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("prin", "rate", "months", "extra", "mode")
        missing = sorted([k for k in keys if (k not in d) or (d[k] is None)])
        if missing:
            return u.need(tid, missing)
        prin = u.int_in(d["prin"], 1, 10**14)
        rate = u.int_in(d["rate"], 0, 10000)
        months = u.int_in(d["months"], 1, 600)
        extra = u.int_in(d["extra"], 0, 10**14)
        mode = u.str_id(d["mode"], 40)
        if prin is None or rate is None or months is None or extra is None:
            return u.inv(tid, "bad_number")
        if mode != "monthly" and mode != "biweekly":
            return u.inv(tid, "bad_mode")

        def fits(principal, payment, term):
            bal = principal
            for _ in range(term):
                if bal <= 0:
                    return True
                intr = u.div_he(bal * rate, 120000)
                if payment <= intr:
                    return False
                bal = bal + intr - payment
            return bal <= 0

        low, high = 0, prin * 2 + 2
        while low < high:
            guess = (low + high) // 2
            if fits(prin, guess, months):
                high = guess
            else:
                low = guess + 1
        base_payment = low
        if mode == "biweekly":
            add_on = extra + u.div_he(base_payment, 12)
        else:
            add_on = extra

        def run(payment):
            bal = prin
            interest_sum = 0
            n = 0
            while bal > 0 and n < 2000:
                n += 1
                intr = u.div_he(bal * rate, 120000)
                interest_sum += intr
                if payment <= intr:
                    break
                pay = payment if payment <= bal + intr else bal + intr
                bal = bal + intr - pay
            return n, interest_sum

        bm, bi = run(base_payment)
        am, ai = run(base_payment + add_on)
        return {
            "task_id": tid,
            "status": "valid",
            "base_payment_cents": base_payment,
            "extra_monthly_cents": add_on,
            "baseline_months": bm,
            "accelerated_months": am,
            "months_saved": bm - am,
            "baseline_interest_cents": bi,
            "accelerated_interest_cents": ai,
            "interest_saved_cents": bi - ai,
        }

    def fn_check_dti(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("income", "debts", "piti", "down", "rate", "months", "back")
        missing = sorted([k for k in keys if (k not in d) or (d[k] is None)])
        if missing:
            return u.need(tid, missing)
        income = u.int_in(d["income"], 1, 10**14)
        debts = u.int_in(d["debts"], 0, 10**14)
        piti = u.int_in(d["piti"], 0, 10**14)
        down = u.int_in(d["down"], 0, 10**14)
        rate = u.int_in(d["rate"], 0, 10000)
        months = u.int_in(d["months"], 1, 600)
        back = u.str_id(d["back"], 40)
        if income is None or debts is None or piti is None or down is None or rate is None or months is None:
            return u.inv(tid, "bad_number")
        if back != "36" and back != "43":
            return u.inv(tid, "bad_back")
        limit_bp = 3600 if back == "36" else 4300
        front_bp = u.div_he(piti * 10000, income)
        back_bp = u.div_he((piti + debts) * 10000, income)
        ok = (piti * 10000 <= income * 2800) and ((piti + debts) * 10000 <= income * limit_bp)
        front_cap = (income * 2800) // 10000
        back_cap = (income * limit_bp) // 10000 - debts
        if back_cap < 0:
            back_cap = 0
        best_piti = min(front_cap, back_cap)

        def can_amortize(principal, payment):
            bal = principal
            if bal <= 0:
                return True
            if payment <= 0:
                return False
            for _ in range(months):
                intr = u.div_he(bal * rate, 120000)
                if payment <= intr:
                    return False
                bal = bal + intr - payment
                if bal <= 0:
                    return True
            return False

        low, high = 0, best_piti * months
        while low < high:
            mid = (low + high + 1) // 2
            if can_amortize(mid, best_piti):
                low = mid
            else:
                high = mid - 1
        return {
            "task_id": tid,
            "status": "valid",
            "front_ratio_bp": front_bp,
            "back_ratio_bp": back_bp,
            "qualifies": ok,
            "max_piti_cents": best_piti,
            "max_home_price_cents": down + low,
        }

    CHECK_FNS = {
        "fin-pf-hsa-lpfsa-dcfsa-coord": fn_check_hsa,
        "fin-pf-hysa-vs-tbill-state-tax": fn_check_yield,
        "fin-pf-margin-call-drawdown-calc": fn_check_margin,
        "fin-pf-mortgage-biweekly-extra": fn_check_mort,
        "fin-pf-mortgage-dti-28-36-43": fn_check_dti,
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
