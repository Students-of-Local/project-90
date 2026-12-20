#!/usr/bin/env python3
"""Clean-room independent verifier for med-cms-hcc-risk-score-calc."""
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
    def fn_check_hcc(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        fields = ("age", "sex", "icd10_codes")
        miss = [f for f in fields if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in fields for k in d): return u.inv(tid, "invalid_input")
        age = u.int_in(d["age"], 0, 120)
        sex = d["sex"]
        codes = d["icd10_codes"]
        if age is None or type(sex) is not str or (sex != "M" and sex != "F"): return u.inv(tid, "invalid_input")
        if type(codes) is not list or len(codes) > 100: return u.inv(tid, "invalid_input")
        for code in codes:
            if type(code) is not str or len(code) < 3 or len(code) > 10: return u.inv(tid, "invalid_input")
        table = {"E11.9": 19, "E11.21": 18, "I50.9": 85, "I50.32": 86, "J44.9": 111}
        active = []
        for code in codes:
            h = table.get(code)
            if h is not None and h not in active: active.append(h)
        if 18 in active and 19 in active: active = [h for h in active if h != 19]
        if 85 in active and 86 in active: active = [h for h in active if h != 86]
        weights = {18: 302, 19: 204, 85: 323, 86: 180, 111: 210}
        total = 0
        for h in active: total += weights.get(h, 0)
        if age >= 65: total += 350 if sex == "F" else 300
        else: total += 250 if sex == "F" else 200
        if (18 in active or 19 in active) and (85 in active or 86 in active): total += 150
        if 111 in active and (85 in active or 86 in active): total += 100
        raf = str(total // 1000) + "." + str(total % 1000).zfill(3)
        return {"task_id": tid, "status": "valid", "raf": raf, "active_hccs": sorted(active)}

    def fn_check_api(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        fields = ("errors_5xx", "latencies_ms")
        miss = [f for f in fields if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in fields for k in d): return u.inv(tid, "invalid_input")
        err = u.int_in(d["errors_5xx"], 0, 1000000)
        lat = d["latencies_ms"]
        if err is None or type(lat) is not list or len(lat) < 1 or len(lat) > 5000: return u.inv(tid, "invalid_input")
        vals = []
        for item in lat:
            val = u.int_in(item, 0, 60000)
            if val is None: return u.inv(tid, "invalid_input")
            vals.append(val)
        if err > len(vals): return u.inv(tid, "invalid_input")
        n = len(vals)
        s = sorted(vals)
        p95 = s[(95 * n + 99) // 100 - 1]
        av = u.div_he((n - err) * 100000, n)
        er = u.div_he(err * 100000, n)
        av_s = str(av // 1000) + "." + str(av % 1000).zfill(3)
        er_s = str(er // 1000) + "." + str(er % 1000).zfill(3)
        return {"task_id": tid, "status": "valid", "availability_pct": av_s, "error_rate_pct": er_s, "p95_latency_ms": p95, "sla_pass": av >= 99500 and er <= 500 and p95 <= 500}

    def fn_check_mpfs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        fields = ("w", "pe_fac", "pe_nonfac", "mp", "gw", "gpe", "gmp", "cf", "site")
        miss = [f for f in fields if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in fields for k in d): return u.inv(tid, "invalid_input")
        def parser(v):
            if type(v) is int:
                if v < 0 or v > 1000000: return None
                return v * 10000
            if type(v) is not str or len(v) < 1 or len(v) > 12: return None
            chunks = v.split(".")
            if len(chunks) > 2: return None
            whole = chunks[0]
            frac_s = chunks[1] if len(chunks) == 2 else ""
            if len(whole) == 0: return None
            if len(chunks) == 2 and (len(frac_s) == 0 or len(frac_s) > 4): return None
            for c in whole + frac_s:
                if c < "0" or c > "9": return None
            return int(whole) * 10000 + (int(frac_s) * (10 ** (4 - len(frac_s))) if frac_s else 0)
        w, pf, pn = parser(d["w"]), parser(d["pe_fac"]), parser(d["pe_nonfac"])
        mp, gw, gpe = parser(d["mp"]), parser(d["gw"]), parser(d["gpe"])
        gmp, cf = parser(d["gmp"]), parser(d["cf"])
        if None in (w, pf, pn, mp, gw, gpe, gmp, cf): return u.inv(tid, "invalid_input")
        if max(w, pf, pn, mp) > 1000000 or max(gw, gpe, gmp) > 50000 or cf > 1000000: return u.inv(tid, "invalid_input")
        site = d["site"]
        if type(site) is not str or site not in ("facility", "nonfacility"): return u.inv(tid, "invalid_input")
        pe = pf if site == "facility" else pn
        total = w * gw + pe * gpe + mp * gmp
        return {"task_id": tid, "status": "valid", "allowed_cents": u.div_he(total * cf, 10000000000)}

    def fn_check_box19(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        fields = ("box19_text",)
        miss = [f for f in fields if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in fields for k in d): return u.inv(tid, "invalid_input")
        text = d["box19_text"]
        if type(text) is not str or len(text) < 1 or len(text) > 500: return u.inv(tid, "invalid_input")
        import re
        pw = re.findall(r"\bPWK\s*[:#]?\s*([A-Za-z0-9-]{4,20})\b", text, flags=re.IGNORECASE)
        cl = re.findall(r"(?<![A-Za-z0-9])([0-9]{2}[A-Z][0-9]{7})(?![A-Za-z0-9])", text)
        rmk = []
        for part in re.split(r"[;|\r\n]+", text):
            s = part.strip()
            if s == "": continue
            if re.fullmatch(r"PWK\s*[:#]?\s*[A-Za-z0-9-]{4,20}", s, flags=re.IGNORECASE): continue
            if re.fullmatch(r"[0-9]{2}[A-Z][0-9]{7}", s): continue
            rmk.append(s)
        return {"task_id": tid, "status": "valid", "pwk_control_numbers": pw, "clia_ids": cl, "remarks": rmk, "verbatim": text}

    def fn_check_balance(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "invalid_input")
        fields = ("ssn_checked", "ein_checked", "tax_id", "accept_assignment", "total_cents", "paid_cents", "balance_cents")
        miss = [f for f in fields if f not in d or d[f] is None or (type(d[f]) is str and d[f] == "")]
        if miss: return u.need(tid, miss)
        if any(k not in fields for k in d): return u.inv(tid, "invalid_input")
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

    CHECK_FNS = {
        "med-cms-hcc-risk-score-calc": fn_check_hcc,
        "med-cms-interoperability-api-uptime": fn_check_api,
        "med-cms-mpfs-rvu-gpci-calc": fn_check_mpfs,
        "med-cms1500-box19-supplemental-parse": fn_check_box19,
        "med-cms1500-box25-30-balance-tie": fn_check_balance,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_cpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("code", "desc", "pwk")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        code = u.str_id(d["code"], 16)
        if code is None:
            return u.inv(tid, "bad_code")
        desc = d["desc"]
        if not isinstance(desc, str) or len(desc) > 200:
            return u.inv(tid, "bad_desc")
        pwk = d["pwk"]
        if not isinstance(pwk, str) or pwk not in ("Y", "N"):
            return u.inv(tid, "bad_pwk")
        is_unlisted = code[-3:] == "999" or code[-2:] == "99"
        if is_unlisted and desc.strip() == "":
            return u.inv(tid, "missing_desc")
        if is_unlisted and pwk != "Y":
            return u.inv(tid, "missing_pwk")
        return {"task_id": tid, "status": "valid", "unlisted": is_unlisted, "compliant": True}

    def fn_check_crash(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("test_date", "daily_test", "seal_serial", "prev_serial", "opened", "expiry")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        td = u.parse_date(d["test_date"])
        if td is None:
            return u.inv(tid, "bad_test_date")
        dt = d["daily_test"]
        if not isinstance(dt, bool):
            return u.inv(tid, "bad_daily_test")
        if dt is False:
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
        if opened and seal <= prev:
            return u.inv(tid, "seal_not_monotonic")
        if (not opened) and seal != prev:
            return u.inv(tid, "seal_changed_without_open")
        days = (exp - td).days
        alert = True if days <= 30 else False
        return {
            "task_id": tid,
            "status": "valid",
            "days_to_expiry": days,
            "expiry_alert": alert,
        }

    def fn_check_cc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("cc", "proc") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cc = d["cc"]
        proc = d["proc"]
        if not isinstance(cc, list) or not isinstance(proc, list):
            return u.inv(tid, "bad_intervals")
        good = []
        for arr in cc:
            if not isinstance(arr, (list, tuple)) or len(arr) != 2:
                return u.inv(tid, "bad_intervals")
            a = u.int_in(arr[0], 0, 1440)
            b = u.int_in(arr[1], 0, 1440)
            if a is None or b is None or not (a < b):
                return u.inv(tid, "bad_intervals")
            good.append((a, b))
        bad = []
        for arr in proc:
            if not isinstance(arr, (list, tuple)) or len(arr) != 2:
                return u.inv(tid, "bad_intervals")
            a = u.int_in(arr[0], 0, 1440)
            b = u.int_in(arr[1], 0, 1440)
            if a is None or b is None or not (a < b):
                return u.inv(tid, "bad_intervals")
            bad.append((a, b))
        good.sort()
        merged = []
        for s, e in good:
            if len(merged) > 0 and s <= merged[-1][1]:
                last_s, last_e = merged[-1]
                merged[-1] = (last_s, e if e > last_e else last_e)
            else:
                merged.append((s, e))
        bad.sort()
        pmerged = []
        for s, e in bad:
            if len(pmerged) > 0 and s <= pmerged[-1][1]:
                last_s, last_e = pmerged[-1]
                pmerged[-1] = (last_s, e if e > last_e else last_e)
            else:
                pmerged.append((s, e))
        total = 0
        for s, e in merged:
            cover = []
            for ps, pe in pmerged:
                if pe <= s or ps >= e:
                    continue
                cover.append((max(ps, s), min(pe, e)))
            cur = s
            for cs, ce in cover:
                if cs > cur:
                    total += cs - cur
                if ce > cur:
                    cur = ce
            if cur < e:
                total += e - cur
        c99291 = 0 if total < 30 else 1
        c99292 = 0 if total < 75 else (total - 45) // 30
        return {
            "task_id": tid,
            "status": "valid",
            "total_minutes": total,
            "cpt_99291": c99291,
            "cpt_99292": c99292,
        }

    def fn_check_cb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("verified", "callback") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        import datetime

        def _parse(s):
            if not isinstance(s, str) or len(s) != 19:
                return None
            if (s[4], s[7], s[10], s[13], s[16]) != ("-", "-", "T", ":", ":"):
                return None
            parts = (s[0:4], s[5:7], s[8:10], s[11:13], s[14:16], s[17:19])
            for p in parts:
                for ch in p:
                    if ch not in "0123456789":
                        return None
            nums = [int(p) for p in parts]
            try:
                return datetime.datetime(nums[0], nums[1], nums[2], nums[3], nums[4], nums[5])
            except Exception:
                return None

        start = _parse(d["verified"])
        if start is None:
            return u.inv(tid, "bad_verified")
        end = _parse(d["callback"])
        if end is None:
            return u.inv(tid, "bad_callback")
        if end < start:
            return u.inv(tid, "callback_before_verified")
        td = end - start
        seconds = (td.days * 24 + td.seconds // 3600) * 3600 + td.seconds % 3600
        minutes = u.div_he(seconds, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "elapsed_minutes": minutes,
            "sla_breach": seconds > 1800,
        }

    def fn_check_dea(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ndc11", "ordered", "received", "receipt_date", "dea")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ndc = d["ndc11"]
        if not isinstance(ndc, str) or len(ndc) != 11 or any(c not in "0123456789" for c in ndc):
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
        if not ("A" <= dea[0] <= "Z" and "A" <= dea[1] <= "Z"):
            return u.inv(tid, "bad_dea")
        if any(c not in "0123456789" for c in dea[2:]):
            return u.inv(tid, "bad_dea")
        v = [int(dea[2 + i]) for i in range(7)]
        chk = (v[0] + v[2] + v[4] + 2 * (v[1] + v[3] + v[5])) % 10
        if chk != v[6]:
            return u.inv(tid, "bad_dea")
        if received > ordered:
            return u.inv(tid, "over_shipment")
        if received < ordered:
            return u.inv(tid, "unrecorded_partial")
        return {"task_id": tid, "status": "valid", "qty": received, "tied": True}

    CHECK_FNS = {
        "med-cpt-unlisted-xx999-pwk-check": fn_check_cpt,
        "med-crash-cart-seal-expiry-log-audit": fn_check_crash,
        "med-critical-care-99291-time-calc": fn_check_cc,
        "med-critical-lab-callback-30m-sla": fn_check_cb,
        "med-dea-form222-csos-receipt-tie": fn_check_dea,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_tin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for key in ("tin", "ref_qualifier"):
            v = d.get(key)
            if key not in d or v is None or (isinstance(v, str) and not v.strip()):
                miss.append(key)
        if miss:
            return u.need(tid, miss)
        tv, qv = d.get("tin"), d.get("ref_qualifier")
        if not isinstance(tv, str) or not isinstance(qv, str):
            return u.inv(tid, "bad_type")
        q = qv.strip().upper()
        if q != "EI" and q != "SY":
            return u.inv(tid, "bad_qualifier")
        cleaned = "".join(ch for ch in tv.strip() if ch != "-")
        if len(cleaned) != 9:
            return u.inv(tid, "bad_tin_format")
        for ch in cleaned:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_tin_format")
        if cleaned == "123456789" or cleaned == "987654321" or len(set(cleaned)) == 1:
            return u.inv(tid, "placeholder_tin")
        if q == "EI":
            p = int(cleaned[:2])
            ranges = ((1, 6), (10, 16), (20, 26), (30, 39), (40, 48), (50, 59), (60, 67), (70, 77), (80, 88), (90, 99))
            ok = any(lo <= p <= hi for lo, hi in ranges)
            if not ok:
                return u.inv(tid, "invalid_ein_prefix")
            return {"task_id": tid, "status": "valid", "is_ein": True, "is_ssn": False, "tin_digits": int(cleaned)}
        if cleaned[:3] in ("000", "666") or int(cleaned[:3]) >= 900 or cleaned[3:5] == "00" or cleaned[5:] == "0000":
            return u.inv(tid, "invalid_ssn")
        return {"task_id": tid, "status": "valid", "is_ein": False, "is_ssn": True, "tin_digits": int(cleaned)}

    def fn_check_tricare(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for key in ("plan", "sponsor_status", "claims"):
            v = d.get(key)
            if key not in d or v is None or (isinstance(v, str) and not v.strip()):
                miss.append(key)
        if miss:
            return u.need(tid, miss)
        pv, sv, cv = d.get("plan"), d.get("sponsor_status"), d.get("claims")
        if not isinstance(pv, str) or not isinstance(sv, str) or not isinstance(cv, list):
            return u.inv(tid, "bad_type")
        pk, sk = pv.strip().lower(), sv.strip().lower()
        if pk != "prime" and pk != "select":
            return u.inv(tid, "bad_enum")
        if sk != "active_duty" and sk != "retiree":
            return u.inv(tid, "bad_enum")
        if not cv or len(cv) > 50:
            return u.inv(tid, "bad_claims")
        cap = 300000 if sk == "retiree" else 100000
        table = {"prime": {"primary": 2000, "specialty": 3000, "urgent_care": 2000, "emergency": 3000}, "select": {"primary": 2500, "specialty": 3500, "urgent_care": 2500, "emergency": 4000}}
        total = 0
        count = 0
        for claim in cv:
            if not isinstance(claim, dict):
                return u.inv(tid, "bad_claim")
            catv = claim.get("category")
            if not isinstance(catv, str):
                return u.inv(tid, "bad_category")
            ck = catv.strip().lower()
            if ck not in ("primary", "specialty", "urgent_care", "emergency"):
                return u.inv(tid, "bad_category")
            bv = u.int_in(claim.get("billed_cents"), 0, 1000000000)
            if bv is None:
                return u.inv(tid, "bad_amount")
            sched = 0 if sk == "active_duty" else table[pk][ck]
            pay = bv if bv < sched else sched
            room = cap - total
            if pay > room:
                pay = room
            total += pay
            count += 1
        return {"task_id": tid, "status": "valid", "total_patient_cents": total, "cap_cents": cap, "cap_reached": total >= cap, "claims_processed": count, "remaining_cents": cap - total}

    def fn_check_occurrence(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for key in ("statement_from", "statement_through", "occurrences"):
            v = d.get(key)
            if key not in d or v is None or (isinstance(v, str) and not v.strip()):
                miss.append(key)
        if miss:
            return u.need(tid, miss)
        sfi, sti, rows = d.get("statement_from"), d.get("statement_through"), d.get("occurrences")
        if not isinstance(sfi, str) or not isinstance(sti, str) or not isinstance(rows, list):
            return u.inv(tid, "bad_type")
        sf, st = u.parse_date(sfi), u.parse_date(sti)
        if sf is None or st is None:
            return u.inv(tid, "bad_date")
        if sf > st:
            return u.inv(tid, "statement_order")
        if len(rows) > 50:
            return u.inv(tid, "bad_occurrences")
        spans = {"70", "71", "72", "74", "75", "76", "77", "78", "79"}
        n_occ = n_span = q_days = s_days = nc_days = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_item")
            c_raw = row.get("code")
            if not isinstance(c_raw, str):
                return u.inv(tid, "bad_code")
            c = c_raw.strip()
            if len(c) != 2 or c == "00":
                return u.inv(tid, "bad_code")
            for x in c:
                if x < "0" or x > "9":
                    return u.inv(tid, "bad_code")
            if c in spans:
                f_raw, t_raw = row.get("from"), row.get("through")
                if not isinstance(f_raw, str) or not isinstance(t_raw, str):
                    return u.inv(tid, "bad_date")
                fd, td = u.parse_date(f_raw), u.parse_date(t_raw)
                if fd is None or td is None:
                    return u.inv(tid, "bad_date")
                if fd > td:
                    return u.inv(tid, "span_order")
                if fd < sf or td > st:
                    return u.inv(tid, "span_out_of_statement")
                length = (td - fd).days + 1
                n_span += 1
                if c in ("70", "71", "72"):
                    q_days += length
                if c in ("70", "76", "77"):
                    s_days += length
                if c in ("74", "76", "78"):
                    nc_days += length
            else:
                f_raw = row.get("from")
                if not isinstance(f_raw, str):
                    return u.inv(tid, "bad_date")
                fd = u.parse_date(f_raw)
                if fd is None:
                    return u.inv(tid, "bad_date")
                if "through" in row and row.get("through") is not None and row.get("through") != "":
                    return u.inv(tid, "bad_span")
                if fd < sf or fd > st:
                    return u.inv(tid, "span_out_of_statement")
                n_occ += 1
        return {"task_id": tid, "status": "valid", "occurrence_count": n_occ, "span_count": n_span, "qualifying_stay_days": q_days, "snf_days": s_days, "non_covered_days": nc_days}

    def fn_check_value_codes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for key in ("length_of_stay", "covered_days", "non_covered_days", "value_codes"):
            v = d.get(key)
            if key not in d or v is None or (isinstance(v, str) and not v.strip()):
                miss.append(key)
        if miss:
            return u.need(tid, miss)
        los = u.int_in(d.get("length_of_stay"), 1, 366)
        cov = u.int_in(d.get("covered_days"), 0, 366)
        non = u.int_in(d.get("non_covered_days"), 0, 366)
        rows = d.get("value_codes")
        if los is None or cov is None or non is None:
            return u.inv(tid, "bad_int")
        if not isinstance(rows, list):
            return u.inv(tid, "bad_type")
        if len(rows) > 50:
            return u.inv(tid, "bad_value_codes")
        if cov + non != los:
            return u.inv(tid, "day_sum_mismatch")
        allowed = {"80", "81", "82", "83", "A1", "B1", "C1", "48", "49"}
        seen = set()
        money = labs = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_item")
            c_raw = row.get("code")
            if not isinstance(c_raw, str):
                return u.inv(tid, "bad_code")
            c = c_raw.strip().upper()
            if c not in allowed:
                return u.inv(tid, "bad_code")
            if c in seen:
                return u.inv(tid, "duplicate_code")
            seen.add(c)
            val = u.int_in(row.get("value"), 0, 1000000000)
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

    def fn_check_poa_pcs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for key in ("statement_from", "statement_through", "diagnoses", "procedures"):
            v = d.get(key)
            if key not in d or v is None or (isinstance(v, str) and not v.strip()):
                miss.append(key)
        if miss:
            return u.need(tid, miss)
        sfi, sti = d.get("statement_from"), d.get("statement_through")
        diags, procs = d.get("diagnoses"), d.get("procedures")
        if not isinstance(sfi, str) or not isinstance(sti, str) or not isinstance(diags, list) or not isinstance(procs, list):
            return u.inv(tid, "bad_type")
        sf, st = u.parse_date(sfi), u.parse_date(sti)
        if sf is None or st is None:
            return u.inv(tid, "bad_date")
        if sf > st:
            return u.inv(tid, "statement_order")
        if len(diags) == 0 or len(diags) > 50:
            return u.inv(tid, "bad_diagnoses")
        if len(procs) == 0 or len(procs) > 50:
            return u.inv(tid, "bad_procedures")
        exempt = {"A50", "A500", "A501", "A502", "A503", "A504", "A505", "A506", "A507", "A509", "B20", "D66", "D67", "D68", "D69", "D70", "D71", "D72", "D73", "D80", "D81", "D82", "D83", "D84", "E84", "F1121", "G40", "G400", "G401", "G402", "G403", "G404", "G405", "G406", "G407", "G408", "G409", "I252", "N186", "O987", "P961", "Z21", "Z992"}
        diag_count = exempt_count = 0
        for item in diags:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            code, poa = item.get("code"), item.get("poa")
            if not isinstance(code, str) or not isinstance(poa, str):
                return u.inv(tid, "bad_diag")
            norm = ""
            for ch in code.strip().upper():
                if ch != ".":
                    norm += ch
            if len(norm) < 3 or len(norm) > 7:
                return u.inv(tid, "bad_diag_code")
            for idx, ch in enumerate(norm):
                if idx == 0:
                    if ch < "A" or ch > "Z":
                        return u.inv(tid, "bad_diag_code")
                elif not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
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
        for item in procs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            code, date_raw = item.get("code"), item.get("date")
            if not isinstance(code, str) or not isinstance(date_raw, str):
                return u.inv(tid, "bad_pcs")
            pcode = code.strip().upper()
            if len(pcode) != 7:
                return u.inv(tid, "bad_pcs")
            if pcode[0] < "0" or pcode[0] > "9":
                return u.inv(tid, "bad_pcs")
            for ch in pcode:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "bad_pcs")
            dt = u.parse_date(date_raw)
            if dt is None:
                return u.inv(tid, "bad_date")
            if dt < sf or dt > st:
                return u.inv(tid, "proc_date_out_of_statement")
            proc_count += 1
        return {"task_id": tid, "status": "valid", "diag_count": diag_count, "proc_count": proc_count, "exempt_count": exempt_count, "poa_exempt_ok": True, "pcs_dates_ok": True}

    CHECK_FNS = {
        "med-tin-ein-ssn-837-qualifier-audit": fn_check_tin,
        "med-tricare-champus-drg-cat-cap": fn_check_tricare,
        "med-ub04-fl31-36-occurrence-spans": fn_check_occurrence,
        "med-ub04-fl39-41-value-codes-tie": fn_check_value_codes,
        "med-ub04-fl66-72-poa-icd-align": fn_check_poa_pcs,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_va(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = []
        for k in ("referral_number", "ref_qualifier", "seoc_start", "seoc_end", "dos", "cpt", "auth_cpts"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        pn = u.str_id(d["referral_number"])
        q = u.str_id(d["ref_qualifier"])
        if pn is None or q is None:
            return u.inv(tid, "bad_string")
        if q != "9F":
            return u.inv(tid, "bad_ref_qualifier")
        ds = u.parse_date(d["seoc_start"])
        de = u.parse_date(d["seoc_end"])
        dd = u.parse_date(d["dos"])
        if ds is None or de is None or dd is None:
            return u.inv(tid, "bad_date")
        if ds > de:
            return u.inv(tid, "bad_seoc_range")
        if not (ds <= dd <= de):
            return u.inv(tid, "dos_outside_seoc")
        cp = u.str_id(d["cpt"])
        if cp is None:
            return u.inv(tid, "bad_cpt")
        raw = d["auth_cpts"]
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "bad_auth_cpts")
        seen = set()
        for item in raw:
            s = u.str_id(item)
            if s is None:
                return u.inv(tid, "bad_auth_cpts")
            seen.add(s)
        if cp not in seen:
            return u.inv(tid, "cpt_out_of_scope")
        return {"task_id": tid, "status": "valid", "seoc_contained": True, "cpt_in_scope": True}

    def fn_check_vfc(tid, d, u):
        def _parse_t(s):
            if type(s) is not str or not s:
                return None
            k = 0
            sign = 1
            if s[0] == "-":
                sign = -1
                k = 1
            if k >= len(s):
                return None
            whole = 0
            cnt = 0
            while k < len(s) and "0" <= s[k] <= "9":
                whole = whole * 10 + (ord(s[k]) - 48)
                cnt += 1
                k += 1
            if cnt == 0 or cnt > 6:
                return None
            frac = 0
            if k < len(s):
                if s[k] != ".":
                    return None
                k += 1
                fc = 0
                while k < len(s) and "0" <= s[k] <= "9":
                    if fc < 2:
                        frac = frac * 10 + (ord(s[k]) - 48)
                    fc += 1
                    k += 1
                if fc == 0 or fc > 2 or k != len(s):
                    return None
                if fc == 1:
                    frac *= 10
            out = whole * 100 + frac
            if out > 100000:
                return None
            return out * sign
        csv_present = "readings_csv" in d and d["readings_csv"] is not None
        unit = u.str_id(d["unit_type"])
        if unit not in ("refrigerator", "freezer"):
            return u.inv(tid, "bad_unit_type")
        low, high = (200, 800) if unit == "refrigerator" else (-5000, -1500)
        samples = []
        if csv_present:
            raw = d["readings_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("minute", "temp_c", "alarm"), max_rows=50)
            if rows is None or not isinstance(rows, list) or len(rows) < 2 or len(rows) > 50:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                minute = u.csv_int(row[0], 0, 1440)
                if minute is None:
                    return u.inv(tid, "bad_minute")
                temp = _parse_t(row[1])
                if temp is None:
                    return u.inv(tid, "bad_temp")
                alarm = u.csv_bool(row[2])
                if alarm is None:
                    return u.inv(tid, "bad_csv")
                bad = temp < low or temp > high
                if alarm != bad:
                    return u.inv(tid, "bad_alarm")
                samples.append((minute, temp))
        else:
            raw = d["readings"]
            if not isinstance(raw, list) or len(raw) < 2 or len(raw) > 50:
                return u.inv(tid, "bad_readings")
            for entry in raw:
                if not isinstance(entry, dict) or "m" not in entry or "t" not in entry:
                    return u.inv(tid, "bad_readings")
                minute = u.int_in(entry["m"], 0, 1440)
                if minute is None:
                    return u.inv(tid, "bad_minute")
                temp = _parse_t(entry["t"])
                if temp is None:
                    return u.inv(tid, "bad_temp")
                samples.append((minute, temp))
        for idx in range(len(samples) - 1):
            if samples[idx + 1][0] <= samples[idx][0]:
                return u.inv(tid, "bad_order")
        minutes = 0
        last_idx = len(samples) - 1
        for idx in range(last_idx):
            temp = samples[idx][1]
            if temp < low or temp > high:
                minutes += samples[idx + 1][0] - samples[idx][0]
        if samples[last_idx][1] < low or samples[last_idx][1] > high:
            minutes += samples[last_idx][0] - samples[last_idx - 1][0]
        return {"task_id": tid, "status": "valid", "excursion_minutes": minutes, "excursion": minutes > 0}

    def fn_check_vcode(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("vcode", "billed_cents", "allowance_cents", "copay_cents", "patient_oop_cents"):
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        code = u.str_id(d["vcode"])
        if code is None or len(code) != 5 or code[0] != "V":
            return u.inv(tid, "bad_vcode")
        for ch in code[1:]:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_vcode")
        if int(code[1:]) < 2020 or int(code[1:]) > 2799:
            return u.inv(tid, "bad_vcode")
        billed = u.int_in(d["billed_cents"], 0, 100000000)
        allowance = u.int_in(d["allowance_cents"], 0, 100000000)
        copay = u.int_in(d["copay_cents"], 0, 100000000)
        claimed = u.int_in(d["patient_oop_cents"], 0, 100000000)
        if billed is None or allowance is None or copay is None or claimed is None:
            return u.inv(tid, "bad_cents")
        extra = billed - allowance
        if extra < 0:
            extra = 0
        patient_overage = u.div_he(extra * 80, 100)
        total = patient_overage + copay
        if claimed != total:
            return u.inv(tid, "oop_mismatch")
        return {"task_id": tid, "status": "valid", "overage_due_cents": patient_overage, "expected_oop_cents": total, "oop_matches": True}

    def fn_check_wc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("cpt", "family", "medicare_cents", "billed_cents"):
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        cpt = u.str_id(d["cpt"])
        if cpt is None or len(cpt) != 5:
            return u.inv(tid, "bad_cpt")
        for ch in cpt:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_cpt")
        fam = u.str_id(d["family"])
        if fam == "em":
            pct = 160
        elif fam == "surgery":
            pct = 125
        elif fam == "radiology":
            pct = 110
        elif fam == "path":
            pct = 100
        elif fam == "med":
            pct = 120
        else:
            return u.inv(tid, "bad_family")
        medicare = u.int_in(d["medicare_cents"], 0, 1000000000)
        billed = u.int_in(d["billed_cents"], 0, 1000000000)
        if medicare is None or billed is None:
            return u.inv(tid, "bad_cents")
        schedule = u.div_he(medicare * pct, 100)
        allowed = min(billed, schedule)
        return {"task_id": tid, "status": "valid", "fee_schedule_cents": schedule, "allowed_cents": allowed, "capped": allowed < schedule}

    def fn_check_x12(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("payer", "payer_id", "last", "member", "npi", "dob", "dos", "codes"):
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        payer = u.str_id(d["payer"])
        pid = u.str_id(d["payer_id"])
        last = u.str_id(d["last"])
        member = u.str_id(d["member"])
        if payer is None or pid is None or last is None or member is None:
            return u.inv(tid, "bad_string")
        if any(ch in s for s in (payer, pid, last, member) for ch in "*~:^"):
            return u.inv(tid, "bad_string")
        npi = u.str_id(d["npi"])
        if npi is None or len(npi) != 10:
            return u.inv(tid, "bad_npi")
        for ch in npi:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_npi")
        p = "80840" + npi[:9]
        total = 0
        for idx, ch in enumerate(p):
            dg = ord(ch) - 48
            if (len(p) - idx) % 2 == 1:
                dg *= 2
                if dg > 9:
                    dg -= 9
            total += dg
        if (10 - (total % 10)) % 10 != ord(npi[9]) - 48:
            return u.inv(tid, "npi_luhn")
        dob = u.parse_date(d["dob"])
        dos = u.parse_date(d["dos"])
        if dob is None or dos is None:
            return u.inv(tid, "bad_date")
        codes = d["codes"]
        if not isinstance(codes, list) or len(codes) == 0 or len(codes) > 8:
            return u.inv(tid, "bad_codes")
        svc = []
        for item in codes:
            code = u.str_id(item, cap=3)
            if code is None:
                return u.inv(tid, "bad_codes")
            for ch in code:
                ok = ("0" <= ch <= "9") or ("A" <= ch <= "Z")
                if not ok:
                    return u.inv(tid, "bad_codes")
            svc.append(code)
        count = len(svc)
        bht_date = dos.strftime("%Y%m%d")
        dod = dob.strftime("%Y%m%d")
        payload = "BHT*0022*13*270*" + bht_date + "*1200~"
        payload += "HL*1**20*1~HL*2*1*21*1~HL*3*2*22*1~"
        payload += "NM1*PR*2*" + payer + "*****PI*" + pid + "~"
        payload += "NM1*1P*2*PROVIDER*****XX*" + npi + "~"
        payload += "NM1*IL*1*" + last + "*****MI*" + member + "~"
        payload += "DMG*D8*" + dod + "~DTP*291*D8*" + bht_date + "~"
        payload += "EQ*" + "*".join(svc) + "~SE*" + str(count) + "*0001~"
        return {"task_id": tid, "status": "valid", "se01_count": count, "npi_valid": True, "payload": payload}

    CHECK_FNS = {
        "med-va-community-care-edi-check": fn_check_va,
        "med-vaccine-cold-chain-ddl-excursion": fn_check_vfc,
        "med-vision-vcode-allowance-calc": fn_check_vcode,
        "med-workers-comp-fee-sched-calc": fn_check_wc,
        "med-x12-270-inquiry-build": fn_check_x12,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Patient demographics + ICD-10-CM list to CMS-HCC v28 RAF score arithmetic": "med-cms-hcc-risk-score-calc",
  "CMS-9115 Patient Access / Provider Directory FHIR API SLA uptime rollup": "med-cms-interoperability-api-uptime",
  "CPT Work/PE/MP RVUs + MAC locality GPCI + CF to Medicare allowed cents": "med-cms-mpfs-rvu-gpci-calc",
  "CMS-1500 Box 19 supplemental PWK/CLIA/NDC/narrative token parser": "med-cms1500-box19-supplemental-parse",
  "CMS-1500 Box 25-30 TIN/EIN, assignment, paid & balance-due cent proof": "med-cms1500-box25-30-balance-tie",
  "Unlisted CPT/HCPCS (xx999 / NOC) claims to narrative & PWK attachment check": "med-cpt-unlisted-xx999-pwk-check",
  "Hospital crash-cart tamper-seal serials & earliest-expiring item log": "med-crash-cart-seal-expiry-log-audit",
  "Critical care discrete timestamp segments minus bundled procedures to units": "med-critical-care-99291-time-calc",
  "Critical-value lab callback audit log (verified TS -> read-back TS <= 30m)": "med-critical-lab-callback-30m-sla",
  "DEA Form 222 / CSOS electronic CII order lines vs wholesaler invoice check": "med-dea-form222-csos-receipt-tie",
  "Provider Tax ID (EIN XX-XXXXXXX vs SSN) vs X12 837 REF*EI/SY qualifier check": "med-tin-ein-ssn-837-qualifier-audit",
  "TRICARE Prime/Select sponsor-rank copay & catastrophic cap accumulator": "med-tricare-champus-drg-cat-cap",
  "UB-04 FL 31-36 occurrence codes & occurrence span date-range check": "med-ub04-fl31-36-occurrence-spans",
  "UB-04 FL 39-41 value codes, covered/non-covered days & dollar math": "med-ub04-fl39-41-value-codes-tie",
  "UB-04 FL 66-72 ICD-10-CM POA indicators (Y/N/U/W/1) & PCS dates check": "med-ub04-fl66-72-poa-icd-align",
  "VA Community Care Network (CCN) 837 claim referral-number & SEOC audit": "med-va-community-care-edi-check",
  "CDC VFC continuous digital data-logger (DDL) CSV to temp excursion audit": "med-vaccine-cold-chain-ddl-excursion",
  "Optometry V-code frame/lens/contact claim vs plan allowance & copay math": "med-vision-vcode-allowance-calc",
  "State workers-comp percent-of-Medicare & billed-cap fee calculator": "med-workers-comp-fee-sched-calc",
  "Patient demographics + DOS + STC list to valid X12 270 inquiry payload": "med-x12-270-inquiry-build"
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
