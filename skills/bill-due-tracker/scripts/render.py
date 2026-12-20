#!/usr/bin/env python3
"""Deterministic renderer for bill-due-tracker."""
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
import sys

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

    def fn_render_bill_due(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bl = u.int_in(d["bills"], 1, 500)
        dc = u.int_in(d["due_cents"], 1, 100000000)
        pc = u.int_in(d["paid_cents"], 0, 100000000)
        ov = u.int_in(d["overdue"], 0, 500)
        if None in (bl, dc, pc, ov) or pc > dc or ov > bl:
            return u.inv(tid, "bad_input")
        rem_cents = dc - pc
        paid_bps = u.div_he(pc * 10000, dc)
        current = ov == 0 and rem_cents == 0
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_cents": rem_cents,
            "paid_bps": paid_bps,
            "all_current": current,
        }

    def fn_render_budget_var(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["plan_cents"], 1, 1000000000)
        ac = u.int_in(d["actual_cents"], 0, 1000000000)
        if None in (pl, ac):
            return u.inv(tid, "bad_input")
        var_c = ac - pl
        var_bps = u.div_he(var_c * 10000, pl)
        over = var_c > 0
        return {
            "task_id": tid,
            "status": "valid",
            "variance_cents": var_c,
            "variance_bps": var_bps,
            "over_budget": over,
        }

    def fn_render_bond_tuition(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ol = u.int_in(d["outlay_usd"], 100, 10000000)
        yb = u.int_in(d["yield_bps"], 0, 2000)
        yr = u.int_in(d["years"], 1, 30)
        if None in (ol, yb, yr):
            return u.inv(tid, "bad_input")
        denom = 10000 + yb * yr
        pv_usd = u.div_he(ol * 10000, denom)
        disc_usd = ol - pv_usd
        return {
            "task_id": tid,
            "status": "valid",
            "pv_bond_usd": pv_usd,
            "discount_usd": disc_usd,
            "ladder_years": yr,
        }

    def fn_render_card_524(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        op = u.int_in(d["open_24m"], 0, 50)
        om = u.int_in(d["oldest_mo"], 1, 24)
        bz = u.int_in(d["biz_cards"], 0, 50)
        if None in (op, om, bz):
            return u.inv(tid, "bad_input")
        slots = max(0, 5 - op)
        drop_mo = 25 - om
        under_524 = op < 5
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_slots": slots,
            "months_to_drop": drop_mo,
            "under_limit": under_524,
            "biz_exempt": bz,
        }

    def fn_render_cd_ladder(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cs = u.int_in(d["cash_usd"], 100, 100000000)
        rn = u.int_in(d["rungs"], 2, 12)
        ab = u.int_in(d["avg_bps"], 1, 2000)
        if None in (cs, rn, ab):
            return u.inv(tid, "bad_input")
        per_rung = u.div_he(cs, rn)
        ann_int = u.div_he(cs * ab, 10000)
        mo_int = u.div_he(ann_int, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "rung_usd": per_rung,
            "annual_int_usd": ann_int,
            "monthly_int_usd": mo_int,
        }

    RENDER_FNS = {
        "bill-due-tracker": fn_render_bill_due,
        "budget-variance": fn_render_budget_var,
        "fin-pf-bond-ladder-tuition-match": fn_render_bond_tuition,
        "fin-pf-card-5-24-velocity-dates": fn_render_card_524,
        "fin-pf-cd-treasury-ladder-build": fn_render_cd_ladder,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "overdraft_sw": "fin-pf-checking-overdraft-sweep",
        "coast_fire": "fin-pf-coast-barista-fire-calc",
        "collar_pnl": "fin-pf-equity-collar-payoff-grid",
        "ev_ice_tco": "fin-pf-ev-vs-ice-5yr-tco-sheet",
        "wedding_cash": "fin-pf-event-wedding-cash-sched",
    }

    def fn_render_overdraft_sw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ck = u.int_in(d["chk_cents"], 0, 100000000)
        hl = u.int_in(d["holds_cents"], 0, 100000000)
        sv = u.int_in(d["sav_cents"], 0, 100000000)
        mb = u.int_in(d["min_buf"], 0, 10000000)
        if None in (ck, hl, sv, mb):
            return u.inv(tid, "bad_input")
        avail = ck - hl
        shortfall = max(0, mb - avail)
        sweep = min(shortfall, sv)
        covered = sweep == shortfall
        return {
            "task_id": tid,
            "status": "valid",
            "avail_cents": avail,
            "sweep_cents": sweep,
            "buffer_covered": covered,
        }

    def fn_render_coast_fire(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        as_ = u.int_in(d["assets_usd"], 1, 100000000)
        sp = u.int_in(d["spend_usd"], 1000, 5000000)
        sw = u.int_in(d["swr_bps"], 200, 600)
        gr = u.int_in(d["grow_bps"], 10000, 100000)
        if None in (as_, sp, sw, gr):
            return u.inv(tid, "bad_input")
        fire_num = u.div_he(sp * 10000, sw)
        proj_usd = u.div_he(as_ * gr, 10000)
        gap_usd = max(0, fire_num - proj_usd)
        return {
            "task_id": tid,
            "status": "valid",
            "fire_target_usd": fire_num,
            "projected_usd": proj_usd,
            "gap_usd": gap_usd,
            "coast_reached": proj_usd >= fire_num,
        }

    def fn_render_collar_pnl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["shares"], 1, 1000000)
        sp = u.int_in(d["spot_c"], 1, 1000000)
        pt = u.int_in(d["put_c"], 1, 1000000)
        cl = u.int_in(d["call_c"], 1, 1000000)
        if None in (sh, sp, pt, cl) or pt >= cl:
            return u.inv(tid, "bad_input")
        eff = min(max(sp, pt), cl)
        val_c = sh * eff
        floor_c = sh * pt
        cap_c = sh * cl
        return {
            "task_id": tid,
            "status": "valid",
            "eff_price_cents": eff,
            "collar_val_cents": val_c,
            "floor_cents": floor_c,
            "cap_cents": cap_c,
        }

    def fn_render_ev_ice_tco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ev = u.int_in(d["ev_price"], 10000, 300000)
        cr = u.int_in(d["ev_credit"], 0, 15000)
        ic = u.int_in(d["ice_price"], 10000, 300000)
        fs = u.int_in(d["fuel_save"], 0, 100000)
        if None in (ev, cr, ic, fs) or cr > ev:
            return u.inv(tid, "bad_input")
        ev_net = ev - cr
        tco_diff = ev_net - fs - ic
        ev_wins = tco_diff < 0
        return {
            "task_id": tid,
            "status": "valid",
            "ev_net_usd": ev_net,
            "ev_minus_ice_usd": tco_diff,
            "ev_cheaper": ev_wins,
        }

    def fn_render_wedding_cash(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gs = u.int_in(d["guests"], 10, 2000)
        pl = u.int_in(d["plate_usd"], 10, 1000)
        sb = u.int_in(d["svc_bps"], 0, 3500)
        db = u.int_in(d["dep_bps"], 500, 10000)
        if None in (gs, pl, sb, db):
            return u.inv(tid, "bad_input")
        sub = gs * pl
        svc = u.div_he(sub * sb, 10000)
        tot = sub + svc
        dep = u.div_he(tot * db, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_usd": sub,
            "service_usd": svc,
            "total_usd": tot,
            "deposit_usd": dep,
            "balance_usd": tot - dep,
        }

    RENDER_FNS = {
        "fin-pf-checking-overdraft-sweep": fn_render_overdraft_sw,
        "fin-pf-coast-barista-fire-calc": fn_render_coast_fire,
        "fin-pf-equity-collar-payoff-grid": fn_render_collar_pnl,
        "fin-pf-ev-vs-ice-5yr-tco-sheet": fn_render_ev_ice_tco,
        "fin-pf-event-wedding-cash-sched": fn_render_wedding_cash,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "tax_1098": "fin-tax-1098-1098e-1098t-audit",
        "wash_sale": "fin-tax-1099b-8949-wash-sale",
        "int_oid_tax": "fin-tax-1099int-oid-treasury",
        "tax_1099k": "fin-tax-1099k-personal-vs-biz",
        "reimb_claim": "reimbursement-claim",
    }

    def fn_render_tax_1098(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mi = u.int_in(d["mort_int"], 0, 500000)
        si = u.int_in(d["stu_int"], 0, 50000)
        tu = u.int_in(d["tuition"], 0, 200000)
        gr = u.int_in(d["grants"], 0, 200000)
        if None in (mi, si, tu, gr):
            return u.inv(tid, "bad_input")
        ded_stu = min(si, 2500)
        net_tuit = max(0, tu - gr)
        tot_qual = mi + ded_stu + net_tuit
        return {
            "task_id": tid,
            "status": "valid",
            "capped_stu_int": ded_stu,
            "net_tuition": net_tuit,
            "total_qual_usd": tot_qual,
            "stu_capped": si > 2500,
        }

    def fn_render_wash_sale(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ss = u.int_in(d["sold_sh"], 1, 1000000)
        rs = u.int_in(d["repurch_sh"], 0, 1000000)
        lc = u.int_in(d["loss_cents"], 0, 1000000000)
        if None in (ss, rs, lc):
            return u.inv(tid, "bad_input")
        wash_sh = min(ss, rs)
        disallowed = u.div_he(lc * wash_sh, ss)
        allowed = lc - disallowed
        return {
            "task_id": tid,
            "status": "valid",
            "wash_shares": wash_sh,
            "disallowed_cents": disallowed,
            "allowed_loss_cents": allowed,
            "has_wash": wash_sh > 0 and lc > 0,
        }

    def fn_render_int_oid_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        b1 = u.int_in(d["box1_c"], 0, 100000000)
        b3 = u.int_in(d["box3_c"], 0, 100000000)
        oi = u.int_in(d["oid_c"], 0, 100000000)
        pr = u.int_in(d["prem_c"], 0, 100000000)
        if None in (b1, b3, oi, pr) or b3 > b1 or pr > b1 + oi:
            return u.inv(tid, "bad_input")
        fed_int = b1 + oi - pr
        state_int = max(0, fed_int - b3)
        return {
            "task_id": tid,
            "status": "valid",
            "fed_taxable_cents": fed_int,
            "state_taxable_cents": state_int,
            "tsy_exempt_cents": b3,
        }

    def fn_render_tax_1099k(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gr = u.int_in(d["gross_c"], 1, 1000000000)
        pb = u.int_in(d["pers_basis"], 0, 1000000000)
        bf = u.int_in(d["biz_fees"], 0, 1000000000)
        if None in (gr, pb, bf) or bf > gr:
            return u.inv(tid, "bad_input")
        after_fees = gr - bf
        net_gain = after_fees - pb
        sched_c_gain = max(0, net_gain)
        return {
            "task_id": tid,
            "status": "valid",
            "after_fees_cents": after_fees,
            "net_diff_cents": net_gain,
            "taxable_gain_cents": sched_c_gain,
            "personal_loss": net_gain < 0,
        }

    def fn_render_reimb_claim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["receipts_log"]
        cap = u.int_in(d["cap_cents"], 1, 100000000)
        if cap is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000) or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        recs = [p.strip() for p in s.split("|")]
        if not recs or len(recs) > 200 or any(not p for p in recs):
            return u.inv(tid, "bad_input")
        seen = set()
        claim = 0
        elig = 0
        unver = []
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"id", "cat", "cents", "ok"}:
                return u.inv(tid, "bad_input")
            rid, cat = kv["id"], kv["cat"]
            if len(rid) > 40 or len(cat) > 40 or " " in rid or " " in cat or rid in seen:
                return u.inv(tid, "bad_input")
            amt = u.csv_int(kv["cents"], 1, 10000000)
            ok_b = u.csv_bool(kv["ok"])
            if amt is None or ok_b is None:
                return u.inv(tid, "bad_input")
            seen.add(rid)
            claim += amt
            if ok_b:
                elig += amt
            else:
                unver.append(rid)
        approved = min(elig, cap)
        denied = claim - approved
        return {
            "task_id": tid,
            "status": "valid",
            "receipt_count": len(seen),
            "claim_cents": claim,
            "eligible_cents": elig,
            "approved_cents": approved,
            "denied_cents": denied,
            "unverified_ids": sorted(unver),
            "full_payout": denied == 0,
        }

    RENDER_FNS = {
        "fin-tax-1098-1098e-1098t-audit": fn_render_tax_1098,
        "fin-tax-1099b-8949-wash-sale": fn_render_wash_sale,
        "fin-tax-1099int-oid-treasury": fn_render_int_oid_tax,
        "fin-tax-1099k-personal-vs-biz": fn_render_tax_1099k,
        "reimbursement-claim": fn_render_reimb_claim,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "rent_vs_buy": "rent-vs-buy-breakeven",
        "retire_cap": "retirement-cap-headroom",
        "roth_trad": "roth-vs-trad-tax-compare",
        "sched_c_se": "schedule-c-se-calc",
        "split_bill": "split-bill-calc",
    }

    def fn_render_rent_vs_buy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bm = u.int_in(d["buy_mo"], 500, 50000)
        rm = u.int_in(d["rent_mo"], 500, 50000)
        cl = u.int_in(d["close_usd"], 0, 200000)
        eq = u.int_in(d["eq_mo"], 0, 40000)
        if None in (bm, rm, cl, eq) or eq > bm:
            return u.inv(tid, "bad_input")
        net_buy_mo = bm - eq
        mo_adv = rm - net_buy_mo
        be_months = u.div_he(cl, mo_adv) if mo_adv > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "net_own_mo_usd": net_buy_mo,
            "monthly_buy_adv_usd": mo_adv,
            "breakeven_months": be_months,
            "buy_breaks_even": mo_adv > 0,
        }

    def fn_render_retire_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cp = u.int_in(d["cap_usd"], 1000, 100000)
        yt = u.int_in(d["ytd_usd"], 0, 100000)
        pk = u.int_in(d["paychecks"], 1, 52)
        if None in (cp, yt, pk) or yt > cp:
            return u.inv(tid, "bad_input")
        room = cp - yt
        per_check = u.div_he(room, pk)
        used_bps = u.div_he(yt * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "headroom_usd": room,
            "per_paycheck_usd": per_check,
            "used_bps": used_bps,
            "maxed_out": room == 0,
        }

    def fn_render_roth_trad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ct = u.int_in(d["contrib_usd"], 100, 500000)
        nw = u.int_in(d["now_bps"], 0, 5500)
        rt = u.int_in(d["ret_bps"], 0, 5500)
        if None in (ct, nw, rt):
            return u.inv(tid, "bad_input")
        roth_after = u.div_he(ct * (10000 - nw), 10000)
        trad_after = u.div_he(ct * (10000 - rt), 10000)
        roth_adv = roth_after - trad_after
        return {
            "task_id": tid,
            "status": "valid",
            "roth_net_usd": roth_after,
            "trad_net_usd": trad_after,
            "roth_adv_usd": roth_adv,
            "prefer_roth": nw < rt,
        }

    def fn_render_sched_c_se(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gr = u.int_in(d["gross_usd"], 1, 10000000)
        ex = u.int_in(d["exp_usd"], 0, 10000000)
        if None in (gr, ex):
            return u.inv(tid, "bad_input")
        net_p = gr - ex
        se_base = u.div_he(net_p * 9235, 10000) if net_p > 0 else 0
        se_tax = u.div_he(se_base * 1530, 10000)
        half_ded = u.div_he(se_tax, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "net_profit_usd": net_p,
            "se_base_usd": se_base,
            "se_tax_usd": se_tax,
            "se_deduct_usd": half_ded,
        }

    def fn_render_split_bill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sb = u.int_in(d["sub_cents"], 100, 10000000)
        tb = u.int_in(d["tax_bps"], 0, 2500)
        tp = u.int_in(d["tip_bps"], 0, 5000)
        dn = u.int_in(d["diners"], 1, 200)
        if None in (sb, tb, tp, dn):
            return u.inv(tid, "bad_input")
        tax_c = u.div_he(sb * tb, 10000)
        tip_c = u.div_he(sb * tp, 10000)
        tot_c = sb + tax_c + tip_c
        per_p = u.div_he(tot_c, dn)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cents": tax_c,
            "tip_cents": tip_c,
            "total_cents": tot_c,
            "per_person_cents": per_p,
        }

    RENDER_FNS = {
        "rent-vs-buy-breakeven": fn_render_rent_vs_buy,
        "retirement-cap-headroom": fn_render_retire_cap,
        "roth-vs-trad-tax-compare": fn_render_roth_trad,
        "schedule-c-se-calc": fn_render_sched_c_se,
        "split-bill-calc": fn_render_split_bill,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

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
