#!/usr/bin/env python3
"""Clean-room independent verifier for address-parse."""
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
  "address-parse": "address-parse",
  "bank-iban-bic-extract": "bank-iban-bic-extract",
  "contact-extract": "contact-extract",
  "currency-minor-units": "currency-minor-units",
  "email-addr-extract": "email-addr-extract",
  "flight-pnr-extract": "flight-pnr-extract",
  "freight-bol-extract": "freight-bol-extract",
  "hts-code-format-lookup": "hts-code-format-lookup",
  "icd10cm-code-validate": "icd10cm-code-validate",
  "incoterms-code-extract": "incoterms-code-extract",
  "ini-conf-to-json": "ini-conf-to-json",
  "insurance-policy-card": "insurance-policy-card",
  "isbn-book-metadata": "isbn-book-metadata",
  "job-posting-extract": "job-posting-extract",
  "log-timeline": "log-timeline",
  "payment-posting-remittance": "payment-posting-remittance",
  "product-spec-matrix": "product-spec-matrix",
  "resume-to-json": "resume-to-json",
  "std-1098-1099div-b-extract": "std-1098-1099div-b-extract",
  "std-aircraft-metar-taf-decode": "std-aircraft-metar-taf-decode"
}
REQ_FIELDS = {
  "address-parse": [
    "addr_text"
  ],
  "bank-iban-bic-extract": [
    "wire_text"
  ],
  "contact-extract": [
    "sig_text"
  ],
  "currency-minor-units": [
    "amt_text"
  ],
  "email-addr-extract": [
    "raw_text"
  ],
  "flight-pnr-extract": [
    "pnr_text"
  ],
  "freight-bol-extract": [
    "bol_text"
  ],
  "hts-code-format-lookup": [
    "hts_text"
  ],
  "icd10cm-code-validate": [
    "code_text"
  ],
  "incoterms-code-extract": [
    "clause_text"
  ],
  "ini-conf-to-json": [
    "ini_text"
  ],
  "insurance-policy-card": [
    "decl_text"
  ],
  "isbn-book-metadata": [
    "book_text"
  ],
  "job-posting-extract": [
    "post_text"
  ],
  "log-timeline": [
    "log_text"
  ],
  "payment-posting-remittance": [
    "remit_text"
  ],
  "product-spec-matrix": [
    "spec_text"
  ],
  "resume-to-json": [
    "resume_text"
  ],
  "std-1098-1099div-b-extract": [
    "tax_text"
  ],
  "std-aircraft-metar-taf-decode": [
    "bulletin"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "address-parse": [
    "addr_text"
  ],
  "bank-iban-bic-extract": [
    "wire_text"
  ],
  "contact-extract": [
    "sig_text"
  ],
  "currency-minor-units": [
    "amt_text"
  ],
  "email-addr-extract": [
    "raw_text"
  ],
  "flight-pnr-extract": [
    "pnr_text"
  ],
  "freight-bol-extract": [
    "bol_text"
  ],
  "hts-code-format-lookup": [
    "hts_text"
  ],
  "icd10cm-code-validate": [
    "code_text"
  ],
  "incoterms-code-extract": [
    "clause_text"
  ],
  "ini-conf-to-json": [
    "ini_text"
  ],
  "insurance-policy-card": [
    "decl_text"
  ],
  "isbn-book-metadata": [
    "book_text"
  ],
  "job-posting-extract": [
    "post_text"
  ],
  "log-timeline": [
    "log_text"
  ],
  "payment-posting-remittance": [
    "remit_text"
  ],
  "product-spec-matrix": [
    "spec_text"
  ],
  "resume-to-json": [
    "resume_text"
  ],
  "std-1098-1099div-b-extract": [
    "tax_text"
  ],
  "std-aircraft-metar-taf-decode": [
    "bulletin"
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
        "adr_prs": "address-parse",
        "bnk_ibn": "bank-iban-bic-extract",
        "cnt_ext": "contact-extract",
        "ccy_min": "currency-minor-units",
        "eml_ext": "email-addr-extract",
    }

    _US_STATES = frozenset({
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI",
        "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN",
        "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH",
        "OK", "OR", "PA", "PR", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA",
        "WA", "WV", "WI", "WY",
    })

    _IBAN_LEN = {
        "AT": 20, "BE": 16, "CH": 21, "DE": 22, "DK": 18, "ES": 24, "FI": 18,
        "FR": 27, "GB": 22, "IE": 22, "IT": 27, "LU": 20, "NL": 18, "NO": 15,
        "PL": 28, "PT": 25, "SE": 24,
    }

    _ISO4217_EXP = {
        "JPY": 0, "KRW": 0, "VND": 0, "CLP": 0, "ISK": 0, "PYG": 0, "RWF": 0,
        "UGX": 0, "XAF": 0, "XOF": 0,
        "USD": 2, "EUR": 2, "GBP": 2, "CAD": 2, "AUD": 2, "CHF": 2, "CNY": 2,
        "INR": 2, "BRL": 2, "MXN": 2, "SGD": 2, "HKD": 2, "NZD": 2, "SEK": 2,
        "NOK": 2, "DKK": 2, "PLN": 2, "ZAR": 2, "TRY": 2, "AED": 2, "SAR": 2,
        "BHD": 3, "IQD": 3, "JOD": 3, "KWD": 3, "LYD": 3, "OMR": 3, "TND": 3,
    }

    def fn_check_adr_prs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["addr_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc == 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in body.split(",")]
        if len(segs) < 3 or len(segs) > 5 or any(len(s) == 0 for s in segs):
            return u.inv(tid, "bad_input")
        last = segs[-1]
        if len(last) == 2 and all("A" <= c <= "Z" for c in last):
            cc = last
            core = segs[:-1]
        else:
            cc = "US"
            core = segs
        if len(core) == 3:
            st_line, cty, stp = core[0], core[1], core[2]
            un = ""
        elif len(core) == 4:
            st_line, un, cty, stp = core[0], core[1], core[2], core[3]
        else:
            return u.inv(tid, "bad_input")
        sp_idx = st_line.find(" ")
        if sp_idx <= 0:
            return u.inv(tid, "bad_input")
        hn = st_line[:sp_idx]
        sn = st_line[sp_idx + 1:].strip()
        if not u.digits(hn) or len(hn) > 8 or not sn:
            return u.inv(tid, "bad_input")
        has_alpha = False
        for ch in cty:
            if ch.isalpha():
                has_alpha = True
            elif ch not in " -.":
                return u.inv(tid, "bad_input")
        if not has_alpha:
            return u.inv(tid, "bad_input")
        ws = stp.split()
        if len(ws) != 2:
            return u.inv(tid, "bad_input")
        st_code, pc = ws[0], ws[1]
        if len(st_code) != 2 or not all("A" <= c <= "Z" for c in st_code):
            return u.inv(tid, "bad_input")
        plus4 = False
        if cc == "US":
            if st_code not in _US_STATES:
                return u.inv(tid, "bad_input")
            dash = pc.find("-")
            if dash != -1:
                if pc.find("-", dash + 1) != -1:
                    return u.inv(tid, "bad_input")
                p1, p2 = pc[:dash], pc[dash + 1:]
                if len(p1) != 5 or len(p2) != 4 or not (u.digits(p1) and u.digits(p2)):
                    return u.inv(tid, "bad_input")
                plus4 = True
            else:
                if len(pc) != 5 or not u.digits(pc):
                    return u.inv(tid, "bad_input")
        else:
            if len(pc) < 3 or len(pc) > 10 or pc[0] == "-" or pc[-1] == "-":
                return u.inv(tid, "bad_input")
            for ch in pc:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "-"):
                    return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "house_num": hn,
            "street_name": sn,
            "unit": un,
            "city": cty,
            "state": st_code,
            "postal": pc,
            "country": cc,
            "has_plus4": plus4,
        }

    def fn_check_bnk_ibn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["wire_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        fields = {}
        for chunk in body.split("|"):
            c = chunk.strip()
            eq = c.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            key = c[:eq].strip().upper()
            val = c[eq + 1:].strip()
            if key not in ("IBAN", "BIC", "CCY", "AMT") or key in fields or not val:
                return u.inv(tid, "bad_input")
            fields[key] = val
        if set(fields.keys()) != {"IBAN", "BIC", "CCY", "AMT"}:
            return u.inv(tid, "bad_input")
        ib = fields["IBAN"].replace(" ", "").upper()
        if len(ib) < 15 or len(ib) > 34 or not all(("A" <= ch <= "Z") or ("0" <= ch <= "9") for ch in ib):
            return u.inv(tid, "bad_input")
        country = ib[0:2]
        chk = ib[2:4]
        exp_len = _IBAN_LEN.get(country)
        if exp_len is None or len(ib) != exp_len or not u.digits(chk):
            return u.inv(tid, "bad_input")
        expanded = []
        for ch in ib[4:] + ib[:4]:
            if "0" <= ch <= "9":
                expanded.append(ch)
            else:
                expanded.append(str(ord(ch) - 55))
        is_mod1 = (int("".join(expanded)) % 97) == 1
        sw = fields["BIC"].upper()
        if len(sw) not in (8, 11) or not all(("A" <= ch <= "Z") or ("0" <= ch <= "9") for ch in sw):
            return u.inv(tid, "bad_input")
        bk = sw[0:4]
        sw_cc = sw[4:6]
        if not (all("A" <= ch <= "Z" for ch in bk) and all("A" <= ch <= "Z" for ch in sw_cc)):
            return u.inv(tid, "bad_input")
        cur = fields["CCY"].upper()
        if len(cur) != 3 or not all("A" <= ch <= "Z" for ch in cur):
            return u.inv(tid, "bad_input")
        amt_v = u.csv_int(fields["AMT"], 1, 100000000)
        if amt_v is None:
            return u.inv(tid, "bad_input")
        same_cc = country == sw_cc
        return {
            "task_id": tid,
            "status": "valid",
            "iban": ib,
            "country": country,
            "check_digits": chk,
            "iban_mod97_ok": is_mod1,
            "bic": sw,
            "bank_code": bk,
            "bic_country": sw_cc,
            "country_match": same_cc,
            "ccy": cur,
            "amt_minor": amt_v,
            "wire_ok": is_mod1 and same_cc,
        }

    def fn_check_cnt_ext(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["sig_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        segs = body.split("|")
        if len(segs) > 10:
            return u.inv(tid, "bad_input")
        em = ""
        ph = ""
        lbls = []
        for seg in segs:
            s = seg.strip()
            if not s:
                return u.inv(tid, "bad_input")
            if "@" in s:
                if em or " " in s or s.count("@") != 1:
                    return u.inv(tid, "bad_input")
                a, b = s.split("@", 1)
                if not a or not b or "." not in b or b[0] == "." or b[-1] == ".":
                    return u.inv(tid, "bad_input")
                em = s.lower()
            else:
                dcnt = 0
                p_ok = True
                for ch in s:
                    if "0" <= ch <= "9":
                        dcnt += 1
                    elif ch not in "+-(). ":
                        p_ok = False
                        break
                if p_ok and dcnt >= 7:
                    if ph or dcnt > 15:
                        return u.inv(tid, "bad_input")
                    ds = "".join(ch for ch in s if "0" <= ch <= "9")
                    ph = ("+" + ds) if s[0] == "+" else ds
                else:
                    lbls.append(s)
        if len(lbls) < 1 or len(lbls) > 3:
            return u.inv(tid, "bad_input")
        fn = lbls[0]
        tl = lbls[1] if len(lbls) == 3 else ""
        og = lbls[2] if len(lbls) == 3 else (lbls[1] if len(lbls) == 2 else "")
        vc = ["BEGIN:VCARD", "VERSION:3.0", "FN:" + fn]
        if tl:
            vc.append("TITLE:" + tl)
        if og:
            vc.append("ORG:" + og)
        if em:
            vc.append("EMAIL:" + em)
        if ph:
            vc.append("TEL:" + ph)
        vc.append("END:VCARD")
        return {
            "task_id": tid,
            "status": "valid",
            "full_name": fn,
            "title": tl,
            "org": og,
            "email": em,
            "phone": ph,
            "vcard": ";".join(vc),
            "complete": (len(fn) > 0) and (len(em) > 0) and (len(ph) > 0),
        }

    def fn_check_ccy_min(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["amt_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 80:
            return u.inv(tid, "bad_input")
        parts = body.split()
        if len(parts) < 2 or len(parts) > 3:
            return u.inv(tid, "bad_input")
        cur = parts[0].upper()
        ex = _ISO4217_EXP.get(cur)
        if ex is None:
            return u.inv(tid, "bad_input")
        num_s = parts[1]
        fb = 0
        if len(parts) == 3:
            if not parts[2].startswith("fee="):
                return u.inv(tid, "bad_input")
            fb = u.csv_int(parts[2][4:], 0, 5000)
            if fb is None:
                return u.inv(tid, "bad_input")
        dot = num_s.find(".")
        if dot != -1:
            if ex == 0 or num_s.find(".", dot + 1) != -1:
                return u.inv(tid, "bad_input")
            wh_s, fr_s = num_s[:dot], num_s[dot + 1:]
            if not u.digits(wh_s) or not u.digits(fr_s) or len(fr_s) > ex:
                return u.inv(tid, "bad_input")
            fr_full = fr_s.ljust(ex, "0")
        else:
            wh_s = num_s
            if not u.digits(wh_s):
                return u.inv(tid, "bad_input")
            fr_full = "0" * ex
        wh_v = u.csv_int(wh_s, 0, 100000000)
        if wh_v is None:
            return u.inv(tid, "bad_input")
        scale = 10 ** ex
        tot_m = wh_v * scale + (int(fr_full) if ex > 0 else 0)
        if tot_m <= 0:
            return u.inv(tid, "bad_input")
        fm = rhe(tot_m * fb, 10000)
        fmt = cur + " " + str(wh_v) + (("." + fr_full) if ex > 0 else "")
        return {
            "task_id": tid,
            "status": "valid",
            "currency": cur,
            "exp_digits": ex,
            "minor_units": tot_m,
            "fee_bps": fb,
            "fee_minor": fm,
            "net_minor": tot_m - fm,
            "canonical": fmt,
        }

    def fn_check_eml_ext(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["raw_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        delim = ";" if ";" in body else ","
        chunks = body.split(delim)
        if len(chunks) > 20:
            return u.inv(tid, "bad_input")
        loc_extra = frozenset(".!#$%&'*+-/=?^_`{|}~")
        uniq = {}
        dups = 0
        dom_set = set()
        for raw_it in chunks:
            s = raw_it.strip()
            if not s:
                return u.inv(tid, "bad_input")
            has_l = "<" in s
            has_r = ">" in s
            if has_l or has_r:
                if not (has_l and has_r) or s.count("<") != 1 or s.count(">") != 1 or s[-1] != ">":
                    return u.inv(tid, "bad_input")
                pos = s.find("<")
                dn = s[:pos].strip()
                em = s[pos + 1:-1].strip()
            else:
                dn = ""
                em = s
            if not em or " " in em or em.count("@") != 1:
                return u.inv(tid, "bad_input")
            at = em.find("@")
            lp = em[:at]
            dp = em[at + 1:]
            if len(lp) < 1 or len(lp) > 64 or lp[0] == "." or lp[-1] == "." or ".." in lp:
                return u.inv(tid, "bad_input")
            for ch in lp:
                if not (ch.isalnum() or ch in loc_extra):
                    return u.inv(tid, "bad_input")
            if len(dp) < 3 or len(dp) > 253 or "." not in dp:
                return u.inv(tid, "bad_input")
            dlbs = dp.split(".")
            if len(dlbs[-1]) < 2 or not dlbs[-1].isalpha():
                return u.inv(tid, "bad_input")
            for lb in dlbs:
                if len(lb) < 1 or len(lb) > 63 or lb[0] == "-" or lb[-1] == "-":
                    return u.inv(tid, "bad_input")
                if not all(ch.isalnum() or ch == "-" for ch in lb):
                    return u.inv(tid, "bad_input")
            low = em.lower()
            if low in uniq:
                dups += 1
            else:
                uniq[low] = dn
                dom_set.add(dp.lower())
        ems = sorted(uniq)
        return {
            "task_id": tid,
            "status": "valid",
            "emails": ems,
            "display_names": [e + "=" + uniq[e] for e in ems if uniq[e]],
            "domains": sorted(dom_set),
            "unique_count": len(ems),
            "dup_count": dups,
            "all_unique": dups == 0,
        }

    CHECK_FNS = {
        "address-parse": fn_check_adr_prs,
        "bank-iban-bic-extract": fn_check_bnk_ibn,
        "contact-extract": fn_check_cnt_ext,
        "currency-minor-units": fn_check_ccy_min,
        "email-addr-extract": fn_check_eml_ext,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "flt_pnr": "flight-pnr-extract",
        "frt_bol": "freight-bol-extract",
        "hts_fmt": "hts-code-format-lookup",
        "icd_val": "icd10cm-code-validate",
        "ico_trm": "incoterms-code-extract",
    }

    _HS_SEC_CUTS = (
        (5, 1), (14, 2), (15, 3), (24, 4), (27, 5), (38, 6), (40, 7),
        (43, 8), (46, 9), (49, 10), (63, 11), (67, 12), (70, 13), (71, 14),
        (83, 15), (85, 16), (89, 17), (92, 18), (93, 19), (96, 20), (99, 21),
    )

    _INCOTERMS = {
        "EXW": ("any", "premises"),
        "FCA": ("any", "carrier"),
        "CPT": ("any", "carrier"),
        "CIP": ("any", "carrier"),
        "DAP": ("any", "dest"),
        "DPU": ("any", "unloaded"),
        "DDP": ("any", "dest"),
        "FAS": ("sea", "alongside"),
        "FOB": ("sea", "on_board"),
        "CFR": ("sea", "on_board"),
        "CIF": ("sea", "on_board"),
    }

    def fn_check_flt_pnr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["pnr_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        loc_code = None
        pax_name = None
        leg_strs = []
        for item in body.split("|"):
            s = item.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k == "PNR":
                if loc_code is not None or len(v) != 6 or not v.isalnum():
                    return u.inv(tid, "bad_input")
                loc_code = v.upper()
            elif k == "PAX":
                if pax_name is not None or len(v) < 2 or len(v) > 60 or not all(ch.isalpha() or ch in " -/" for ch in v):
                    return u.inv(tid, "bad_input")
                pax_name = v
            elif k == "LEG":
                leg_strs.append(v)
            else:
                return u.inv(tid, "bad_input")
        if not loc_code or not pax_name or len(leg_strs) < 1 or len(leg_strs) > 6:
            return u.inv(tid, "bad_input")
        parsed = []
        car_set = set()
        dur_sum = 0
        for ls in leg_strs:
            toks = ls.split()
            if len(toks) != 4:
                return u.inv(tid, "bad_input")
            cf = toks[0].upper()
            if len(cf) < 3 or len(cf) > 6:
                return u.inv(tid, "bad_input")
            al, fn = cf[:2], cf[2:]
            if not al.isalnum() or not any("A" <= ch <= "Z" for ch in al) or not u.digits(fn):
                return u.inv(tid, "bad_input")
            fn_i = int(fn)
            if fn_i < 1 or fn_i > 9999:
                return u.inv(tid, "bad_input")
            rt = toks[1].upper()
            dash = rt.find("-")
            if dash != 3 or len(rt) != 7 or rt.find("-", 4) != -1:
                return u.inv(tid, "bad_input")
            o_ap, d_ap = rt[:3], rt[4:]
            if not (all("A" <= c <= "Z" for c in o_ap) and all("A" <= c <= "Z" for c in d_ap)) or o_ap == d_ap:
                return u.inv(tid, "bad_input")
            dt = u.parse_date(toks[2])
            mins = u.csv_int(toks[3], 15, 1200)
            if dt is None or mins is None:
                return u.inv(tid, "bad_input")
            car_set.add(al)
            dur_sum += mins
            parsed.append((cf, o_ap, d_ap, dt, toks[2], mins))
        is_conn = all(parsed[i][1] == parsed[i - 1][2] for i in range(1, len(parsed)))
        is_chr = all(parsed[i][3] >= parsed[i - 1][3] for i in range(1, len(parsed)))
        return {
            "task_id": tid,
            "status": "valid",
            "pnr": loc_code,
            "pax": pax_name,
            "leg_count": len(parsed),
            "origin": parsed[0][1],
            "final_dest": parsed[-1][2],
            "total_min": dur_sum,
            "carriers": sorted(car_set),
            "legs": [f"{p[0]}|{p[1]}-{p[2]}|{p[4]}|{p[5]}" for p in parsed],
            "connected": is_conn,
            "chrono_ok": is_chr,
        }

    def fn_check_frt_bol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["bol_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        meta = {}
        cargo = []
        for chunk in body.split("|"):
            s = chunk.strip()
            pos = s.find("=")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            k = s[:pos].strip().upper()
            v = s[pos + 1:].strip()
            if k == "ITEM":
                cargo.append(v)
            elif k in ("BOL", "MODE", "GROSS", "TARE") and k not in meta and v:
                meta[k] = v
            else:
                return u.inv(tid, "bad_input")
        if set(meta.keys()) != {"BOL", "MODE", "GROSS", "TARE"} or not (1 <= len(cargo) <= 10):
            return u.inv(tid, "bad_input")
        bn = meta["BOL"].upper()
        if len(bn) < 6 or len(bn) > 20 or not all(ch.isalnum() or ch == "-" for ch in bn):
            return u.inv(tid, "bad_input")
        md = meta["MODE"].upper()
        if md not in ("OCEAN", "AIR", "TRUCK", "RAIL"):
            return u.inv(tid, "bad_input")
        gr = u.csv_int(meta["GROSS"], 1, 1000000)
        tr = u.csv_int(meta["TARE"], 0, 500000)
        if gr is None or tr is None:
            return u.inv(tid, "bad_input")
        tot_pcs = 0
        tot_net = 0
        for c_item in cargo:
            si = c_item.find("*")
            ai = c_item.find("@")
            if si <= 0 or ai <= si + 1 or c_item.find("*", si + 1) != -1 or c_item.find("@", ai + 1) != -1:
                return u.inv(tid, "bad_input")
            nm = c_item[:si].strip()
            qs = c_item[si + 1:ai].strip()
            ws = c_item[ai + 1:].strip()
            if len(nm) < 1 or len(nm) > 30 or len(ws) < 3 or ws[-2:].lower() != "kg":
                return u.inv(tid, "bad_input")
            qv = u.csv_int(qs, 1, 10000)
            wv = u.csv_int(ws[:-2].strip(), 1, 100000)
            if qv is None or wv is None:
                return u.inv(tid, "bad_input")
            tot_pcs += qv
            tot_net += qv * wv
        exp_g = tr + tot_net
        delta = gr - exp_g
        return {
            "task_id": tid,
            "status": "valid",
            "bol_no": bn,
            "mode": md,
            "item_count": len(cargo),
            "total_pieces": tot_pcs,
            "tare_kg": tr,
            "calc_net_kg": tot_net,
            "stated_gross_kg": gr,
            "calc_gross_kg": exp_g,
            "wt_diff_kg": delta,
            "weight_ok": delta == 0,
        }

    def fn_check_hts_fmt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["hts_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 120:
            return u.inv(tid, "bad_input")
        rec = {}
        for seg in body.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k not in ("CODE", "VAL", "DUTY_BPS", "MPF_BPS") or k in rec or not v:
                return u.inv(tid, "bad_input")
            rec[k] = v
        if set(rec.keys()) != {"CODE", "VAL", "DUTY_BPS", "MPF_BPS"}:
            return u.inv(tid, "bad_input")
        cs = rec["CODE"]
        if "." in cs:
            ps = cs.split(".")
            if [len(x) for x in ps] not in ([4, 2, 2, 2], [4, 2, 4]) or not all(u.digits(x) for x in ps):
                return u.inv(tid, "bad_input")
            d10 = "".join(ps)
        else:
            if len(cs) != 10 or not u.digits(cs):
                return u.inv(tid, "bad_input")
            d10 = cs
        ch_n = int(d10[0:2])
        if ch_n < 1 or ch_n > 99 or ch_n == 77:
            return u.inv(tid, "bad_input")
        sec_i = next(sn for hi, sn in _HS_SEC_CUTS if ch_n <= hi)
        vc = u.csv_int(rec["VAL"], 100, 100000000)
        db = u.csv_int(rec["DUTY_BPS"], 0, 5000)
        mb = u.csv_int(rec["MPF_BPS"], 0, 1000)
        if vc is None or db is None or mb is None:
            return u.inv(tid, "bad_input")
        dc = rhe(vc * db, 10000)
        mc = rhe(vc * mb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "hts_formatted": d10[0:4] + "." + d10[4:6] + "." + d10[6:8] + "." + d10[8:10],
            "chapter": ch_n,
            "hs_section": sec_i,
            "heading": d10[0:4],
            "subheading": d10[0:6],
            "stat_suffix": d10[8:10],
            "duty_c": dc,
            "mpf_c": mc,
            "total_c": dc + mc,
        }

    def fn_check_icd_val(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["code_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        tok = txt.strip().upper()
        if len(tok) < 3 or len(tok) > 8 or " " in tok:
            return u.inv(tid, "bad_input")
        dp = tok.find(".")
        if dp != -1:
            if dp != 3 or tok.find(".", 4) != -1 or len(tok) < 5:
                return u.inv(tid, "bad_input")
            has_dot = True
            flat = tok[:3] + tok[4:]
        else:
            has_dot = False
            flat = tok
        n = len(flat)
        if n < 3 or n > 7:
            return u.inv(tid, "bad_input")
        if not ("A" <= flat[0] <= "Z"):
            return u.inv(tid, "bad_input")
        if not ("0" <= flat[1] <= "9"):
            return u.inv(tid, "bad_input")
        if not (("0" <= flat[2] <= "9") or flat[2] == "A" or flat[2] == "B"):
            return u.inv(tid, "bad_input")
        if not all(("0" <= c <= "9") or ("A" <= c <= "Z") for c in flat[3:]):
            return u.inv(tid, "bad_input")
        c3 = flat[:3]
        ext = flat[3:]
        dotted = c3 if n == 3 else (c3 + "." + ext)
        d_ok = (not has_dot) if n == 3 else has_dot
        xc = 0
        for c in flat[3:6]:
            if c == "X":
                xc += 1
        return {
            "task_id": tid,
            "status": "valid",
            "canonical": dotted,
            "category": c3,
            "subcode": ext,
            "code_len": n,
            "dot_present": has_dot,
            "dot_ok": d_ok,
            "has_seventh": n == 7,
            "seventh_char": flat[6] if n == 7 else "",
            "placeholder_x_count": xc,
        }

    def fn_check_ico_trm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["clause_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220 or body.count("|") != 1:
            return u.inv(tid, "bad_input")
        bar = body.find("|")
        left = body[:bar].strip()
        right = body[bar + 1:].strip()
        if not left or not right:
            return u.inv(tid, "bad_input")
        eq = right.find("=")
        if eq <= 0 or right[:eq].strip().upper() != "MODE":
            return u.inv(tid, "bad_input")
        md = right[eq + 1:].strip().upper()
        if md not in ("SEA", "AIR", "ROAD", "RAIL", "MULTI"):
            return u.inv(tid, "bad_input")
        toks = left.split()
        found_idx = -1
        for i, t in enumerate(toks):
            if t in _INCOTERMS:
                if found_idx != -1:
                    return u.inv(tid, "bad_input")
                found_idx = i
        if found_idx == -1:
            return u.inv(tid, "bad_input")
        ic = toks[found_idx]
        pl_toks = []
        for t in toks[found_idx + 1:]:
            if t == "Incoterms":
                break
            pl_toks.append(t)
        pl = " ".join(pl_toks).strip()
        if len(pl) < 2 or len(pl) > 80:
            return u.inv(tid, "bad_input")
        mg, rp = _INCOTERMS[ic]
        return {
            "task_id": tid,
            "status": "valid",
            "code": ic,
            "named_place": pl,
            "mode": md,
            "mode_group": mg,
            "risk_point": rp,
            "seller_export": ic != "EXW",
            "seller_import": ic == "DDP",
            "seller_insures": ic == "CIF" or ic == "CIP",
            "mode_ok": True if mg == "any" else (md == "SEA"),
            "has_2020": "Incoterms 2020" in left,
        }

    CHECK_FNS = {
        "flight-pnr-extract": fn_check_flt_pnr,
        "freight-bol-extract": fn_check_frt_bol,
        "hts-code-format-lookup": fn_check_hts_fmt,
        "icd10cm-code-validate": fn_check_icd_val,
        "incoterms-code-extract": fn_check_ico_trm,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "ini_cnf": "ini-conf-to-json",
        "ins_pol": "insurance-policy-card",
        "isb_chk": "isbn-book-metadata",
        "job_pst": "job-posting-extract",
        "log_tml": "log-timeline",
    }

    def fn_check_ini_cnf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["ini_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        sec_now = "global"
        sec_set = set()
        kv_map = {}
        dup_set = set()
        n_seen = 0
        for seg in body.split(";"):
            t = seg.strip()
            if not t or t[0] == "#":
                continue
            if t[0] == "[":
                if t[-1] != "]" or len(t) < 3:
                    return u.inv(tid, "bad_input")
                sn = t[1:-1].strip()
                if not sn or len(sn) > 40 or not all(ch.isalnum() or ch in "_-." for ch in sn):
                    return u.inv(tid, "bad_input")
                sec_now = sn
                sec_set.add(sec_now)
            else:
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                kn = t[:pos].strip()
                vn = t[pos + 1:].strip()
                if not kn or not vn or len(kn) > 40 or not all(ch.isalnum() or ch in "_-." for ch in kn):
                    return u.inv(tid, "bad_input")
                sec_set.add(sec_now)
                full_k = sec_now + "." + kn
                if full_k in kv_map:
                    dup_set.add(full_k)
                if vn == "true" or vn == "false":
                    enc = "bool:" + vn
                else:
                    num = u.csv_int(vn, -1000000000, 1000000000)
                    enc = ("int:" + str(num)) if num is not None else ("str:" + vn)
                kv_map[full_k] = enc
                n_seen += 1
        if n_seen == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sections": sorted(sec_set),
            "key_count": len(kv_map),
            "typed_entries": [k + "=" + kv_map[k] for k in sorted(kv_map)],
            "dup_keys": sorted(dup_set),
            "ini_ok": len(dup_set) == 0,
        }

    def fn_check_ins_pol(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["decl_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        meta = {}
        cov_map = {}
        for seg in body.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k == "COV":
                at = v.find("@")
                if at <= 0 or v.find("@", at + 1) != -1:
                    return u.inv(tid, "bad_input")
                cn = v[:at].strip()
                cl = u.csv_int(v[at + 1:].strip(), 1, 100000000)
                if len(cn) < 1 or len(cn) > 30 or cl is None or cn in cov_map:
                    return u.inv(tid, "bad_input")
                cov_map[cn] = cl
            elif k in ("POL", "INSURED", "EFF", "EXP", "DED", "PREM") and k not in meta and v:
                meta[k] = v
            else:
                return u.inv(tid, "bad_input")
        if set(meta.keys()) != {"POL", "INSURED", "EFF", "EXP", "DED", "PREM"} or not (1 <= len(cov_map) <= 8):
            return u.inv(tid, "bad_input")
        pno = meta["POL"].upper()
        if len(pno) < 4 or len(pno) > 30 or not all(ch.isalnum() or ch == "-" for ch in pno):
            return u.inv(tid, "bad_input")
        ins = meta["INSURED"]
        if len(ins) < 2 or len(ins) > 60:
            return u.inv(tid, "bad_input")
        d0 = u.parse_date(meta["EFF"])
        d1 = u.parse_date(meta["EXP"])
        dd = u.csv_int(meta["DED"], 0, 1000000)
        pr = u.csv_int(meta["PREM"], 1, 1000000)
        if d0 is None or d1 is None or d1 <= d0 or dd is None or pr is None:
            return u.inv(tid, "bad_input")
        s_lim = 0
        m_lim = 0
        for lv in cov_map.values():
            s_lim += lv
            if lv > m_lim:
                m_lim = lv
        return {
            "task_id": tid,
            "status": "valid",
            "policy_no": pno,
            "insured": ins,
            "eff_date": meta["EFF"],
            "exp_date": meta["EXP"],
            "term_days": (d1 - d0).days,
            "deductible": dd,
            "premium": pr,
            "coverage_count": len(cov_map),
            "total_limit": s_lim,
            "max_limit": m_lim,
            "ded_bps": rhe(dd * 10000, s_lim),
            "coverages": [cn + "=" + str(cov_map[cn]) for cn in sorted(cov_map)],
        }

    def fn_check_isb_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["book_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        rec = {}
        for seg in body.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k not in ("ISBN", "TITLE", "AUTHOR", "YEAR") or k in rec or not v:
                return u.inv(tid, "bad_input")
            rec[k] = v
        if set(rec.keys()) != {"ISBN", "TITLE", "AUTHOR", "YEAR"}:
            return u.inv(tid, "bad_input")
        code = rec["ISBN"].replace("-", "").replace(" ", "").upper()
        if len(code) == 10:
            if not u.digits(code[:9]) or (code[9] != "X" and not ("0" <= code[9] <= "9")):
                return u.inv(tid, "bad_input")
            acc = sum((10 - idx) * (10 if ch == "X" else int(ch)) for idx, ch in enumerate(code))
            ok_chk = (acc % 11) == 0
            kind = "ISBN-10"
            pre = ""
        elif len(code) == 13:
            if not u.digits(code) or code[:3] not in ("978", "979"):
                return u.inv(tid, "bad_input")
            acc = sum((1 if (idx & 1) == 0 else 3) * int(ch) for idx, ch in enumerate(code))
            ok_chk = (acc % 10) == 0
            kind = "ISBN-13"
            pre = code[:3]
        else:
            return u.inv(tid, "bad_input")
        tl = rec["TITLE"]
        au = rec["AUTHOR"]
        yr = u.csv_int(rec["YEAR"], 1450, 2100)
        if len(tl) < 1 or len(tl) > 80 or len(au) < 1 or len(au) > 60 or yr is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "isbn_norm": code,
            "isbn_type": kind,
            "prefix": pre,
            "checksum_ok": ok_chk,
            "title": tl,
            "author": au,
            "year": yr,
        }

    def fn_check_job_pst(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["post_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        rec = {}
        for seg in body.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k not in ("ROLE", "CO", "LOC", "WORK", "COMP", "EXP", "SKILLS") or k in rec or not v:
                return u.inv(tid, "bad_input")
            rec[k] = v
        if set(rec.keys()) != {"ROLE", "CO", "LOC", "WORK", "COMP", "EXP", "SKILLS"}:
            return u.inv(tid, "bad_input")
        for k in ("ROLE", "CO", "LOC"):
            if len(rec[k]) < 1 or len(rec[k]) > 60:
                return u.inv(tid, "bad_input")
        wm = rec["WORK"].upper()
        if wm not in ("REMOTE", "HYBRID", "ONSITE"):
            return u.inv(tid, "bad_input")
        cp = rec["COMP"]
        dash = cp.find("-")
        if dash <= 0 or cp.find("-", dash + 1) != -1:
            return u.inv(tid, "bad_input")
        c_lo = u.csv_int(cp[:dash].strip(), 20000, 1000000)
        c_hi = u.csv_int(cp[dash + 1:].strip(), 20000, 1000000)
        if c_lo is None or c_hi is None or c_hi < c_lo:
            return u.inv(tid, "bad_input")
        es = rec["EXP"][:-1] if rec["EXP"].endswith("+") else rec["EXP"]
        ey = u.csv_int(es, 0, 40)
        if ey is None:
            return u.inv(tid, "bad_input")
        sk_parts = rec["SKILLS"].split(",")
        if len(sk_parts) > 12:
            return u.inv(tid, "bad_input")
        sk_set = set()
        for sp in sk_parts:
            t = sp.strip().lower()
            if not t or len(t) > 30:
                return u.inv(tid, "bad_input")
            sk_set.add(t)
        sk_sorted = sorted(sk_set)
        return {
            "task_id": tid,
            "status": "valid",
            "role": rec["ROLE"],
            "company": rec["CO"],
            "location": rec["LOC"],
            "work_mode": wm,
            "min_comp": c_lo,
            "max_comp": c_hi,
            "mid_comp": rhe(c_lo + c_hi, 2),
            "spread_comp": c_hi - c_lo,
            "min_years": ey,
            "skill_count": len(sk_sorted),
            "skills": sk_sorted,
        }

    def fn_check_log_tml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["log_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        segs = body.split(";")
        if len(segs) > 12:
            return u.inv(tid, "bad_input")
        base_d = u.parse_date("1970-01-01")
        rows = []
        svc_set = set()
        errs = 0
        for seq, seg in enumerate(segs):
            ln = seg.strip()
            if not ln:
                return u.inv(tid, "bad_input")
            parts = ln.split(None, 3)
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            t_s, lv_s, sv_s, ms_s = parts
            t_s = t_s.upper()
            if len(t_s) != 20 or t_s[10] != "T" or t_s[13] != ":" or t_s[16] != ":" or t_s[19] != "Z":
                return u.inv(tid, "bad_input")
            day_obj = u.parse_date(t_s[0:10])
            h_v = u.csv_int(t_s[11:13], 0, 23)
            m_v = u.csv_int(t_s[14:16], 0, 59)
            s_v = u.csv_int(t_s[17:19], 0, 59)
            if day_obj is None or h_v is None or m_v is None or s_v is None:
                return u.inv(tid, "bad_input")
            t_epoch = (day_obj - base_d).days * 86400 + h_v * 3600 + m_v * 60 + s_v
            lv = lv_s.upper()
            if lv not in ("INFO", "WARN", "ERROR", "CRIT"):
                return u.inv(tid, "bad_input")
            sv = sv_s.lower()
            if len(sv) < 1 or len(sv) > 24 or not all(ch.isalnum() or ch in "_-" for ch in sv):
                return u.inv(tid, "bad_input")
            ms = ms_s.strip()
            if len(ms) < 1 or len(ms) > 60:
                return u.inv(tid, "bad_input")
            if lv == "ERROR" or lv == "CRIT":
                errs += 1
            svc_set.add(sv)
            rows.append((t_epoch, seq, t_s, lv, sv, ms))
        inv_cnt = sum(1 for i in range(1, len(rows)) if rows[i][0] < rows[i - 1][0])
        ordered = sorted(rows, key=lambda r: (r[0], r[1]))
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(ordered),
            "error_count": errs,
            "out_of_order": inv_cnt,
            "in_order": inv_cnt == 0,
            "first_ts": ordered[0][2],
            "last_ts": ordered[-1][2],
            "span_sec": ordered[-1][0] - ordered[0][0],
            "services": sorted(svc_set),
            "timeline": [r[2] + "|" + r[3] + "|" + r[4] + "|" + r[5] for r in ordered],
        }

    CHECK_FNS = {
        "ini-conf-to-json": fn_check_ini_cnf,
        "insurance-policy-card": fn_check_ins_pol,
        "isbn-book-metadata": fn_check_isb_chk,
        "job-posting-extract": fn_check_job_pst,
        "log-timeline": fn_check_log_tml,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pay_rem": "payment-posting-remittance",
        "prd_mat": "product-spec-matrix",
        "rsm_jsn": "resume-to-json",
        "tax_div": "std-1098-1099div-b-extract",
        "met_taf": "std-aircraft-metar-taf-decode",
    }

    def fn_check_pay_rem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["remit_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        meta = {}
        lines = []
        for seg in body.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k == "INV":
                lines.append(v)
            elif k in ("PMT", "PAID") and k not in meta and v:
                meta[k] = v
            else:
                return u.inv(tid, "bad_input")
        if set(meta.keys()) != {"PMT", "PAID"} or not (1 <= len(lines) <= 10):
            return u.inv(tid, "bad_input")
        ref = meta["PMT"].upper()
        if len(ref) < 3 or len(ref) > 30 or not all(ch.isalnum() or ch == "-" for ch in ref):
            return u.inv(tid, "bad_input")
        pd = u.csv_int(meta["PAID"], 1, 100000000)
        if pd is None:
            return u.inv(tid, "bad_input")
        ids = set()
        rows = []
        for ln in lines:
            parts = ln.split("@")
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            inv_id = parts[0].strip()
            if len(inv_id) < 2 or len(inv_id) > 24 or not all(ch.isalnum() or ch == "-" for ch in inv_id) or inv_id in ids:
                return u.inv(tid, "bad_input")
            bv = u.csv_int(parts[1].strip(), 1, 100000000)
            av = u.csv_int(parts[2].strip(), 0, 100000000)
            dv = u.csv_int(parts[3].strip(), 0, 100000000)
            if bv is None or av is None or dv is None:
                return u.inv(tid, "bad_input")
            ids.add(inv_id)
            rows.append((bv, av, dv, bv - av - dv))
        s_b = sum(r[0] for r in rows)
        s_a = sum(r[1] for r in rows)
        s_d = sum(r[2] for r in rows)
        s_o = sum(r[3] for r in rows)
        cl_n = sum(1 for r in rows if r[3] == 0)
        un_c = pd - s_a
        return {
            "task_id": tid,
            "status": "valid",
            "pmt_ref": ref,
            "invoice_count": len(rows),
            "closed_count": cl_n,
            "paid_c": pd,
            "total_billed_c": s_b,
            "total_applied_c": s_a,
            "total_disc_c": s_d,
            "total_open_c": s_o,
            "unapplied_c": un_c,
            "reconciled": un_c == 0 and all(r[3] >= 0 for r in rows),
        }

    def fn_check_prd_mat(tid, d, u):
        def decode_qty(raw_v, suffix_specs, lo, hi):
            for suf, decs, factor in suffix_specs:
                if raw_v.endswith(suf):
                    body = raw_v[:-len(suf)]
                    dot = body.find(".")
                    if dot != -1:
                        if decs == 0 or body.find(".", dot + 1) != -1:
                            return None
                        a_s, b_s = body[:dot], body[dot + 1:]
                        if not u.digits(a_s) or not u.digits(b_s) or len(b_s) > decs:
                            return None
                        ai = u.csv_int(a_s, 0, hi)
                        if ai is None:
                            return None
                        bi = int(b_s.ljust(decs, "0")) * (factor // (10 ** decs))
                        res = ai * factor + bi
                    else:
                        ai = u.csv_int(body, 0, hi)
                        if ai is None:
                            return None
                        res = ai * factor
                    return res if lo <= res <= hi else None
            return None

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["spec_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        chunks = body.split(";")
        if len(chunks) > 8:
            return u.inv(tid, "bad_input")
        items = {}
        for ch in chunks:
            s = ch.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tk in s.split():
                eq = tk.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k = tk[:eq].upper()
                v = tk[eq + 1:]
                if k not in ("SKU", "PWR", "WT", "LEN") or k in mp or not v:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp.keys()) != {"SKU", "PWR", "WT", "LEN"}:
                return u.inv(tid, "bad_input")
            sk = mp["SKU"].upper()
            if len(sk) < 2 or len(sk) > 20 or not all(c.isalnum() or c == "-" for c in sk) or sk in items:
                return u.inv(tid, "bad_input")
            pw = decode_qty(mp["PWR"], (("kW", 3, 1000), ("W", 0, 1)), 1, 1000000)
            wt = decode_qty(mp["WT"], (("kg", 3, 1000), ("g", 0, 1)), 1, 10000000)
            ln = decode_qty(mp["LEN"], (("mm", 0, 1), ("cm", 1, 10), ("m", 3, 1000)), 1, 1000000)
            if pw is None or wt is None or ln is None:
                return u.inv(tid, "bad_input")
            items[sk] = (pw, wt, ln)
        ks = sorted(items)
        pws = [items[k][0] for k in ks]
        wts = [items[k][1] for k in ks]
        lns = [items[k][2] for k in ks]
        lt_sku = sorted(ks, key=lambda k: (items[k][1], k))[0]
        lp_sku = sorted(ks, key=lambda k: (items[k][0], k))[0]
        return {
            "task_id": tid,
            "status": "valid",
            "sku_count": len(ks),
            "min_pwr_w": min(pws),
            "max_pwr_w": max(pws),
            "min_wt_g": min(wts),
            "max_wt_g": max(wts),
            "min_len_mm": min(lns),
            "max_len_mm": max(lns),
            "lightest_sku": lt_sku,
            "lowest_pwr_sku": lp_sku,
            "normalized": [k + "|" + str(items[k][0]) + "W|" + str(items[k][1]) + "g|" + str(items[k][2]) + "mm" for k in ks],
        }

    def fn_check_rsm_jsn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["resume_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        meta = {}
        w_list = []
        e_list = []
        for seg in body.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k == "EXP":
                w_list.append(v)
            elif k == "EDU":
                e_list.append(v)
            elif k in ("NAME", "EMAIL", "SKILLS") and k not in meta and v:
                meta[k] = v
            else:
                return u.inv(tid, "bad_input")
        if set(meta.keys()) != {"NAME", "EMAIL", "SKILLS"} or not (1 <= len(w_list) <= 6) or not (1 <= len(e_list) <= 4):
            return u.inv(tid, "bad_input")
        nm = meta["NAME"]
        if len(nm) < 2 or len(nm) > 60:
            return u.inv(tid, "bad_input")
        em_raw = meta["EMAIL"]
        at = em_raw.find("@")
        if " " in em_raw or at <= 0 or em_raw.find("@", at + 1) != -1:
            return u.inv(tid, "bad_input")
        dm = em_raw[at + 1:]
        if not dm or "." not in dm or dm[0] == "." or dm[-1] == ".":
            return u.inv(tid, "bad_input")
        em_low = em_raw.lower()
        works = []
        m_sum = 0
        for w in w_list:
            ps = [p.strip() for p in w.split("@")]
            if len(ps) != 4:
                return u.inv(tid, "bad_input")
            c_n, r_n, a_s, b_s = ps
            if not (1 <= len(c_n) <= 30 and 1 <= len(r_n) <= 30):
                return u.inv(tid, "bad_input")
            if len(a_s) != 7 or a_s[4] != "-" or len(b_s) != 7 or b_s[4] != "-":
                return u.inv(tid, "bad_input")
            y0 = u.csv_int(a_s[:4], 1970, 2030)
            m0 = u.csv_int(a_s[5:], 1, 12)
            y1 = u.csv_int(b_s[:4], 1970, 2030)
            m1 = u.csv_int(b_s[5:], 1, 12)
            if None in (y0, m0, y1, m1):
                return u.inv(tid, "bad_input")
            span_m = (y1 * 12 + m1) - (y0 * 12 + m0) + 1
            if span_m < 1:
                return u.inv(tid, "bad_input")
            m_sum += span_m
            works.append(c_n + "|" + r_n + "|" + a_s + ".." + b_s + "|" + str(span_m) + "m")
        edus = []
        yrs = []
        for ed in e_list:
            ps = [p.strip() for p in ed.split("@")]
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            sc, dg, ys = ps
            yv = u.csv_int(ys, 1950, 2035)
            if not (1 <= len(sc) <= 30 and 1 <= len(dg) <= 30) or yv is None:
                return u.inv(tid, "bad_input")
            yrs.append(yv)
            edus.append(sc + "|" + dg + "|" + str(yv))
        sk_toks = meta["SKILLS"].split(",")
        if len(sk_toks) > 15:
            return u.inv(tid, "bad_input")
        sk_set = set()
        for t in sk_toks:
            s = t.strip().lower()
            if not s or len(s) > 30:
                return u.inv(tid, "bad_input")
            sk_set.add(s)
        sk_out = sorted(sk_set)
        return {
            "task_id": tid,
            "status": "valid",
            "name": nm,
            "email": em_low,
            "exp_count": len(works),
            "total_exp_months": m_sum,
            "edu_count": len(edus),
            "latest_grad_year": max(yrs),
            "skill_count": len(sk_out),
            "skills": sk_out,
            "work_entries": works,
            "edu_entries": edus,
        }

    def fn_check_tax_div(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["tax_text"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        meta = {}
        lot_rows = []
        for seg in body.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().upper()
            v = s[eq + 1:].strip()
            if k == "LOT":
                lot_rows.append(v)
            elif k in ("YEAR", "BROKER", "DIV_ORD", "DIV_QUAL") and k not in meta and v:
                meta[k] = v
            else:
                return u.inv(tid, "bad_input")
        if set(meta.keys()) != {"YEAR", "BROKER", "DIV_ORD", "DIV_QUAL"} or not (1 <= len(lot_rows) <= 8):
            return u.inv(tid, "bad_input")
        ty = u.csv_int(meta["YEAR"], 2000, 2100)
        brk = meta["BROKER"]
        do_c = u.csv_int(meta["DIV_ORD"], 0, 100000000)
        dq_c = u.csv_int(meta["DIV_QUAL"], 0, 100000000)
        if ty is None or len(brk) < 2 or len(brk) > 40 or do_c is None or dq_c is None or dq_c > do_c:
            return u.inv(tid, "bad_input")
        parsed = []
        for lr in lot_rows:
            ps = [p.strip() for p in lr.split("@")]
            if len(ps) != 6:
                return u.inv(tid, "bad_input")
            tk = ps[0].upper()
            if len(tk) < 1 or len(tk) > 10 or not all(ch.isalnum() or ch == "." for ch in tk):
                return u.inv(tid, "bad_input")
            d0 = u.parse_date(ps[1])
            d1 = u.parse_date(ps[2])
            pv = u.csv_int(ps[3], 0, 100000000)
            bv = u.csv_int(ps[4], 0, 100000000)
            wv = u.csv_int(ps[5], 0, 100000000)
            if d0 is None or d1 is None or d1 < d0 or d1.year != ty or pv is None or bv is None or wv is None:
                return u.inv(tid, "bad_input")
            parsed.append(((d1 - d0).days > 365, pv, bv, wv, pv - bv + wv))
        st_g = sum(x[4] for x in parsed if not x[0])
        lt_g = sum(x[4] for x in parsed if x[0])
        return {
            "task_id": tid,
            "status": "valid",
            "tax_year": ty,
            "broker": brk,
            "lot_count": len(parsed),
            "total_proceeds_c": sum(x[1] for x in parsed),
            "total_basis_c": sum(x[2] for x in parsed),
            "total_wash_c": sum(x[3] for x in parsed),
            "st_gain_c": st_g,
            "lt_gain_c": lt_g,
            "net_gain_c": st_g + lt_g,
            "div_ord_c": do_c,
            "div_qual_c": dq_c,
            "div_nonqual_c": do_c - dq_c,
        }

    def fn_check_met_taf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a

        def read_t(tok):
            if len(tok) == 3 and tok[0] == "M" and u.digits(tok[1:]):
                val = int(tok[1:])
                return -val if val <= 80 else None
            if len(tok) == 2 and u.digits(tok):
                val = int(tok)
                return val if val <= 60 else None
            return None

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["bulletin"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 220:
            return u.inv(tid, "bad_input")
        parts = body.upper().split()
        if len(parts) < 4 or len(parts) > 20:
            return u.inv(tid, "bad_input")
        kind = parts[0]
        if kind != "METAR" and kind != "TAF":
            return u.inv(tid, "bad_input")
        stn = parts[1]
        if len(stn) != 4 or not all("A" <= c <= "Z" for c in stn):
            return u.inv(tid, "bad_input")
        ts = parts[2]
        if len(ts) != 7 or ts[-1] != "Z" or not u.digits(ts[:6]):
            return u.inv(tid, "bad_input")
        dd, hh, mm = int(ts[0:2]), int(ts[2:4]), int(ts[4:6])
        if dd < 1 or dd > 31 or hh > 23 or mm > 59:
            return u.inv(tid, "bad_input")
        pos = 3
        vper = ""
        if kind == "TAF":
            if pos >= len(parts):
                return u.inv(tid, "bad_input")
            vp = parts[pos]
            if len(vp) != 9 or vp[4] != "/" or not u.digits(vp[:4]) or not u.digits(vp[5:]):
                return u.inv(tid, "bad_input")
            d1, h1, d2, h2 = int(vp[0:2]), int(vp[2:4]), int(vp[5:7]), int(vp[7:9])
            if not (1 <= d1 <= 31 and 0 <= h1 <= 24 and 1 <= d2 <= 31 and 0 <= h2 <= 24):
                return u.inv(tid, "bad_input")
            vper = vp
            pos += 1
        wd = None
        wk = None
        gk = 0
        vm = None
        cld = []
        ceil_list = []
        got_t = False
        tc = 0
        dc = 0
        qnh = 0
        got_q = False
        for tk in parts[pos:]:
            if tk.endswith("KT"):
                if wd is not None:
                    return u.inv(tid, "bad_input")
                core = tk[:-2]
                if core[:3] == "VRB":
                    w_d = -1
                    rem = core[3:]
                elif len(core) >= 5 and u.digits(core[:3]):
                    w_d = int(core[:3])
                    if w_d > 360:
                        return u.inv(tid, "bad_input")
                    rem = core[3:]
                else:
                    return u.inv(tid, "bad_input")
                gi = rem.find("G")
                if gi != -1:
                    if rem.find("G", gi + 1) != -1:
                        return u.inv(tid, "bad_input")
                    a_s, b_s = rem[:gi], rem[gi + 1:]
                    if len(a_s) < 2 or len(b_s) < 2:
                        return u.inv(tid, "bad_input")
                    av = u.csv_int(a_s, 0, 199)
                    bv = u.csv_int(b_s, 1, 250)
                    if av is None or bv is None or bv <= av:
                        return u.inv(tid, "bad_input")
                    wk = av
                    gk = bv
                else:
                    if len(rem) < 2:
                        return u.inv(tid, "bad_input")
                    av = u.csv_int(rem, 0, 199)
                    if av is None:
                        return u.inv(tid, "bad_input")
                    wk = av
                wd = w_d
            elif tk == "CAVOK":
                if vm is not None or cld:
                    return u.inv(tid, "bad_input")
                vm = 9999
                cld.append("CAVOK")
            elif tk.endswith("SM"):
                if vm is not None:
                    return u.inv(tid, "bad_input")
                sv = u.csv_int(tk[:-2], 1, 15)
                if sv is None:
                    return u.inv(tid, "bad_input")
                vm = sv * 1609
            elif len(tk) == 4 and u.digits(tk):
                if vm is not None:
                    return u.inv(tid, "bad_input")
                vm = int(tk)
            elif tk == "SKC" or tk == "CLR":
                if len(cld) >= 6:
                    return u.inv(tid, "bad_input")
                cld.append(tk)
            elif len(tk) == 6 and tk[:3] in ("FEW", "SCT", "BKN", "OVC") and u.digits(tk[3:]):
                if len(cld) >= 6:
                    return u.inv(tid, "bad_input")
                lv = int(tk[3:])
                if lv < 1 or lv > 500:
                    return u.inv(tid, "bad_input")
                cld.append(tk)
                if tk[:3] in ("BKN", "OVC"):
                    ceil_list.append(lv * 100)
            elif "/" in tk:
                sl = tk.find("/")
                if got_t or tk.find("/", sl + 1) != -1:
                    return u.inv(tid, "bad_input")
                t_v = read_t(tk[:sl])
                d_v = read_t(tk[sl + 1:])
                if t_v is None or d_v is None or d_v > t_v:
                    return u.inv(tid, "bad_input")
                got_t = True
                tc = t_v
                dc = d_v
            elif len(tk) == 5 and (tk[0] == "Q" or tk[0] == "A") and u.digits(tk[1:]):
                if got_q:
                    return u.inv(tid, "bad_input")
                nv = int(tk[1:])
                if tk[0] == "Q":
                    if nv < 850 or nv > 1100:
                        return u.inv(tid, "bad_input")
                    qnh = nv
                else:
                    if nv < 2750 or nv > 3200:
                        return u.inv(tid, "bad_input")
                    qnh = rhe(nv * 338639, 1000000)
                got_q = True
            else:
                return u.inv(tid, "bad_input")
        if wd is None or vm is None:
            return u.inv(tid, "bad_input")
        if kind == "METAR" and not (got_t and got_q):
            return u.inv(tid, "bad_input")
        c_ft = min(ceil_list) if ceil_list else -1
        if (c_ft != -1 and c_ft < 500) or vm < 1609:
            cat = "LIFR"
        elif (c_ft != -1 and c_ft < 1000) or vm < 4827:
            cat = "IFR"
        elif (c_ft != -1 and c_ft <= 3000) or vm <= 8045:
            cat = "MVFR"
        else:
            cat = "VFR"
        return {
            "task_id": tid,
            "status": "valid",
            "report_type": kind,
            "icao": stn,
            "issue_time": ts,
            "valid_period": vper,
            "wind_dir_deg": wd,
            "wind_kt": wk,
            "gust_kt": gk,
            "vis_m": vm,
            "ceiling_ft": c_ft,
            "clouds": cld,
            "has_temp": got_t,
            "temp_c": tc,
            "dew_c": dc,
            "altim_hpa": qnh,
            "flight_cat": cat,
        }

    CHECK_FNS = {
        "payment-posting-remittance": fn_check_pay_rem,
        "product-spec-matrix": fn_check_prd_mat,
        "resume-to-json": fn_check_rsm_jsn,
        "std-1098-1099div-b-extract": fn_check_tax_div,
        "std-aircraft-metar-taf-decode": fn_check_met_taf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Freeform mailing address to structured JSON": "address-parse",
  "Wire transfer instructions to checksum-verified IBAN/SWIFT JSON": "bank-iban-bic-extract",
  "Email signature / text to vCard & JSON contact": "contact-extract",
  "ISO 4217 currency minor-unit lookup & exact integer-cent scaler": "currency-minor-units",
  "Unstructured text to deduplicated RFC 5322 email & display-name JSON": "email-addr-extract",
  "Airline confirmation text to IATA-validated leg JSON": "flight-pnr-extract",
  "Bill of Lading (BOL) text to weight-verified shipment JSON": "freight-bol-extract",
  "US HTS 10-digit tariff code dot-format & chapter duty extractor": "hts-code-format-lookup",
  "ICD-10-CM diagnosis code format, decimal dot & 7th-char audit": "icd10cm-code-validate",
  "Trade contract prose to ICC Incoterms 2020 code & risk point JSON": "incoterms-code-extract",
  "Unix .ini/.conf files to typed hierarchical JSON": "ini-conf-to-json",
  "Insurance declarations page text to coverage & deductible JSON": "insurance-policy-card",
  "Raw book list text to ISBN-10/13 check-digit verified JSON": "isbn-book-metadata",
  "Job listing text to structured role JSON": "job-posting-extract",
  "Error logs to chronological incident timeline": "log-timeline",
  "Remittance advice text to invoice-applied cash posting & balance JSON": "payment-posting-remittance",
  "Datasheet prose to normalized spec comparison JSON": "product-spec-matrix",
  "Plain-text resume to JSON Resume schema": "resume-to-json",
  "Brokerage 1099-B / 1099-DIV text to gain/loss & dividend JSON": "std-1098-1099div-b-extract",
  "ICAO METAR & TAF aviation weather bulletins to decoded JSON": "std-aircraft-metar-taf-decode"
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
