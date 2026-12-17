#!/usr/bin/env python3
"""Clean-room independent verifier for med-x12-835-bpr-trn-routing."""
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
    def fn_check_bpr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        handling, method = d.get("bpr01"), d.get("bpr04")
        if type(handling) is not str or handling not in ("I", "C", "D", "H") or type(method) is not str or method not in ("ACH", "CHK", "NON"):
            return u.inv(tid, "bad_method")
        cents = u.int_in(d.get("bpr02"), 0, 999999999999)
        if cents is None:
            return u.inv(tid, "bad_amt")
        trace = u.str_id(d.get("trn02"), 30)
        if trace is None or not trace.isascii() or not trace.isdigit():
            return u.inv(tid, "bad_trace")
        pn, en = d.get("payer_npi"), d.get("payee_npi")
        for npi in (pn, en):
            if type(npi) is not str or len(npi) != 10 or not npi.isascii() or not npi.isdigit() or npi[0] not in "12":
                return u.inv(tid, "bad_npi")
            s, idx = 0, 0
            for ch in reversed("80840" + npi):
                x = ord(ch) - 48
                if idx & 1:
                    x = x + x
                    if x > 9:
                        x = x - 9
                s = s + x
                idx = idx + 1
            if s % 10:
                return u.inv(tid, "bad_npi")
        out_tax = []
        for raw in (d.get("payer_tax_id"), d.get("payee_tax_id")):
            if type(raw) is not str:
                return u.inv(tid, "bad_tax")
            if len(raw) == 10:
                if raw[2:3] != "-":
                    return u.inv(tid, "bad_tax")
                joined = raw[:2] + raw[3:]
            else:
                joined = raw
            if len(joined) != 9 or not joined.isascii() or not joined.isdigit():
                return u.inv(tid, "bad_tax")
            out_tax.append(joined)
        return {"task_id": tid, "status": "valid", "handling": handling, "method": method, "amount_cents": cents,
                "trace": trace, "payer_npi": pn, "payee_npi": en, "payer_tax_id": out_tax[0], "payee_tax_id": out_tax[1]}

    def fn_check_cas(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if ("rows" in d) and ("rows_csv" in d):
            return u.inv(tid, "bad_shape")
        allow = {"N130", "N56", "N657", "N30", "MA130"}
        recs = []
        if "rows" in d:
            rows = d.get("rows")
            if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_rows")
            for r in rows:
                if type(r) is not dict or len(r) != 4 or "group" not in r or "carc" not in r or "rarc" not in r or "cents" not in r:
                    return u.inv(tid, "bad_row")
                g, c, ra, ce = r.get("group"), r.get("carc"), r.get("rarc"), r.get("cents")
                if type(g) is not str or g not in ("CO", "OA", "PI", "PR"):
                    return u.inv(tid, "bad_group")
                if type(c) is not str or not (1 <= len(c) <= 3) or c[0] == "0" or not c.isascii() or not c.isdigit():
                    return u.inv(tid, "bad_carc")
                if int(c) > 300 or int(c) < 1:
                    return u.inv(tid, "bad_carc")
                if type(ra) is not str or len(ra) > 5:
                    return u.inv(tid, "bad_rarc")
                if ra != "":
                    if ra not in allow or not ra.isascii() or not all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in ra):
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
                if not (1 <= len(c) <= 3) or c[0] == "0" or not c.isascii() or not c.isdigit():
                    return u.inv(tid, "bad_carc")
                if int(c) < 1 or int(c) > 300:
                    return u.inv(tid, "bad_carc")
                if len(ra) > 5 or (ra != "" and (ra not in allow or not (ra.isascii() and all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in ra)))):
                    return u.inv(tid, "bad_rarc")
                ce = u.csv_int(ce_s, 0, 100000000000)
                if ce is None:
                    return u.inv(tid, "bad_cents")
                recs.append((g, c, ra, ce))
        buckets = {"contractual": 0, "patient-resp": 0, "appealable": 0, "info": 0}
        lines, total = [], 0
        for g, c, ra, ce in recs:
            if ra == "N130" or ra == "N657":
                bkt = "info"
            elif ra == "N56" or ra == "MA130":
                bkt = "appealable"
            elif ra == "N30":
                bkt = "patient-resp"
            elif g == "PR":
                bkt = "patient-resp"
            elif g == "PI":
                bkt = "appealable"
            else:
                bkt = "contractual"
            buckets[bkt] = buckets[bkt] + ce
            total = total + ce
            lines.append({"group": g, "carc": c, "rarc": ra, "bucket": bkt, "cents": ce})
        return {"task_id": tid, "status": "valid", "count": len(recs), "total_cents": total, "buckets": buckets, "lines": lines}

    def fn_check_clp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cid = u.str_id(d.get("claim_id"), 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        billed = u.int_in(d.get("billed"), 0, 100000000000)
        paid = u.int_in(d.get("paid"), 0, 100000000000)
        claim_cas = u.int_in(d.get("claim_cas"), 0, 100000000000)
        if billed is None or paid is None or claim_cas is None:
            return u.inv(tid, "bad_amt")
        services = d.get("services")
        if type(services) is not list or not (1 <= len(services) <= 50):
            return u.inv(tid, "bad_svc")
        sum_b = sum_p = sum_c = 0
        for item in services:
            if type(item) is not dict or set(item.keys()) != {"billed", "paid", "cas"}:
                return u.inv(tid, "bad_svc")
            vb = u.int_in(item.get("billed"), 0, 100000000000)
            vp = u.int_in(item.get("paid"), 0, 100000000000)
            vc = u.int_in(item.get("cas"), 0, 100000000000)
            if vb is None or vp is None or vc is None:
                return u.inv(tid, "bad_svc")
            sum_b = sum_b + vb
            sum_p = sum_p + vp
            sum_c = sum_c + vc
        if sum_b != billed or sum_p != paid:
            return u.inv(tid, "bad_sum")
        adj = claim_cas + sum_c
        if billed - adj != paid:
            return u.inv(tid, "bad_tie")
        return {"task_id": tid, "status": "valid", "claim_id": cid, "billed": billed, "paid": paid,
                "adjustments": adj, "service_billed": sum_b, "service_paid": sum_p, "balanced": True}

    def fn_check_crossover(tid, d, u):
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
        vals = []
        for k in ("pr1", "pr2", "pr3"):
            v = u.int_in(d.get(k), 0, 100000000000)
            if v is None:
                return u.inv(tid, "bad_pr")
            vals.append(v)
        cname = u.str_id(d.get("carrier_name"), 80)
        if cname is None:
            return u.inv(tid, "bad_name")
        cid2 = u.str_id(d.get("carrier_id"), 40)
        if cid2 is None:
            return u.inv(tid, "bad_carrier")
        if paid > billed:
            return u.inv(tid, "over_paid")
        is_cross = code in ("19", "20", "21")
        return {"task_id": tid, "status": "valid", "claim_id": cid, "clp02": code, "crossover": is_cross,
                "carrier_name": cname, "carrier_id": cid2, "pr1": vals[0], "pr2": vals[1], "pr3": vals[2],
                "pr_total": vals[0] + vals[1] + vals[2], "secondary_billable": billed - paid if is_cross else 0}

    def fn_check_mia(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cid = u.str_id(d.get("claim_id"), 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        setting = d.get("setting")
        if type(setting) is not str or setting not in ("inpatient", "outpatient"):
            return u.inv(tid, "bad_setting")
        remark = d.get("remark_code")
        if type(remark) is not str or not (1 <= len(remark) <= 5):
            return u.inv(tid, "bad_remark")
        if not all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in remark):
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

    CHECK_FNS = {
        "med-x12-835-bpr-trn-routing": fn_check_bpr,
        "med-x12-835-cas-carc-rarc-map": fn_check_cas,
        "med-x12-835-clp-balance-proof": fn_check_clp,
        "med-x12-835-crossover-cob-post": fn_check_crossover,
        "med-x12-835-mia-moa-sequestration": fn_check_mia,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_plb_auto_post_rules(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("bpr02_cents", "claim_total_cents", "plb_items")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        net = u.int_in(d.get("bpr02_cents"), -1000000000000, 1000000000000)
        claims = u.int_in(d.get("claim_total_cents"), -1000000000000, 1000000000000)
        items = d.get("plb_items")
        if net is None or claims is None or not isinstance(items, list) or len(items) == 0:
            return u.inv(tid, "invalid_input")
        glmap = {"WO": "GL-6100-CONTRACTUAL", "L6": "GL-6110-INTEREST", "FB": "GL-6120-FORWARDING",
                 "CS": "GL-6130-COSTSHARE", "50": "GL-6140-OTHER", "B2": "GL-6150-PENALTY",
                 "J1": "GL-6160-CAPITATION", "IR": "GL-6170-INCENTIVE"}
        out = []
        tot = 0
        for row in items:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            c = u.str_id(row.get("code"), 8)
            a = u.int_in(row.get("amt_cents"), -1000000000000, 1000000000000)
            if c is None or a is None or c not in glmap:
                return u.inv(tid, "invalid_input")
            out.append({"code": c, "gl": glmap[c], "amount_cents": a})
            tot += a
        if claims + tot != net:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "gl_entries": out,
                "plb_total_cents": tot, "net_cents": net, "tied_out": True}

    def fn_check_plb_provider_adj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("bpr02_cents", "clp04_cents", "plb_items")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        pay = u.int_in(d.get("bpr02_cents"), -1000000000000, 1000000000000)
        clp_list = d.get("clp04_cents")
        plbs = d.get("plb_items")
        if pay is None or not isinstance(clp_list, list) or not isinstance(plbs, list) or len(clp_list) == 0 or len(plbs) == 0:
            return u.inv(tid, "invalid_input")
        clp_sum = 0
        for x in clp_list:
            n = u.int_in(x, -1000000000000, 1000000000000)
            if n is None:
                return u.inv(tid, "invalid_input")
            clp_sum += n
        ok = {"WO", "L6", "CS", "FB", "50", "72"}
        plb_sum = 0
        bucket = {}
        for it in plbs:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            rc = u.str_id(it.get("code"), 8)
            am = u.int_in(it.get("amt_cents"), -1000000000000, 1000000000000)
            if rc is None or am is None or rc not in ok:
                return u.inv(tid, "invalid_input")
            plb_sum += am
            bucket[rc] = bucket.get(rc, 0) + am
        if clp_sum - plb_sum != pay:
            return u.inv(tid, "invalid_input")
        rows = [{"code": k, "amount_cents": bucket[k]} for k in sorted(bucket.keys())]
        return {"task_id": tid, "status": "valid", "clp_total_cents": clp_sum,
                "provider_adj_total_cents": plb_sum, "net_cents": pay,
                "reason_breakdown": rows, "tied_out": True}

    def fn_check_split_remit_subledger(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "remit_id" not in d or d["remit_id"] is None:
            return u.need(tid, ["remit_id"])
        rid = u.str_id(d.get("remit_id"), 80)
        if rid is None:
            return u.inv(tid, "invalid_input")
        jkey = "service_lines" in d and d.get("service_lines") is not None
        ckey = "service_lines_csv" in d and d.get("service_lines_csv") is not None
        if not jkey and not ckey:
            return u.need(tid, ["service_lines", "service_lines_csv"])
        if jkey and ckey:
            return u.inv(tid, "invalid_input")
        recs = []
        if jkey:
            seq = d.get("service_lines")
            if not isinstance(seq, list) or len(seq) == 0:
                return u.inv(tid, "invalid_input")
            for obj in seq:
                if not isinstance(obj, dict):
                    return u.inv(tid, "invalid_input")
                s = u.str_id(obj.get("svc_id"), 80)
                c1 = u.int_in(obj.get("charge_cents"), 0, 100000000000)
                c2 = u.int_in(obj.get("paid_cents"), 0, 100000000000)
                c3 = u.int_in(obj.get("writeoff_cents"), 0, 100000000000)
                c4 = u.int_in(obj.get("patient_cents"), 0, 100000000000)
                c5 = u.int_in(obj.get("refund_cents"), 0, 100000000000)
                if s is None or c1 is None or c2 is None or c3 is None or c4 is None or c5 is None:
                    return u.inv(tid, "invalid_input")
                recs.append((s, c1, c2, c3, c4, c5))
        else:
            txt = d.get("service_lines_csv")
            if not isinstance(txt, str):
                return u.inv(tid, "invalid_input")
            hdr = ("svc_id", "charge_cents", "paid_cents", "writeoff_cents", "patient_cents", "refund_cents")
            grid = u.parse_csv(txt, hdr, max_rows=50)
            if grid is None or not isinstance(grid, list) or len(grid) == 0:
                return u.inv(tid, "invalid_input")
            for line in grid:
                if not isinstance(line, (list, tuple)) or len(line) != 6:
                    return u.inv(tid, "invalid_input")
                s = u.str_id(line[0], 80)
                c1 = u.csv_int(line[1], 0, 100000000000)
                c2 = u.csv_int(line[2], 0, 100000000000)
                c3 = u.csv_int(line[3], 0, 100000000000)
                c4 = u.csv_int(line[4], 0, 100000000000)
                c5 = u.csv_int(line[5], 0, 100000000000)
                if s is None or c1 is None or c2 is None or c3 is None or c4 is None or c5 is None:
                    return u.inv(tid, "invalid_input")
                recs.append((s, c1, c2, c3, c4, c5))
        used = set()
        ids = []
        lines = []
        dr = 0
        cr = 0
        for s, c1, c2, c3, c4, c5 in recs:
            if s in used:
                return u.inv(tid, "invalid_input")
            used.add(s)
            if c1 != c2 + c3 + c4:
                return u.inv(tid, "invalid_input")
            ids.append(s)
            amt = c1 + c5
            lines.extend([
                {"svc_id": s, "account": "Cash", "side": "debit", "amount_cents": c2},
                {"svc_id": s, "account": "Contractual Writeoff", "side": "debit", "amount_cents": c3},
                {"svc_id": s, "account": "Patient AR", "side": "debit", "amount_cents": c4},
                {"svc_id": s, "account": "Refund", "side": "debit", "amount_cents": c5},
                {"svc_id": s, "account": "Insurance Transfer", "side": "credit", "amount_cents": amt},
            ])
            dr += c2 + c3 + c4 + c5
            cr += amt
        if dr != cr:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "remit_id": rid, "svc_ids": ids,
                "journal_lines": lines, "debit_total_cents": dr,
                "credit_total_cents": cr, "zero_sum": True}

    def fn_check_takeback_reversal_match(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("ledger", "reversals", "plb_wo")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        led = d.get("ledger")
        rvs = d.get("reversals")
        plbs = d.get("plb_wo")
        if not isinstance(led, list) or not isinstance(rvs, list) or not isinstance(plbs, list) or len(led) == 0:
            return u.inv(tid, "invalid_input")
        base = {}
        for row in led:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            k = u.str_id(row.get("icn"), 80)
            v = u.int_in(row.get("posted_cents"), -1000000000000, 1000000000000)
            if k is None or v is None or k in base:
                return u.inv(tid, "invalid_input")
            base[k] = v
        rsum = {}
        for row in rvs:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            k = u.str_id(row.get("icn"), 80)
            c = u.str_id(row.get("clp02"), 8)
            v = u.int_in(row.get("clp04_cents"), -1000000000000, 1000000000000)
            if k is None or c != "22" or v is None or k not in base:
                return u.inv(tid, "invalid_input")
            rsum[k] = rsum.get(k, 0) + v
        wsum = {}
        for row in plbs:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            k = u.str_id(row.get("icn"), 80)
            c = u.str_id(row.get("code"), 8)
            v = u.int_in(row.get("amt_cents"), -1000000000000, 1000000000000)
            if k is None or c != "WO" or v is None or k not in base:
                return u.inv(tid, "invalid_input")
            wsum[k] = wsum.get(k, 0) + v
        rows = []
        for k in sorted(base.keys()):
            b = base[k]
            r = rsum.get(k, 0)
            w = wsum.get(k, 0)
            if b + r + w != 0:
                return u.inv(tid, "invalid_input")
            rows.append({"icn": k, "posted_cents": b, "reversal_cents": r,
                         "recoupment_cents": w, "net_cents": 0, "matched": True})
        return {"task_id": tid, "status": "valid", "icns": rows, "matched_count": len(rows),
                "total_net_cents": 0, "zero_sum": True}

    def fn_check_zero_pay_denial_queue(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("remit_date", "payer_windows", "claims")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        remit = u.parse_date(d.get("remit_date"))
        wins = d.get("payer_windows")
        claims = d.get("claims")
        if remit is None or not isinstance(wins, list) or not isinstance(claims, list):
            return u.inv(tid, "invalid_input")
        wmap = {}
        for row in wins:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            p = u.str_id(row.get("payer"), 80)
            n = u.int_in(row.get("days"), 0, 3650)
            if p is None or n is None or p in wmap:
                return u.inv(tid, "invalid_input")
            wmap[p] = n
        q = []
        skipped = 0
        for row in claims:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            cid = u.str_id(row.get("claim_id"), 80)
            payer = u.str_id(row.get("payer"), 80)
            code = u.str_id(row.get("clp02"), 8)
            cents = u.int_in(row.get("clp04_cents"), -1000000000000, 1000000000000)
            dos = u.parse_date(row.get("dos"))
            rec = u.int_in(row.get("recoverable_cents"), 0, 1000000000000)
            if cid is None or payer is None or code is None or cents is None or dos is None or rec is None:
                return u.inv(tid, "invalid_input")
            if code == "4" and cents == 0:
                if payer not in wmap:
                    skipped += 1
                    continue
                due = dos + datetime.timedelta(days=wmap[payer])
                left = (due - remit).days
                q.append({"claim_id": cid, "payer": payer, "recoverable_cents": rec,
                          "deadline": due.isoformat(), "days_left": left})
        q.sort(key=lambda x: (-x["recoverable_cents"], x["days_left"], x["claim_id"]))
        return {"task_id": tid, "status": "valid", "queue": q,
                "queue_count": len(q), "skipped_unmatched": skipped}

    CHECK_FNS = {
        "med-x12-835-plb-auto-post-rules": fn_check_plb_auto_post_rules,
        "med-x12-835-plb-provider-adj": fn_check_plb_provider_adj,
        "med-x12-835-split-remit-subledger": fn_check_split_remit_subledger,
        "med-x12-835-takeback-reversal-match": fn_check_takeback_reversal_match,
        "med-x12-835-zero-pay-denial-queue": fn_check_zero_pay_denial_queue,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_clm05_freq(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = []
        for key in ("bht02", "clm05_3"):
            val = d.get(key)
            if val is None or (isinstance(val, str) and len(val.strip()) == 0):
                miss.append(key)
            elif not isinstance(val, str):
                return u.inv(tid, "bad_field_type")
        if miss:
            return u.need(tid, miss)
        purpose = u.str_id(d.get("bht02"), 8)
        freq = u.str_id(d.get("clm05_3"), 8)
        if purpose is None or freq is None:
            return u.inv(tid, "bad_field_type")
        if purpose != "00" and purpose != "07" and purpose != "18":
            return u.inv(tid, "bad_bht02")
        if freq != "1" and freq != "7" and freq != "8":
            return u.inv(tid, "bad_clm05_3")
        refval = d.get("ref_f8")
        if refval is not None and type(refval) is not str:
            return u.inv(tid, "bad_field_type")
        normalized = None
        if isinstance(refval, str) and len(refval.strip()) > 0:
            normalized = u.str_id(refval, 80)
            if normalized is None:
                return u.inv(tid, "bad_field_type")
        required = freq == "7" or freq == "8"
        if required and normalized is None:
            return u.inv(tid, "ref_f8_required")
        return {"task_id": tid, "status": "valid", "bht02": purpose, "clm05_3": freq, "ref_f8_required": required}

    def fn_check_billing_payto_addr(tid, d, u):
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
        street = u.str_id(d.get("n3"), 120)
        zipc = u.str_id(d.get("n4"), 20)
        taxid = u.str_id(d.get("tax_id"), 30)
        if street is None or zipc is None or taxid is None:
            return u.inv(tid, "bad_field_type")
        def is_zip9(z):
            z = z.strip()
            if len(z) == 9:
                return all("0" <= c <= "9" for c in z)
            if len(z) == 10 and z[5] == "-":
                return all("0" <= c <= "9" for c in z[0:5]) and all("0" <= c <= "9" for c in z[6:10])
            return False
        street_s = street.strip()
        upper = street_s.upper().replace(".", "")
        squashed = "".join(ch for ch in upper if not ch.isspace())
        is_box = "POBOX" in squashed
        has_digit = any("0" <= c <= "9" for c in street_s)
        if is_box or not has_digit:
            return u.inv(tid, "bad_n3_pobox")
        if not is_zip9(zipc):
            return u.inv(tid, "bad_zip9")
        tax_s = taxid.strip()
        tax_digits = 0
        for c in tax_s:
            if "0" <= c <= "9":
                tax_digits += 1
            elif c != "-":
                return u.inv(tid, "bad_tax_id")
        if tax_digits != 9:
            return u.inv(tid, "bad_tax_id")
        pay3 = d.get("payto_n3")
        pay4 = d.get("payto_n4")
        if (pay3 is not None and type(pay3) is not str) or (pay4 is not None and type(pay4) is not str):
            return u.inv(tid, "bad_field_type")
        blank3 = pay3 is None or (isinstance(pay3, str) and len(pay3.strip()) == 0)
        blank4 = pay4 is None or (isinstance(pay4, str) and len(pay4.strip()) == 0)
        if blank3 and blank4:
            result_has = False
        else:
            if blank3 or blank4:
                return u.inv(tid, "payto_incomplete")
            p3 = u.str_id(pay3, 120)
            p4 = u.str_id(pay4, 20)
            if p3 is None or p4 is None:
                return u.inv(tid, "bad_field_type")
            p3s = p3.strip()
            p4s = p4.strip()
            p3u = p3s.upper().replace(".", "")
            p3q = "".join(ch for ch in p3u if not ch.isspace())
            if "POBOX" in p3q or not any("0" <= c <= "9" for c in p3s):
                return u.inv(tid, "bad_payto_n3")
            if not is_zip9(p4s):
                return u.inv(tid, "bad_payto_n4")
            if p3s.upper() == street_s.upper() and p4s == zipc.strip():
                return u.inv(tid, "payto_not_different")
            result_has = True
        return {"task_id": tid, "status": "valid", "has_payto": result_has, "zip9": True}

    def fn_check_clm02_sv_tieout(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = []
        for key in ("clm02", "claim_type"):
            val = d.get(key)
            if val is None or (isinstance(val, str) and not val.strip()):
                miss.append(key)
            elif not isinstance(val, str):
                return u.inv(tid, "bad_field_type")
        if "sv_amts" not in d or d.get("sv_amts") is None:
            miss.append("sv_amts")
        elif not isinstance(d.get("sv_amts"), list):
            return u.inv(tid, "bad_field_type")
        if miss:
            return u.need(tid, miss)
        clm = u.str_id(d.get("clm02"), 30)
        ctype = u.str_id(d.get("claim_type"), 4)
        if clm is None or ctype is None:
            return u.inv(tid, "bad_field_type")
        if ctype != "P" and ctype != "I":
            return u.inv(tid, "bad_claim_type")
        def parse_money(v):
            if type(v) is not str:
                return None
            s = v.strip()
            if len(s) == 0:
                return None
            if "." in s:
                pieces = s.split(".")
                if len(pieces) != 2:
                    return None
                whole, frac = pieces
                if len(whole) == 0 or len(whole) > 12:
                    return None
                if not all("0" <= ch <= "9" for ch in whole):
                    return None
                if len(frac) == 0 or len(frac) > 2:
                    return None
                if not all("0" <= ch <= "9" for ch in frac):
                    return None
                if len(frac) == 1:
                    frac = frac + "0"
                return int(whole) * 100 + int(frac)
            if len(s) > 12:
                return None
            if not all("0" <= ch <= "9" for ch in s):
                return None
            return int(s) * 100
        claim_cents = parse_money(clm)
        if claim_cents is None:
            return u.inv(tid, "bad_amount")
        sum_cents = 0
        for entry in d.get("sv_amts"):
            value = parse_money(entry)
            if value is None:
                return u.inv(tid, "bad_amount")
            sum_cents = sum_cents + value
        if sum_cents != claim_cents:
            return u.inv(tid, "clm02_mismatch")
        return {"task_id": tid, "status": "valid", "claim_type": ctype, "clm02_cents": claim_cents, "sum_cents": sum_cents}

    def fn_check_cob_2320_2430(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = []
        for key in ("clm02", "amt_d"):
            val = d.get(key)
            if val is None or (isinstance(val, str) and not val.strip()):
                miss.append(key)
            elif not isinstance(val, str):
                return u.inv(tid, "bad_field_type")
        if "cas_amts" not in d or d.get("cas_amts") is None:
            miss.append("cas_amts")
        elif not isinstance(d.get("cas_amts"), list):
            return u.inv(tid, "bad_field_type")
        if miss:
            return u.need(tid, miss)
        clm = u.str_id(d.get("clm02"), 30)
        paid = u.str_id(d.get("amt_d"), 30)
        if clm is None or paid is None:
            return u.inv(tid, "bad_field_type")
        def parse_money(v):
            if type(v) is not str:
                return None
            s = v.strip()
            if len(s) == 0:
                return None
            if "." in s:
                pieces = s.split(".")
                if len(pieces) != 2:
                    return None
                whole, frac = pieces
                if len(whole) == 0 or len(whole) > 12:
                    return None
                if not all("0" <= ch <= "9" for ch in whole):
                    return None
                if len(frac) == 0 or len(frac) > 2:
                    return None
                if not all("0" <= ch <= "9" for ch in frac):
                    return None
                if len(frac) == 1:
                    frac = frac + "0"
                return int(whole) * 100 + int(frac)
            if len(s) > 12:
                return None
            if not all("0" <= ch <= "9" for ch in s):
                return None
            return int(s) * 100
        claim_cents = parse_money(clm)
        paid_cents = parse_money(paid)
        if claim_cents is None or paid_cents is None:
            return u.inv(tid, "bad_amount")
        cas_cents = 0
        for entry in d.get("cas_amts"):
            value = parse_money(entry)
            if value is None:
                return u.inv(tid, "bad_amount")
            cas_cents = cas_cents + value
        if claim_cents - cas_cents != paid_cents:
            return u.inv(tid, "cob_mismatch")
        return {"task_id": tid, "status": "valid", "clm02_cents": claim_cents, "cas_cents": cas_cents, "amt_d_cents": paid_cents}

    def fn_check_dtp_causality(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        required = ("birth", "dtp_431", "dtp_435", "dtp_472", "dtp_096", "bht04")
        miss = []
        for key in required:
            val = d.get(key)
            if val is None or (isinstance(val, str) and len(val.strip()) == 0):
                miss.append(key)
            elif not isinstance(val, str):
                return u.inv(tid, "bad_field_type")
        if "dtp_434" in d and d.get("dtp_434") is not None and type(d.get("dtp_434")) is not str:
            return u.inv(tid, "bad_field_type")
        if miss:
            return u.need(tid, miss)
        def cdate(s):
            s = s.strip()
            if len(s) != 8:
                return None
            if not all("0" <= ch <= "9" for ch in s):
                return None
            return u.parse_date(s[0:4] + "-" + s[4:6] + "-" + s[6:8])
        def qdate(v):
            s = v.strip()
            if "-" in s:
                halves = s.split("-")
                if len(halves) != 2:
                    return None
                x = cdate(halves[0])
                y = cdate(halves[1])
                if x is None or y is None or x > y:
                    return None
                return x
            return cdate(s)
        bdate = cdate(d.get("birth"))
        tdate = cdate(d.get("bht04"))
        if bdate is None or tdate is None:
            return u.inv(tid, "bad_date")
        if "dtp_434" in d and d.get("dtp_434") is not None and len(d.get("dtp_434").strip()) > 0:
            r = d.get("dtp_434").strip()
            if "-" in r:
                halves = r.split("-")
                if len(halves) != 2:
                    return u.inv(tid, "bad_date")
                x = cdate(halves[0])
                y = cdate(halves[1])
                if x is None or y is None or x > y:
                    return u.inv(tid, "bad_date")
            elif cdate(r) is None:
                return u.inv(tid, "bad_date")
        ordered = []
        for key in ("dtp_431", "dtp_435", "dtp_472", "dtp_096"):
            dt = qdate(d.get(key))
            if dt is None:
                return u.inv(tid, "bad_date")
            ordered.append(dt)
        prev = bdate
        for dt in ordered:
            if prev > dt:
                return u.inv(tid, "date_order")
            prev = dt
        if prev > tdate:
            return u.inv(tid, "date_order")
        return {"task_id": tid, "status": "valid", "dates_ok": True}

    CHECK_FNS = {
        "med-x12-837-bht-clm05-freq": fn_check_clm05_freq,
        "med-x12-837-billing-payto-addr": fn_check_billing_payto_addr,
        "med-x12-837-clm02-sv-tieout": fn_check_clm02_sv_tieout,
        "med-x12-837-cob-loop-2320-2430": fn_check_cob_2320_2430,
        "med-x12-837-dtp-causality": fn_check_dtp_causality,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_hi_pointer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for key in ("hi", "sv107"):
            if key not in d:
                absent.append(key)
                continue
            val = d[key]
            if val is None or (isinstance(val, str) and val.strip() == "") or (isinstance(val, (list, tuple)) and len(val) == 0):
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        hi = d["hi"]
        sv = d["sv107"]
        if not isinstance(hi, list) or not isinstance(sv, list):
            return u.inv(tid, "bad_input")
        pos = 0
        for row in hi:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            q = row.get("qual")
            c = row.get("code")
            if not isinstance(q, str) or not isinstance(c, str):
                return u.inv(tid, "bad_input")
            if q != ("ABK" if pos == 0 else "ABF"):
                return u.inv(tid, "bad_input")
            if not (3 <= len(c) <= 7) or "." in c:
                return u.inv(tid, "bad_input")
            all_ok = True
            for ch in c:
                if not ch.isascii() or not ch.isalnum():
                    all_ok = False
            if not all_ok or not c[0].isalpha() or not c.isupper():
                return u.inv(tid, "bad_input")
            pos += 1
        for ptr in sv:
            if isinstance(ptr, bool) or not isinstance(ptr, int):
                return u.inv(tid, "bad_input")
            if not (1 <= ptr <= len(hi)):
                return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "hi_count": len(hi), "pointer_count": len(sv)}

    def fn_check_hl_tree(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for key in ("hl", "sbr02", "pat01"):
            if key not in d:
                absent.append(key)
                continue
            val = d[key]
            if val is None or (isinstance(val, str) and val.strip() == "") or (isinstance(val, (list, tuple)) and len(val) == 0):
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        hl = d["hl"]
        sbr = d["sbr02"]
        pat = d["pat01"]
        if not isinstance(hl, list) or not isinstance(sbr, str) or not isinstance(pat, str):
            return u.inv(tid, "bad_input")
        if (sbr == "18") != (pat == "18"):
            return u.inv(tid, "bad_input")
        stored = []
        expected_id = 1
        for rec in hl:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_input")
            rid = rec.get("id")
            par = rec.get("parent")
            lvl = rec.get("level")
            ch = rec.get("child")
            if isinstance(rid, bool) or not isinstance(rid, int) or rid != expected_id:
                return u.inv(tid, "bad_input")
            if isinstance(par, bool) or not isinstance(par, int):
                return u.inv(tid, "bad_input")
            if expected_id == 1 and par != 0:
                return u.inv(tid, "bad_input")
            if expected_id > 1 and not (1 <= par < expected_id):
                return u.inv(tid, "bad_input")
            if not isinstance(lvl, str) or lvl not in ("20", "22", "23"):
                return u.inv(tid, "bad_input")
            if not isinstance(ch, str) or ch not in ("0", "1"):
                return u.inv(tid, "bad_input")
            stored.append((rid, par, ch))
            expected_id += 1
        for rid, par, ch in stored:
            kids = 0
            for r2, p2, c2 in stored:
                if p2 == rid:
                    kids += 1
            want = "1" if kids > 0 else "0"
            if ch != want:
                return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "hl_count": len(hl)}

    def fn_check_ndc_lin_ctp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for key in ("lin02", "lin03", "ctp04", "ctp05"):
            if key not in d:
                absent.append(key)
                continue
            val = d[key]
            if val is None or (isinstance(val, str) and val.strip() == "") or (isinstance(val, (list, tuple)) and len(val) == 0):
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        lin02 = d["lin02"]
        lin03 = d["lin03"]
        ctp04 = d["ctp04"]
        ctp05 = d["ctp05"]
        if not isinstance(lin02, str) or not isinstance(lin03, str) or not isinstance(ctp04, str) or not isinstance(ctp05, str):
            return u.inv(tid, "bad_input")
        if lin02 != "N4" or len(lin03) != 11:
            return u.inv(tid, "bad_input")
        for ch in lin03:
            if not ("0" <= ch <= "9"):
                return u.inv(tid, "bad_input")
        if len(ctp04) > 16:
            return u.inv(tid, "bad_input")
        bits = ctp04.split(".")
        if len(bits) not in (1, 2):
            return u.inv(tid, "bad_input")
        whole = bits[0]
        frac = "" if len(bits) == 1 else bits[1]
        if len(bits) == 2 and (frac == "" or len(frac) > 6):
            return u.inv(tid, "bad_input")
        if whole == "" or len(whole) > 9:
            return u.inv(tid, "bad_input")
        all_digits = whole + frac
        nonzero = False
        for ch in all_digits:
            if not ("0" <= ch <= "9"):
                return u.inv(tid, "bad_input")
            if ch != "0":
                nonzero = True
        if not nonzero:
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
                    if not ch.isascii() or not (ch.isalnum() or ch == "-" or ch == "_"):
                        return u.inv(tid, "bad_input")
        has_ref = isinstance(rx, str) and rx != ""
        return {"task_id": tid, "status": "valid", "has_ref": has_ref}

    def fn_check_provider_loops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for key in ("providers",):
            if key not in d:
                absent.append(key)
                continue
            val = d[key]
            if val is None or (isinstance(val, str) and val.strip() == "") or (isinstance(val, (list, tuple)) and len(val) == 0):
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        providers = d["providers"]
        if not isinstance(providers, list):
            return u.inv(tid, "bad_input")
        rows = []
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
            if len(loop) != 5 or qual != "XX":
                return u.inv(tid, "bad_input")
            head = loop[:4]
            tail = loop[4]
            ok_loop = False
            if head == "2310" and "A" <= tail <= "F":
                ok_loop = True
            if head == "2420" and "A" <= tail <= "H":
                ok_loop = True
            if not ok_loop:
                return u.inv(tid, "bad_input")
            if len(npi) != 10 or not (npi[0] == "1" or npi[0] == "2"):
                return u.inv(tid, "bad_input")
            for ch in npi:
                if not ("0" <= ch <= "9"):
                    return u.inv(tid, "bad_input")
            check_digits = "80840" + npi
            acc = 0
            flip = False
            for ch in reversed(check_digits):
                v = ord(ch) - 48
                if flip:
                    v += v
                    if v > 9:
                        v -= 9
                acc += v
                flip = not flip
            if acc % 10 != 0:
                return u.inv(tid, "bad_input")
            if len(tax) != 10 or tax[-1] != "X":
                return u.inv(tid, "bad_input")
            for ch in tax:
                if not ch.isascii() or not ch.isalnum() or ("a" <= ch <= "z"):
                    return u.inv(tid, "bad_input")
            for ch in tax[:3]:
                if not ("0" <= ch <= "9"):
                    return u.inv(tid, "bad_input")
            rows.append((loop, npi, tax, ov))
        counts = {}
        dup = 0
        for loop, npi, tax, ov in rows:
            key = (loop, npi, tax)
            counts[key] = counts.get(key, 0) + 1
        for key, cnt in counts.items():
            if cnt > 1:
                dup += cnt - 1
        bases = set()
        for loop, npi, tax, ov in rows:
            if loop[:4] == "2310":
                bases.add((npi, tax))
        redundant = 0
        for loop, npi, tax, ov in rows:
            if loop[:4] == "2420" and ov is True and (npi, tax) in bases:
                redundant += 1
        return {"task_id": tid, "status": "valid", "provider_count": len(rows), "duplicate_loops": dup, "redundant_overrides": redundant}

    def fn_check_pwk_attachment(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for key in ("pwk01", "pwk02", "pwk06", "manifest"):
            if key not in d:
                absent.append(key)
                continue
            val = d[key]
            if val is None or (isinstance(val, str) and val.strip() == "") or (isinstance(val, (list, tuple)) and len(val) == 0):
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        p1 = d["pwk01"]
        p2 = d["pwk02"]
        acns = d["pwk06"]
        man = d["manifest"]
        if not isinstance(p1, str) or not isinstance(p2, str) or not isinstance(acns, list) or not isinstance(man, list):
            return u.inv(tid, "bad_input")
        if p1 not in ("OZ", "OB", "RB", "B4") or p2 not in ("AA", "BM", "EL", "FX"):
            return u.inv(tid, "bad_input")
        for x in acns:
            if not isinstance(x, str) or len(x) == 0 or len(x) > 40:
                return u.inv(tid, "bad_input")
            for ch in x:
                if not ch.isascii() or not (ch.isalnum() or ch == "-" or ch == "_"):
                    return u.inv(tid, "bad_input")
        for x in man:
            if not isinstance(x, str) or len(x) == 0 or len(x) > 40:
                return u.inv(tid, "bad_input")
            for ch in x:
                if not ch.isascii() or not (ch.isalnum() or ch == "-" or ch == "_"):
                    return u.inv(tid, "bad_input")
        if len(acns) != len(man):
            return u.inv(tid, "bad_input")
        seen_a = set()
        for x in acns:
            if x in seen_a:
                return u.inv(tid, "bad_input")
            seen_a.add(x)
        seen_m = set()
        for x in man:
            if x in seen_m:
                return u.inv(tid, "bad_input")
            seen_m.add(x)
        if seen_a != seen_m:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "attachment_count": len(acns)}

    CHECK_FNS = {
        "med-x12-837-hi-pointer-check": fn_check_hi_pointer,
        "med-x12-837-hl-tree-verify": fn_check_hl_tree,
        "med-x12-837-ndc-lin-ctp-check": fn_check_ndc_lin_ctp,
        "med-x12-837-provider-loops": fn_check_provider_loops,
        "med-x12-837-pwk-attachment-link": fn_check_pwk_attachment,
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
