#!/usr/bin/env python3
"""Clean-room independent verifier for bill-due-tracker."""
from __future__ import annotations
import re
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "bill-due-tracker": "bill-due-tracker",
  "budget-variance": "budget-variance",
  "fin-pf-bond-ladder-tuition-match": "fin-pf-bond-ladder-tuition-match",
  "fin-pf-card-5-24-velocity-dates": "fin-pf-card-5-24-velocity-dates",
  "fin-pf-cd-treasury-ladder-build": "fin-pf-cd-treasury-ladder-build",
  "fin-pf-checking-overdraft-sweep": "fin-pf-checking-overdraft-sweep",
  "fin-pf-coast-barista-fire-calc": "fin-pf-coast-barista-fire-calc",
  "fin-pf-equity-collar-payoff-grid": "fin-pf-equity-collar-payoff-grid",
  "fin-pf-ev-vs-ice-5yr-tco-sheet": "fin-pf-ev-vs-ice-5yr-tco-sheet",
  "fin-pf-event-wedding-cash-sched": "fin-pf-event-wedding-cash-sched",
  "fin-tax-1098-1098e-1098t-audit": "fin-tax-1098-1098e-1098t-audit",
  "fin-tax-1099b-8949-wash-sale": "fin-tax-1099b-8949-wash-sale",
  "fin-tax-1099int-oid-treasury": "fin-tax-1099int-oid-treasury",
  "fin-tax-1099k-personal-vs-biz": "fin-tax-1099k-personal-vs-biz",
  "reimbursement-claim": "reimbursement-claim",
  "rent-vs-buy-breakeven": "rent-vs-buy-breakeven",
  "retirement-cap-headroom": "retirement-cap-headroom",
  "roth-vs-trad-tax-compare": "roth-vs-trad-tax-compare",
  "schedule-c-se-calc": "schedule-c-se-calc",
  "split-bill-calc": "split-bill-calc"
}
REQ_FIELDS = {
  "bill-due-tracker": [
    "bills",
    "due_cents",
    "paid_cents",
    "overdue"
  ],
  "budget-variance": [
    "plan_cents",
    "actual_cents"
  ],
  "fin-pf-bond-ladder-tuition-match": [
    "outlay_usd",
    "yield_bps",
    "years"
  ],
  "fin-pf-card-5-24-velocity-dates": [
    "open_24m",
    "oldest_mo",
    "biz_cards"
  ],
  "fin-pf-cd-treasury-ladder-build": [
    "cash_usd",
    "rungs",
    "avg_bps"
  ],
  "fin-pf-checking-overdraft-sweep": [
    "chk_cents",
    "holds_cents",
    "sav_cents",
    "min_buf"
  ],
  "fin-pf-coast-barista-fire-calc": [
    "assets_usd",
    "spend_usd",
    "swr_bps",
    "grow_bps"
  ],
  "fin-pf-equity-collar-payoff-grid": [
    "shares",
    "spot_c",
    "put_c",
    "call_c"
  ],
  "fin-pf-ev-vs-ice-5yr-tco-sheet": [
    "ev_price",
    "ev_credit",
    "ice_price",
    "fuel_save"
  ],
  "fin-pf-event-wedding-cash-sched": [
    "guests",
    "plate_usd",
    "svc_bps",
    "dep_bps"
  ],
  "fin-tax-1098-1098e-1098t-audit": [
    "mort_int",
    "stu_int",
    "tuition",
    "grants"
  ],
  "fin-tax-1099b-8949-wash-sale": [
    "sold_sh",
    "repurch_sh",
    "loss_cents"
  ],
  "fin-tax-1099int-oid-treasury": [
    "box1_c",
    "box3_c",
    "oid_c",
    "prem_c"
  ],
  "fin-tax-1099k-personal-vs-biz": [
    "gross_c",
    "pers_basis",
    "biz_fees"
  ],
  "reimbursement-claim": [
    "receipts_log",
    "cap_cents"
  ],
  "rent-vs-buy-breakeven": [
    "buy_mo",
    "rent_mo",
    "close_usd",
    "eq_mo"
  ],
  "retirement-cap-headroom": [
    "cap_usd",
    "ytd_usd",
    "paychecks"
  ],
  "roth-vs-trad-tax-compare": [
    "contrib_usd",
    "now_bps",
    "ret_bps"
  ],
  "schedule-c-se-calc": [
    "gross_usd",
    "exp_usd"
  ],
  "split-bill-calc": [
    "sub_cents",
    "tax_bps",
    "tip_bps",
    "diners"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bill-due-tracker": [
    "bills",
    "due_cents",
    "overdue",
    "paid_cents"
  ],
  "budget-variance": [
    "actual_cents",
    "plan_cents"
  ],
  "fin-pf-bond-ladder-tuition-match": [
    "outlay_usd",
    "years",
    "yield_bps"
  ],
  "fin-pf-card-5-24-velocity-dates": [
    "biz_cards",
    "oldest_mo",
    "open_24m"
  ],
  "fin-pf-cd-treasury-ladder-build": [
    "avg_bps",
    "cash_usd",
    "rungs"
  ],
  "fin-pf-checking-overdraft-sweep": [
    "chk_cents",
    "holds_cents",
    "min_buf",
    "sav_cents"
  ],
  "fin-pf-coast-barista-fire-calc": [
    "assets_usd",
    "grow_bps",
    "spend_usd",
    "swr_bps"
  ],
  "fin-pf-equity-collar-payoff-grid": [
    "call_c",
    "put_c",
    "shares",
    "spot_c"
  ],
  "fin-pf-ev-vs-ice-5yr-tco-sheet": [
    "ev_credit",
    "ev_price",
    "fuel_save",
    "ice_price"
  ],
  "fin-pf-event-wedding-cash-sched": [
    "dep_bps",
    "guests",
    "plate_usd",
    "svc_bps"
  ],
  "fin-tax-1098-1098e-1098t-audit": [
    "grants",
    "mort_int",
    "stu_int",
    "tuition"
  ],
  "fin-tax-1099b-8949-wash-sale": [
    "loss_cents",
    "repurch_sh",
    "sold_sh"
  ],
  "fin-tax-1099int-oid-treasury": [
    "box1_c",
    "box3_c",
    "oid_c",
    "prem_c"
  ],
  "fin-tax-1099k-personal-vs-biz": [
    "biz_fees",
    "gross_c",
    "pers_basis"
  ],
  "reimbursement-claim": [
    "cap_cents",
    "receipts_log"
  ],
  "rent-vs-buy-breakeven": [
    "buy_mo",
    "close_usd",
    "eq_mo",
    "rent_mo"
  ],
  "retirement-cap-headroom": [
    "cap_usd",
    "paychecks",
    "ytd_usd"
  ],
  "roth-vs-trad-tax-compare": [
    "contrib_usd",
    "now_bps",
    "ret_bps"
  ],
  "schedule-c-se-calc": [
    "exp_usd",
    "gross_usd"
  ],
  "split-bill-calc": [
    "diners",
    "sub_cents",
    "tax_bps",
    "tip_bps"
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
        return _check_envelope(tid, {})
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
    ROUTES = {
        "bill_due": "bill-due-tracker",
        "budget_var": "budget-variance",
        "bond_tuition": "fin-pf-bond-ladder-tuition-match",
        "card_524": "fin-pf-card-5-24-velocity-dates",
        "cd_ladder": "fin-pf-cd-treasury-ladder-build",
    }

    def fn_check_bill_due(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bill_n = u.int_in(d["bills"], 1, 500)
        tot_c = u.int_in(d["due_cents"], 1, 100000000)
        pay_c = u.int_in(d["paid_cents"], 0, 100000000)
        late_n = u.int_in(d["overdue"], 0, 500)
        if any(v is None for v in (bill_n, tot_c, pay_c, late_n)) or pay_c > tot_c or late_n > bill_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        bal = tot_c - pay_c
        pbps = rhe(pay_c * 10000, tot_c)
        ok_b = (late_n == 0) and (bal == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_cents": bal,
            "paid_bps": pbps,
            "all_current": ok_b,
        }

    def fn_check_budget_var(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bud_c = u.int_in(d["plan_cents"], 1, 1000000000)
        act_c = u.int_in(d["actual_cents"], 0, 1000000000)
        if any(v is None for v in (bud_c, act_c)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        diff = act_c - bud_c
        vbps = rhe(diff * 10000, bud_c)
        is_over = act_c > bud_c
        return {
            "task_id": tid,
            "status": "valid",
            "variance_cents": diff,
            "variance_bps": vbps,
            "over_budget": is_over,
        }

    def fn_check_bond_tuition(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        need_u = u.int_in(d["outlay_usd"], 100, 10000000)
        yld_b = u.int_in(d["yield_bps"], 0, 2000)
        term_y = u.int_in(d["years"], 1, 30)
        if any(v is None for v in (need_u, yld_b, term_y)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        factor = 10000 + (yld_b * term_y)
        buy_u = rhe(need_u * 10000, factor)
        save_u = need_u - buy_u
        return {
            "task_id": tid,
            "status": "valid",
            "pv_bond_usd": buy_u,
            "discount_usd": save_u,
            "ladder_years": term_y,
        }

    def fn_check_card_524(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt_24 = u.int_in(d["open_24m"], 0, 50)
        age_m = u.int_in(d["oldest_mo"], 1, 24)
        biz_n = u.int_in(d["biz_cards"], 0, 50)
        if any(v is None for v in (cnt_24, age_m, biz_n)):
            return u.inv(tid, "bad_input")
        rem = 5 - cnt_24 if cnt_24 < 5 else 0
        wait_m = 25 - age_m
        ok_524 = cnt_24 <= 4
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_slots": rem,
            "months_to_drop": wait_m,
            "under_limit": ok_524,
            "biz_exempt": biz_n,
        }

    def fn_check_cd_ladder(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cap_u = u.int_in(d["cash_usd"], 100, 100000000)
        cnt_r = u.int_in(d["rungs"], 2, 12)
        apy_b = u.int_in(d["avg_bps"], 1, 2000)
        if any(v is None for v in (cap_u, cnt_r, apy_b)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        slice_u = rhe(cap_u, cnt_r)
        yr_u = rhe(cap_u * apy_b, 10000)
        m_u = rhe(yr_u, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "rung_usd": slice_u,
            "annual_int_usd": yr_u,
            "monthly_int_usd": m_u,
        }

    CHECK_FNS = {
        "bill-due-tracker": fn_check_bill_due,
        "budget-variance": fn_check_budget_var,
        "fin-pf-bond-ladder-tuition-match": fn_check_bond_tuition,
        "fin-pf-card-5-24-velocity-dates": fn_check_card_524,
        "fin-pf-cd-treasury-ladder-build": fn_check_cd_ladder,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "overdraft_sw": "fin-pf-checking-overdraft-sweep",
        "coast_fire": "fin-pf-coast-barista-fire-calc",
        "collar_pnl": "fin-pf-equity-collar-payoff-grid",
        "ev_ice_tco": "fin-pf-ev-vs-ice-5yr-tco-sheet",
        "wedding_cash": "fin-pf-event-wedding-cash-sched",
    }

    def fn_check_overdraft_sw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bal_c = u.int_in(d["chk_cents"], 0, 100000000)
        hld_c = u.int_in(d["holds_cents"], 0, 100000000)
        sav_c = u.int_in(d["sav_cents"], 0, 100000000)
        buf_c = u.int_in(d["min_buf"], 0, 10000000)
        if any(v is None for v in (bal_c, hld_c, sav_c, buf_c)):
            return u.inv(tid, "bad_input")
        net_c = bal_c - hld_c
        gap = buf_c - net_c if buf_c > net_c else 0
        xfer = gap if gap <= sav_c else sav_c
        ok_sw = xfer >= gap
        return {
            "task_id": tid,
            "status": "valid",
            "avail_cents": net_c,
            "sweep_cents": xfer,
            "buffer_covered": ok_sw,
        }

    def fn_check_coast_fire(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        inv_u = u.int_in(d["assets_usd"], 1, 100000000)
        ann_u = u.int_in(d["spend_usd"], 1000, 5000000)
        rate_b = u.int_in(d["swr_bps"], 200, 600)
        mul_b = u.int_in(d["grow_bps"], 10000, 100000)
        if any(v is None for v in (inv_u, ann_u, rate_b, mul_b)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        target = rhe(ann_u * 10000, rate_b)
        fut = rhe(inv_u * mul_b, 10000)
        short = target - fut if target > fut else 0
        return {
            "task_id": tid,
            "status": "valid",
            "fire_target_usd": target,
            "projected_usd": fut,
            "gap_usd": short,
            "coast_reached": short == 0,
        }

    def fn_check_collar_pnl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        qty_s = u.int_in(d["shares"], 1, 1000000)
        px_s = u.int_in(d["spot_c"], 1, 1000000)
        k_put = u.int_in(d["put_c"], 1, 1000000)
        k_call = u.int_in(d["call_c"], 1, 1000000)
        if any(v is None for v in (qty_s, px_s, k_put, k_call)) or k_put >= k_call:
            return u.inv(tid, "bad_input")
        clamped = k_put if px_s < k_put else (k_call if px_s > k_call else px_s)
        tot_v = qty_s * clamped
        min_v = qty_s * k_put
        max_v = qty_s * k_call
        return {
            "task_id": tid,
            "status": "valid",
            "eff_price_cents": clamped,
            "collar_val_cents": tot_v,
            "floor_cents": min_v,
            "cap_cents": max_v,
        }

    def fn_check_ev_ice_tco(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ev_p = u.int_in(d["ev_price"], 10000, 300000)
        crd_u = u.int_in(d["ev_credit"], 0, 15000)
        ice_p = u.int_in(d["ice_price"], 10000, 300000)
        sav_5y = u.int_in(d["fuel_save"], 0, 100000)
        if any(v is None for v in (ev_p, crd_u, ice_p, sav_5y)) or crd_u > ev_p:
            return u.inv(tid, "bad_input")
        net_e = ev_p - crd_u
        delta = (net_e - sav_5y) - ice_p
        is_ev = delta < 0
        return {
            "task_id": tid,
            "status": "valid",
            "ev_net_usd": net_e,
            "ev_minus_ice_usd": delta,
            "ev_cheaper": is_ev,
        }

    def fn_check_wedding_cash(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        gst_n = u.int_in(d["guests"], 10, 2000)
        pp_u = u.int_in(d["plate_usd"], 10, 1000)
        fee_b = u.int_in(d["svc_bps"], 0, 3500)
        dep_b = u.int_in(d["dep_bps"], 500, 10000)
        if any(v is None for v in (gst_n, pp_u, fee_b, dep_b)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        base = gst_n * pp_u
        chg = rhe(base * fee_b, 10000)
        grand = base + chg
        upfront = rhe(grand * dep_b, 10000)
        rem = grand - upfront
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_usd": base,
            "service_usd": chg,
            "total_usd": grand,
            "deposit_usd": upfront,
            "balance_usd": rem,
        }

    CHECK_FNS = {
        "fin-pf-checking-overdraft-sweep": fn_check_overdraft_sw,
        "fin-pf-coast-barista-fire-calc": fn_check_coast_fire,
        "fin-pf-equity-collar-payoff-grid": fn_check_collar_pnl,
        "fin-pf-ev-vs-ice-5yr-tco-sheet": fn_check_ev_ice_tco,
        "fin-pf-event-wedding-cash-sched": fn_check_wedding_cash,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "tax_1098": "fin-tax-1098-1098e-1098t-audit",
        "wash_sale": "fin-tax-1099b-8949-wash-sale",
        "int_oid_tax": "fin-tax-1099int-oid-treasury",
        "tax_1099k": "fin-tax-1099k-personal-vs-biz",
        "reimb_claim": "reimbursement-claim",
    }

    def fn_check_tax_1098(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        m_int = u.int_in(d["mort_int"], 0, 500000)
        s_int = u.int_in(d["stu_int"], 0, 50000)
        t_amt = u.int_in(d["tuition"], 0, 200000)
        g_amt = u.int_in(d["grants"], 0, 200000)
        if any(v is None for v in (m_int, s_int, t_amt, g_amt)):
            return u.inv(tid, "bad_input")
        s_cap = 2500 if s_int > 2500 else s_int
        t_net = t_amt - g_amt if t_amt > g_amt else 0
        sum_q = m_int + s_cap + t_net
        return {
            "task_id": tid,
            "status": "valid",
            "capped_stu_int": s_cap,
            "net_tuition": t_net,
            "total_qual_usd": sum_q,
            "stu_capped": s_int > 2500,
        }

    def fn_check_wash_sale(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sell_q = u.int_in(d["sold_sh"], 1, 1000000)
        buy_q = u.int_in(d["repurch_sh"], 0, 1000000)
        l_amt = u.int_in(d["loss_cents"], 0, 1000000000)
        if any(v is None for v in (sell_q, buy_q, l_amt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        w_qty = sell_q if buy_q >= sell_q else buy_q
        dis = rhe(l_amt * w_qty, sell_q)
        allow = l_amt - dis
        flag = (w_qty > 0) and (l_amt > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "wash_shares": w_qty,
            "disallowed_cents": dis,
            "allowed_loss_cents": allow,
            "has_wash": flag,
        }

    def fn_check_int_oid_tax(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        int_c = u.int_in(d["box1_c"], 0, 100000000)
        tsy_c = u.int_in(d["box3_c"], 0, 100000000)
        oid_a = u.int_in(d["oid_c"], 0, 100000000)
        prm_a = u.int_in(d["prem_c"], 0, 100000000)
        if any(v is None for v in (int_c, tsy_c, oid_a, prm_a)) or tsy_c > int_c or prm_a > (int_c + oid_a):
            return u.inv(tid, "bad_input")
        fed = (int_c + oid_a) - prm_a
        st = fed - tsy_c if fed > tsy_c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "fed_taxable_cents": fed,
            "state_taxable_cents": st,
            "tsy_exempt_cents": tsy_c,
        }

    def fn_check_tax_1099k(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot_g = u.int_in(d["gross_c"], 1, 1000000000)
        bas_p = u.int_in(d["pers_basis"], 0, 1000000000)
        fee_b = u.int_in(d["biz_fees"], 0, 1000000000)
        if any(v is None for v in (tot_g, bas_p, fee_b)) or fee_b > tot_g:
            return u.inv(tid, "bad_input")
        net_f = tot_g - fee_b
        diff = net_f - bas_p
        tax_g = diff if diff > 0 else 0
        is_loss = diff < 0
        return {
            "task_id": tid,
            "status": "valid",
            "after_fees_cents": net_f,
            "net_diff_cents": diff,
            "taxable_gain_cents": tax_g,
            "personal_loss": is_loss,
        }

    def fn_check_reimb_claim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lim_c = u.int_in(d["cap_cents"], 1, 100000000)
        txt = d["receipts_log"]
        if lim_c is None or type(txt) is not str or not txt.isascii():
            return u.inv(tid, "bad_input")
        if "\n" in txt or "\r" in txt or any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        chunks = body.split("|")
        if len(chunks) > 200:
            return u.inv(tid, "bad_input")
        ids = set()
        tot_c = 0
        ok_c = 0
        bad_ids = []
        for chunk in chunks:
            c = chunk.strip()
            if not c:
                return u.inv(tid, "bad_input")
            fields = {}
            for tok in c.split(";"):
                t = tok.strip()
                eq = t.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                fk = t[:eq].strip()
                fv = t[eq + 1 :].strip()
                if not fk or not fv or fk in fields:
                    return u.inv(tid, "bad_input")
                fields[fk] = fv
            if len(fields) != 4 or not all(k in fields for k in ("id", "cat", "cents", "ok")):
                return u.inv(tid, "bad_input")
            r_id = fields["id"]
            r_cat = fields["cat"]
            if len(r_id) > 40 or len(r_cat) > 40 or " " in r_id or " " in r_cat or r_id in ids:
                return u.inv(tid, "bad_input")
            val = u.csv_int(fields["cents"], 1, 10000000)
            flg = u.csv_bool(fields["ok"])
            if val is None or flg is None:
                return u.inv(tid, "bad_input")
            ids.add(r_id)
            tot_c += val
            if flg:
                ok_c += val
            else:
                bad_ids.append(r_id)
        pay = lim_c if ok_c > lim_c else ok_c
        cut = tot_c - pay
        bad_ids.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "receipt_count": len(ids),
            "claim_cents": tot_c,
            "eligible_cents": ok_c,
            "approved_cents": pay,
            "denied_cents": cut,
            "unverified_ids": bad_ids,
            "full_payout": cut == 0,
        }

    CHECK_FNS = {
        "fin-tax-1098-1098e-1098t-audit": fn_check_tax_1098,
        "fin-tax-1099b-8949-wash-sale": fn_check_wash_sale,
        "fin-tax-1099int-oid-treasury": fn_check_int_oid_tax,
        "fin-tax-1099k-personal-vs-biz": fn_check_tax_1099k,
        "reimbursement-claim": fn_check_reimb_claim,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "rent_vs_buy": "rent-vs-buy-breakeven",
        "retire_cap": "retirement-cap-headroom",
        "roth_trad": "roth-vs-trad-tax-compare",
        "sched_c_se": "schedule-c-se-calc",
        "split_bill": "split-bill-calc",
    }

    def fn_check_rent_vs_buy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        own_m = u.int_in(d["buy_mo"], 500, 50000)
        rnt_m = u.int_in(d["rent_mo"], 500, 50000)
        cls_u = u.int_in(d["close_usd"], 0, 200000)
        prn_m = u.int_in(d["eq_mo"], 0, 40000)
        if any(v is None for v in (own_m, rnt_m, cls_u, prn_m)) or prn_m > own_m:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        eff_own = own_m - prn_m
        gain_m = rnt_m - eff_own
        be_m = rhe(cls_u, gain_m) if gain_m > 0 else 0
        ok_be = gain_m > 0
        return {
            "task_id": tid,
            "status": "valid",
            "net_own_mo_usd": eff_own,
            "monthly_buy_adv_usd": gain_m,
            "breakeven_months": be_m,
            "buy_breaks_even": ok_be,
        }

    def fn_check_retire_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lim_u = u.int_in(d["cap_usd"], 1000, 100000)
        cur_u = u.int_in(d["ytd_usd"], 0, 100000)
        chk_n = u.int_in(d["paychecks"], 1, 52)
        if any(v is None for v in (lim_u, cur_u, chk_n)) or cur_u > lim_u:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        left = lim_u - cur_u
        each = rhe(left, chk_n)
        ubps = rhe(cur_u * 10000, lim_u)
        done = left == 0
        return {
            "task_id": tid,
            "status": "valid",
            "headroom_usd": left,
            "per_paycheck_usd": each,
            "used_bps": ubps,
            "maxed_out": done,
        }

    def fn_check_roth_trad(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        amt_u = u.int_in(d["contrib_usd"], 100, 500000)
        cur_b = u.int_in(d["now_bps"], 0, 5500)
        fut_b = u.int_in(d["ret_bps"], 0, 5500)
        if any(v is None for v in (amt_u, cur_b, fut_b)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        r_net = rhe(amt_u * (10000 - cur_b), 10000)
        t_net = rhe(amt_u * (10000 - fut_b), 10000)
        delta = r_net - t_net
        go_roth = cur_b < fut_b
        return {
            "task_id": tid,
            "status": "valid",
            "roth_net_usd": r_net,
            "trad_net_usd": t_net,
            "roth_adv_usd": delta,
            "prefer_roth": go_roth,
        }

    def fn_check_sched_c_se(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rev_u = u.int_in(d["gross_usd"], 1, 10000000)
        cst_u = u.int_in(d["exp_usd"], 0, 10000000)
        if any(v is None for v in (rev_u, cst_u)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        prof = rev_u - cst_u
        base = rhe(prof * 9235, 10000) if prof > 0 else 0
        tax = rhe(base * 1530, 10000)
        ded = rhe(tax, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "net_profit_usd": prof,
            "se_base_usd": base,
            "se_tax_usd": tax,
            "se_deduct_usd": ded,
        }

    def fn_check_split_bill(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sub_c = u.int_in(d["sub_cents"], 100, 10000000)
        tx_b = u.int_in(d["tax_bps"], 0, 2500)
        ti_b = u.int_in(d["tip_bps"], 0, 5000)
        ppl_n = u.int_in(d["diners"], 1, 200)
        if any(v is None for v in (sub_c, tx_b, ti_b, ppl_n)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        tx = rhe(sub_c * tx_b, 10000)
        ti = rhe(sub_c * ti_b, 10000)
        grand = sub_c + tx + ti
        each = rhe(grand, ppl_n)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cents": tx,
            "tip_cents": ti,
            "total_cents": grand,
            "per_person_cents": each,
        }

    CHECK_FNS = {
        "rent-vs-buy-breakeven": fn_check_rent_vs_buy,
        "retirement-cap-headroom": fn_check_retire_cap,
        "roth-vs-trad-tax-compare": fn_check_roth_trad,
        "schedule-c-se-calc": fn_check_sched_c_se,
        "split-bill-calc": fn_check_split_bill,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Utility/bill notices to due-date schedule JSON": "bill-due-tracker",
  "Planned vs actual monthly budget variance report": "budget-variance",
  "Dated future college/retirement outlays + Treasury quotes to bond ladder": "fin-pf-bond-ladder-tuition-match",
  "Credit card open-date log to rolling 24-month 5/24 count & drop-off date": "fin-pf-card-5-24-velocity-dates",
  "Cash sum + target 3m/6m/9m/12m/24m rungs & yields to weighted APY map": "fin-pf-cd-treasury-ladder-build",
  "Daily checking txns + pending holds + savings balance to overdraft buffer": "fin-pf-checking-overdraft-sweep",
  "Current invested assets, real return %, target age & spend to Coast FIRE": "fin-pf-coast-barista-fire-calc",
  "Concentrated stock basis + protective put + short call to collar P&L": "fin-pf-equity-collar-payoff-grid",
  "Vehicle price, $7.5k credit, loan APR, $/kWh vs $/gal & insurance to TCO": "fin-pf-ev-vs-ice-5yr-tco-sheet",
  "Vendor contracts, deposit due dates, guest count & service fee to calendar": "fin-pf-event-wedding-cash-sched",
  "Received 1098 mortgage/student-loan/tuition forms to box & cap sanity": "fin-tax-1098-1098e-1098t-audit",
  "Brokerage 1099-B trades + +/-30d cross-account buys to Form 8949 wash sale": "fin-tax-1099b-8949-wash-sale",
  "1099-INT + 1099-OID + Treasury Box 3 + bond premium to fed/state int": "fin-tax-1099int-oid-treasury",
  "Form 1099-K gross payouts + personal-item basis & fees to Sched 1/C tie": "fin-tax-1099k-personal-vs-biz",
  "Multiple receipts to expense reimbursement manifest": "reimbursement-claim",
  "Home price, rate, tax, HOA & rent inputs to year-by-year breakeven table": "rent-vs-buy-breakeven",
  "YTD 401k/IRA/HSA contributions to remaining annual cap & per-paycheck plan": "retirement-cap-headroom",
  "Contribution amount + current/retirement marginal brackets to after-tax math": "roth-vs-trad-tax-compare",
  "Freelance income & expenses to Schedule C & SE tax worksheet": "schedule-c-se-calc",
  "Group dinner / trip receipt split JSON": "split-bill-calc"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
