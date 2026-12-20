#!/usr/bin/env python3
"""Deterministic renderer for onet-21317-examine-evaluate-process-loan-applications."""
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
  "onet-21317-examine-evaluate-process-loan-applications": "onet-21317-examine-evaluate-process-loan-applications",
  "onet-21318-approve-reject-coordinate-approval-rejection": "onet-21318-approve-reject-coordinate-approval-rejection",
  "onet-21320-prepare-financial-regulatory-reports-required": "onet-21320-prepare-financial-regulatory-reports-required",
  "onet-21321-develop-analyze-assess-current-future": "onet-21321-develop-analyze-assess-current-future",
  "onet-21323-evaluate-financial-reporting-accounting-collectio": "onet-21323-evaluate-financial-reporting-accounting-collectio",
  "onet-21326-review-collection-reports-status-collections": "onet-21326-review-collection-reports-status-collections",
  "onet-21327-establish-custody-control-assets-records": "onet-21327-establish-custody-control-assets-records",
  "onet-21329-review-reports-securities-transactions-price": "onet-21329-review-reports-securities-transactions-price",
  "onet-21345-analyze-aspects-corporate-logistics-most": "onet-21345-analyze-aspects-corporate-logistics-most",
  "onet-21349-analyze-financial-impact-proposed-logistics": "onet-21349-analyze-financial-impact-proposed-logistics",
  "onet-21357-analyze-expenditures-financial-develop-plans": "onet-21357-analyze-expenditures-financial-develop-plans",
  "onet-21380-maintain-financial-operational-production-employm": "onet-21380-maintain-financial-operational-production-employm",
  "onet-21392-types-quantities-crops-plants-livestock": "onet-21392-types-quantities-crops-plants-livestock",
  "onet-21416-write-budgets-plan-recreational-programs": "onet-21416-write-budgets-plan-recreational-programs",
  "onet-21469-monitor-costs-incurred-project-staff": "onet-21469-monitor-costs-incurred-project-staff",
  "onet-21478-report-project-status-budget-resources": "onet-21478-report-project-status-budget-resources",
  "onet-21637-calculate-amount-debt-funds-available": "onet-21637-calculate-amount-debt-funds-available",
  "onet-21642-establish-payment-priorities-according-credit": "onet-21642-establish-payment-priorities-according-credit",
  "onet-21645-match-individuals-needs-eligibility-available": "onet-21645-match-individuals-needs-eligibility-available",
  "onet-2563-monitor-bank-vaults-cash-balances": "onet-2563-monitor-bank-vaults-cash-balances"
}
REQ_FIELDS = {
  "onet-21317-examine-evaluate-process-loan-applications": [
    "loan_amt",
    "collat",
    "fico",
    "dti_bps"
  ],
  "onet-21318-approve-reject-coordinate-approval-rejection": [
    "req_lim",
    "ebitda",
    "cur_debt",
    "max_lev_x10"
  ],
  "onet-21320-prepare-financial-regulatory-reports-required": [
    "tier1_c",
    "rwa_c",
    "min_bps"
  ],
  "onet-21321-develop-analyze-assess-current-future": [
    "rev",
    "ebitda",
    "tot_debt",
    "cash"
  ],
  "onet-21323-evaluate-financial-reporting-accounting-collectio": [
    "controls",
    "passed",
    "defic",
    "max_def"
  ],
  "onet-21326-review-collection-reports-status-collections": [
    "billed",
    "collected",
    "past_due"
  ],
  "onet-21327-establish-custody-control-assets-records": [
    "assets",
    "vaulted",
    "audited"
  ],
  "onet-21329-review-reports-securities-transactions-price": [
    "shares",
    "buy_px",
    "sell_px",
    "comm_c"
  ],
  "onet-21345-analyze-aspects-corporate-logistics-most": [
    "shipments",
    "on_time",
    "damaged",
    "frt_spend"
  ],
  "onet-21349-analyze-financial-impact-proposed-logistics": [
    "cur_ann",
    "new_ann",
    "trans_c"
  ],
  "onet-21357-analyze-expenditures-financial-develop-plans": [
    "opex_y1",
    "capex_y1",
    "rev_y1",
    "cap_bps"
  ],
  "onet-21380-maintain-financial-operational-production-employm": [
    "acres",
    "yield_ac",
    "px_unit",
    "cost_ac"
  ],
  "onet-21392-types-quantities-crops-plants-livestock": [
    "tot_ac",
    "corn_ac",
    "soy_ac",
    "corn_net",
    "soy_net"
  ],
  "onet-21416-write-budgets-plan-recreational-programs": [
    "parts",
    "fee_part",
    "staff_c",
    "eq_c"
  ],
  "onet-21469-monitor-costs-incurred-project-staff": [
    "budget",
    "hrs_used",
    "hr_rate",
    "non_lab"
  ],
  "onet-21478-report-project-status-budget-resources": [
    "plan_v",
    "earn_v",
    "act_c"
  ],
  "onet-21637-calculate-amount-debt-funds-available": [
    "debt",
    "avail_mo",
    "reserve_c"
  ],
  "onet-21642-establish-payment-priorities-according-credit": [
    "bal_a",
    "apr_a",
    "bal_b",
    "apr_b"
  ],
  "onet-21645-match-individuals-needs-eligibility-available": [
    "need_c",
    "grant_c",
    "loan_c",
    "efc_c"
  ],
  "onet-2563-monitor-bank-vaults-cash-balances": [
    "open_c",
    "dep_c",
    "wdr_c",
    "counted_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21317-examine-evaluate-process-loan-applications": [
    "collat",
    "dti_bps",
    "fico",
    "loan_amt"
  ],
  "onet-21318-approve-reject-coordinate-approval-rejection": [
    "cur_debt",
    "ebitda",
    "max_lev_x10",
    "req_lim"
  ],
  "onet-21320-prepare-financial-regulatory-reports-required": [
    "min_bps",
    "rwa_c",
    "tier1_c"
  ],
  "onet-21321-develop-analyze-assess-current-future": [
    "cash",
    "ebitda",
    "rev",
    "tot_debt"
  ],
  "onet-21323-evaluate-financial-reporting-accounting-collectio": [
    "controls",
    "defic",
    "max_def",
    "passed"
  ],
  "onet-21326-review-collection-reports-status-collections": [
    "billed",
    "collected",
    "past_due"
  ],
  "onet-21327-establish-custody-control-assets-records": [
    "assets",
    "audited",
    "vaulted"
  ],
  "onet-21329-review-reports-securities-transactions-price": [
    "buy_px",
    "comm_c",
    "sell_px",
    "shares"
  ],
  "onet-21345-analyze-aspects-corporate-logistics-most": [
    "damaged",
    "frt_spend",
    "on_time",
    "shipments"
  ],
  "onet-21349-analyze-financial-impact-proposed-logistics": [
    "cur_ann",
    "new_ann",
    "trans_c"
  ],
  "onet-21357-analyze-expenditures-financial-develop-plans": [
    "cap_bps",
    "capex_y1",
    "opex_y1",
    "rev_y1"
  ],
  "onet-21380-maintain-financial-operational-production-employm": [
    "acres",
    "cost_ac",
    "px_unit",
    "yield_ac"
  ],
  "onet-21392-types-quantities-crops-plants-livestock": [
    "corn_ac",
    "corn_net",
    "soy_ac",
    "soy_net",
    "tot_ac"
  ],
  "onet-21416-write-budgets-plan-recreational-programs": [
    "eq_c",
    "fee_part",
    "parts",
    "staff_c"
  ],
  "onet-21469-monitor-costs-incurred-project-staff": [
    "budget",
    "hr_rate",
    "hrs_used",
    "non_lab"
  ],
  "onet-21478-report-project-status-budget-resources": [
    "act_c",
    "earn_v",
    "plan_v"
  ],
  "onet-21637-calculate-amount-debt-funds-available": [
    "avail_mo",
    "debt",
    "reserve_c"
  ],
  "onet-21642-establish-payment-priorities-according-credit": [
    "apr_a",
    "apr_b",
    "bal_a",
    "bal_b"
  ],
  "onet-21645-match-individuals-needs-eligibility-available": [
    "efc_c",
    "grant_c",
    "loan_c",
    "need_c"
  ],
  "onet-2563-monitor-bank-vaults-cash-balances": [
    "counted_c",
    "dep_c",
    "open_c",
    "wdr_c"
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

    def fn_render_ln_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        la = u.int_in(d["loan_amt"], 1, 10**12)
        cl = u.int_in(d["collat"], 1, 10**12)
        fc = u.int_in(d["fico"], 300, 850)
        dt = u.int_in(d["dti_bps"], 0, 10000)
        if None in (la, cl, fc, dt):
            return u.inv(tid, "bad_input")
        ltv = u.div_he(la * 10000, cl)
        buf = max(0, cl - la)
        return {
            "task_id": tid,
            "status": "valid",
            "ltv_bps": ltv,
            "equity_buf": buf,
            "eligible": ltv <= 8000 and fc >= 660 and dt <= 4300,
        }

    def fn_render_loc_dec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rl = u.int_in(d["req_lim"], 1, 10**12)
        eb = u.int_in(d["ebitda"], 1, 10**12)
        cd = u.int_in(d["cur_debt"], 0, 10**12)
        ml = u.int_in(d["max_lev_x10"], 5, 200)
        if None in (rl, eb, cd, ml):
            return u.inv(tid, "bad_input")
        td = cd + rl
        lv = u.div_he(td * 10, eb)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_debt": td,
            "lev_x10": lv,
            "approve": lv <= ml,
        }

    def fn_render_reg_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        t1 = u.int_in(d["tier1_c"], 1, 10**13)
        rw = u.int_in(d["rwa_c"], 1, 10**13)
        mb = u.int_in(d["min_bps"], 100, 3000)
        if None in (t1, rw, mb):
            return u.inv(tid, "bad_input")
        ct = u.div_he(t1 * 10000, rw)
        return {
            "task_id": tid,
            "status": "valid",
            "cet1_bps": ct,
            "buf_bps": ct - mb,
            "compliant": ct >= mb,
        }

    def fn_render_frm_sts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rv = u.int_in(d["rev"], 1, 10**13)
        eb = u.int_in(d["ebitda"], 1, 10**12)
        td = u.int_in(d["tot_debt"], 0, 10**13)
        cs = u.int_in(d["cash"], 0, 10**13)
        if None in (rv, eb, td, cs):
            return u.inv(tid, "bad_input")
        nd = td - cs
        mg = u.div_he(eb * 10000, rv)
        lv = u.div_he(nd * 10, eb)
        return {
            "task_id": tid,
            "status": "valid",
            "net_debt": nd,
            "mgn_bps": mg,
            "nd_ebitda_x10": lv,
        }

    def fn_render_rpt_ctl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["controls"], 1, 10**5)
        ps = u.int_in(d["passed"], 0, 10**5)
        df = u.int_in(d["defic"], 0, 10**5)
        md = u.int_in(d["max_def"], 0, 10**5)
        if None in (ct, ps, df, md) or ps > ct:
            return u.inv(tid, "bad_input")
        pb = u.div_he(ps * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": ct - ps,
            "pass_bps": pb,
            "effective": df <= md and ps == ct,
        }

    RENDER_FNS = {
        "onet-21317-examine-evaluate-process-loan-applications": fn_render_ln_evl,
        "onet-21318-approve-reject-coordinate-approval-rejection": fn_render_loc_dec,
        "onet-21320-prepare-financial-regulatory-reports-required": fn_render_reg_rpt,
        "onet-21321-develop-analyze-assess-current-future": fn_render_frm_sts,
        "onet-21323-evaluate-financial-reporting-accounting-collectio": fn_render_rpt_ctl,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_col_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["billed"], 1, 10**12)
        cl = u.int_in(d["collected"], 0, 10**12)
        pd = u.int_in(d["past_due"], 0, 10**12)
        if None in (bl, cl, pd) or cl > bl or pd > bl - cl:
            return u.inv(tid, "bad_input")
        ob = bl - cl
        cb = u.div_he(cl * 10000, bl)
        db = u.div_he(pd * 10000, bl)
        return {
            "task_id": tid,
            "status": "valid",
            "out_bal": ob,
            "coll_bps": cb,
            "delinq_bps": db,
        }

    def fn_render_cus_ctl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        as_ = u.int_in(d["assets"], 1, 10**6)
        vl = u.int_in(d["vaulted"], 0, 10**6)
        au = u.int_in(d["audited"], 0, 10**6)
        if None in (as_, vl, au) or vl > as_ or au > as_:
            return u.inv(tid, "bad_input")
        uv = as_ - vl
        ua = as_ - au
        return {
            "task_id": tid,
            "status": "valid",
            "unvault": uv,
            "unaudit": ua,
            "secured": uv == 0 and ua == 0,
        }

    def fn_render_sec_trd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shares"], 1, 10**7)
        bp = u.int_in(d["buy_px"], 1, 10**7)
        sp = u.int_in(d["sell_px"], 1, 10**7)
        cm = u.int_in(d["comm_c"], 0, 10**9)
        if None in (sh, bp, sp, cm):
            return u.inv(tid, "bad_input")
        gp = sh * (sp - bp)
        np = gp - cm
        rb = u.div_he(np * 10000, sh * bp)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_pnl": gp,
            "net_pnl": np,
            "ret_bps": rb,
        }

    def fn_render_crp_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shipments"], 1, 10**7)
        ot = u.int_in(d["on_time"], 0, 10**7)
        dm = u.int_in(d["damaged"], 0, 10**7)
        fs = u.int_in(d["frt_spend"], 1, 10**12)
        if None in (sh, ot, dm, fs) or ot > sh or dm > sh:
            return u.inv(tid, "bad_input")
        ob = u.div_he(ot * 10000, sh)
        af = u.div_he(fs, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "otd_bps": ob,
            "avg_frt": af,
            "clean_ops": ob >= 9500 and dm == 0,
        }

    def fn_render_log_imp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ca = u.int_in(d["cur_ann"], 1, 10**12)
        na = u.int_in(d["new_ann"], 1, 10**12)
        tc = u.int_in(d["trans_c"], 0, 10**11)
        if None in (ca, na, tc):
            return u.inv(tid, "bad_input")
        sv = ca - na
        y1 = sv - tc
        return {
            "task_id": tid,
            "status": "valid",
            "ann_sav": sv,
            "yr1_net": y1,
            "adopt": y1 > 0,
        }

    RENDER_FNS = {
        "onet-21326-review-collection-reports-status-collections": fn_render_col_rpt,
        "onet-21327-establish-custody-control-assets-records": fn_render_cus_ctl,
        "onet-21329-review-reports-securities-transactions-price": fn_render_sec_trd,
        "onet-21345-analyze-aspects-corporate-logistics-most": fn_render_crp_log,
        "onet-21349-analyze-financial-impact-proposed-logistics": fn_render_log_imp,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_exp_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ox = u.int_in(d["opex_y1"], 0, 10**12)
        cx = u.int_in(d["capex_y1"], 0, 10**12)
        rv = u.int_in(d["rev_y1"], 1, 10**12)
        cb = u.int_in(d["cap_bps"], 1, 10000)
        if None in (ox, cx, rv, cb):
            return u.inv(tid, "bad_input")
        te = ox + cx
        eb = u.div_he(te * 10000, rv)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_exp": te,
            "exp_bps": eb,
            "within_pol": eb <= cb,
        }

    def fn_render_frm_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["acres"], 1, 10**6)
        ya = u.int_in(d["yield_ac"], 1, 10000)
        pu = u.int_in(d["px_unit"], 1, 10**7)
        ca = u.int_in(d["cost_ac"], 1, 10**8)
        if None in (ac, ya, pu, ca):
            return u.inv(tid, "bad_input")
        tu = ac * ya
        rv = tu * pu
        cs = ac * ca
        return {
            "task_id": tid,
            "status": "valid",
            "tot_units": tu,
            "gross_rev": rv,
            "net_farm": rv - cs,
        }

    def fn_render_crp_mix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ta = u.int_in(d["tot_ac"], 1, 10**6)
        ca = u.int_in(d["corn_ac"], 0, 10**6)
        sa = u.int_in(d["soy_ac"], 0, 10**6)
        cn = u.int_in(d["corn_net"], 0, 10**8)
        sn = u.int_in(d["soy_net"], 0, 10**8)
        if None in (ta, ca, sa, cn, sn) or ca + sa > ta:
            return u.inv(tid, "bad_input")
        un = ta - ca - sa
        tn = ca * cn + sa * sn
        na = u.div_he(tn, ta)
        return {
            "task_id": tid,
            "status": "valid",
            "unplanted": un,
            "tot_net": tn,
            "net_per_ac": na,
        }

    def fn_render_rec_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts"], 1, 10**5)
        fp = u.int_in(d["fee_part"], 0, 10**7)
        sc = u.int_in(d["staff_c"], 0, 10**10)
        ec = u.int_in(d["eq_c"], 0, 10**10)
        if None in (pt, fp, sc, ec):
            return u.inv(tid, "bad_input")
        rv = pt * fp
        cs = sc + ec
        sb = max(0, cs - rv)
        return {
            "task_id": tid,
            "status": "valid",
            "prog_rev": rv,
            "subsidy": sb,
            "self_fund": rv >= cs,
        }

    def fn_render_prj_cst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["budget"], 1, 10**11)
        hu = u.int_in(d["hrs_used"], 0, 10**6)
        hr = u.int_in(d["hr_rate"], 1, 10**7)
        nl = u.int_in(d["non_lab"], 0, 10**11)
        if None in (bg, hu, hr, nl):
            return u.inv(tid, "bad_input")
        sp = hu * hr + nl
        return {
            "task_id": tid,
            "status": "valid",
            "spent": sp,
            "rem_bud": bg - sp,
            "over_bud": sp > bg,
        }

    RENDER_FNS = {
        "onet-21357-analyze-expenditures-financial-develop-plans": fn_render_exp_pln,
        "onet-21380-maintain-financial-operational-production-employm": fn_render_frm_rec,
        "onet-21392-types-quantities-crops-plants-livestock": fn_render_crp_mix,
        "onet-21416-write-budgets-plan-recreational-programs": fn_render_rec_bud,
        "onet-21469-monitor-costs-incurred-project-staff": fn_render_prj_cst,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_prj_sts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pv = u.int_in(d["plan_v"], 1, 10**12)
        ev = u.int_in(d["earn_v"], 0, 10**12)
        ac = u.int_in(d["act_c"], 1, 10**12)
        if None in (pv, ev, ac):
            return u.inv(tid, "bad_input")
        cpi = u.div_he(ev * 100, ac)
        spi = u.div_he(ev * 100, pv)
        return {
            "task_id": tid,
            "status": "valid",
            "cpi_x100": cpi,
            "spi_x100": spi,
            "green": cpi >= 95 and spi >= 95,
        }

    def fn_render_dbt_liq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        db = u.int_in(d["debt"], 1, 10**12)
        am = u.int_in(d["avail_mo"], 1, 10**10)
        rc = u.int_in(d["reserve_c"], 0, 10**12)
        if None in (db, am, rc):
            return u.inv(tid, "bad_input")
        nd = max(0, db - rc)
        ms = u.div_he(nd, am)
        return {
            "task_id": tid,
            "status": "valid",
            "net_debt": nd,
            "mos_pay": ms,
            "instant": rc >= db,
        }

    def fn_render_pay_pri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ba = u.int_in(d["bal_a"], 1, 10**11)
        aa = u.int_in(d["apr_a"], 0, 5000)
        bb = u.int_in(d["bal_b"], 1, 10**11)
        ab = u.int_in(d["apr_b"], 0, 5000)
        if None in (ba, aa, bb, ab):
            return u.inv(tid, "bad_input")
        ia = u.div_he(ba * aa, 120000)
        ib = u.div_he(bb * ab, 120000)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_mo_int": ia + ib,
            "pay_a_first": aa >= ab,
            "rate_gap_bps": abs(aa - ab),
        }

    def fn_render_aid_mch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nc = u.int_in(d["need_c"], 1, 10**10)
        gc = u.int_in(d["grant_c"], 0, 10**10)
        lc = u.int_in(d["loan_c"], 0, 10**10)
        ec = u.int_in(d["efc_c"], 0, 10**10)
        if None in (nc, gc, lc, ec):
            return u.inv(tid, "bad_input")
        ta = gc + lc
        un = max(0, nc - ec - ta)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_aid": ta,
            "unmet_need": un,
            "fully_met": un == 0,
        }

    def fn_render_vlt_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["open_c"], 0, 10**12)
        dc = u.int_in(d["dep_c"], 0, 10**12)
        wc = u.int_in(d["wdr_c"], 0, 10**12)
        cc = u.int_in(d["counted_c"], 0, 10**12)
        if None in (oc, dc, wc, cc) or wc > oc + dc:
            return u.inv(tid, "bad_input")
        ex = oc + dc - wc
        vc = cc - ex
        return {
            "task_id": tid,
            "status": "valid",
            "exp_cash": ex,
            "var_cents": vc,
            "balanced": vc == 0,
        }

    RENDER_FNS = {
        "onet-21478-report-project-status-budget-resources": fn_render_prj_sts,
        "onet-21637-calculate-amount-debt-funds-available": fn_render_dbt_liq,
        "onet-21642-establish-payment-priorities-according-credit": fn_render_pay_pri,
        "onet-21645-match-individuals-needs-eligibility-available": fn_render_aid_mch,
        "onet-2563-monitor-bank-vaults-cash-balances": fn_render_vlt_mon,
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
