#!/usr/bin/env python3
"""Deterministic renderer for onet-2425-read-catalogs-microfiche-viewers-computer."""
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

    def fn_render_cat_stk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["prt_tot"], 1, 5000)
        fc = u.int_in(d["fnd_cnt"], 0, 5000)
        po = u.int_in(d["prc_ok"], 0, 5000)
        sc = u.int_in(d["stk_cnt"], 0, 5000)
        if None in (pt, fc, po, sc) or fc > pt or po > fc or sc > fc:
            return u.inv(tid, "bad_input")
        gap = pt - fc
        fbps = u.div_he(sc * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "unmat": gap,
            "stk_bps": fbps,
            "cat_ok": gap == 0 and po == pt and sc == pt,
        }

    def fn_render_sls_slp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sub_cts"], 100, 10**8)
        tb = u.int_in(d["tax_bps"], 0, 2000)
        dc = u.int_in(d["dep_cts"], 0, 10**8)
        dr = u.int_in(d["due_rpt"], -10**8, 2 * 10**8)
        if None in (sc, tb, dc, dr):
            return u.inv(tid, "bad_input")
        tax = u.div_he(sc * tb, 10000)
        due = sc + tax - dc
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cts": tax,
            "due_cts": due,
            "tie_ok": due == dr,
        }

    def fn_render_acc_bas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["ret_cnt"], 0, 10000)
        bc = u.int_in(d["bas_cnt"], 1, 10000)
        nw = u.int_in(d["new_cnt"], 0, 10000)
        nt = u.int_in(d["new_tgt"], 1, 10000)
        if None in (rc, bc, nw, nt) or rc > bc:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rc * 10000, bc)
        ngap = max(0, nt - nw)
        return {
            "task_id": tid,
            "status": "valid",
            "ret_bps": rbps,
            "new_gap": ngap,
            "acc_ok": rbps >= 9000 and ngap == 0,
        }

    def fn_render_cor_acc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["msg_tot"], 1, 50000)
        cc = u.int_in(d["cls_cnt"], 0, 50000)
        sc = u.int_in(d["sla_cnt"], 0, 50000)
        od = u.int_in(d["ovr_day"], 0, 365)
        if None in (mt, cc, sc, od) or cc > mt or sc > cc:
            return u.inv(tid, "bad_input")
        opn = mt - cc
        sbps = u.div_he(sc * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": opn,
            "sla_bps": sbps,
            "cor_ok": opn == 0 and sbps >= 9500 and od == 0,
        }

    def fn_render_prm_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["ast_req"], 1, 500)
        ao = u.int_in(d["ast_ok"], 0, 500)
        bc = u.int_in(d["bgt_cts"], 100, 10**9)
        sc = u.int_in(d["spn_cts"], 0, 10**9)
        if None in (ar, ao, bc, sc) or ao > ar:
            return u.inv(tid, "bad_input")
        ag = ar - ao
        rem = bc - sc
        return {
            "task_id": tid,
            "status": "valid",
            "ast_gap": ag,
            "bgt_rem": rem,
            "kit_ok": ag == 0 and rem >= 0,
        }

    RENDER_FNS = {
        "onet-2425-read-catalogs-microfiche-viewers-computer": fn_render_cat_stk,
        "onet-2429-prepare-sales-slips-sales-contracts": fn_render_sls_slp,
        "onet-4581-maintain-assigned-account-bases-while": fn_render_acc_bas,
        "onet-4582-process-correspondence-paperwork-accounts": fn_render_cor_acc,
        "onet-4592-prepare-promotional-plans-sales-literature": fn_render_prm_pln,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_sls_out(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mr = u.int_in(d["mod_req"], 1, 100)
        mo = u.int_in(d["mod_ok"], 0, 100)
        sc = u.int_in(d["stf_cnt"], 1, 5000)
        rd = u.int_in(d["rev_day"], 0, 1000)
        if None in (mr, mo, sc, rd) or mo > mr:
            return u.inv(tid, "bad_input")
        gap = mr - mo
        bps = u.div_he(mo * 10000, mr)
        return {
            "task_id": tid,
            "status": "valid",
            "mod_gap": gap,
            "cov_bps": bps,
            "out_ok": gap == 0 and rd <= 90,
        }

    def fn_render_prs_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["prs_tot"], 1, 50000)
        ao = u.int_in(d["adr_ok"], 0, 50000)
        bc = u.int_in(d["buy_cnt"], 0, 50000)
        pc = u.int_in(d["pos_cnt"], 0, 50000)
        if None in (pt, ao, bc, pc) or ao > pt or bc > pt or pc > pt:
            return u.inv(tid, "bad_input")
        bbps = u.div_he(bc * 10000, pt)
        pbps = u.div_he(pc * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "buy_bps": bbps,
            "pos_bps": pbps,
            "log_ok": ao == pt,
        }

    def fn_render_scr_adj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ca = u.int_in(d["call_a"], 1, 50000)
        wa = u.int_in(d["win_a"], 0, 50000)
        cb = u.int_in(d["call_b"], 1, 50000)
        wb = u.int_in(d["win_b"], 0, 50000)
        if None in (ca, wa, cb, wb) or wa > ca or wb > cb:
            return u.inv(tid, "bad_input")
        ra = u.div_he(wa * 10000, ca)
        rb = u.div_he(wb * 10000, cb)
        lift = rb - ra
        return {
            "task_id": tid,
            "status": "valid",
            "rat_a": ra,
            "rat_b": rb,
            "lift_bps": lift,
            "use_b": lift > 0,
        }

    def fn_render_cnt_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["ord_tot"], 1, 50000)
        lo = u.int_in(d["lnk_ok"], 0, 50000)
        dc = u.int_in(d["dup_cnt"], 0, 50000)
        so = u.int_in(d["syn_ok"], 0, 50000)
        if None in (ot, lo, dc, so) or lo > ot or so > ot:
            return u.inv(tid, "bad_input")
        gs = (ot - lo) + (ot - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "rec_ok": gs == 0 and dc == 0,
        }

    def fn_render_svc_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["ord_tot"], 1, 50000)
        sc = u.int_in(d["sat_cnt"], 0, 50000)
        dc = u.int_in(d["def_cnt"], 0, 50000)
        ec = u.int_in(d["esc_cnt"], 0, 50000)
        if None in (ot, sc, dc, ec) or sc > ot or dc > ot:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sc * 10000, ot)
        dbps = u.div_he(dc * 10000, ot)
        return {
            "task_id": tid,
            "status": "valid",
            "sat_bps": sbps,
            "def_bps": dbps,
            "svc_ok": sbps >= 9500 and dbps <= 100 and ec == 0,
        }

    RENDER_FNS = {
        "onet-4598-write-sales-outlines-use-staff": fn_render_sls_out,
        "onet-4622-record-names-addresses-purchases-reactions": fn_render_prs_log,
        "onet-4623-adjust-sales-scripts-better-target": fn_render_scr_adj,
        "onet-4627-maintain-records-contacts-accounts-orders": fn_render_cnt_rec,
        "onet-658-monitor-sales-customers-receive-satisfactory": fn_render_svc_mon,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_dem_est(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bq = u.int_in(d["base_qty"], 1, 10**6)
        gb = u.int_in(d["grw_bps"], -5000, 20000)
        bf = u.int_in(d["buf_qty"], 0, 10**6)
        sq = u.int_in(d["stk_qty"], 0, 10**7)
        if None in (bq, gb, bf, sq):
            return u.inv(tid, "bad_input")
        fc = u.div_he(bq * (10000 + gb), 10000) + bf
        ord_q = max(0, fc - sq)
        return {
            "task_id": tid,
            "status": "valid",
            "fc_qty": fc,
            "ord_qty": ord_q,
            "stk_ok": ord_q == 0,
        }

    def fn_render_inv_bgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["beg_qty"], 0, 10**7)
        rc = u.int_in(d["rcv_qty"], 0, 10**7)
        sl = u.int_in(d["sld_qty"], 0, 10**7)
        er = u.int_in(d["end_rpt"], 0, 2 * 10**7)
        if None in (bg, rc, sl, er) or sl > bg + rc:
            return u.inv(tid, "bad_input")
        exp = bg + rc - sl
        shr = exp - er
        return {
            "task_id": tid,
            "status": "valid",
            "exp_qty": exp,
            "var_qty": shr,
            "tie_ok": shr == 0,
        }

    def fn_render_crd_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["exp_cts"], 0, 10**9)
        lc = u.int_in(d["lim_cts"], 100, 10**9)
        a9 = u.int_in(d["ar90_cts"], 0, 10**9)
        at = u.int_in(d["ar_tot"], 100, 10**9)
        if None in (ec, lc, a9, at) or a9 > at:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(ec * 10000, lc)
        abps = u.div_he(a9 * 10000, at)
        return {
            "task_id": tid,
            "status": "valid",
            "use_bps": ubps,
            "ar90_bps": abps,
            "pol_ok": ec <= lc and abps <= 500,
        }

    def fn_render_rnt_frm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["day_cnt"], 1, 365)
        rc = u.int_in(d["rate_ct"], 100, 10**6)
        dp = u.int_in(d["dep_cts"], 0, 10**7)
        lo = u.int_in(d["lic_ok"], 0, 1)
        if None in (dc, rc, dp, lo):
            return u.inv(tid, "bad_input")
        rnt = dc * rc
        tot = rnt + dp
        return {
            "task_id": tid,
            "status": "valid",
            "rnt_cts": rnt,
            "tot_cts": tot,
            "rnt_ok": lo == 1 and dp >= rc,
        }

    def fn_render_prm_knw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lst_cts"], 100, 10**8)
        pb = u.int_in(d["prm_bps"], 0, 8000)
        ed = u.int_in(d["ex_day"], 1, 50000)
        cd = u.int_in(d["cur_day"], 1, 60000)
        if None in (lc, pb, ed, cd):
            return u.inv(tid, "bad_input")
        act = cd <= ed
        dsc = u.div_he(lc * pb, 10000) if act else 0
        return {
            "task_id": tid,
            "status": "valid",
            "dsc_cts": dsc,
            "net_cts": lc - dsc,
            "prm_act": act,
        }

    RENDER_FNS = {
        "onet-670-estimate-consumer-demand-types-amounts": fn_render_dem_est,
        "onet-673-review-inventory-sales-records-prepare": fn_render_inv_bgt,
        "onet-676-establish-credit-policies-operating": fn_render_crd_pol,
        "onet-684-prepare-rental-forms-obtaining-customer": fn_render_rnt_frm,
        "onet-696-maintain-knowledge-current-sales-promotions": fn_render_prm_knw,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_pos_pay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["itm_cts"], 100, 10**8)
        tb = u.int_in(d["tax_bps"], 0, 2000)
        tc = u.int_in(d["tnd_cts"], 0, 2 * 10**8)
        dc = u.int_in(d["dsc_cts"], 0, 10**8)
        if None in (ic, tb, tc, dc) or dc > ic:
            return u.inv(tid, "bad_input")
        net = ic - dc
        tax = u.div_he(net * tb, 10000)
        tot = net + tax
        chg = max(0, tc - tot)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": tot,
            "chg_cts": chg,
            "paid_ok": tc >= tot,
        }

    def fn_render_sls_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sls_tot"], 1, 50000)
        ro = u.int_in(d["rec_ok"], 0, 50000)
        io = u.int_in(d["inv_ok"], 0, 50000)
        ag = u.int_in(d["aud_gap"], 0, 50000)
        if None in (st, ro, io, ag) or ro > st or io > st:
            return u.inv(tid, "bad_input")
        gs = (st - ro) + (st - io)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "rec_pass": gs == 0 and ag == 0,
        }

    def fn_render_day_bal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["opn_cts"], 0, 10**8)
        sl = u.int_in(d["sls_cts"], 0, 10**8)
        ou = u.int_in(d["out_cts"], 0, 10**8)
        cl = u.int_in(d["cls_cts"], 0, 2 * 10**8)
        if None in (op, sl, ou, cl):
            return u.inv(tid, "bad_input")
        exp = op + sl - ou
        var = cl - exp
        return {
            "task_id": tid,
            "status": "valid",
            "exp_cts": exp,
            "var_cts": var,
            "bal_ok": var == 0,
        }

    def fn_render_trd_alw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["val_cts"], 100, 10**8)
        dc = u.int_in(d["ded_cts"], 0, 10**8)
        cp = u.int_in(d["cap_cts"], 100, 10**8)
        qc = u.int_in(d["qte_cts"], 0, 10**8)
        if None in (vc, dc, cp, qc):
            return u.inv(tid, "bad_input")
        alw = min(max(0, vc - dc), cp)
        return {
            "task_id": tid,
            "status": "valid",
            "alw_cts": alw,
            "qte_ok": qc <= alw,
        }

    def fn_render_trv_pay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trn_cts"], 0, 10**8)
        ld = u.int_in(d["lod_cts"], 0, 10**8)
        fc = u.int_in(d["fee_cts"], 0, 10**7)
        cc = u.int_in(d["col_cts"], 0, 3 * 10**8)
        if None in (tr, ld, fc, cc):
            return u.inv(tid, "bad_input")
        tot = tr + ld + fc
        due = max(0, tot - cc)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": tot,
            "due_cts": due,
            "col_ok": due == 0,
        }

    RENDER_FNS = {
        "onet-697-compute-sales-prices-total-purchases": fn_render_pos_pay,
        "onet-698-maintain-records-sales": fn_render_sls_rec,
        "onet-7005-reconcile-daily-summaries-transactions-balance": fn_render_day_bal,
        "onet-714-estimate-quote-trade-allowances": fn_render_trd_alw,
        "onet-737-collect-payment-transportation-accommodations-custo": fn_render_trv_pay,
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
