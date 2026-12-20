#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2425-read-catalogs-microfiche-viewers-computer."""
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
  "onet-2425-read-catalogs-microfiche-viewers-computer": "onet-2425-read-catalogs-microfiche-viewers-computer",
  "onet-2429-prepare-sales-slips-sales-contracts": "onet-2429-prepare-sales-slips-sales-contracts",
  "onet-4581-maintain-assigned-account-bases-while": "onet-4581-maintain-assigned-account-bases-while",
  "onet-4582-process-correspondence-paperwork-accounts": "onet-4582-process-correspondence-paperwork-accounts",
  "onet-4592-prepare-promotional-plans-sales-literature": "onet-4592-prepare-promotional-plans-sales-literature",
  "onet-4598-write-sales-outlines-use-staff": "onet-4598-write-sales-outlines-use-staff",
  "onet-4622-record-names-addresses-purchases-reactions": "onet-4622-record-names-addresses-purchases-reactions",
  "onet-4623-adjust-sales-scripts-better-target": "onet-4623-adjust-sales-scripts-better-target",
  "onet-4627-maintain-records-contacts-accounts-orders": "onet-4627-maintain-records-contacts-accounts-orders",
  "onet-658-monitor-sales-customers-receive-satisfactory": "onet-658-monitor-sales-customers-receive-satisfactory",
  "onet-670-estimate-consumer-demand-types-amounts": "onet-670-estimate-consumer-demand-types-amounts",
  "onet-673-review-inventory-sales-records-prepare": "onet-673-review-inventory-sales-records-prepare",
  "onet-676-establish-credit-policies-operating": "onet-676-establish-credit-policies-operating",
  "onet-684-prepare-rental-forms-obtaining-customer": "onet-684-prepare-rental-forms-obtaining-customer",
  "onet-696-maintain-knowledge-current-sales-promotions": "onet-696-maintain-knowledge-current-sales-promotions",
  "onet-697-compute-sales-prices-total-purchases": "onet-697-compute-sales-prices-total-purchases",
  "onet-698-maintain-records-sales": "onet-698-maintain-records-sales",
  "onet-7005-reconcile-daily-summaries-transactions-balance": "onet-7005-reconcile-daily-summaries-transactions-balance",
  "onet-714-estimate-quote-trade-allowances": "onet-714-estimate-quote-trade-allowances",
  "onet-737-collect-payment-transportation-accommodations-custo": "onet-737-collect-payment-transportation-accommodations-custo"
}
REQ_FIELDS = {
  "onet-2425-read-catalogs-microfiche-viewers-computer": [
    "prt_tot",
    "fnd_cnt",
    "prc_ok",
    "stk_cnt"
  ],
  "onet-2429-prepare-sales-slips-sales-contracts": [
    "sub_cts",
    "tax_bps",
    "dep_cts",
    "due_rpt"
  ],
  "onet-4581-maintain-assigned-account-bases-while": [
    "ret_cnt",
    "bas_cnt",
    "new_cnt",
    "new_tgt"
  ],
  "onet-4582-process-correspondence-paperwork-accounts": [
    "msg_tot",
    "cls_cnt",
    "sla_cnt",
    "ovr_day"
  ],
  "onet-4592-prepare-promotional-plans-sales-literature": [
    "ast_req",
    "ast_ok",
    "bgt_cts",
    "spn_cts"
  ],
  "onet-4598-write-sales-outlines-use-staff": [
    "mod_req",
    "mod_ok",
    "stf_cnt",
    "rev_day"
  ],
  "onet-4622-record-names-addresses-purchases-reactions": [
    "prs_tot",
    "adr_ok",
    "buy_cnt",
    "pos_cnt"
  ],
  "onet-4623-adjust-sales-scripts-better-target": [
    "call_a",
    "win_a",
    "call_b",
    "win_b"
  ],
  "onet-4627-maintain-records-contacts-accounts-orders": [
    "ord_tot",
    "lnk_ok",
    "dup_cnt",
    "syn_ok"
  ],
  "onet-658-monitor-sales-customers-receive-satisfactory": [
    "ord_tot",
    "sat_cnt",
    "def_cnt",
    "esc_cnt"
  ],
  "onet-670-estimate-consumer-demand-types-amounts": [
    "base_qty",
    "grw_bps",
    "buf_qty",
    "stk_qty"
  ],
  "onet-673-review-inventory-sales-records-prepare": [
    "beg_qty",
    "rcv_qty",
    "sld_qty",
    "end_rpt"
  ],
  "onet-676-establish-credit-policies-operating": [
    "exp_cts",
    "lim_cts",
    "ar90_cts",
    "ar_tot"
  ],
  "onet-684-prepare-rental-forms-obtaining-customer": [
    "day_cnt",
    "rate_ct",
    "dep_cts",
    "lic_ok"
  ],
  "onet-696-maintain-knowledge-current-sales-promotions": [
    "lst_cts",
    "prm_bps",
    "ex_day",
    "cur_day"
  ],
  "onet-697-compute-sales-prices-total-purchases": [
    "itm_cts",
    "tax_bps",
    "tnd_cts",
    "dsc_cts"
  ],
  "onet-698-maintain-records-sales": [
    "sls_tot",
    "rec_ok",
    "inv_ok",
    "aud_gap"
  ],
  "onet-7005-reconcile-daily-summaries-transactions-balance": [
    "opn_cts",
    "sls_cts",
    "out_cts",
    "cls_cts"
  ],
  "onet-714-estimate-quote-trade-allowances": [
    "val_cts",
    "ded_cts",
    "cap_cts",
    "qte_cts"
  ],
  "onet-737-collect-payment-transportation-accommodations-custo": [
    "trn_cts",
    "lod_cts",
    "fee_cts",
    "col_cts"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2425-read-catalogs-microfiche-viewers-computer": [
    "fnd_cnt",
    "prc_ok",
    "prt_tot",
    "stk_cnt"
  ],
  "onet-2429-prepare-sales-slips-sales-contracts": [
    "dep_cts",
    "due_rpt",
    "sub_cts",
    "tax_bps"
  ],
  "onet-4581-maintain-assigned-account-bases-while": [
    "bas_cnt",
    "new_cnt",
    "new_tgt",
    "ret_cnt"
  ],
  "onet-4582-process-correspondence-paperwork-accounts": [
    "cls_cnt",
    "msg_tot",
    "ovr_day",
    "sla_cnt"
  ],
  "onet-4592-prepare-promotional-plans-sales-literature": [
    "ast_ok",
    "ast_req",
    "bgt_cts",
    "spn_cts"
  ],
  "onet-4598-write-sales-outlines-use-staff": [
    "mod_ok",
    "mod_req",
    "rev_day",
    "stf_cnt"
  ],
  "onet-4622-record-names-addresses-purchases-reactions": [
    "adr_ok",
    "buy_cnt",
    "pos_cnt",
    "prs_tot"
  ],
  "onet-4623-adjust-sales-scripts-better-target": [
    "call_a",
    "call_b",
    "win_a",
    "win_b"
  ],
  "onet-4627-maintain-records-contacts-accounts-orders": [
    "dup_cnt",
    "lnk_ok",
    "ord_tot",
    "syn_ok"
  ],
  "onet-658-monitor-sales-customers-receive-satisfactory": [
    "def_cnt",
    "esc_cnt",
    "ord_tot",
    "sat_cnt"
  ],
  "onet-670-estimate-consumer-demand-types-amounts": [
    "base_qty",
    "buf_qty",
    "grw_bps",
    "stk_qty"
  ],
  "onet-673-review-inventory-sales-records-prepare": [
    "beg_qty",
    "end_rpt",
    "rcv_qty",
    "sld_qty"
  ],
  "onet-676-establish-credit-policies-operating": [
    "ar90_cts",
    "ar_tot",
    "exp_cts",
    "lim_cts"
  ],
  "onet-684-prepare-rental-forms-obtaining-customer": [
    "day_cnt",
    "dep_cts",
    "lic_ok",
    "rate_ct"
  ],
  "onet-696-maintain-knowledge-current-sales-promotions": [
    "cur_day",
    "ex_day",
    "lst_cts",
    "prm_bps"
  ],
  "onet-697-compute-sales-prices-total-purchases": [
    "dsc_cts",
    "itm_cts",
    "tax_bps",
    "tnd_cts"
  ],
  "onet-698-maintain-records-sales": [
    "aud_gap",
    "inv_ok",
    "rec_ok",
    "sls_tot"
  ],
  "onet-7005-reconcile-daily-summaries-transactions-balance": [
    "cls_cts",
    "opn_cts",
    "out_cts",
    "sls_cts"
  ],
  "onet-714-estimate-quote-trade-allowances": [
    "cap_cts",
    "ded_cts",
    "qte_cts",
    "val_cts"
  ],
  "onet-737-collect-payment-transportation-accommodations-custo": [
    "col_cts",
    "fee_cts",
    "lod_cts",
    "trn_cts"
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

    def fn_check_cat_stk(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["prt_tot"], 1, 5000)
        f = u.int_in(d["fnd_cnt"], 0, 5000)
        p = u.int_in(d["prc_ok"], 0, 5000)
        s = u.int_in(d["stk_cnt"], 0, 5000)
        if any(x is None for x in (t, f, p, s)) or f > t or p > f or s > f:
            return u.inv(tid, "bad_input")
        rem = t - f
        pct = rhe(s * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unmat": rem,
            "stk_bps": pct,
            "cat_ok": (3 * t - (f + p + s)) == 0,
        }

    def fn_check_sls_slp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sub_cts"], 100, 10**8)
        b = u.int_in(d["tax_bps"], 0, 2000)
        p = u.int_in(d["dep_cts"], 0, 10**8)
        r = u.int_in(d["due_rpt"], -10**8, 2 * 10**8)
        if any(x is None for x in (s, b, p, r)):
            return u.inv(tid, "bad_input")
        tx = rhe(s * b, 10000)
        bal = (s + tx) - p
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cts": tx,
            "due_cts": bal,
            "tie_ok": abs(bal - r) < 1,
        }

    def fn_check_acc_bas(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ret_cnt"], 0, 10000)
        b = u.int_in(d["bas_cnt"], 1, 10000)
        w = u.int_in(d["new_cnt"], 0, 10000)
        t = u.int_in(d["new_tgt"], 1, 10000)
        if any(x is None for x in (r, b, w, t)) or r > b:
            return u.inv(tid, "bad_input")
        pct = rhe(r * 10000, b)
        short = t - w if t > w else 0
        return {
            "task_id": tid,
            "status": "valid",
            "ret_bps": pct,
            "new_gap": short,
            "acc_ok": (pct > 8999) and not (short >= 1),
        }

    def fn_check_cor_acc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["msg_tot"], 1, 50000)
        c = u.int_in(d["cls_cnt"], 0, 50000)
        s = u.int_in(d["sla_cnt"], 0, 50000)
        o = u.int_in(d["ovr_day"], 0, 365)
        if any(x is None for x in (m, c, s, o)) or c > m or s > c:
            return u.inv(tid, "bad_input")
        rem = m - c
        rate = rhe(s * 10000, m)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": rem,
            "sla_bps": rate,
            "cor_ok": (rem + o) == 0 and (rate > 9499),
        }

    def fn_check_prm_pln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ast_req"], 1, 500)
        o = u.int_in(d["ast_ok"], 0, 500)
        b = u.int_in(d["bgt_cts"], 100, 10**9)
        s = u.int_in(d["spn_cts"], 0, 10**9)
        if any(x is None for x in (r, o, b, s)) or o > r:
            return u.inv(tid, "bad_input")
        un = r - o
        left = b - s
        return {
            "task_id": tid,
            "status": "valid",
            "ast_gap": un,
            "bgt_rem": left,
            "kit_ok": not (un >= 1) and not (left < 0),
        }

    CHECK_FNS = {
        "onet-2425-read-catalogs-microfiche-viewers-computer": fn_check_cat_stk,
        "onet-2429-prepare-sales-slips-sales-contracts": fn_check_sls_slp,
        "onet-4581-maintain-assigned-account-bases-while": fn_check_acc_bas,
        "onet-4582-process-correspondence-paperwork-accounts": fn_check_cor_acc,
        "onet-4592-prepare-promotional-plans-sales-literature": fn_check_prm_pln,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_sls_out(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["mod_req"], 1, 100)
        o = u.int_in(d["mod_ok"], 0, 100)
        s = u.int_in(d["stf_cnt"], 1, 5000)
        v = u.int_in(d["rev_day"], 0, 1000)
        if any(x is None for x in (r, o, s, v)) or o > r:
            return u.inv(tid, "bad_input")
        short = r - o
        pct = rhe(o * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "mod_gap": short,
            "cov_bps": pct,
            "out_ok": not (short >= 1) and not (v > 90),
        }

    def fn_check_prs_log(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["prs_tot"], 1, 50000)
        a = u.int_in(d["adr_ok"], 0, 50000)
        b = u.int_in(d["buy_cnt"], 0, 50000)
        p = u.int_in(d["pos_cnt"], 0, 50000)
        if any(x is None for x in (t, a, b, p)) or a > t or b > t or p > t:
            return u.inv(tid, "bad_input")
        br = rhe(b * 10000, t)
        pr = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "buy_bps": br,
            "pos_bps": pr,
            "log_ok": not (t - a >= 1),
        }

    def fn_check_scr_adj(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["call_a"], 1, 50000)
        w = u.int_in(d["win_a"], 0, 50000)
        b = u.int_in(d["call_b"], 1, 50000)
        v = u.int_in(d["win_b"], 0, 50000)
        if any(x is None for x in (a, w, b, v)) or w > a or v > b:
            return u.inv(tid, "bad_input")
        pa = rhe(w * 10000, a)
        pb = rhe(v * 10000, b)
        chg = pb - pa
        return {
            "task_id": tid,
            "status": "valid",
            "rat_a": pa,
            "rat_b": pb,
            "lift_bps": chg,
            "use_b": chg >= 1,
        }

    def fn_check_cnt_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ord_tot"], 1, 50000)
        l = u.int_in(d["lnk_ok"], 0, 50000)
        p = u.int_in(d["dup_cnt"], 0, 50000)
        s = u.int_in(d["syn_ok"], 0, 50000)
        if any(x is None for x in (t, l, p, s)) or l > t or s > t:
            return u.inv(tid, "bad_input")
        tot = 2 * t - (l + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "rec_ok": (tot + p) == 0,
        }

    def fn_check_svc_mon(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ord_tot"], 1, 50000)
        s = u.int_in(d["sat_cnt"], 0, 50000)
        f = u.int_in(d["def_cnt"], 0, 50000)
        e = u.int_in(d["esc_cnt"], 0, 50000)
        if any(x is None for x in (t, s, f, e)) or s > t or f > t:
            return u.inv(tid, "bad_input")
        sr = rhe(s * 10000, t)
        fr = rhe(f * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "sat_bps": sr,
            "def_bps": fr,
            "svc_ok": (sr > 9499) and not (fr > 100) and not (e >= 1),
        }

    CHECK_FNS = {
        "onet-4598-write-sales-outlines-use-staff": fn_check_sls_out,
        "onet-4622-record-names-addresses-purchases-reactions": fn_check_prs_log,
        "onet-4623-adjust-sales-scripts-better-target": fn_check_scr_adj,
        "onet-4627-maintain-records-contacts-accounts-orders": fn_check_cnt_rec,
        "onet-658-monitor-sales-customers-receive-satisfactory": fn_check_svc_mon,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_dem_est(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["base_qty"], 1, 10**6)
        g = u.int_in(d["grw_bps"], -5000, 20000)
        b = u.int_in(d["buf_qty"], 0, 10**6)
        s = u.int_in(d["stk_qty"], 0, 10**7)
        if any(x is None for x in (q, g, b, s)):
            return u.inv(tid, "bad_input")
        need = rhe(q * (10000 + g), 10000) + b
        buy = need - s if need > s else 0
        return {
            "task_id": tid,
            "status": "valid",
            "fc_qty": need,
            "ord_qty": buy,
            "stk_ok": not (buy >= 1),
        }

    def fn_check_inv_bgt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beg_qty"], 0, 10**7)
        r = u.int_in(d["rcv_qty"], 0, 10**7)
        s = u.int_in(d["sld_qty"], 0, 10**7)
        e = u.int_in(d["end_rpt"], 0, 2 * 10**7)
        if any(x is None for x in (b, r, s, e)) or s > (b + r):
            return u.inv(tid, "bad_input")
        calc = (b + r) - s
        diff = calc - e
        return {
            "task_id": tid,
            "status": "valid",
            "exp_qty": calc,
            "var_qty": diff,
            "tie_ok": abs(diff) < 1,
        }

    def fn_check_crd_pol(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exp_cts"], 0, 10**9)
        l = u.int_in(d["lim_cts"], 100, 10**9)
        p = u.int_in(d["ar90_cts"], 0, 10**9)
        t = u.int_in(d["ar_tot"], 100, 10**9)
        if any(x is None for x in (e, l, p, t)) or p > t:
            return u.inv(tid, "bad_input")
        ur = rhe(e * 10000, l)
        pr = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "use_bps": ur,
            "ar90_bps": pr,
            "pol_ok": not (e > l) and not (pr > 500),
        }

    def fn_check_rnt_frm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["day_cnt"], 1, 365)
        r = u.int_in(d["rate_ct"], 100, 10**6)
        p = u.int_in(d["dep_cts"], 0, 10**7)
        l = u.int_in(d["lic_ok"], 0, 1)
        if any(x is None for x in (k, r, p, l)):
            return u.inv(tid, "bad_input")
        fee = k * r
        due = fee + p
        return {
            "task_id": tid,
            "status": "valid",
            "rnt_cts": fee,
            "tot_cts": due,
            "rnt_ok": (l > 0) and not (p < r),
        }

    def fn_check_prm_knw(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lst_cts"], 100, 10**8)
        p = u.int_in(d["prm_bps"], 0, 8000)
        e = u.int_in(d["ex_day"], 1, 50000)
        c = u.int_in(d["cur_day"], 1, 60000)
        if any(x is None for x in (l, p, e, c)):
            return u.inv(tid, "bad_input")
        live = not (c > e)
        off = rhe(l * p, 10000) if live else 0
        return {
            "task_id": tid,
            "status": "valid",
            "dsc_cts": off,
            "net_cts": l - off,
            "prm_act": live,
        }

    CHECK_FNS = {
        "onet-670-estimate-consumer-demand-types-amounts": fn_check_dem_est,
        "onet-673-review-inventory-sales-records-prepare": fn_check_inv_bgt,
        "onet-676-establish-credit-policies-operating": fn_check_crd_pol,
        "onet-684-prepare-rental-forms-obtaining-customer": fn_check_rnt_frm,
        "onet-696-maintain-knowledge-current-sales-promotions": fn_check_prm_knw,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_pos_pay(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["itm_cts"], 100, 10**8)
        b = u.int_in(d["tax_bps"], 0, 2000)
        t = u.int_in(d["tnd_cts"], 0, 2 * 10**8)
        e = u.int_in(d["dsc_cts"], 0, 10**8)
        if any(x is None for x in (i, b, t, e)) or e > i:
            return u.inv(tid, "bad_input")
        sub = i - e
        tx = rhe(sub * b, 10000)
        due = sub + tx
        back = t - due if t > due else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": due,
            "chg_cts": back,
            "paid_ok": not (t < due),
        }

    def fn_check_sls_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sls_tot"], 1, 50000)
        r = u.int_in(d["rec_ok"], 0, 50000)
        i = u.int_in(d["inv_ok"], 0, 50000)
        a = u.int_in(d["aud_gap"], 0, 50000)
        if any(x is None for x in (s, r, i, a)) or r > s or i > s:
            return u.inv(tid, "bad_input")
        tot = 2 * s - (r + i)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "rec_pass": (tot + a) == 0,
        }

    def fn_check_day_bal(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["opn_cts"], 0, 10**8)
        s = u.int_in(d["sls_cts"], 0, 10**8)
        o = u.int_in(d["out_cts"], 0, 10**8)
        c = u.int_in(d["cls_cts"], 0, 2 * 10**8)
        if any(x is None for x in (p, s, o, c)):
            return u.inv(tid, "bad_input")
        calc = (p + s) - o
        diff = c - calc
        return {
            "task_id": tid,
            "status": "valid",
            "exp_cts": calc,
            "var_cts": diff,
            "bal_ok": abs(diff) < 1,
        }

    def fn_check_trd_alw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["val_cts"], 100, 10**8)
        e = u.int_in(d["ded_cts"], 0, 10**8)
        k = u.int_in(d["cap_cts"], 100, 10**8)
        q = u.int_in(d["qte_cts"], 0, 10**8)
        if any(x is None for x in (v, e, k, q)):
            return u.inv(tid, "bad_input")
        net = v - e if v > e else 0
        lim = k if net > k else net
        return {
            "task_id": tid,
            "status": "valid",
            "alw_cts": lim,
            "qte_ok": not (q > lim),
        }

    def fn_check_trv_pay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["trn_cts"], 0, 10**8)
        l = u.int_in(d["lod_cts"], 0, 10**8)
        f = u.int_in(d["fee_cts"], 0, 10**7)
        c = u.int_in(d["col_cts"], 0, 3 * 10**8)
        if any(x is None for x in (t, l, f, c)):
            return u.inv(tid, "bad_input")
        bil = sum((t, l, f))
        rem = bil - c if bil > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": bil,
            "due_cts": rem,
            "col_ok": not (rem >= 1),
        }

    CHECK_FNS = {
        "onet-697-compute-sales-prices-total-purchases": fn_check_pos_pay,
        "onet-698-maintain-records-sales": fn_check_sls_rec,
        "onet-7005-reconcile-daily-summaries-transactions-balance": fn_check_day_bal,
        "onet-714-estimate-quote-trade-allowances": fn_check_trd_alw,
        "onet-737-collect-payment-transportation-accommodations-custo": fn_check_trv_pay,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Read catalogs, microfiche viewers, or computer displays to determine replacement part stock numbers and prices": "onet-2425-read-catalogs-microfiche-viewers-computer",
  "Prepare sales slips or sales contracts": "onet-2429-prepare-sales-slips-sales-contracts",
  "Maintain assigned account bases while developing new accounts": "onet-4581-maintain-assigned-account-bases-while",
  "Process all correspondence and paperwork related to accounts": "onet-4582-process-correspondence-paperwork-accounts",
  "Prepare promotional plans, sales literature, media kits, and sales contracts, using computer": "onet-4592-prepare-promotional-plans-sales-literature",
  "Write sales outlines for use by staff": "onet-4598-write-sales-outlines-use-staff",
  "Record names, addresses, purchases, and reactions of prospects contacted": "onet-4622-record-names-addresses-purchases-reactions",
  "Adjust sales scripts to better target the needs and interests of specific individuals": "onet-4623-adjust-sales-scripts-better-target",
  "Maintain records of contacts, accounts, and orders": "onet-4627-maintain-records-contacts-accounts-orders",
  "Monitor sales activities to ensure that customers receive satisfactory service and quality goods": "onet-658-monitor-sales-customers-receive-satisfactory",
  "Estimate consumer demand and determine the types and amounts of goods to be sold": "onet-670-estimate-consumer-demand-types-amounts",
  "Review inventory and sales records to prepare reports for management and budget departments": "onet-673-review-inventory-sales-records-prepare",
  "Establish credit policies and operating procedures": "onet-676-establish-credit-policies-operating",
  "Prepare rental forms, obtaining customer signature and other information, such as required licenses": "onet-684-prepare-rental-forms-obtaining-customer",
  "Maintain knowledge of current sales and promotions, policies regarding payment and exchanges": "onet-696-maintain-knowledge-current-sales-promotions",
  "Compute sales prices, total purchases, and receive and process cash or credit payment": "onet-697-compute-sales-prices-total-purchases",
  "Maintain records related to sales": "onet-698-maintain-records-sales",
  "Reconcile daily summaries of transactions to balance books": "onet-7005-reconcile-daily-summaries-transactions-balance",
  "Estimate and quote trade-in allowances": "onet-714-estimate-quote-trade-allowances",
  "Collect payment for transportation and accommodations from customer": "onet-737-collect-payment-transportation-accommodations-custo"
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
