#!/usr/bin/env python3
"""Deterministic renderer for med-x12-835-bpr-trn-routing."""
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
  "med-x12-835-bpr-trn-routing": "med-x12-835-bpr-trn-routing",
  "med-x12-835-cas-carc-rarc-map": "med-x12-835-cas-carc-rarc-map",
  "med-x12-835-clp-balance-proof": "med-x12-835-clp-balance-proof",
  "med-x12-835-crossover-cob-post": "med-x12-835-crossover-cob-post",
  "med-x12-835-mia-moa-sequestration": "med-x12-835-mia-moa-sequestration",
  "med-x12-835-plb-auto-post-rules": "med-x12-835-plb-auto-post-rules",
  "med-x12-835-plb-provider-adj": "med-x12-835-plb-provider-adj",
  "med-x12-835-split-remit-subledger": "med-x12-835-split-remit-subledger",
  "med-x12-835-takeback-reversal-match": "med-x12-835-takeback-reversal-match",
  "med-x12-835-zero-pay-denial-queue": "med-x12-835-zero-pay-denial-queue",
  "med-x12-837-bht-clm05-freq": "med-x12-837-bht-clm05-freq",
  "med-x12-837-billing-payto-addr": "med-x12-837-billing-payto-addr",
  "med-x12-837-clm02-sv-tieout": "med-x12-837-clm02-sv-tieout",
  "med-x12-837-cob-loop-2320-2430": "med-x12-837-cob-loop-2320-2430",
  "med-x12-837-dtp-causality": "med-x12-837-dtp-causality",
  "med-x12-837-hi-pointer-check": "med-x12-837-hi-pointer-check",
  "med-x12-837-hl-tree-verify": "med-x12-837-hl-tree-verify",
  "med-x12-837-ndc-lin-ctp-check": "med-x12-837-ndc-lin-ctp-check",
  "med-x12-837-provider-loops": "med-x12-837-provider-loops",
  "med-x12-837-pwk-attachment-link": "med-x12-837-pwk-attachment-link"
}
REQ_FIELDS = {
  "med-x12-835-bpr-trn-routing": [
    "bpr01",
    "bpr02",
    "bpr04",
    "trn02",
    "payer_npi",
    "payer_tax_id",
    "payee_npi",
    "payee_tax_id"
  ],
  "med-x12-835-cas-carc-rarc-map": [
    "rows"
  ],
  "med-x12-835-clp-balance-proof": [
    "claim_id",
    "billed",
    "paid",
    "claim_cas",
    "services"
  ],
  "med-x12-835-crossover-cob-post": [
    "clp02",
    "claim_id",
    "billed",
    "paid",
    "pr1",
    "pr2",
    "pr3",
    "carrier_name",
    "carrier_id"
  ],
  "med-x12-835-mia-moa-sequestration": [
    "claim_id",
    "setting",
    "remark_code",
    "drg_amount",
    "outlier_amount",
    "allowed",
    "plan_payable",
    "co253"
  ],
  "med-x12-835-plb-auto-post-rules": [
    "bpr02_cents",
    "claim_total_cents",
    "plb_items"
  ],
  "med-x12-835-plb-provider-adj": [
    "bpr02_cents",
    "clp04_cents",
    "plb_items"
  ],
  "med-x12-835-split-remit-subledger": [
    "remit_id"
  ],
  "med-x12-835-takeback-reversal-match": [
    "ledger",
    "reversals",
    "plb_wo"
  ],
  "med-x12-835-zero-pay-denial-queue": [
    "remit_date",
    "payer_windows",
    "claims"
  ],
  "med-x12-837-bht-clm05-freq": [
    "bht02",
    "clm05_3"
  ],
  "med-x12-837-billing-payto-addr": [
    "n3",
    "n4",
    "tax_id"
  ],
  "med-x12-837-clm02-sv-tieout": [
    "claim_type",
    "clm02",
    "sv_amts"
  ],
  "med-x12-837-cob-loop-2320-2430": [
    "amt_d",
    "cas_amts",
    "clm02"
  ],
  "med-x12-837-dtp-causality": [
    "bht04",
    "birth",
    "dtp_096",
    "dtp_431",
    "dtp_435",
    "dtp_472"
  ],
  "med-x12-837-hi-pointer-check": [
    "hi",
    "sv107"
  ],
  "med-x12-837-hl-tree-verify": [
    "hl",
    "sbr02",
    "pat01"
  ],
  "med-x12-837-ndc-lin-ctp-check": [
    "lin02",
    "lin03",
    "ctp04",
    "ctp05"
  ],
  "med-x12-837-provider-loops": [
    "providers"
  ],
  "med-x12-837-pwk-attachment-link": [
    "pwk01",
    "pwk02",
    "pwk06",
    "manifest"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-x12-835-bpr-trn-routing": [
    "bpr01",
    "bpr02",
    "bpr04",
    "payee_npi",
    "payee_tax_id",
    "payer_npi",
    "payer_tax_id",
    "trn02"
  ],
  "med-x12-835-cas-carc-rarc-map": [
    "rows",
    "rows_csv"
  ],
  "med-x12-835-clp-balance-proof": [
    "billed",
    "claim_cas",
    "claim_id",
    "paid",
    "services"
  ],
  "med-x12-835-crossover-cob-post": [
    "billed",
    "carrier_id",
    "carrier_name",
    "claim_id",
    "clp02",
    "paid",
    "pr1",
    "pr2",
    "pr3"
  ],
  "med-x12-835-mia-moa-sequestration": [
    "allowed",
    "claim_id",
    "co253",
    "drg_amount",
    "outlier_amount",
    "plan_payable",
    "remark_code",
    "setting"
  ],
  "med-x12-835-plb-auto-post-rules": [
    "bpr02_cents",
    "claim_total_cents",
    "plb_items"
  ],
  "med-x12-835-plb-provider-adj": [
    "bpr02_cents",
    "clp04_cents",
    "plb_items"
  ],
  "med-x12-835-split-remit-subledger": [
    "remit_id",
    "service_lines",
    "service_lines_csv"
  ],
  "med-x12-835-takeback-reversal-match": [
    "ledger",
    "plb_wo",
    "reversals"
  ],
  "med-x12-835-zero-pay-denial-queue": [
    "claims",
    "payer_windows",
    "remit_date"
  ],
  "med-x12-837-bht-clm05-freq": [
    "bht02",
    "clm05_3",
    "ref_f8"
  ],
  "med-x12-837-billing-payto-addr": [
    "n3",
    "n4",
    "payto_n3",
    "payto_n4",
    "tax_id"
  ],
  "med-x12-837-clm02-sv-tieout": [
    "claim_type",
    "clm02",
    "sv_amts"
  ],
  "med-x12-837-cob-loop-2320-2430": [
    "amt_d",
    "cas_amts",
    "clm02"
  ],
  "med-x12-837-dtp-causality": [
    "bht04",
    "birth",
    "dtp_096",
    "dtp_431",
    "dtp_434",
    "dtp_435",
    "dtp_472"
  ],
  "med-x12-837-hi-pointer-check": [
    "hi",
    "sv107"
  ],
  "med-x12-837-hl-tree-verify": [
    "hl",
    "pat01",
    "sbr02"
  ],
  "med-x12-837-ndc-lin-ctp-check": [
    "ctp04",
    "ctp05",
    "lin02",
    "lin03",
    "ref_xz"
  ],
  "med-x12-837-provider-loops": [
    "providers"
  ],
  "med-x12-837-pwk-attachment-link": [
    "manifest",
    "pwk01",
    "pwk02",
    "pwk06"
  ]
}.items()}
CSV_MODES = {
  "med-x12-835-cas-carc-rarc-map": [
    "rows",
    "rows_csv"
  ],
  "med-x12-835-split-remit-subledger": [
    "service_lines",
    "service_lines_csv"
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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_bpr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        b01, b04 = d.get("bpr01"), d.get("bpr04")
        if type(b01) is not str or b01 not in ("I", "C", "D", "H") or type(b04) is not str or b04 not in ("ACH", "CHK", "NON"):
            return u.inv(tid, "bad_method")
        amt = u.int_in(d.get("bpr02"), 0, 999999999999)
        if amt is None:
            return u.inv(tid, "bad_amt")
        tr = u.str_id(d.get("trn02"), 30)
        if tr is None or not all("0" <= c <= "9" for c in tr):
            return u.inv(tid, "bad_trace")
        pn, en = d.get("payer_npi"), d.get("payee_npi")
        for n in (pn, en):
            if type(n) is not str or len(n) != 10 or any(c < "0" or c > "9" for c in n) or n[0] not in "12":
                return u.inv(tid, "bad_npi")
            tot, i = 0, 0
            for ch in reversed("80840" + n):
                v = ord(ch) - 48
                if i % 2 == 1:
                    v = v * 2
                    if v > 9:
                        v -= 9
                tot += v
                i += 1
            if tot % 10:
                return u.inv(tid, "bad_npi")
        taxes = []
        for raw in (d.get("payer_tax_id"), d.get("payee_tax_id")):
            if type(raw) is not str:
                return u.inv(tid, "bad_tax")
            if len(raw) == 9 and all("0" <= c <= "9" for c in raw):
                taxes.append(raw)
            elif len(raw) == 10 and raw[2] == "-" and all("0" <= c <= "9" for c in raw[:2] + raw[3:]):
                taxes.append(raw[:2] + raw[3:])
            else:
                return u.inv(tid, "bad_tax")
        return {"task_id": tid, "status": "valid", "handling": b01, "method": b04, "amount_cents": amt, "trace": tr,
                "payer_npi": pn, "payee_npi": en, "payer_tax_id": taxes[0], "payee_tax_id": taxes[1]}

    def fn_render_cas(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        has_rows, has_csv = "rows" in d, "rows_csv" in d
        if has_rows and has_csv:
            return u.inv(tid, "bad_shape")
        allowed_rarc = ("N130", "N56", "N657", "N30", "MA130")
        recs = []
        if has_rows:
            rows = d.get("rows")
            if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_rows")
            for r in rows:
                if type(r) is not dict or set(r.keys()) != {"group", "carc", "rarc", "cents"}:
                    return u.inv(tid, "bad_row")
                g, c, ra, ce = r.get("group"), r.get("carc"), r.get("rarc"), r.get("cents")
                if type(g) is not str or g not in ("CO", "OA", "PI", "PR"):
                    return u.inv(tid, "bad_group")
                if type(c) is not str or len(c) < 1 or len(c) > 3 or c[0] == "0" or not all("0" <= ch <= "9" for ch in c):
                    return u.inv(tid, "bad_carc")
                if int(c) < 1 or int(c) > 300:
                    return u.inv(tid, "bad_carc")
                if type(ra) is not str or len(ra) > 5:
                    return u.inv(tid, "bad_rarc")
                if ra != "" and (ra not in allowed_rarc or not all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in ra)):
                    return u.inv(tid, "bad_rarc")
                if type(ce) is not int or ce < 0 or ce > 100000000000:
                    return u.inv(tid, "bad_cents")
                recs.append((g, c, ra, ce))
        else:
            rows = u.parse_csv(d.get("rows_csv"), ("group", "carc", "rarc", "cents"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                g, c, ra, ce_s = row
                if g not in ("CO", "OA", "PI", "PR"):
                    return u.inv(tid, "bad_group")
                if len(c) < 1 or len(c) > 3 or c[0] == "0" or not all("0" <= ch <= "9" for ch in c):
                    return u.inv(tid, "bad_carc")
                if int(c) < 1 or int(c) > 300:
                    return u.inv(tid, "bad_carc")
                if len(ra) > 5 or (ra != "" and (ra not in allowed_rarc or not all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in ra))):
                    return u.inv(tid, "bad_rarc")
                ce = u.csv_int(ce_s, 0, 100000000000)
                if ce is None:
                    return u.inv(tid, "bad_cents")
                recs.append((g, c, ra, ce))
        buckets = {"contractual": 0, "patient-resp": 0, "appealable": 0, "info": 0}
        lines, total = [], 0
        for g, c, ra, ce in recs:
            if ra in ("N130", "N657"):
                bkt = "info"
            elif ra in ("N56", "MA130"):
                bkt = "appealable"
            elif ra == "N30":
                bkt = "patient-resp"
            elif g == "PR":
                bkt = "patient-resp"
            elif g == "PI":
                bkt = "appealable"
            else:
                bkt = "contractual"
            buckets[bkt] += ce
            total += ce
            lines.append({"group": g, "carc": c, "rarc": ra, "bucket": bkt, "cents": ce})
        return {"task_id": tid, "status": "valid", "count": len(recs), "total_cents": total, "buckets": buckets, "lines": lines}

    def fn_render_clp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cid = u.str_id(d.get("claim_id"), 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        billed = u.int_in(d.get("billed"), 0, 100000000000)
        paid = u.int_in(d.get("paid"), 0, 100000000000)
        ccas = u.int_in(d.get("claim_cas"), 0, 100000000000)
        if billed is None or paid is None or ccas is None:
            return u.inv(tid, "bad_amt")
        svcs = d.get("services")
        if type(svcs) is not list or len(svcs) < 1 or len(svcs) > 50:
            return u.inv(tid, "bad_svc")
        sb = sp = sc = 0
        for s in svcs:
            if type(s) is not dict or len(s) != 3 or "billed" not in s or "paid" not in s or "cas" not in s:
                return u.inv(tid, "bad_svc")
            b = u.int_in(s.get("billed"), 0, 100000000000)
            p = u.int_in(s.get("paid"), 0, 100000000000)
            c = u.int_in(s.get("cas"), 0, 100000000000)
            if b is None or p is None or c is None:
                return u.inv(tid, "bad_svc")
            sb += b
            sp += p
            sc += c
        if sb != billed or sp != paid:
            return u.inv(tid, "bad_sum")
        total_cas = ccas + sc
        if billed - total_cas != paid:
            return u.inv(tid, "bad_tie")
        return {"task_id": tid, "status": "valid", "claim_id": cid, "billed": billed, "paid": paid,
                "adjustments": total_cas, "service_billed": sb, "service_paid": sp, "balanced": True}

    def fn_render_crossover(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        code = d.get("clp02")
        if type(code) is not str or code not in ("1", "2", "3", "4", "19", "20", "21"):
            return u.inv(tid, "bad_clp02")
        cid = u.str_id(d.get("claim_id"), 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        billed = u.int_in(d.get("billed"), 0, 100000000000)
        paid = u.int_in(d.get("paid"), 0, 100000000000)
        if billed is None or paid is None:
            return u.inv(tid, "bad_amt")
        p1 = u.int_in(d.get("pr1"), 0, 100000000000)
        p2 = u.int_in(d.get("pr2"), 0, 100000000000)
        p3 = u.int_in(d.get("pr3"), 0, 100000000000)
        if p1 is None or p2 is None or p3 is None:
            return u.inv(tid, "bad_pr")
        cname = u.str_id(d.get("carrier_name"), 80)
        if cname is None:
            return u.inv(tid, "bad_name")
        carrier_id = u.str_id(d.get("carrier_id"), 40)
        if carrier_id is None:
            return u.inv(tid, "bad_carrier")
        if paid > billed:
            return u.inv(tid, "over_paid")
        cross = code in ("19", "20", "21")
        return {"task_id": tid, "status": "valid", "claim_id": cid, "clp02": code, "crossover": cross,
                "carrier_name": cname, "carrier_id": carrier_id, "pr1": p1, "pr2": p2, "pr3": p3,
                "pr_total": p1 + p2 + p3, "secondary_billable": billed - paid if cross else 0}

    def fn_render_mia(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cid = u.str_id(d.get("claim_id"), 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        setting = d.get("setting")
        if type(setting) is not str or setting not in ("inpatient", "outpatient"):
            return u.inv(tid, "bad_setting")
        remark = d.get("remark_code")
        if type(remark) is not str or len(remark) < 1 or len(remark) > 5 or not all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in remark):
            return u.inv(tid, "bad_remark")
        drg = u.int_in(d.get("drg_amount"), 0, 100000000000)
        outlier = u.int_in(d.get("outlier_amount"), 0, 100000000000)
        allowed = u.int_in(d.get("allowed"), 0, 100000000000)
        plan = u.int_in(d.get("plan_payable"), 0, 100000000000)
        co253 = u.int_in(d.get("co253"), 0, 100000000000)
        if drg is None or outlier is None or allowed is None or plan is None or co253 is None:
            return u.inv(tid, "bad_amt")
        if drg + outlier != allowed:
            return u.inv(tid, "bad_comp")
        if plan > allowed:
            return u.inv(tid, "bad_plan")
        if co253 != u.div_he(plan * 2, 100):
            return u.inv(tid, "bad_seq")
        return {"task_id": tid, "status": "valid", "claim_id": cid, "setting": setting, "remark": remark,
                "drg": drg, "outlier": outlier, "allowed": allowed, "plan_payable": plan,
                "co253": co253, "net_paid": plan - co253, "seq_ok": True}

    RENDER_FNS = {
        "med-x12-835-bpr-trn-routing": fn_render_bpr,
        "med-x12-835-cas-carc-rarc-map": fn_render_cas,
        "med-x12-835-clp-balance-proof": fn_render_clp,
        "med-x12-835-crossover-cob-post": fn_render_crossover,
        "med-x12-835-mia-moa-sequestration": fn_render_mia,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_plb_auto_post_rules(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("bpr02_cents", "claim_total_cents", "plb_items")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        bpr = u.int_in(d.get("bpr02_cents"), -1000000000000, 1000000000000)
        claim = u.int_in(d.get("claim_total_cents"), -1000000000000, 1000000000000)
        items = d.get("plb_items")
        if bpr is None or claim is None or not isinstance(items, list) or len(items) == 0:
            return u.inv(tid, "invalid_input")
        gl = {"WO": "GL-6100-CONTRACTUAL", "L6": "GL-6110-INTEREST", "FB": "GL-6120-FORWARDING",
              "CS": "GL-6130-COSTSHARE", "50": "GL-6140-OTHER", "B2": "GL-6150-PENALTY",
              "J1": "GL-6160-CAPITATION", "IR": "GL-6170-INCENTIVE"}
        entries = []
        total = 0
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            code = u.str_id(it.get("code"), 8)
            amt = u.int_in(it.get("amt_cents"), -1000000000000, 1000000000000)
            if code is None or amt is None or code not in gl:
                return u.inv(tid, "invalid_input")
            entries.append({"code": code, "gl": gl[code], "amount_cents": amt})
            total += amt
        if claim + total != bpr:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "gl_entries": entries,
                "plb_total_cents": total, "net_cents": bpr, "tied_out": True}

    def fn_render_plb_provider_adj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("bpr02_cents", "clp04_cents", "plb_items")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        bpr = u.int_in(d.get("bpr02_cents"), -1000000000000, 1000000000000)
        clps = d.get("clp04_cents")
        items = d.get("plb_items")
        if bpr is None or not isinstance(clps, list) or not isinstance(items, list) or len(clps) == 0 or len(items) == 0:
            return u.inv(tid, "invalid_input")
        clp_total = 0
        for c in clps:
            v = u.int_in(c, -1000000000000, 1000000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            clp_total += v
        allowed = {"WO", "L6", "CS", "FB", "50", "72"}
        adj_total = 0
        sums = {}
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            code = u.str_id(it.get("code"), 8)
            amt = u.int_in(it.get("amt_cents"), -1000000000000, 1000000000000)
            if code is None or amt is None or code not in allowed:
                return u.inv(tid, "invalid_input")
            adj_total += amt
            sums[code] = sums.get(code, 0) + amt
        if clp_total - adj_total != bpr:
            return u.inv(tid, "invalid_input")
        breakdown = [{"code": k, "amount_cents": sums[k]} for k in sorted(sums.keys())]
        return {"task_id": tid, "status": "valid", "clp_total_cents": clp_total,
                "provider_adj_total_cents": adj_total, "net_cents": bpr,
                "reason_breakdown": breakdown, "tied_out": True}

    def fn_render_split_remit_subledger(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "remit_id" not in d or d["remit_id"] is None:
            return u.need(tid, ["remit_id"])
        remit_id = u.str_id(d.get("remit_id"), 80)
        if remit_id is None:
            return u.inv(tid, "invalid_input")
        has_json = "service_lines" in d and d.get("service_lines") is not None
        has_csv = "service_lines_csv" in d and d.get("service_lines_csv") is not None
        if not has_json and not has_csv:
            return u.need(tid, ["service_lines", "service_lines_csv"])
        if has_json and has_csv:
            return u.inv(tid, "invalid_input")
        rows = []
        if has_json:
            raw = d.get("service_lines")
            if not isinstance(raw, list) or len(raw) == 0:
                return u.inv(tid, "invalid_input")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                sid = u.str_id(it.get("svc_id"), 80)
                ch = u.int_in(it.get("charge_cents"), 0, 100000000000)
                pa = u.int_in(it.get("paid_cents"), 0, 100000000000)
                wo = u.int_in(it.get("writeoff_cents"), 0, 100000000000)
                pt = u.int_in(it.get("patient_cents"), 0, 100000000000)
                rf = u.int_in(it.get("refund_cents"), 0, 100000000000)
                if sid is None or ch is None or pa is None or wo is None or pt is None or rf is None:
                    return u.inv(tid, "invalid_input")
                rows.append((sid, ch, pa, wo, pt, rf))
        else:
            raw = d.get("service_lines_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            hdr = ("svc_id", "charge_cents", "paid_cents", "writeoff_cents", "patient_cents", "refund_cents")
            parsed = u.parse_csv(raw, hdr, max_rows=50)
            if parsed is None or not isinstance(parsed, list) or len(parsed) == 0:
                return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "invalid_input")
                sid = u.str_id(row[0], 80)
                ch = u.csv_int(row[1], 0, 100000000000)
                pa = u.csv_int(row[2], 0, 100000000000)
                wo = u.csv_int(row[3], 0, 100000000000)
                pt = u.csv_int(row[4], 0, 100000000000)
                rf = u.csv_int(row[5], 0, 100000000000)
                if sid is None or ch is None or pa is None or wo is None or pt is None or rf is None:
                    return u.inv(tid, "invalid_input")
                rows.append((sid, ch, pa, wo, pt, rf))
        seen = set()
        svc_ids = []
        journal = []
        debit = 0
        credit = 0
        for sid, ch, pa, wo, pt, rf in rows:
            if sid in seen:
                return u.inv(tid, "invalid_input")
            seen.add(sid)
            if ch != pa + wo + pt:
                return u.inv(tid, "invalid_input")
            svc_ids.append(sid)
            ca = ch + rf
            journal.extend([
                {"svc_id": sid, "account": "Cash", "side": "debit", "amount_cents": pa},
                {"svc_id": sid, "account": "Contractual Writeoff", "side": "debit", "amount_cents": wo},
                {"svc_id": sid, "account": "Patient AR", "side": "debit", "amount_cents": pt},
                {"svc_id": sid, "account": "Refund", "side": "debit", "amount_cents": rf},
                {"svc_id": sid, "account": "Insurance Transfer", "side": "credit", "amount_cents": ca},
            ])
            debit += pa + wo + pt + rf
            credit += ca
        if debit != credit:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "remit_id": remit_id, "svc_ids": svc_ids,
                "journal_lines": journal, "debit_total_cents": debit,
                "credit_total_cents": credit, "zero_sum": True}

    def fn_render_takeback_reversal_match(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("ledger", "reversals", "plb_wo")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        ledger = d.get("ledger")
        revs = d.get("reversals")
        wos = d.get("plb_wo")
        if not isinstance(ledger, list) or not isinstance(revs, list) or not isinstance(wos, list) or len(ledger) == 0:
            return u.inv(tid, "invalid_input")
        posted = {}
        for it in ledger:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            icn = u.str_id(it.get("icn"), 80)
            amt = u.int_in(it.get("posted_cents"), -1000000000000, 1000000000000)
            if icn is None or amt is None or icn in posted:
                return u.inv(tid, "invalid_input")
            posted[icn] = amt
        rev_map = {}
        for it in revs:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            icn = u.str_id(it.get("icn"), 80)
            code = u.str_id(it.get("clp02"), 8)
            amt = u.int_in(it.get("clp04_cents"), -1000000000000, 1000000000000)
            if icn is None or code != "22" or amt is None or icn not in posted:
                return u.inv(tid, "invalid_input")
            rev_map[icn] = rev_map.get(icn, 0) + amt
        wo_map = {}
        for it in wos:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            icn = u.str_id(it.get("icn"), 80)
            code = u.str_id(it.get("code"), 8)
            amt = u.int_in(it.get("amt_cents"), -1000000000000, 1000000000000)
            if icn is None or code != "WO" or amt is None or icn not in posted:
                return u.inv(tid, "invalid_input")
            wo_map[icn] = wo_map.get(icn, 0) + amt
        out = []
        for icn in sorted(posted.keys()):
            p = posted[icn]
            rv = rev_map.get(icn, 0)
            wo = wo_map.get(icn, 0)
            if p + rv + wo != 0:
                return u.inv(tid, "invalid_input")
            out.append({"icn": icn, "posted_cents": p, "reversal_cents": rv,
                        "recoupment_cents": wo, "net_cents": 0, "matched": True})
        return {"task_id": tid, "status": "valid", "icns": out, "matched_count": len(out),
                "total_net_cents": 0, "zero_sum": True}

    def fn_render_zero_pay_denial_queue(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("remit_date", "payer_windows", "claims")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        remit = u.parse_date(d.get("remit_date"))
        windows = d.get("payer_windows")
        claims = d.get("claims")
        if remit is None or not isinstance(windows, list) or not isinstance(claims, list):
            return u.inv(tid, "invalid_input")
        win_map = {}
        for it in windows:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            payer = u.str_id(it.get("payer"), 80)
            days = u.int_in(it.get("days"), 0, 3650)
            if payer is None or days is None or payer in win_map:
                return u.inv(tid, "invalid_input")
            win_map[payer] = days
        queue = []
        unmatched = 0
        for it in claims:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            cid = u.str_id(it.get("claim_id"), 80)
            payer = u.str_id(it.get("payer"), 80)
            clp02 = u.str_id(it.get("clp02"), 8)
            clp04 = u.int_in(it.get("clp04_cents"), -1000000000000, 1000000000000)
            dos = u.parse_date(it.get("dos"))
            rec = u.int_in(it.get("recoverable_cents"), 0, 1000000000000)
            if cid is None or payer is None or clp02 is None or clp04 is None or dos is None or rec is None:
                return u.inv(tid, "invalid_input")
            if clp02 == "4" and clp04 == 0:
                if payer not in win_map:
                    unmatched += 1
                    continue
                deadline = dos + datetime.timedelta(days=win_map[payer])
                days_left = (deadline - remit).days
                queue.append({"claim_id": cid, "payer": payer, "recoverable_cents": rec,
                              "deadline": deadline.isoformat(), "days_left": days_left})
        queue.sort(key=lambda x: (-x["recoverable_cents"], x["days_left"], x["claim_id"]))
        return {"task_id": tid, "status": "valid", "queue": queue,
                "queue_count": len(queue), "skipped_unmatched": unmatched}

    RENDER_FNS = {
        "med-x12-835-plb-auto-post-rules": fn_render_plb_auto_post_rules,
        "med-x12-835-plb-provider-adj": fn_render_plb_provider_adj,
        "med-x12-835-split-remit-subledger": fn_render_split_remit_subledger,
        "med-x12-835-takeback-reversal-match": fn_render_takeback_reversal_match,
        "med-x12-835-zero-pay-denial-queue": fn_render_zero_pay_denial_queue,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_clm05_freq(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in ("bht02", "clm05_3"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and not v.strip()):
                missing.append(k)
            elif not isinstance(v, str):
                return u.inv(tid, "bad_field_type")
        if missing:
            return u.need(tid, missing)
        bht02 = u.str_id(d.get("bht02"), 8)
        clm05_3 = u.str_id(d.get("clm05_3"), 8)
        if bht02 is None or clm05_3 is None:
            return u.inv(tid, "bad_field_type")
        if bht02 not in ("00", "07", "18"):
            return u.inv(tid, "bad_bht02")
        if clm05_3 not in ("1", "7", "8"):
            return u.inv(tid, "bad_clm05_3")
        ref = d.get("ref_f8")
        if ref is not None and not isinstance(ref, str):
            return u.inv(tid, "bad_field_type")
        ref_norm = None
        if isinstance(ref, str) and ref.strip():
            ref_norm = u.str_id(ref, 80)
            if ref_norm is None:
                return u.inv(tid, "bad_field_type")
        need_ref = clm05_3 in ("7", "8")
        if need_ref and ref_norm is None:
            return u.inv(tid, "ref_f8_required")
        return {"task_id": tid, "status": "valid", "bht02": bht02, "clm05_3": clm05_3, "ref_f8_required": need_ref}

    def fn_render_billing_payto_addr(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in ("n3", "n4", "tax_id"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and not v.strip()):
                missing.append(k)
            elif not isinstance(v, str):
                return u.inv(tid, "bad_field_type")
        if missing:
            return u.need(tid, missing)
        n3 = u.str_id(d.get("n3"), 120)
        n4 = u.str_id(d.get("n4"), 20)
        tax = u.str_id(d.get("tax_id"), 30)
        if n3 is None or n4 is None or tax is None:
            return u.inv(tid, "bad_field_type")
        def zip9_ok(z):
            z = z.strip()
            if len(z) == 9 and all("0" <= c <= "9" for c in z):
                return True
            return len(z) == 10 and z[5] == "-" and all("0" <= c <= "9" for c in z[:5]) and all("0" <= c <= "9" for c in z[6:])
        n3s = n3.strip()
        up = n3s.upper().replace(".", "")
        nospace = "".join(ch for ch in up if not ch.isspace())
        if "POBOX" in nospace or not any("0" <= c <= "9" for c in n3s):
            return u.inv(tid, "bad_n3_pobox")
        if not zip9_ok(n4):
            return u.inv(tid, "bad_zip9")
        t = tax.strip()
        if not all(("0" <= c <= "9") or c == "-" for c in t):
            return u.inv(tid, "bad_tax_id")
        if sum(1 for c in t if "0" <= c <= "9") != 9:
            return u.inv(tid, "bad_tax_id")
        p3 = d.get("payto_n3")
        p4 = d.get("payto_n4")
        if (p3 is not None and not isinstance(p3, str)) or (p4 is not None and not isinstance(p4, str)):
            return u.inv(tid, "bad_field_type")
        p3_blank = p3 is None or (isinstance(p3, str) and not p3.strip())
        p4_blank = p4 is None or (isinstance(p4, str) and not p4.strip())
        if p3_blank and p4_blank:
            has_payto = False
        else:
            if p3_blank or p4_blank:
                return u.inv(tid, "payto_incomplete")
            p3n = u.str_id(p3, 120)
            p4n = u.str_id(p4, 20)
            if p3n is None or p4n is None:
                return u.inv(tid, "bad_field_type")
            p3s = p3n.strip()
            p4s = p4n.strip()
            up2 = p3s.upper().replace(".", "")
            ns2 = "".join(ch for ch in up2 if not ch.isspace())
            if "POBOX" in ns2 or not any("0" <= c <= "9" for c in p3s):
                return u.inv(tid, "bad_payto_n3")
            if not zip9_ok(p4s):
                return u.inv(tid, "bad_payto_n4")
            if p3s.upper() == n3s.upper() and p4s == n4.strip():
                return u.inv(tid, "payto_not_different")
            has_payto = True
        return {"task_id": tid, "status": "valid", "has_payto": has_payto, "zip9": True}

    def fn_render_clm02_sv_tieout(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in ("clm02", "claim_type"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and not v.strip()):
                missing.append(k)
            elif not isinstance(v, str):
                return u.inv(tid, "bad_field_type")
        if "sv_amts" not in d or d.get("sv_amts") is None:
            missing.append("sv_amts")
        elif not isinstance(d.get("sv_amts"), list):
            return u.inv(tid, "bad_field_type")
        if missing:
            return u.need(tid, missing)
        clm = u.str_id(d.get("clm02"), 30)
        ctype = u.str_id(d.get("claim_type"), 4)
        if clm is None or ctype is None:
            return u.inv(tid, "bad_field_type")
        if ctype not in ("P", "I"):
            return u.inv(tid, "bad_claim_type")
        def to_cents(v):
            if not isinstance(v, str):
                return None
            s = v.strip()
            if not s:
                return None
            if "." in s:
                parts = s.split(".")
                if len(parts) != 2:
                    return None
                a, b = parts
                if not a or len(a) > 12 or not all("0" <= c <= "9" for c in a):
                    return None
                if not b or len(b) > 2 or not all("0" <= c <= "9" for c in b):
                    return None
                if len(b) == 1:
                    b = b + "0"
                return int(a) * 100 + int(b)
            if len(s) > 12 or not all("0" <= c <= "9" for c in s):
                return None
            return int(s) * 100
        total_claim = to_cents(clm)
        if total_claim is None:
            return u.inv(tid, "bad_amount")
        line_sum = 0
        for item in d.get("sv_amts"):
            cents = to_cents(item)
            if cents is None:
                return u.inv(tid, "bad_amount")
            line_sum += cents
        if line_sum != total_claim:
            return u.inv(tid, "clm02_mismatch")
        return {"task_id": tid, "status": "valid", "claim_type": ctype, "clm02_cents": total_claim, "sum_cents": line_sum}

    def fn_render_cob_2320_2430(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in ("clm02", "amt_d"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and not v.strip()):
                missing.append(k)
            elif not isinstance(v, str):
                return u.inv(tid, "bad_field_type")
        if "cas_amts" not in d or d.get("cas_amts") is None:
            missing.append("cas_amts")
        elif not isinstance(d.get("cas_amts"), list):
            return u.inv(tid, "bad_field_type")
        if missing:
            return u.need(tid, missing)
        clm = u.str_id(d.get("clm02"), 30)
        paid = u.str_id(d.get("amt_d"), 30)
        if clm is None or paid is None:
            return u.inv(tid, "bad_field_type")
        def to_cents(v):
            if not isinstance(v, str):
                return None
            s = v.strip()
            if not s:
                return None
            if "." in s:
                parts = s.split(".")
                if len(parts) != 2:
                    return None
                a, b = parts
                if not a or len(a) > 12 or not all("0" <= c <= "9" for c in a):
                    return None
                if not b or len(b) > 2 or not all("0" <= c <= "9" for c in b):
                    return None
                if len(b) == 1:
                    b = b + "0"
                return int(a) * 100 + int(b)
            if len(s) > 12 or not all("0" <= c <= "9" for c in s):
                return None
            return int(s) * 100
        total_claim = to_cents(clm)
        amt_d = to_cents(paid)
        if total_claim is None or amt_d is None:
            return u.inv(tid, "bad_amount")
        cas_sum = 0
        for item in d.get("cas_amts"):
            cents = to_cents(item)
            if cents is None:
                return u.inv(tid, "bad_amount")
            cas_sum += cents
        if total_claim - cas_sum != amt_d:
            return u.inv(tid, "cob_mismatch")
        return {"task_id": tid, "status": "valid", "clm02_cents": total_claim, "cas_cents": cas_sum, "amt_d_cents": amt_d}

    def fn_render_dtp_causality(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        required = ("birth", "dtp_431", "dtp_435", "dtp_472", "dtp_096", "bht04")
        missing = []
        for k in required:
            v = d.get(k)
            if v is None or (isinstance(v, str) and not v.strip()):
                missing.append(k)
            elif not isinstance(v, str):
                return u.inv(tid, "bad_field_type")
        if "dtp_434" in d and d.get("dtp_434") is not None and not isinstance(d.get("dtp_434"), str):
            return u.inv(tid, "bad_field_type")
        if missing:
            return u.need(tid, missing)
        def pdate(s):
            s = s.strip()
            if len(s) != 8 or not all("0" <= c <= "9" for c in s):
                return None
            return u.parse_date(s[:4] + "-" + s[4:6] + "-" + s[6:8])
        def pdtp(v):
            s = v.strip()
            if "-" in s:
                parts = s.split("-")
                if len(parts) != 2:
                    return None
                a = pdate(parts[0])
                b = pdate(parts[1])
                if a is None or b is None or a > b:
                    return None
                return a
            return pdate(s)
        birth = pdate(d.get("birth"))
        bht = pdate(d.get("bht04"))
        if birth is None or bht is None:
            return u.inv(tid, "bad_date")
        if "dtp_434" in d and d.get("dtp_434") is not None and d.get("dtp_434").strip():
            r = d.get("dtp_434").strip()
            if "-" in r:
                parts = r.split("-")
                if len(parts) != 2:
                    return u.inv(tid, "bad_date")
                a = pdate(parts[0])
                b = pdate(parts[1])
                if a is None or b is None or a > b:
                    return u.inv(tid, "bad_date")
            elif pdate(r) is None:
                return u.inv(tid, "bad_date")
        seq = []
        for k in ("dtp_431", "dtp_435", "dtp_472", "dtp_096"):
            dt = pdtp(d.get(k))
            if dt is None:
                return u.inv(tid, "bad_date")
            seq.append(dt)
        prev = birth
        for dt in seq:
            if prev > dt:
                return u.inv(tid, "date_order")
            prev = dt
        if prev > bht:
            return u.inv(tid, "date_order")
        return {"task_id": tid, "status": "valid", "dates_ok": True}

    RENDER_FNS = {
        "med-x12-837-bht-clm05-freq": fn_render_clm05_freq,
        "med-x12-837-billing-payto-addr": fn_render_billing_payto_addr,
        "med-x12-837-clm02-sv-tieout": fn_render_clm02_sv_tieout,
        "med-x12-837-cob-loop-2320-2430": fn_render_cob_2320_2430,
        "med-x12-837-dtp-causality": fn_render_dtp_causality,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_hi_pointer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("hi", "sv107"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "") or (isinstance(d[k], (list, tuple)) and len(d[k]) == 0):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        hi = d["hi"]
        sv = d["sv107"]
        if not isinstance(hi, list) or not isinstance(sv, list):
            return u.inv(tid, "bad_input")
        for idx, item in enumerate(hi):
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            qual = item.get("qual")
            code = item.get("code")
            if not isinstance(qual, str) or not isinstance(code, str):
                return u.inv(tid, "bad_input")
            if qual != ("ABK" if idx == 0 else "ABF"):
                return u.inv(tid, "bad_input")
            if "." in code or not (3 <= len(code) <= 7):
                return u.inv(tid, "bad_input")
            if not code.isascii() or not code.isalnum() or not code[0].isalpha() or not code.isupper():
                return u.inv(tid, "bad_input")
        for ptr in sv:
            if isinstance(ptr, bool) or not isinstance(ptr, int):
                return u.inv(tid, "bad_input")
            if ptr < 1 or ptr > len(hi):
                return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "hi_count": len(hi), "pointer_count": len(sv)}

    def fn_render_hl_tree(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("hl", "sbr02", "pat01"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "") or (isinstance(d[k], (list, tuple)) and len(d[k]) == 0):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        hl = d["hl"]
        sbr = d["sbr02"]
        pat = d["pat01"]
        if not isinstance(hl, list) or not isinstance(sbr, str) or not isinstance(pat, str):
            return u.inv(tid, "bad_input")
        if (sbr == "18") != (pat == "18"):
            return u.inv(tid, "bad_input")
        rows = []
        for i, item in enumerate(hl, 1):
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            rid = item.get("id")
            par = item.get("parent")
            lvl = item.get("level")
            ch = item.get("child")
            if isinstance(rid, bool) or not isinstance(rid, int) or rid != i:
                return u.inv(tid, "bad_input")
            if isinstance(par, bool) or not isinstance(par, int):
                return u.inv(tid, "bad_input")
            if i == 1:
                if par != 0:
                    return u.inv(tid, "bad_input")
            elif par < 1 or par >= i:
                return u.inv(tid, "bad_input")
            if not isinstance(lvl, str) or lvl not in ("20", "22", "23"):
                return u.inv(tid, "bad_input")
            if not isinstance(ch, str) or ch not in ("0", "1"):
                return u.inv(tid, "bad_input")
            rows.append((rid, par, lvl, ch))
        for rid, par, lvl, ch in rows:
            has_child = False
            for r2, p2, l2, c2 in rows:
                if p2 == rid:
                    has_child = True
            if ch != ("1" if has_child else "0"):
                return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "hl_count": len(hl)}

    def fn_render_ndc_lin_ctp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("lin02", "lin03", "ctp04", "ctp05"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "") or (isinstance(d[k], (list, tuple)) and len(d[k]) == 0):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        lin02 = d["lin02"]
        lin03 = d["lin03"]
        ctp04 = d["ctp04"]
        ctp05 = d["ctp05"]
        if not isinstance(lin02, str) or not isinstance(lin03, str) or not isinstance(ctp04, str) or not isinstance(ctp05, str):
            return u.inv(tid, "bad_input")
        if lin02 != "N4" or len(lin03) != 11:
            return u.inv(tid, "bad_input")
        for ch in lin03:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_input")
        if len(ctp04) > 16:
            return u.inv(tid, "bad_input")
        parts = ctp04.split(".")
        if len(parts) > 2:
            return u.inv(tid, "bad_input")
        if len(parts) == 1:
            intpart = parts[0]
            frac = ""
        else:
            intpart = parts[0]
            frac = parts[1]
            if frac == "" or len(frac) > 6:
                return u.inv(tid, "bad_input")
        if intpart == "" or len(intpart) > 9:
            return u.inv(tid, "bad_input")
        digits = intpart + frac
        for ch in digits:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_input")
        if all(ch == "0" for ch in digits):
            return u.inv(tid, "bad_input")
        if ctp05 not in ("F2", "GR", "ML", "UN"):
            return u.inv(tid, "bad_input")
        rx = d.get("ref_xz")
        if rx is not None:
            if not isinstance(rx, str):
                return u.inv(tid, "bad_input")
            if rx != "":
                if len(rx) > 40:
                    return u.inv(tid, "bad_input")
                for ch in rx:
                    if not ch.isascii() or not (ch.isalnum() or ch in "-_"):
                        return u.inv(tid, "bad_input")
        has_ref = isinstance(rx, str) and rx != ""
        return {"task_id": tid, "status": "valid", "has_ref": has_ref}

    def fn_render_provider_loops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("providers",):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "") or (isinstance(d[k], (list, tuple)) and len(d[k]) == 0):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        providers = d["providers"]
        if not isinstance(providers, list):
            return u.inv(tid, "bad_input")
        parsed = []
        for item in providers:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            loop = item.get("loop")
            qual = item.get("qual")
            npi = item.get("npi")
            tax = item.get("taxonomy")
            ov = item.get("override")
            if not isinstance(loop, str) or not isinstance(qual, str) or not isinstance(npi, str) or not isinstance(tax, str) or not isinstance(ov, bool):
                return u.inv(tid, "bad_input")
            if len(loop) != 5:
                return u.inv(tid, "bad_input")
            prefix = loop[:4]
            letter = loop[4]
            if prefix == "2310":
                if letter < "A" or letter > "F":
                    return u.inv(tid, "bad_input")
            elif prefix == "2420":
                if letter < "A" or letter > "H":
                    return u.inv(tid, "bad_input")
            else:
                return u.inv(tid, "bad_input")
            if qual != "XX":
                return u.inv(tid, "bad_input")
            if len(npi) != 10 or npi[0] not in ("1", "2"):
                return u.inv(tid, "bad_input")
            for ch in npi:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_input")
            digits = "80840" + npi
            total = 0
            rev = digits[::-1]
            for idx, ch in enumerate(rev):
                val = ord(ch) - 48
                if idx % 2 == 1:
                    val = val * 2
                    if val > 9:
                        val = val - 9
                total += val
            if total % 10 != 0:
                return u.inv(tid, "bad_input")
            if len(tax) != 10 or tax[9] != "X":
                return u.inv(tid, "bad_input")
            for ch in tax:
                if not ch.isascii() or not ch.isalnum():
                    return u.inv(tid, "bad_input")
                if ch >= "a" and ch <= "z":
                    return u.inv(tid, "bad_input")
            for ch in tax[:3]:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_input")
            parsed.append((loop, npi, tax, ov))
        seen = set()
        dup = 0
        for loop, npi, tax, ov in parsed:
            key = (loop, npi, tax)
            if key in seen:
                dup += 1
            else:
                seen.add(key)
        base = set()
        for loop, npi, tax, ov in parsed:
            if loop[:4] == "2310":
                base.add((npi, tax))
        redundant = 0
        for loop, npi, tax, ov in parsed:
            if loop[:4] == "2420" and ov and (npi, tax) in base:
                redundant += 1
        return {"task_id": tid, "status": "valid", "provider_count": len(parsed), "duplicate_loops": dup, "redundant_overrides": redundant}

    def fn_render_pwk_attachment(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("pwk01", "pwk02", "pwk06", "manifest"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "") or (isinstance(d[k], (list, tuple)) and len(d[k]) == 0):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        p1 = d["pwk01"]
        p2 = d["pwk02"]
        acns = d["pwk06"]
        man = d["manifest"]
        if not isinstance(p1, str) or not isinstance(p2, str) or not isinstance(acns, list) or not isinstance(man, list):
            return u.inv(tid, "bad_input")
        if p1 not in ("OZ", "OB", "RB", "B4"):
            return u.inv(tid, "bad_input")
        if p2 not in ("AA", "BM", "EL", "FX"):
            return u.inv(tid, "bad_input")
        for lst in (acns, man):
            for x in lst:
                if not isinstance(x, str) or len(x) == 0 or len(x) > 40:
                    return u.inv(tid, "bad_input")
                for ch in x:
                    if not ch.isascii() or not (ch.isalnum() or ch in "-_"):
                        return u.inv(tid, "bad_input")
        if len(acns) != len(man):
            return u.inv(tid, "bad_input")
        sa = set(acns)
        sm = set(man)
        if len(sa) != len(acns) or len(sm) != len(man) or sa != sm:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "attachment_count": len(acns)}

    RENDER_FNS = {
        "med-x12-837-hi-pointer-check": fn_render_hi_pointer,
        "med-x12-837-hl-tree-verify": fn_render_hl_tree,
        "med-x12-837-ndc-lin-ctp-check": fn_render_ndc_lin_ctp,
        "med-x12-837-provider-loops": fn_render_provider_loops,
        "med-x12-837-pwk-attachment-link": fn_render_pwk_attachment,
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
