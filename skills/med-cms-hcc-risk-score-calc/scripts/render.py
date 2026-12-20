#!/usr/bin/env python3
"""Deterministic renderer for med-cms-hcc-risk-score-calc."""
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
  "med-cms-hcc-risk-score-calc": "med-cms-hcc-risk-score-calc",
  "med-cms-interoperability-api-uptime": "med-cms-interoperability-api-uptime",
  "med-cms-mpfs-rvu-gpci-calc": "med-cms-mpfs-rvu-gpci-calc",
  "med-cms1500-box19-supplemental-parse": "med-cms1500-box19-supplemental-parse",
  "med-cms1500-box25-30-balance-tie": "med-cms1500-box25-30-balance-tie",
  "med-cpt-unlisted-xx999-pwk-check": "med-cpt-unlisted-xx999-pwk-check",
  "med-crash-cart-seal-expiry-log-audit": "med-crash-cart-seal-expiry-log-audit",
  "med-critical-care-99291-time-calc": "med-critical-care-99291-time-calc",
  "med-critical-lab-callback-30m-sla": "med-critical-lab-callback-30m-sla",
  "med-dea-form222-csos-receipt-tie": "med-dea-form222-csos-receipt-tie",
  "med-tin-ein-ssn-837-qualifier-audit": "med-tin-ein-ssn-837-qualifier-audit",
  "med-tricare-champus-drg-cat-cap": "med-tricare-champus-drg-cat-cap",
  "med-ub04-fl31-36-occurrence-spans": "med-ub04-fl31-36-occurrence-spans",
  "med-ub04-fl39-41-value-codes-tie": "med-ub04-fl39-41-value-codes-tie",
  "med-ub04-fl66-72-poa-icd-align": "med-ub04-fl66-72-poa-icd-align",
  "med-va-community-care-edi-check": "med-va-community-care-edi-check",
  "med-vaccine-cold-chain-ddl-excursion": "med-vaccine-cold-chain-ddl-excursion",
  "med-vision-vcode-allowance-calc": "med-vision-vcode-allowance-calc",
  "med-workers-comp-fee-sched-calc": "med-workers-comp-fee-sched-calc",
  "med-x12-270-inquiry-build": "med-x12-270-inquiry-build"
}
REQ_FIELDS = {
  "med-cms-hcc-risk-score-calc": [
    "age",
    "sex",
    "icd10_codes"
  ],
  "med-cms-interoperability-api-uptime": [
    "errors_5xx",
    "latencies_ms"
  ],
  "med-cms-mpfs-rvu-gpci-calc": [
    "w",
    "pe_fac",
    "pe_nonfac",
    "mp",
    "gw",
    "gpe",
    "gmp",
    "cf",
    "site"
  ],
  "med-cms1500-box19-supplemental-parse": [
    "box19_text"
  ],
  "med-cms1500-box25-30-balance-tie": [
    "ssn_checked",
    "ein_checked",
    "tax_id",
    "accept_assignment",
    "total_cents",
    "paid_cents",
    "balance_cents"
  ],
  "med-cpt-unlisted-xx999-pwk-check": [
    "code",
    "desc",
    "pwk"
  ],
  "med-crash-cart-seal-expiry-log-audit": [
    "test_date",
    "daily_test",
    "seal_serial",
    "prev_serial",
    "opened",
    "expiry"
  ],
  "med-critical-care-99291-time-calc": [
    "cc",
    "proc"
  ],
  "med-critical-lab-callback-30m-sla": [
    "verified",
    "callback"
  ],
  "med-dea-form222-csos-receipt-tie": [
    "ndc11",
    "ordered",
    "received",
    "receipt_date",
    "dea"
  ],
  "med-tin-ein-ssn-837-qualifier-audit": [
    "tin",
    "ref_qualifier"
  ],
  "med-tricare-champus-drg-cat-cap": [
    "plan",
    "sponsor_status",
    "claims"
  ],
  "med-ub04-fl31-36-occurrence-spans": [
    "statement_from",
    "statement_through",
    "occurrences"
  ],
  "med-ub04-fl39-41-value-codes-tie": [
    "length_of_stay",
    "covered_days",
    "non_covered_days",
    "value_codes"
  ],
  "med-ub04-fl66-72-poa-icd-align": [
    "statement_from",
    "statement_through",
    "diagnoses",
    "procedures"
  ],
  "med-va-community-care-edi-check": [
    "referral_number",
    "ref_qualifier",
    "seoc_start",
    "seoc_end",
    "dos",
    "cpt",
    "auth_cpts"
  ],
  "med-vaccine-cold-chain-ddl-excursion": [
    "unit_type"
  ],
  "med-vision-vcode-allowance-calc": [
    "vcode",
    "billed_cents",
    "allowance_cents",
    "copay_cents",
    "patient_oop_cents"
  ],
  "med-workers-comp-fee-sched-calc": [
    "cpt",
    "family",
    "medicare_cents",
    "billed_cents"
  ],
  "med-x12-270-inquiry-build": [
    "payer",
    "payer_id",
    "last",
    "member",
    "npi",
    "dob",
    "dos",
    "codes"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-cms-hcc-risk-score-calc": [
    "age",
    "icd10_codes",
    "sex"
  ],
  "med-cms-interoperability-api-uptime": [
    "errors_5xx",
    "latencies_ms"
  ],
  "med-cms-mpfs-rvu-gpci-calc": [
    "cf",
    "gmp",
    "gpe",
    "gw",
    "mp",
    "pe_fac",
    "pe_nonfac",
    "site",
    "w"
  ],
  "med-cms1500-box19-supplemental-parse": [
    "box19_text"
  ],
  "med-cms1500-box25-30-balance-tie": [
    "accept_assignment",
    "balance_cents",
    "ein_checked",
    "paid_cents",
    "ssn_checked",
    "tax_id",
    "total_cents"
  ],
  "med-cpt-unlisted-xx999-pwk-check": [
    "code",
    "desc",
    "pwk"
  ],
  "med-crash-cart-seal-expiry-log-audit": [
    "daily_test",
    "expiry",
    "opened",
    "prev_serial",
    "seal_serial",
    "test_date"
  ],
  "med-critical-care-99291-time-calc": [
    "cc",
    "proc"
  ],
  "med-critical-lab-callback-30m-sla": [
    "callback",
    "verified"
  ],
  "med-dea-form222-csos-receipt-tie": [
    "dea",
    "ndc11",
    "ordered",
    "receipt_date",
    "received"
  ],
  "med-tin-ein-ssn-837-qualifier-audit": [
    "ref_qualifier",
    "tin"
  ],
  "med-tricare-champus-drg-cat-cap": [
    "claims",
    "plan",
    "sponsor_status"
  ],
  "med-ub04-fl31-36-occurrence-spans": [
    "occurrences",
    "statement_from",
    "statement_through"
  ],
  "med-ub04-fl39-41-value-codes-tie": [
    "covered_days",
    "length_of_stay",
    "non_covered_days",
    "value_codes"
  ],
  "med-ub04-fl66-72-poa-icd-align": [
    "diagnoses",
    "procedures",
    "statement_from",
    "statement_through"
  ],
  "med-va-community-care-edi-check": [
    "auth_cpts",
    "cpt",
    "dos",
    "ref_qualifier",
    "referral_number",
    "seoc_end",
    "seoc_start"
  ],
  "med-vaccine-cold-chain-ddl-excursion": [
    "readings",
    "readings_csv",
    "unit_type"
  ],
  "med-vision-vcode-allowance-calc": [
    "allowance_cents",
    "billed_cents",
    "copay_cents",
    "patient_oop_cents",
    "vcode"
  ],
  "med-workers-comp-fee-sched-calc": [
    "billed_cents",
    "cpt",
    "family",
    "medicare_cents"
  ],
  "med-x12-270-inquiry-build": [
    "codes",
    "dob",
    "dos",
    "last",
    "member",
    "npi",
    "payer",
    "payer_id"
  ]
}.items()}
CSV_MODES = {
  "med-vaccine-cold-chain-ddl-excursion": [
    "readings",
    "readings_csv"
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
    def fn_render_hcc(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        req = ("age", "sex", "icd10_codes")
        miss = [f for f in req if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "invalid_input")
        age = u.int_in(d["age"], 0, 120)
        sex = d["sex"]
        codes = d["icd10_codes"]
        if age is None or type(sex) is not str or sex not in ("M", "F"): return u.inv(tid, "invalid_input")
        if type(codes) is not list or len(codes) > 100: return u.inv(tid, "invalid_input")
        for c in codes:
            if type(c) is not str or not (3 <= len(c) <= 10): return u.inv(tid, "invalid_input")
        mp = {"E11.9": 19, "E11.21": 18, "I50.9": 85, "I50.32": 86, "J44.9": 111}
        act = []
        for c in codes:
            h = mp.get(c)
            if h is not None and h not in act: act.append(h)
        if 18 in act and 19 in act: act = [h for h in act if h != 19]
        if 85 in act and 86 in act: act = [h for h in act if h != 86]
        cf = {18: 302, 19: 204, 85: 323, 86: 180, 111: 210}
        m = 0
        for h in act: m += cf.get(h, 0)
        if age >= 65: m += 300 if sex == "M" else 350
        else: m += 200 if sex == "M" else 250
        if (18 in act or 19 in act) and (85 in act or 86 in act): m += 150
        if 111 in act and (85 in act or 86 in act): m += 100
        raf = str(m // 1000) + "." + str(m % 1000).zfill(3)
        return {"task_id": tid, "status": "valid", "raf": raf, "active_hccs": sorted(act)}

    def fn_render_api(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        req = ("errors_5xx", "latencies_ms")
        miss = [f for f in req if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "invalid_input")
        err = u.int_in(d["errors_5xx"], 0, 1000000)
        lat = d["latencies_ms"]
        if err is None or type(lat) is not list or not (1 <= len(lat) <= 5000): return u.inv(tid, "invalid_input")
        vals = []
        for x in lat:
            v = u.int_in(x, 0, 60000)
            if v is None: return u.inv(tid, "invalid_input")
            vals.append(v)
        if err > len(vals): return u.inv(tid, "invalid_input")
        n = len(vals)
        s = sorted(vals)
        p95 = s[(95 * n + 99) // 100 - 1]
        av = u.div_he((n - err) * 100000, n)
        er = u.div_he(err * 100000, n)
        av_s = str(av // 1000) + "." + str(av % 1000).zfill(3)
        er_s = str(er // 1000) + "." + str(er % 1000).zfill(3)
        return {"task_id": tid, "status": "valid", "availability_pct": av_s, "error_rate_pct": er_s, "p95_latency_ms": p95, "sla_pass": av >= 99500 and er <= 500 and p95 <= 500}

    def fn_render_mpfs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        req = ("w", "pe_fac", "pe_nonfac", "mp", "gw", "gpe", "gmp", "cf", "site")
        miss = [f for f in req if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "invalid_input")
        def pdec(v):
            if type(v) is int: return v * 10000 if 0 <= v <= 1000000 else None
            if type(v) is not str or not (1 <= len(v) <= 12): return None
            parts = v.split(".")
            if len(parts) > 2: return None
            a = parts[0]
            b = parts[1] if len(parts) == 2 else ""
            if not a or (len(parts) == 2 and (not b or len(b) > 4)): return None
            for ch in a + b:
                if ch < "0" or ch > "9": return None
            return int(a) * 10000 + (int(b) * (10 ** (4 - len(b))) if b else 0)
        w, pf, pn = pdec(d["w"]), pdec(d["pe_fac"]), pdec(d["pe_nonfac"])
        mp, gw, gpe = pdec(d["mp"]), pdec(d["gw"]), pdec(d["gpe"])
        gmp, cf = pdec(d["gmp"]), pdec(d["cf"])
        if None in (w, pf, pn, mp, gw, gpe, gmp, cf): return u.inv(tid, "invalid_input")
        if max(w, pf, pn, mp) > 1000000 or max(gw, gpe, gmp) > 50000 or cf > 1000000: return u.inv(tid, "invalid_input")
        site = d["site"]
        if type(site) is not str or (site != "facility" and site != "nonfacility"): return u.inv(tid, "invalid_input")
        pe = pf if site == "facility" else pn
        total = w * gw + pe * gpe + mp * gmp
        return {"task_id": tid, "status": "valid", "allowed_cents": u.div_he(total * cf, 10000000000)}

    def fn_render_box19(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        req = ("box19_text",)
        miss = [f for f in req if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "invalid_input")
        t = d["box19_text"]
        if type(t) is not str or not (1 <= len(t) <= 500): return u.inv(tid, "invalid_input")
        import re
        pwks = re.findall(r"\bPWK\s*[:#]?\s*([A-Za-z0-9-]{4,20})\b", t, re.IGNORECASE)
        clias = re.findall(r"(?<![A-Za-z0-9])([0-9]{2}[A-Z][0-9]{7})(?![A-Za-z0-9])", t)
        remarks = []
        for seg in re.split(r"[;|\r\n]+", t):
            s = seg.strip()
            if not s: continue
            if re.fullmatch(r"PWK\s*[:#]?\s*[A-Za-z0-9-]{4,20}", s, re.IGNORECASE): continue
            if re.fullmatch(r"[0-9]{2}[A-Z][0-9]{7}", s): continue
            remarks.append(s)
        return {"task_id": tid, "status": "valid", "pwk_control_numbers": pwks, "clia_ids": clias, "remarks": remarks, "verbatim": t}

    def fn_render_balance(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        req = ("ssn_checked", "ein_checked", "tax_id", "accept_assignment", "total_cents", "paid_cents", "balance_cents")
        miss = [f for f in req if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "invalid_input")
        ssn, ein = d["ssn_checked"], d["ein_checked"]
        if type(ssn) is not bool or type(ein) is not bool or ssn == ein: return u.inv(tid, "invalid_input")
        tax = d["tax_id"]
        if type(tax) is not str: return u.inv(tid, "invalid_input")
        ok = False
        if ssn:
            if len(tax) == 11 and tax[3] == "-" and tax[6] == "-":
                ok = True
                for i in (0, 1, 2, 4, 5, 7, 8, 9, 10):
                    if tax[i] < "0" or tax[i] > "9": ok = False; break
        else:
            if len(tax) == 10 and tax[2] == "-":
                ok = True
                for i in (0, 1, 3, 4, 5, 6, 7, 8, 9):
                    if tax[i] < "0" or tax[i] > "9": ok = False; break
        if not ok: return u.inv(tid, "invalid_input")
        acc = d["accept_assignment"]
        if type(acc) is not bool: return u.inv(tid, "invalid_input")
        tot = u.int_in(d["total_cents"], 0, 100000000000)
        paid = u.int_in(d["paid_cents"], 0, 100000000000)
        bal = u.int_in(d["balance_cents"], 0, 100000000000)
        if tot is None or paid is None or bal is None: return u.inv(tid, "invalid_input")
        diff = tot - paid
        return {"task_id": tid, "status": "valid", "balanced": diff == bal, "computed_balance_cents": diff, "accept_assignment": acc}

    RENDER_FNS = {
        "med-cms-hcc-risk-score-calc": fn_render_hcc,
        "med-cms-interoperability-api-uptime": fn_render_api,
        "med-cms-mpfs-rvu-gpci-calc": fn_render_mpfs,
        "med-cms1500-box19-supplemental-parse": fn_render_box19,
        "med-cms1500-box25-30-balance-tie": fn_render_balance,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_cpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("code", "desc", "pwk") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        code = u.str_id(d["code"], 16)
        if code is None:
            return u.inv(tid, "bad_code")
        desc = d["desc"]
        if not isinstance(desc, str) or len(desc) > 200:
            return u.inv(tid, "bad_desc")
        pwk = d["pwk"]
        if not isinstance(pwk, str) or pwk not in ("Y", "N"):
            return u.inv(tid, "bad_pwk")
        unlisted = code.endswith("999") or code.endswith("99")
        if unlisted:
            if desc.strip() == "":
                return u.inv(tid, "missing_desc")
            if pwk != "Y":
                return u.inv(tid, "missing_pwk")
        return {"task_id": tid, "status": "valid", "unlisted": unlisted, "compliant": True}

    def fn_render_crash(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("test_date", "daily_test", "seal_serial", "prev_serial", "opened", "expiry")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        td = u.parse_date(d["test_date"])
        if td is None:
            return u.inv(tid, "bad_test_date")
        dt = d["daily_test"]
        if not isinstance(dt, bool):
            return u.inv(tid, "bad_daily_test")
        if not dt:
            return u.inv(tid, "missing_daily_test")
        seal = u.int_in(d["seal_serial"], 0, 1000000000)
        if seal is None:
            return u.inv(tid, "bad_seal")
        prev = u.int_in(d["prev_serial"], 0, 1000000000)
        if prev is None:
            return u.inv(tid, "bad_prev")
        opened = d["opened"]
        if not isinstance(opened, bool):
            return u.inv(tid, "bad_opened")
        exp = u.parse_date(d["expiry"])
        if exp is None:
            return u.inv(tid, "bad_expiry")
        if opened:
            if seal <= prev:
                return u.inv(tid, "seal_not_monotonic")
        else:
            if seal != prev:
                return u.inv(tid, "seal_changed_without_open")
        days = (exp - td).days
        return {
            "task_id": tid,
            "status": "valid",
            "days_to_expiry": days,
            "expiry_alert": days <= 30,
        }

    def fn_render_cc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("cc", "proc") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cc = d["cc"]
        proc = d["proc"]
        if not isinstance(cc, list) or not isinstance(proc, list):
            return u.inv(tid, "bad_intervals")
        segs = []
        for arr in cc:
            if not isinstance(arr, (list, tuple)) or len(arr) != 2:
                return u.inv(tid, "bad_intervals")
            a = u.int_in(arr[0], 0, 1440)
            b = u.int_in(arr[1], 0, 1440)
            if a is None or b is None or a >= b:
                return u.inv(tid, "bad_intervals")
            segs.append((a, b))
        psegs = []
        for arr in proc:
            if not isinstance(arr, (list, tuple)) or len(arr) != 2:
                return u.inv(tid, "bad_intervals")
            a = u.int_in(arr[0], 0, 1440)
            b = u.int_in(arr[1], 0, 1440)
            if a is None or b is None or a >= b:
                return u.inv(tid, "bad_intervals")
            psegs.append((a, b))
        merged = []
        for s, e in sorted(segs):
            if merged and s <= merged[-1][1]:
                if e > merged[-1][1]:
                    merged[-1] = (merged[-1][0], e)
            else:
                merged.append((s, e))
        pmerged = []
        for s, e in sorted(psegs):
            if pmerged and s <= pmerged[-1][1]:
                if e > pmerged[-1][1]:
                    pmerged[-1] = (pmerged[-1][0], e)
            else:
                pmerged.append((s, e))
        total = 0
        for s, e in merged:
            cur = s
            for ps, pe in pmerged:
                if pe <= cur:
                    continue
                if ps >= e:
                    break
                if ps > cur:
                    total += min(ps, e) - cur
                if pe > cur:
                    cur = pe
                if cur >= e:
                    break
            if cur < e:
                total += e - cur
        c99291 = 1 if total >= 30 else 0
        addon = 0 if total < 75 else (total - 45) // 30
        return {
            "task_id": tid,
            "status": "valid",
            "total_minutes": total,
            "cpt_99291": c99291,
            "cpt_99292": addon,
        }

    def fn_render_cb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("verified", "callback") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        import datetime

        def _p(s):
            if not isinstance(s, str) or len(s) != 19:
                return None
            if s[4] != "-" or s[7] != "-" or s[10] != "T" or s[13] != ":" or s[16] != ":":
                return None
            digs = s[:4] + s[5:7] + s[8:10] + s[11:13] + s[14:16] + s[17:19]
            for ch in digs:
                if ch not in "0123456789":
                    return None
            try:
                return datetime.datetime(
                    int(s[:4]), int(s[5:7]), int(s[8:10]),
                    int(s[11:13]), int(s[14:16]), int(s[17:19])
                )
            except Exception:
                return None

        v = _p(d["verified"])
        if v is None:
            return u.inv(tid, "bad_verified")
        c = _p(d["callback"])
        if c is None:
            return u.inv(tid, "bad_callback")
        if c < v:
            return u.inv(tid, "callback_before_verified")
        delta = c - v
        secs = delta.days * 86400 + delta.seconds
        mins = u.div_he(secs, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "elapsed_minutes": mins,
            "sla_breach": secs > 1800,
        }

    def fn_render_dea(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ndc11", "ordered", "received", "receipt_date", "dea")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        ndc = d["ndc11"]
        if not isinstance(ndc, str) or len(ndc) != 11:
            return u.inv(tid, "bad_ndc11")
        for ch in ndc:
            if ch not in "0123456789":
                return u.inv(tid, "bad_ndc11")
        ordered = u.int_in(d["ordered"], 1, 1000000000)
        if ordered is None:
            return u.inv(tid, "bad_ordered")
        received = u.int_in(d["received"], 0, 1000000000)
        if received is None:
            return u.inv(tid, "bad_received")
        rdate = u.parse_date(d["receipt_date"])
        if rdate is None:
            return u.inv(tid, "bad_receipt_date")
        dea = d["dea"]
        if not isinstance(dea, str) or len(dea) != 9:
            return u.inv(tid, "bad_dea")
        if dea[0] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" or dea[1] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            return u.inv(tid, "bad_dea")
        for ch in dea[2:]:
            if ch not in "0123456789":
                return u.inv(tid, "bad_dea")
        digs = [int(ch) for ch in dea[2:]]
        s = digs[0] + digs[2] + digs[4] + 2 * (digs[1] + digs[3] + digs[5])
        if s % 10 != digs[6]:
            return u.inv(tid, "bad_dea")
        if received > ordered:
            return u.inv(tid, "over_shipment")
        if received < ordered:
            return u.inv(tid, "unrecorded_partial")
        return {"task_id": tid, "status": "valid", "qty": received, "tied": True}

    RENDER_FNS = {
        "med-cpt-unlisted-xx999-pwk-check": fn_render_cpt,
        "med-crash-cart-seal-expiry-log-audit": fn_render_crash,
        "med-critical-care-99291-time-calc": fn_render_cc,
        "med-critical-lab-callback-30m-sla": fn_render_cb,
        "med-dea-form222-csos-receipt-tie": fn_render_dea,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_tin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("tin", "ref_qualifier"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip()):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        tin, qual = d["tin"], d["ref_qualifier"]
        if not isinstance(tin, str) or not isinstance(qual, str):
            return u.inv(tid, "bad_type")
        q = qual.strip().upper()
        if q not in ("EI", "SY"):
            return u.inv(tid, "bad_qualifier")
        digits = tin.strip().replace("-", "")
        if len(digits) != 9 or not all("0" <= c <= "9" for c in digits):
            return u.inv(tid, "bad_tin_format")
        if digits in ("123456789", "987654321") or len(set(digits)) == 1:
            return u.inv(tid, "placeholder_tin")
        if q == "EI":
            p = int(digits[:2])
            ok = (1 <= p <= 6) or (10 <= p <= 16) or (20 <= p <= 26) or (30 <= p <= 39) or (40 <= p <= 48) or (50 <= p <= 59) or (60 <= p <= 67) or (70 <= p <= 77) or (80 <= p <= 88) or (90 <= p <= 99)
            if not ok:
                return u.inv(tid, "invalid_ein_prefix")
            return {"task_id": tid, "status": "valid", "is_ein": True, "is_ssn": False, "tin_digits": int(digits)}
        if digits[:3] in ("000", "666") or int(digits[:3]) >= 900 or digits[3:5] == "00" or digits[5:] == "0000":
            return u.inv(tid, "invalid_ssn")
        return {"task_id": tid, "status": "valid", "is_ein": False, "is_ssn": True, "tin_digits": int(digits)}

    def fn_render_tricare(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("plan", "sponsor_status", "claims"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip()):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        plan, status, claims = d["plan"], d["sponsor_status"], d["claims"]
        if not isinstance(plan, str) or not isinstance(status, str) or not isinstance(claims, list):
            return u.inv(tid, "bad_type")
        p, s = plan.strip().lower(), status.strip().lower()
        if p not in ("prime", "select") or s not in ("active_duty", "retiree"):
            return u.inv(tid, "bad_enum")
        if not claims or len(claims) > 50:
            return u.inv(tid, "bad_claims")
        cap = 100000 if s == "active_duty" else 300000
        total = 0
        processed = 0
        for item in claims:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_claim")
            cat = item.get("category")
            if not isinstance(cat, str):
                return u.inv(tid, "bad_category")
            c = cat.strip().lower()
            if c not in ("primary", "specialty", "urgent_care", "emergency"):
                return u.inv(tid, "bad_category")
            billed = u.int_in(item.get("billed_cents"), 0, 1000000000)
            if billed is None:
                return u.inv(tid, "bad_amount")
            if s == "active_duty":
                sched = 0
            elif p == "prime":
                sched = 2000 if c == "primary" else (3000 if c == "specialty" else (2000 if c == "urgent_care" else 3000))
            else:
                sched = 2500 if c == "primary" else (3500 if c == "specialty" else (2500 if c == "urgent_care" else 4000))
            pay = sched if sched < billed else billed
            rem = cap - total
            if pay > rem:
                pay = rem
            total += pay
            processed += 1
        return {"task_id": tid, "status": "valid", "total_patient_cents": total, "cap_cents": cap, "cap_reached": total >= cap, "claims_processed": processed, "remaining_cents": cap - total}

    def fn_render_occurrence(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("statement_from", "statement_through", "occurrences"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip()):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        sf_raw, st_raw, rows = d["statement_from"], d["statement_through"], d["occurrences"]
        if not isinstance(sf_raw, str) or not isinstance(st_raw, str) or not isinstance(rows, list):
            return u.inv(tid, "bad_type")
        sf, st = u.parse_date(sf_raw), u.parse_date(st_raw)
        if sf is None or st is None:
            return u.inv(tid, "bad_date")
        if sf > st:
            return u.inv(tid, "statement_order")
        if len(rows) > 50:
            return u.inv(tid, "bad_occurrences")
        spans = {"70", "71", "72", "74", "75", "76", "77", "78", "79"}
        n_occ = n_span = q_days = s_days = nc_days = 0
        for item in rows:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            cr = item.get("code")
            if not isinstance(cr, str):
                return u.inv(tid, "bad_code")
            c = cr.strip()
            if len(c) != 2 or c == "00" or not all("0" <= x <= "9" for x in c):
                return u.inv(tid, "bad_code")
            if c in spans:
                fr, tr = item.get("from"), item.get("through")
                if not isinstance(fr, str) or not isinstance(tr, str):
                    return u.inv(tid, "bad_date")
                d1, d2 = u.parse_date(fr), u.parse_date(tr)
                if d1 is None or d2 is None:
                    return u.inv(tid, "bad_date")
                if d1 > d2:
                    return u.inv(tid, "span_order")
                if d1 < sf or d2 > st:
                    return u.inv(tid, "span_out_of_statement")
                days = (d2 - d1).days + 1
                n_span += 1
                if c in ("70", "71", "72"):
                    q_days += days
                if c in ("70", "76", "77"):
                    s_days += days
                if c in ("74", "76", "78"):
                    nc_days += days
            else:
                fr = item.get("from")
                if not isinstance(fr, str):
                    return u.inv(tid, "bad_date")
                d1 = u.parse_date(fr)
                if d1 is None:
                    return u.inv(tid, "bad_date")
                if "through" in item and item.get("through") not in (None, ""):
                    return u.inv(tid, "bad_span")
                if d1 < sf or d1 > st:
                    return u.inv(tid, "span_out_of_statement")
                n_occ += 1
        return {"task_id": tid, "status": "valid", "occurrence_count": n_occ, "span_count": n_span, "qualifying_stay_days": q_days, "snf_days": s_days, "non_covered_days": nc_days}

    def fn_render_value_codes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("length_of_stay", "covered_days", "non_covered_days", "value_codes"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip()):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        los = u.int_in(d["length_of_stay"], 1, 366)
        cov = u.int_in(d["covered_days"], 0, 366)
        non = u.int_in(d["non_covered_days"], 0, 366)
        rows = d["value_codes"]
        if los is None or cov is None or non is None:
            return u.inv(tid, "bad_int")
        if not isinstance(rows, list):
            return u.inv(tid, "bad_type")
        if len(rows) > 50:
            return u.inv(tid, "bad_value_codes")
        if cov + non != los:
            return u.inv(tid, "day_sum_mismatch")
        seen = set()
        money = labs = 0
        for item in rows:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            cr = item.get("code")
            if not isinstance(cr, str):
                return u.inv(tid, "bad_code")
            c = cr.strip().upper()
            if c not in ("80", "81", "82", "83", "A1", "B1", "C1", "48", "49"):
                return u.inv(tid, "bad_code")
            if c in seen:
                return u.inv(tid, "duplicate_code")
            seen.add(c)
            val = u.int_in(item.get("value"), 0, 1000000000)
            if val is None:
                return u.inv(tid, "bad_value")
            if c in ("80", "81", "82", "83"):
                if val > 366:
                    return u.inv(tid, "bad_days")
                if c == "80" and val != cov:
                    return u.inv(tid, "covered_days_mismatch")
                if c == "81" and val != non:
                    return u.inv(tid, "noncovered_days_mismatch")
            elif c in ("A1", "B1", "C1"):
                money += val
            else:
                labs += val
        return {"task_id": tid, "status": "valid", "length_of_stay": los, "covered_days": cov, "non_covered_days": non, "money_cents": money, "lab_units": labs, "day_sum_ok": True}

    def fn_render_poa_pcs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("statement_from", "statement_through", "diagnoses", "procedures"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip()):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        sf_raw, st_raw = d["statement_from"], d["statement_through"]
        diagnoses, procedures = d["diagnoses"], d["procedures"]
        if not isinstance(sf_raw, str) or not isinstance(st_raw, str) or not isinstance(diagnoses, list) or not isinstance(procedures, list):
            return u.inv(tid, "bad_type")
        sf, st = u.parse_date(sf_raw), u.parse_date(st_raw)
        if sf is None or st is None:
            return u.inv(tid, "bad_date")
        if sf > st:
            return u.inv(tid, "statement_order")
        if not diagnoses or len(diagnoses) > 50:
            return u.inv(tid, "bad_diagnoses")
        if not procedures or len(procedures) > 50:
            return u.inv(tid, "bad_procedures")
        exempt = {"A50", "A500", "A501", "A502", "A503", "A504", "A505", "A506", "A507", "A509", "B20", "D66", "D67", "D68", "D69", "D70", "D71", "D72", "D73", "D80", "D81", "D82", "D83", "D84", "E84", "F1121", "G40", "G400", "G401", "G402", "G403", "G404", "G405", "G406", "G407", "G408", "G409", "I252", "N186", "O987", "P961", "Z21", "Z992"}
        diag_count = exempt_count = 0
        for item in diagnoses:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            code, poa = item.get("code"), item.get("poa")
            if not isinstance(code, str) or not isinstance(poa, str):
                return u.inv(tid, "bad_diag")
            norm = "".join(ch for ch in code.strip().upper() if ch != ".")
            if len(norm) < 3 or len(norm) > 7 or not ("A" <= norm[0] <= "Z") or not all(("A" <= ch <= "Z") or ("0" <= ch <= "9") for ch in norm):
                return u.inv(tid, "bad_diag_code")
            poa_s = poa.strip().upper()
            if poa_s not in ("Y", "N", "U", "W", "1"):
                return u.inv(tid, "bad_poa")
            if norm in exempt:
                if poa_s != "1":
                    return u.inv(tid, "poa_exempt_mismatch")
                exempt_count += 1
            elif poa_s == "1":
                return u.inv(tid, "poa_nonexempt_1")
            diag_count += 1
        proc_count = 0
        for item in procedures:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            code, date_raw = item.get("code"), item.get("date")
            if not isinstance(code, str) or not isinstance(date_raw, str):
                return u.inv(tid, "bad_pcs")
            pcode = code.strip().upper()
            if len(pcode) != 7 or not ("0" <= pcode[0] <= "9") or not all(("A" <= ch <= "Z") or ("0" <= ch <= "9") for ch in pcode):
                return u.inv(tid, "bad_pcs")
            dt = u.parse_date(date_raw)
            if dt is None:
                return u.inv(tid, "bad_date")
            if dt < sf or dt > st:
                return u.inv(tid, "proc_date_out_of_statement")
            proc_count += 1
        return {"task_id": tid, "status": "valid", "diag_count": diag_count, "proc_count": proc_count, "exempt_count": exempt_count, "poa_exempt_ok": True, "pcs_dates_ok": True}

    RENDER_FNS = {
        "med-tin-ein-ssn-837-qualifier-audit": fn_render_tin,
        "med-tricare-champus-drg-cat-cap": fn_render_tricare,
        "med-ub04-fl31-36-occurrence-spans": fn_render_occurrence,
        "med-ub04-fl39-41-value-codes-tie": fn_render_value_codes,
        "med-ub04-fl66-72-poa-icd-align": fn_render_poa_pcs,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_va(tid, d, u):
        req = ("referral_number", "ref_qualifier", "seoc_start", "seoc_end", "dos", "cpt", "auth_cpts")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        rn = u.str_id(d.get("referral_number"))
        rq = u.str_id(d.get("ref_qualifier"))
        if rn is None or rq is None:
            return u.inv(tid, "bad_string")
        if rq != "9F":
            return u.inv(tid, "bad_ref_qualifier")
        a = u.parse_date(d.get("seoc_start"))
        b = u.parse_date(d.get("seoc_end"))
        x = u.parse_date(d.get("dos"))
        if a is None or b is None or x is None:
            return u.inv(tid, "bad_date")
        if a > b:
            return u.inv(tid, "bad_seoc_range")
        if x < a or x > b:
            return u.inv(tid, "dos_outside_seoc")
        cpt = u.str_id(d.get("cpt"))
        if cpt is None:
            return u.inv(tid, "bad_cpt")
        lst = d.get("auth_cpts")
        if not isinstance(lst, list) or not lst or len(lst) > 50:
            return u.inv(tid, "bad_auth_cpts")
        allowed = []
        for v in lst:
            sv = u.str_id(v)
            if sv is None:
                return u.inv(tid, "bad_auth_cpts")
            allowed.append(sv)
        if cpt not in set(allowed):
            return u.inv(tid, "cpt_out_of_scope")
        return {"task_id": tid, "status": "valid", "seoc_contained": True, "cpt_in_scope": True}

    def fn_render_vfc(tid, d, u):
        def _pt(s):
            if not isinstance(s, str) or len(s) == 0:
                return None
            i = 0
            neg = False
            if s[0] == "-":
                neg = True
                i = 1
            if i >= len(s):
                return None
            w = 0
            wd = 0
            while i < len(s) and "0" <= s[i] <= "9":
                w = w * 10 + (ord(s[i]) - 48)
                wd += 1
                i += 1
            if wd == 0 or wd > 6:
                return None
            f = 0
            if i < len(s):
                if s[i] != ".":
                    return None
                i += 1
                fd = 0
                while i < len(s) and "0" <= s[i] <= "9":
                    if fd < 2:
                        f = f * 10 + (ord(s[i]) - 48)
                    fd += 1
                    i += 1
                if fd == 0 or fd > 2 or i != len(s):
                    return None
                if fd == 1:
                    f *= 10
            val = w * 100 + f
            if val > 100000:
                return None
            return -val if neg else val
        has_csv = "readings_csv" in d and d["readings_csv"] is not None
        ut = u.str_id(d["unit_type"])
        if ut not in ("refrigerator", "freezer"):
            return u.inv(tid, "bad_unit_type")
        if ut == "refrigerator":
            lo, hi = 200, 800
        else:
            lo, hi = -5000, -1500
        pts = []
        if has_csv:
            raw = d["readings_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("minute", "temp_c", "alarm"), max_rows=50)
            if rows is None or not isinstance(rows, list) or len(rows) < 2 or len(rows) > 50:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                m = u.csv_int(row[0], 0, 1440)
                if m is None:
                    return u.inv(tid, "bad_minute")
                tv = _pt(row[1])
                if tv is None:
                    return u.inv(tid, "bad_temp")
                al = u.csv_bool(row[2])
                if al is None:
                    return u.inv(tid, "bad_csv")
                out = tv < lo or tv > hi
                if al != out:
                    return u.inv(tid, "bad_alarm")
                pts.append((m, tv))
        else:
            raw = d["readings"]
            if not isinstance(raw, list) or len(raw) < 2 or len(raw) > 50:
                return u.inv(tid, "bad_readings")
            for item in raw:
                if not isinstance(item, dict) or "m" not in item or "t" not in item:
                    return u.inv(tid, "bad_readings")
                m = u.int_in(item["m"], 0, 1440)
                if m is None:
                    return u.inv(tid, "bad_minute")
                tv = _pt(item["t"])
                if tv is None:
                    return u.inv(tid, "bad_temp")
                pts.append((m, tv))
        for i in range(len(pts) - 1):
            if pts[i + 1][0] <= pts[i][0]:
                return u.inv(tid, "bad_order")
        total = 0
        n = len(pts)
        for i in range(n - 1):
            tv = pts[i][1]
            if tv < lo or tv > hi:
                total += pts[i + 1][0] - pts[i][0]
        if pts[n - 1][1] < lo or pts[n - 1][1] > hi:
            total += pts[n - 1][0] - pts[n - 2][0]
        return {"task_id": tid, "status": "valid", "excursion_minutes": total, "excursion": total > 0}

    def fn_render_vcode(tid, d, u):
        req = ("vcode", "billed_cents", "allowance_cents", "copay_cents", "patient_oop_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        vc = u.str_id(d.get("vcode"))
        if vc is None or len(vc) != 5 or vc[0] != "V" or not all("0" <= c <= "9" for c in vc[1:]):
            return u.inv(tid, "bad_vcode")
        vn = int(vc[1:])
        if vn < 2020 or vn > 2799:
            return u.inv(tid, "bad_vcode")
        b = u.int_in(d.get("billed_cents"), 0, 100000000)
        a = u.int_in(d.get("allowance_cents"), 0, 100000000)
        c = u.int_in(d.get("copay_cents"), 0, 100000000)
        p = u.int_in(d.get("patient_oop_cents"), 0, 100000000)
        if b is None or a is None or c is None or p is None:
            return u.inv(tid, "bad_cents")
        over = b - a
        if over < 0:
            over = 0
        due = u.div_he(over * 80, 100)
        exp = due + c
        if p != exp:
            return u.inv(tid, "oop_mismatch")
        return {"task_id": tid, "status": "valid", "overage_due_cents": due, "expected_oop_cents": exp, "oop_matches": True}

    def fn_render_wc(tid, d, u):
        req = ("cpt", "family", "medicare_cents", "billed_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        cpt = u.str_id(d.get("cpt"))
        if cpt is None or len(cpt) != 5 or not all("0" <= ch <= "9" for ch in cpt):
            return u.inv(tid, "bad_cpt")
        fam = u.str_id(d.get("family"))
        mult = {"em": 160, "surgery": 125, "radiology": 110, "path": 100, "med": 120}
        if fam is None or fam not in mult:
            return u.inv(tid, "bad_family")
        med = u.int_in(d.get("medicare_cents"), 0, 1000000000)
        bil = u.int_in(d.get("billed_cents"), 0, 1000000000)
        if med is None or bil is None:
            return u.inv(tid, "bad_cents")
        fs = u.div_he(med * mult[fam], 100)
        allowed = bil if bil < fs else fs
        return {"task_id": tid, "status": "valid", "fee_schedule_cents": fs, "allowed_cents": allowed, "capped": allowed < fs}

    def fn_render_x12(tid, d, u):
        req = ("payer", "payer_id", "last", "member", "npi", "dob", "dos", "codes")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        payer = u.str_id(d.get("payer"))
        payer_id = u.str_id(d.get("payer_id"))
        last = u.str_id(d.get("last"))
        member = u.str_id(d.get("member"))
        if payer is None or payer_id is None or last is None or member is None:
            return u.inv(tid, "bad_string")
        if any(ch in s for s in (payer, payer_id, last, member) for ch in "*~:^"):
            return u.inv(tid, "bad_string")
        npi = u.str_id(d.get("npi"))
        if npi is None or len(npi) != 10 or not all("0" <= c <= "9" for c in npi):
            return u.inv(tid, "bad_npi")
        pref = "80840" + npi[:9]
        s = 0
        for i, ch in enumerate(reversed(pref)):
            v = ord(ch) - 48
            if i % 2 == 0:
                v *= 2
                if v > 9:
                    v -= 9
            s += v
        chk = (10 - (s % 10)) % 10
        if chk != ord(npi[9]) - 48:
            return u.inv(tid, "npi_luhn")
        dob = u.parse_date(d.get("dob"))
        dos = u.parse_date(d.get("dos"))
        if dob is None or dos is None:
            return u.inv(tid, "bad_date")
        codes = d.get("codes")
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 8:
            return u.inv(tid, "bad_codes")
        cv = []
        for c in codes:
            sc = u.str_id(c, cap=3)
            if sc is None:
                return u.inv(tid, "bad_codes")
            for ch in sc:
                if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                    return u.inv(tid, "bad_codes")
            cv.append(sc)
        n = len(cv)
        payload = ("BHT*0022*13*270*" + dos.strftime("%Y%m%d") + "*1200~"
                   + "HL*1**20*1~HL*2*1*21*1~HL*3*2*22*1~"
                   + "NM1*PR*2*" + payer + "*****PI*" + payer_id + "~"
                   + "NM1*1P*2*PROVIDER*****XX*" + npi + "~"
                   + "NM1*IL*1*" + last + "*****MI*" + member + "~"
                   + "DMG*D8*" + dob.strftime("%Y%m%d") + "~"
                   + "DTP*291*D8*" + dos.strftime("%Y%m%d") + "~"
                   + "EQ*" + "*".join(cv) + "~"
                   + "SE*" + str(n) + "*0001~")
        return {"task_id": tid, "status": "valid", "se01_count": n, "npi_valid": True, "payload": payload}

    RENDER_FNS = {
        "med-va-community-care-edi-check": fn_render_va,
        "med-vaccine-cold-chain-ddl-excursion": fn_render_vfc,
        "med-vision-vcode-allowance-calc": fn_render_vcode,
        "med-workers-comp-fee-sched-calc": fn_render_wc,
        "med-x12-270-inquiry-build": fn_render_x12,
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
