#!/usr/bin/env python3
"""Deterministic renderer for address-parse."""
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

    def fn_render_adr_prs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["addr_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in raw.strip().split(",")]
        if len(parts) < 3 or len(parts) > 5 or any(not p for p in parts):
            return u.inv(tid, "bad_input")
        country = "US"
        if len(parts[-1]) == 2 and parts[-1].isalpha() and parts[-1].isupper():
            country = parts.pop()
        if len(parts) == 3:
            street, city, st_zip = parts
            unit = ""
        elif len(parts) == 4:
            street, unit, city, st_zip = parts
        else:
            return u.inv(tid, "bad_input")
        if " " not in street:
            return u.inv(tid, "bad_input")
        house_num, street_name = street.split(" ", 1)
        street_name = street_name.strip()
        if not u.digits(house_num) or len(house_num) > 8 or not street_name:
            return u.inv(tid, "bad_input")
        if not all(c.isalpha() or c in " -." for c in city) or not any(c.isalpha() for c in city):
            return u.inv(tid, "bad_input")
        sz_toks = st_zip.split()
        if len(sz_toks) != 2:
            return u.inv(tid, "bad_input")
        state, postal = sz_toks[0], sz_toks[1]
        if len(state) != 2 or not state.isalpha() or not state.isupper():
            return u.inv(tid, "bad_input")
        if country == "US":
            if state not in _US_STATES:
                return u.inv(tid, "bad_input")
            if "-" in postal:
                if postal.count("-") != 1:
                    return u.inv(tid, "bad_input")
                z5, z4 = postal.split("-", 1)
                if not (len(z5) == 5 and u.digits(z5) and len(z4) == 4 and u.digits(z4)):
                    return u.inv(tid, "bad_input")
                has_plus4 = True
            else:
                if not (len(postal) == 5 and u.digits(postal)):
                    return u.inv(tid, "bad_input")
                has_plus4 = False
        else:
            if not (3 <= len(postal) <= 10) or not all(c.isupper() or ("0" <= c <= "9") or c == "-" for c in postal):
                return u.inv(tid, "bad_input")
            if postal.startswith("-") or postal.endswith("-"):
                return u.inv(tid, "bad_input")
            has_plus4 = False
        return {
            "task_id": tid,
            "status": "valid",
            "house_num": house_num,
            "street_name": street_name,
            "unit": unit,
            "city": city,
            "state": state,
            "postal": postal,
            "country": country,
            "has_plus4": has_plus4,
        }

    def fn_render_bnk_ibn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["wire_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k not in ("IBAN", "BIC", "CCY", "AMT") or k in kv or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if len(kv) != 4:
            return u.inv(tid, "bad_input")
        iban = "".join(ch for ch in kv["IBAN"] if ch != " ").upper()
        if len(iban) < 15 or len(iban) > 34 or not iban.isalnum():
            return u.inv(tid, "bad_input")
        cc = iban[:2]
        cd = iban[2:4]
        if cc not in _IBAN_LEN or len(iban) != _IBAN_LEN[cc] or not u.digits(cd):
            return u.inv(tid, "bad_input")
        rearr = iban[4:] + iban[:4]
        rem = 0
        for ch in rearr:
            if "0" <= ch <= "9":
                rem = (rem * 10 + (ord(ch) - 48)) % 97
            else:
                val = ord(ch) - 55
                rem = (rem * 100 + val) % 97
        mod97_ok = rem == 1
        bic = kv["BIC"].upper()
        if len(bic) not in (8, 11) or not bic.isalnum():
            return u.inv(tid, "bad_input")
        bank_code = bic[:4]
        bic_cc = bic[4:6]
        if not (bank_code.isalpha() and bic_cc.isalpha()):
            return u.inv(tid, "bad_input")
        ccy = kv["CCY"].upper()
        if len(ccy) != 3 or not ccy.isalpha():
            return u.inv(tid, "bad_input")
        amt = u.csv_int(kv["AMT"], 1, 100000000)
        if amt is None:
            return u.inv(tid, "bad_input")
        cc_match = cc == bic_cc
        return {
            "task_id": tid,
            "status": "valid",
            "iban": iban,
            "country": cc,
            "check_digits": cd,
            "iban_mod97_ok": mod97_ok,
            "bic": bic,
            "bank_code": bank_code,
            "bic_country": bic_cc,
            "country_match": cc_match,
            "ccy": ccy,
            "amt_minor": amt,
            "wire_ok": mod97_ok and cc_match,
        }

    def fn_render_cnt_ext(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["sig_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in raw.strip().split("|")]
        if not parts or len(parts) > 10 or any(not p for p in parts):
            return u.inv(tid, "bad_input")
        email = ""
        phone = ""
        texts = []
        for p in parts:
            if "@" in p:
                if email or " " in p or p.count("@") != 1:
                    return u.inv(tid, "bad_input")
                loc, dom = p.split("@", 1)
                if not loc or not dom or "." not in dom or dom.startswith(".") or dom.endswith("."):
                    return u.inv(tid, "bad_input")
                email = p.lower()
            elif all(c in "0123456789+-(). " for c in p) and sum("0" <= c <= "9" for c in p) >= 7:
                if phone:
                    return u.inv(tid, "bad_input")
                digs = "".join(c for c in p if "0" <= c <= "9")
                if len(digs) > 15:
                    return u.inv(tid, "bad_input")
                phone = ("+" + digs) if p.startswith("+") else digs
            else:
                texts.append(p)
        if not texts or len(texts) > 3:
            return u.inv(tid, "bad_input")
        full_name = texts[0]
        title = texts[1] if len(texts) == 3 else ""
        org = texts[2] if len(texts) == 3 else (texts[1] if len(texts) == 2 else "")
        vparts = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{full_name}"]
        if title:
            vparts.append(f"TITLE:{title}")
        if org:
            vparts.append(f"ORG:{org}")
        if email:
            vparts.append(f"EMAIL:{email}")
        if phone:
            vparts.append(f"TEL:{phone}")
        vparts.append("END:VCARD")
        return {
            "task_id": tid,
            "status": "valid",
            "full_name": full_name,
            "title": title,
            "org": org,
            "email": email,
            "phone": phone,
            "vcard": ";".join(vparts),
            "complete": bool(full_name and email and phone),
        }

    def fn_render_ccy_min(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["amt_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 80):
            return u.inv(tid, "bad_input")
        toks = raw.strip().split()
        if len(toks) not in (2, 3):
            return u.inv(tid, "bad_input")
        ccy = toks[0].upper()
        if ccy not in _ISO4217_EXP:
            return u.inv(tid, "bad_input")
        exp_d = _ISO4217_EXP[ccy]
        amt_s = toks[1]
        fee_bps = 0
        if len(toks) == 3:
            ft = toks[2]
            if not ft.startswith("fee="):
                return u.inv(tid, "bad_input")
            fv = u.csv_int(ft[4:], 0, 5000)
            if fv is None:
                return u.inv(tid, "bad_input")
            fee_bps = fv
        if "." in amt_s:
            if exp_d == 0 or amt_s.count(".") != 1:
                return u.inv(tid, "bad_input")
            maj_s, frac_s = amt_s.split(".", 1)
            if not u.digits(maj_s) or not u.digits(frac_s) or len(frac_s) > exp_d:
                return u.inv(tid, "bad_input")
            frac_pad = frac_s + "0" * (exp_d - len(frac_s))
        else:
            maj_s = amt_s
            if not u.digits(maj_s):
                return u.inv(tid, "bad_input")
            frac_pad = "0" * exp_d
        maj_v = u.csv_int(maj_s, 0, 100000000)
        if maj_v is None:
            return u.inv(tid, "bad_input")
        frac_v = int(frac_pad) if exp_d > 0 else 0
        minor_u = maj_v * (10 ** exp_d) + frac_v
        if minor_u < 1:
            return u.inv(tid, "bad_input")
        fee_m = u.div_he(minor_u * fee_bps, 10000)
        canon = f"{ccy} {maj_v}.{frac_pad}" if exp_d > 0 else f"{ccy} {maj_v}"
        return {
            "task_id": tid,
            "status": "valid",
            "currency": ccy,
            "exp_digits": exp_d,
            "minor_units": minor_u,
            "fee_bps": fee_bps,
            "fee_minor": fee_m,
            "net_minor": minor_u - fee_m,
            "canonical": canon,
        }

    def fn_render_eml_ext(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["raw_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        body = raw.strip()
        sep = ";" if ";" in body else ","
        items = [it.strip() for it in body.split(sep)]
        if not items or len(items) > 20 or any(not it for it in items):
            return u.inv(tid, "bad_input")
        local_ok_chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.!#$%&'*+-/=?^_`{|}~"
        seen = {}
        dup_n = 0
        for it in items:
            if "<" in it or ">" in it:
                if it.count("<") != 1 or it.count(">") != 1 or not it.endswith(">"):
                    return u.inv(tid, "bad_input")
                lt = it.index("<")
                disp = it[:lt].strip()
                addr = it[lt + 1:-1].strip()
            else:
                disp = ""
                addr = it
            if not addr or " " in addr or addr.count("@") != 1:
                return u.inv(tid, "bad_input")
            loc, dom = addr.split("@", 1)
            if not (1 <= len(loc) <= 64) or loc.startswith(".") or loc.endswith(".") or ".." in loc:
                return u.inv(tid, "bad_input")
            if any(c not in local_ok_chars for c in loc):
                return u.inv(tid, "bad_input")
            if not (3 <= len(dom) <= 253) or "." not in dom:
                return u.inv(tid, "bad_input")
            labels = dom.split(".")
            if len(labels) < 2 or len(labels[-1]) < 2 or not labels[-1].isalpha():
                return u.inv(tid, "bad_input")
            for lb in labels:
                if not (1 <= len(lb) <= 63) or lb.startswith("-") or lb.endswith("-"):
                    return u.inv(tid, "bad_input")
                if any(not (c.isalnum() or c == "-") for c in lb):
                    return u.inv(tid, "bad_input")
            norm = addr.lower()
            if norm in seen:
                dup_n += 1
            else:
                seen[norm] = disp
        emails = sorted(seen.keys())
        disp_list = [f"{e}={seen[e]}" for e in emails if seen[e]]
        domains = sorted({e.split("@", 1)[1] for e in emails})
        return {
            "task_id": tid,
            "status": "valid",
            "emails": emails,
            "display_names": disp_list,
            "domains": domains,
            "unique_count": len(emails),
            "dup_count": dup_n,
            "all_unique": dup_n == 0,
        }

    RENDER_FNS = {
        "address-parse": fn_render_adr_prs,
        "bank-iban-bic-extract": fn_render_bnk_ibn,
        "contact-extract": fn_render_cnt_ext,
        "currency-minor-units": fn_render_ccy_min,
        "email-addr-extract": fn_render_eml_ext,
    }
    return RENDER_FNS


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

    def fn_render_flt_pnr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["pnr_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        pnr = ""
        pax = ""
        raw_legs = []
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k == "PNR":
                if pnr or len(v) != 6 or not v.isalnum():
                    return u.inv(tid, "bad_input")
                pnr = v.upper()
            elif k == "PAX":
                if pax or not (2 <= len(v) <= 60) or not all(c.isalpha() or c in " -/" for c in v):
                    return u.inv(tid, "bad_input")
                pax = v
            elif k == "LEG":
                raw_legs.append(v)
            else:
                return u.inv(tid, "bad_input")
        if not pnr or not pax or not (1 <= len(raw_legs) <= 6):
            return u.inv(tid, "bad_input")
        legs_out = []
        carriers = set()
        total_min = 0
        prev_dest = None
        prev_dt = None
        connected = True
        chrono_ok = True
        first_orig = ""
        last_dest = ""
        for lg in raw_legs:
            pts = lg.split()
            if len(pts) != 4:
                return u.inv(tid, "bad_input")
            flt, pair, dt_s, dur_s = pts
            flt = flt.upper()
            if not (3 <= len(flt) <= 6):
                return u.inv(tid, "bad_input")
            car, fnum = flt[:2], flt[2:]
            if not (car.isalnum() and any(c.isalpha() for c in car) and u.digits(fnum)):
                return u.inv(tid, "bad_input")
            if int(fnum) < 1 or int(fnum) > 9999:
                return u.inv(tid, "bad_input")
            if "-" not in pair or pair.count("-") != 1:
                return u.inv(tid, "bad_input")
            orig, dest = pair.upper().split("-", 1)
            if len(orig) != 3 or len(dest) != 3 or not (orig.isalpha() and dest.isalpha()) or orig == dest:
                return u.inv(tid, "bad_input")
            dt = u.parse_date(dt_s)
            dur = u.csv_int(dur_s, 15, 1200)
            if dt is None or dur is None:
                return u.inv(tid, "bad_input")
            if not first_orig:
                first_orig = orig
            if prev_dest is not None and orig != prev_dest:
                connected = False
            if prev_dt is not None and dt < prev_dt:
                chrono_ok = False
            prev_dest = dest
            prev_dt = dt
            last_dest = dest
            carriers.add(car)
            total_min += dur
            legs_out.append(f"{flt}|{orig}-{dest}|{dt_s}|{dur}")
        return {
            "task_id": tid,
            "status": "valid",
            "pnr": pnr,
            "pax": pax,
            "leg_count": len(legs_out),
            "origin": first_orig,
            "final_dest": last_dest,
            "total_min": total_min,
            "carriers": sorted(carriers),
            "legs": legs_out,
            "connected": connected,
            "chrono_ok": chrono_ok,
        }

    def fn_render_frt_bol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["bol_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        hdr = {}
        items = []
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k == "ITEM":
                items.append(v)
            elif k in ("BOL", "MODE", "GROSS", "TARE"):
                if k in hdr or not v:
                    return u.inv(tid, "bad_input")
                hdr[k] = v
            else:
                return u.inv(tid, "bad_input")
        if len(hdr) != 4 or not (1 <= len(items) <= 10):
            return u.inv(tid, "bad_input")
        bol_no = hdr["BOL"].upper()
        if not (6 <= len(bol_no) <= 20) or not all(c.isalnum() or c == "-" for c in bol_no):
            return u.inv(tid, "bad_input")
        mode = hdr["MODE"].upper()
        if mode not in ("OCEAN", "AIR", "TRUCK", "RAIL"):
            return u.inv(tid, "bad_input")
        gross = u.csv_int(hdr["GROSS"], 1, 1000000)
        tare = u.csv_int(hdr["TARE"], 0, 500000)
        if gross is None or tare is None:
            return u.inv(tid, "bad_input")
        pieces = 0
        net_kg = 0
        for it in items:
            if "*" not in it or "@" not in it or it.count("*") != 1 or it.count("@") != 1:
                return u.inv(tid, "bad_input")
            desc, rest = it.split("*", 1)
            if "@" not in rest:
                return u.inv(tid, "bad_input")
            qty_s, wt_s = rest.split("@", 1)
            desc = desc.strip()
            if not (1 <= len(desc) <= 30) or not wt_s.lower().endswith("kg"):
                return u.inv(tid, "bad_input")
            qty = u.csv_int(qty_s.strip(), 1, 10000)
            uwt = u.csv_int(wt_s[:-2].strip(), 1, 100000)
            if qty is None or uwt is None:
                return u.inv(tid, "bad_input")
            pieces += qty
            net_kg += qty * uwt
        calc_gross = tare + net_kg
        diff = gross - calc_gross
        return {
            "task_id": tid,
            "status": "valid",
            "bol_no": bol_no,
            "mode": mode,
            "item_count": len(items),
            "total_pieces": pieces,
            "tare_kg": tare,
            "calc_net_kg": net_kg,
            "stated_gross_kg": gross,
            "calc_gross_kg": calc_gross,
            "wt_diff_kg": diff,
            "weight_ok": diff == 0,
        }

    def fn_render_hts_fmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["hts_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 120):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k not in ("CODE", "VAL", "DUTY_BPS", "MPF_BPS") or k in kv or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if len(kv) != 4:
            return u.inv(tid, "bad_input")
        code_raw = kv["CODE"]
        if "." in code_raw:
            cparts = code_raw.split(".")
            lens = tuple(len(p) for p in cparts)
            if lens not in ((4, 2, 2, 2), (4, 2, 4)) or not all(u.digits(p) for p in cparts):
                return u.inv(tid, "bad_input")
            digs = "".join(cparts)
        else:
            if len(code_raw) != 10 or not u.digits(code_raw):
                return u.inv(tid, "bad_input")
            digs = code_raw
        chap = int(digs[:2])
        if chap < 1 or chap > 99 or chap == 77:
            return u.inv(tid, "bad_input")
        sec = 21
        for hi, snum in _HS_SEC_CUTS:
            if chap <= hi:
                sec = snum
                break
        val_c = u.csv_int(kv["VAL"], 100, 100000000)
        duty_bps = u.csv_int(kv["DUTY_BPS"], 0, 5000)
        mpf_bps = u.csv_int(kv["MPF_BPS"], 0, 1000)
        if None in (val_c, duty_bps, mpf_bps):
            return u.inv(tid, "bad_input")
        duty_c = u.div_he(val_c * duty_bps, 10000)
        mpf_c = u.div_he(val_c * mpf_bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "hts_formatted": f"{digs[:4]}.{digs[4:6]}.{digs[6:8]}.{digs[8:10]}",
            "chapter": chap,
            "hs_section": sec,
            "heading": digs[:4],
            "subheading": digs[:6],
            "stat_suffix": digs[8:10],
            "duty_c": duty_c,
            "mpf_c": mpf_c,
            "total_c": duty_c + mpf_c,
        }

    def fn_render_icd_val(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["code_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip().upper()
        if not (3 <= len(s) <= 8) or " " in s:
            return u.inv(tid, "bad_input")
        dot_present = "." in s
        if dot_present:
            if s.count(".") != 1 or len(s) < 5 or s[3] != ".":
                return u.inv(tid, "bad_input")
            comp = s[:3] + s[4:]
        else:
            comp = s
        if not (3 <= len(comp) <= 7):
            return u.inv(tid, "bad_input")
        if not ("A" <= comp[0] <= "Z") or not ("0" <= comp[1] <= "9"):
            return u.inv(tid, "bad_input")
        if not (("0" <= comp[2] <= "9") or comp[2] in ("A", "B")):
            return u.inv(tid, "bad_input")
        for ch in comp[3:]:
            if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                return u.inv(tid, "bad_input")
        cat = comp[:3]
        sub = comp[3:]
        canon = cat if not sub else f"{cat}.{sub}"
        dot_ok = (len(comp) == 3 and not dot_present) or (len(comp) > 3 and dot_present)
        has_7 = len(comp) == 7
        ch7 = comp[6] if has_7 else ""
        x_cnt = comp[3:6].count("X")
        return {
            "task_id": tid,
            "status": "valid",
            "canonical": canon,
            "category": cat,
            "subcode": sub,
            "code_len": len(comp),
            "dot_present": dot_present,
            "dot_ok": dot_ok,
            "has_seventh": has_7,
            "seventh_char": ch7,
            "placeholder_x_count": x_cnt,
        }

    def fn_render_ico_trm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["clause_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.strip().split("|")]
        if len(segs) != 2 or not segs[0] or not segs[1]:
            return u.inv(tid, "bad_input")
        prose, mode_seg = segs[0], segs[1]
        if "=" not in mode_seg:
            return u.inv(tid, "bad_input")
        mk, mv = mode_seg.split("=", 1)
        if mk.strip().upper() != "MODE":
            return u.inv(tid, "bad_input")
        mode = mv.strip().upper()
        if mode not in ("SEA", "AIR", "ROAD", "RAIL", "MULTI"):
            return u.inv(tid, "bad_input")
        words = prose.split()
        hits = [i for i, w in enumerate(words) if w in _INCOTERMS]
        if len(hits) != 1:
            return u.inv(tid, "bad_input")
        idx = hits[0]
        code = words[idx]
        after = words[idx + 1:]
        place_words = []
        for w in after:
            if w == "Incoterms":
                break
            place_words.append(w)
        place = " ".join(place_words).strip()
        if not (2 <= len(place) <= 80):
            return u.inv(tid, "bad_input")
        mgrp, rpt = _INCOTERMS[code]
        has_2020 = "Incoterms 2020" in prose
        mode_ok = (mgrp == "any") or (mode == "SEA")
        return {
            "task_id": tid,
            "status": "valid",
            "code": code,
            "named_place": place,
            "mode": mode,
            "mode_group": mgrp,
            "risk_point": rpt,
            "seller_export": code != "EXW",
            "seller_import": code == "DDP",
            "seller_insures": code in ("CIF", "CIP"),
            "mode_ok": mode_ok,
            "has_2020": has_2020,
        }

    RENDER_FNS = {
        "flight-pnr-extract": fn_render_flt_pnr,
        "freight-bol-extract": fn_render_frt_bol,
        "hts-code-format-lookup": fn_render_hts_fmt,
        "icd10cm-code-validate": fn_render_icd_val,
        "incoterms-code-extract": fn_render_ico_trm,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "ini_cnf": "ini-conf-to-json",
        "ins_pol": "insurance-policy-card",
        "isb_chk": "isbn-book-metadata",
        "job_pst": "job-posting-extract",
        "log_tml": "log-timeline",
    }

    def fn_render_ini_cnf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["ini_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
            return u.inv(tid, "bad_input")
        cur_sec = "global"
        sections = set()
        entries = {}
        dups = set()
        parsed_keys = 0
        for item in raw.strip().split(";"):
            tok = item.strip()
            if not tok or tok.startswith("#"):
                continue
            if tok.startswith("["):
                if not tok.endswith("]") or len(tok) < 3:
                    return u.inv(tid, "bad_input")
                sec = tok[1:-1].strip()
                if not sec or len(sec) > 40 or any(not (c.isalnum() or c in "_-.") for c in sec):
                    return u.inv(tid, "bad_input")
                cur_sec = sec
                sections.add(cur_sec)
            else:
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                k, v = tok.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or len(k) > 40 or any(not (c.isalnum() or c in "_-.") for c in k):
                    return u.inv(tid, "bad_input")
                sections.add(cur_sec)
                fk = f"{cur_sec}.{k}"
                if fk in entries:
                    dups.add(fk)
                if v in ("true", "false"):
                    tv = f"bool:{v}"
                else:
                    iv = u.csv_int(v, -1000000000, 1000000000)
                    tv = f"int:{iv}" if iv is not None else f"str:{v}"
                entries[fk] = tv
                parsed_keys += 1
        if parsed_keys == 0:
            return u.inv(tid, "bad_input")
        typed_list = [f"{k}={entries[k]}" for k in sorted(entries)]
        return {
            "task_id": tid,
            "status": "valid",
            "sections": sorted(sections),
            "key_count": len(entries),
            "typed_entries": typed_list,
            "dup_keys": sorted(dups),
            "ini_ok": len(dups) == 0,
        }

    def fn_render_ins_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["decl_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        hdr = {}
        covs = {}
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k == "COV":
                if "@" not in v or v.count("@") != 1:
                    return u.inv(tid, "bad_input")
                cname, clim_s = v.split("@", 1)
                cname = cname.strip()
                clim = u.csv_int(clim_s.strip(), 1, 100000000)
                if not (1 <= len(cname) <= 30) or clim is None or cname in covs:
                    return u.inv(tid, "bad_input")
                covs[cname] = clim
            elif k in ("POL", "INSURED", "EFF", "EXP", "DED", "PREM"):
                if k in hdr or not v:
                    return u.inv(tid, "bad_input")
                hdr[k] = v
            else:
                return u.inv(tid, "bad_input")
        if len(hdr) != 6 or not (1 <= len(covs) <= 8):
            return u.inv(tid, "bad_input")
        pol = hdr["POL"].upper()
        if not (4 <= len(pol) <= 30) or not all(c.isalnum() or c == "-" for c in pol):
            return u.inv(tid, "bad_input")
        insured = hdr["INSURED"]
        if not (2 <= len(insured) <= 60):
            return u.inv(tid, "bad_input")
        eff_d = u.parse_date(hdr["EFF"])
        exp_d = u.parse_date(hdr["EXP"])
        ded = u.csv_int(hdr["DED"], 0, 1000000)
        prem = u.csv_int(hdr["PREM"], 1, 1000000)
        if eff_d is None or exp_d is None or exp_d <= eff_d or ded is None or prem is None:
            return u.inv(tid, "bad_input")
        term_days = (exp_d - eff_d).days
        tot_lim = sum(covs.values())
        max_lim = max(covs.values())
        ded_bps = u.div_he(ded * 10000, tot_lim)
        return {
            "task_id": tid,
            "status": "valid",
            "policy_no": pol,
            "insured": insured,
            "eff_date": hdr["EFF"],
            "exp_date": hdr["EXP"],
            "term_days": term_days,
            "deductible": ded,
            "premium": prem,
            "coverage_count": len(covs),
            "total_limit": tot_lim,
            "max_limit": max_lim,
            "ded_bps": ded_bps,
            "coverages": [f"{k}={covs[k]}" for k in sorted(covs)],
        }

    def fn_render_isb_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["book_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k not in ("ISBN", "TITLE", "AUTHOR", "YEAR") or k in kv or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if len(kv) != 4:
            return u.inv(tid, "bad_input")
        isbn_clean = "".join(c for c in kv["ISBN"] if c not in "- ").upper()
        if len(isbn_clean) == 10:
            if not u.digits(isbn_clean[:9]) or not (("0" <= isbn_clean[9] <= "9") or isbn_clean[9] == "X"):
                return u.inv(tid, "bad_input")
            total = 0
            for i in range(10):
                val = 10 if isbn_clean[i] == "X" else (ord(isbn_clean[i]) - 48)
                total += (10 - i) * val
            chk_ok = (total % 11) == 0
            itype = "ISBN-10"
            pfx = ""
        elif len(isbn_clean) == 13:
            if not u.digits(isbn_clean) or isbn_clean[:3] not in ("978", "979"):
                return u.inv(tid, "bad_input")
            total = 0
            for i, ch in enumerate(isbn_clean):
                w = 1 if (i % 2 == 0) else 3
                total += w * (ord(ch) - 48)
            chk_ok = (total % 10) == 0
            itype = "ISBN-13"
            pfx = isbn_clean[:3]
        else:
            return u.inv(tid, "bad_input")
        title = kv["TITLE"]
        author = kv["AUTHOR"]
        year = u.csv_int(kv["YEAR"], 1450, 2100)
        if not (1 <= len(title) <= 80) or not (1 <= len(author) <= 60) or year is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "isbn_norm": isbn_clean,
            "isbn_type": itype,
            "prefix": pfx,
            "checksum_ok": chk_ok,
            "title": title,
            "author": author,
            "year": year,
        }

    def fn_render_job_pst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["post_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k not in ("ROLE", "CO", "LOC", "WORK", "COMP", "EXP", "SKILLS") or k in kv or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if len(kv) != 7:
            return u.inv(tid, "bad_input")
        role, co, loc = kv["ROLE"], kv["CO"], kv["LOC"]
        if any(not (1 <= len(x) <= 60) for x in (role, co, loc)):
            return u.inv(tid, "bad_input")
        work = kv["WORK"].upper()
        if work not in ("REMOTE", "HYBRID", "ONSITE"):
            return u.inv(tid, "bad_input")
        comp_s = kv["COMP"]
        if "-" not in comp_s or comp_s.count("-") != 1:
            return u.inv(tid, "bad_input")
        lo_s, hi_s = comp_s.split("-", 1)
        min_c = u.csv_int(lo_s.strip(), 20000, 1000000)
        max_c = u.csv_int(hi_s.strip(), 20000, 1000000)
        if min_c is None or max_c is None or max_c < min_c:
            return u.inv(tid, "bad_input")
        exp_s = kv["EXP"]
        if exp_s.endswith("+"):
            exp_s = exp_s[:-1]
        min_yrs = u.csv_int(exp_s, 0, 40)
        if min_yrs is None:
            return u.inv(tid, "bad_input")
        sk_raw = [x.strip().lower() for x in kv["SKILLS"].split(",")]
        if not sk_raw or len(sk_raw) > 12 or any(not x or len(x) > 30 for x in sk_raw):
            return u.inv(tid, "bad_input")
        skills = sorted(set(sk_raw))
        return {
            "task_id": tid,
            "status": "valid",
            "role": role,
            "company": co,
            "location": loc,
            "work_mode": work,
            "min_comp": min_c,
            "max_comp": max_c,
            "mid_comp": u.div_he(min_c + max_c, 2),
            "spread_comp": max_c - min_c,
            "min_years": min_yrs,
            "skill_count": len(skills),
            "skills": skills,
        }

    def fn_render_log_tml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["log_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.strip().split(";")]
        if not lines or len(lines) > 12 or any(not ln for ln in lines):
            return u.inv(tid, "bad_input")
        epoch = u.parse_date("1970-01-01")
        events = []
        svcs = set()
        err_cnt = 0
        ooo_cnt = 0
        prev_sec = None
        for idx, ln in enumerate(lines):
            pts = ln.split(None, 3)
            if len(pts) != 4:
                return u.inv(tid, "bad_input")
            ts, lvl, svc, msg = pts
            ts = ts.upper()
            if len(ts) != 20 or ts[10] != "T" or ts[13] != ":" or ts[16] != ":" or ts[19] != "Z":
                return u.inv(tid, "bad_input")
            dt = u.parse_date(ts[:10])
            hh = u.csv_int(ts[11:13], 0, 23)
            mm = u.csv_int(ts[14:16], 0, 59)
            ss = u.csv_int(ts[17:19], 0, 59)
            if dt is None or None in (hh, mm, ss):
                return u.inv(tid, "bad_input")
            sec = (dt - epoch).days * 86400 + hh * 3600 + mm * 60 + ss
            lvl_u = lvl.upper()
            if lvl_u not in ("INFO", "WARN", "ERROR", "CRIT"):
                return u.inv(tid, "bad_input")
            svc_l = svc.lower()
            if not (1 <= len(svc_l) <= 24) or not all(c.isalnum() or c in "_-" for c in svc_l):
                return u.inv(tid, "bad_input")
            msg_s = msg.strip()
            if not (1 <= len(msg_s) <= 60):
                return u.inv(tid, "bad_input")
            if prev_sec is not None and sec < prev_sec:
                ooo_cnt += 1
            prev_sec = sec
            if lvl_u in ("ERROR", "CRIT"):
                err_cnt += 1
            svcs.add(svc_l)
            events.append((sec, idx, ts, lvl_u, svc_l, msg_s))
        events.sort(key=lambda e: (e[0], e[1]))
        span = events[-1][0] - events[0][0]
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(events),
            "error_count": err_cnt,
            "out_of_order": ooo_cnt,
            "in_order": ooo_cnt == 0,
            "first_ts": events[0][2],
            "last_ts": events[-1][2],
            "span_sec": span,
            "services": sorted(svcs),
            "timeline": [f"{e[2]}|{e[3]}|{e[4]}|{e[5]}" for e in events],
        }

    RENDER_FNS = {
        "ini-conf-to-json": fn_render_ini_cnf,
        "insurance-policy-card": fn_render_ins_pol,
        "isbn-book-metadata": fn_render_isb_chk,
        "job-posting-extract": fn_render_job_pst,
        "log-timeline": fn_render_log_tml,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pay_rem": "payment-posting-remittance",
        "prd_mat": "product-spec-matrix",
        "rsm_jsn": "resume-to-json",
        "tax_div": "std-1098-1099div-b-extract",
        "met_taf": "std-aircraft-metar-taf-decode",
    }

    def fn_render_pay_rem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["remit_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        hdr = {}
        invs = []
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k == "INV":
                invs.append(v)
            elif k in ("PMT", "PAID"):
                if k in hdr or not v:
                    return u.inv(tid, "bad_input")
                hdr[k] = v
            else:
                return u.inv(tid, "bad_input")
        if len(hdr) != 2 or not (1 <= len(invs) <= 10):
            return u.inv(tid, "bad_input")
        pmt_ref = hdr["PMT"].upper()
        if not (3 <= len(pmt_ref) <= 30) or not all(c.isalnum() or c == "-" for c in pmt_ref):
            return u.inv(tid, "bad_input")
        paid_c = u.csv_int(hdr["PAID"], 1, 100000000)
        if paid_c is None:
            return u.inv(tid, "bad_input")
        seen_ids = set()
        tot_billed = 0
        tot_applied = 0
        tot_disc = 0
        tot_open = 0
        closed_n = 0
        any_over = False
        for iv in invs:
            if iv.count("@") != 3:
                return u.inv(tid, "bad_input")
            iid, bs, aps, ds = [x.strip() for x in iv.split("@")]
            if not (2 <= len(iid) <= 24) or not all(c.isalnum() or c == "-" for c in iid) or iid in seen_ids:
                return u.inv(tid, "bad_input")
            b_c = u.csv_int(bs, 1, 100000000)
            a_c = u.csv_int(aps, 0, 100000000)
            d_c = u.csv_int(ds, 0, 100000000)
            if None in (b_c, a_c, d_c):
                return u.inv(tid, "bad_input")
            seen_ids.add(iid)
            op_c = b_c - a_c - d_c
            if op_c < 0:
                any_over = True
            if op_c == 0:
                closed_n += 1
            tot_billed += b_c
            tot_applied += a_c
            tot_disc += d_c
            tot_open += op_c
        unapp = paid_c - tot_applied
        return {
            "task_id": tid,
            "status": "valid",
            "pmt_ref": pmt_ref,
            "invoice_count": len(invs),
            "closed_count": closed_n,
            "paid_c": paid_c,
            "total_billed_c": tot_billed,
            "total_applied_c": tot_applied,
            "total_disc_c": tot_disc,
            "total_open_c": tot_open,
            "unapplied_c": unapp,
            "reconciled": (unapp == 0) and (not any_over),
        }

    def fn_render_prd_mat(tid, d, u):
        def parse_scaled(num_s, max_dec, mult, lo, hi):
            if "." in num_s:
                if max_dec == 0 or num_s.count(".") != 1:
                    return None
                w_s, f_s = num_s.split(".", 1)
                if not u.digits(w_s) or not u.digits(f_s) or len(f_s) > max_dec:
                    return None
                wv = u.csv_int(w_s, 0, hi)
                if wv is None:
                    return None
                f_pad = f_s + "0" * (max_dec - len(f_s))
                val = wv * mult + int(f_pad) * (mult // (10 ** max_dec))
            else:
                wv = u.csv_int(num_s, 0, hi)
                if wv is None:
                    return None
                val = wv * mult
            return val if lo <= val <= hi else None

        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["spec_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.strip().split(";")]
        if not recs or len(recs) > 8 or any(not r for r in recs):
            return u.inv(tid, "bad_input")
        skus = {}
        for rec in recs:
            kv = {}
            for tok in rec.split():
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                k, v = tok.split("=", 1)
                k = k.upper()
                if k not in ("SKU", "PWR", "WT", "LEN") or k in kv or not v:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if len(kv) != 4:
                return u.inv(tid, "bad_input")
            sku = kv["SKU"].upper()
            if not (2 <= len(sku) <= 20) or not all(c.isalnum() or c == "-" for c in sku) or sku in skus:
                return u.inv(tid, "bad_input")
            ps = kv["PWR"]
            if ps.endswith("kW"):
                pwr_w = parse_scaled(ps[:-2], 3, 1000, 1, 1000000)
            elif ps.endswith("W"):
                pwr_w = parse_scaled(ps[:-1], 0, 1, 1, 1000000)
            else:
                pwr_w = None
            ws = kv["WT"]
            if ws.endswith("kg"):
                wt_g = parse_scaled(ws[:-2], 3, 1000, 1, 10000000)
            elif ws.endswith("g"):
                wt_g = parse_scaled(ws[:-1], 0, 1, 1, 10000000)
            else:
                wt_g = None
            ls = kv["LEN"]
            if ls.endswith("mm"):
                len_mm = parse_scaled(ls[:-2], 0, 1, 1, 1000000)
            elif ls.endswith("cm"):
                len_mm = parse_scaled(ls[:-2], 1, 10, 1, 1000000)
            elif ls.endswith("m"):
                len_mm = parse_scaled(ls[:-1], 3, 1000, 1, 1000000)
            else:
                len_mm = None
            if None in (pwr_w, wt_g, len_mm):
                return u.inv(tid, "bad_input")
            skus[sku] = (pwr_w, wt_g, len_mm)
        names = sorted(skus)
        lightest = min(names, key=lambda s: (skus[s][1], s))
        low_pwr = min(names, key=lambda s: (skus[s][0], s))
        return {
            "task_id": tid,
            "status": "valid",
            "sku_count": len(names),
            "min_pwr_w": min(skus[s][0] for s in names),
            "max_pwr_w": max(skus[s][0] for s in names),
            "min_wt_g": min(skus[s][1] for s in names),
            "max_wt_g": max(skus[s][1] for s in names),
            "min_len_mm": min(skus[s][2] for s in names),
            "max_len_mm": max(skus[s][2] for s in names),
            "lightest_sku": lightest,
            "lowest_pwr_sku": low_pwr,
            "normalized": [f"{s}|{skus[s][0]}W|{skus[s][1]}g|{skus[s][2]}mm" for s in names],
        }

    def fn_render_rsm_jsn(tid, d, u):
        def parse_ym(s):
            if len(s) != 7 or s[4] != "-":
                return None
            y = u.csv_int(s[:4], 1970, 2030)
            m = u.csv_int(s[5:7], 1, 12)
            if y is None or m is None:
                return None
            return (y, m)

        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["resume_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        hdr = {}
        exps = []
        edus = []
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k == "EXP":
                exps.append(v)
            elif k == "EDU":
                edus.append(v)
            elif k in ("NAME", "EMAIL", "SKILLS"):
                if k in hdr or not v:
                    return u.inv(tid, "bad_input")
                hdr[k] = v
            else:
                return u.inv(tid, "bad_input")
        if len(hdr) != 3 or not (1 <= len(exps) <= 6) or not (1 <= len(edus) <= 4):
            return u.inv(tid, "bad_input")
        name = hdr["NAME"]
        if not (2 <= len(name) <= 60):
            return u.inv(tid, "bad_input")
        em = hdr["EMAIL"]
        if " " in em or em.count("@") != 1:
            return u.inv(tid, "bad_input")
        eloc, edom = em.split("@", 1)
        if not eloc or not edom or "." not in edom or edom.startswith(".") or edom.endswith("."):
            return u.inv(tid, "bad_input")
        em = em.lower()
        work_out = []
        tot_months = 0
        for ex in exps:
            if ex.count("@") != 3:
                return u.inv(tid, "bad_input")
            co, role, s_ym, e_ym = [x.strip() for x in ex.split("@")]
            if not co or not role or len(co) > 30 or len(role) > 30:
                return u.inv(tid, "bad_input")
            ym0 = parse_ym(s_ym)
            ym1 = parse_ym(e_ym)
            if ym0 is None or ym1 is None or ym1 < ym0:
                return u.inv(tid, "bad_input")
            mos = (ym1[0] - ym0[0]) * 12 + (ym1[1] - ym0[1]) + 1
            tot_months += mos
            work_out.append(f"{co}|{role}|{s_ym}..{e_ym}|{mos}m")
        edu_out = []
        max_yr = 0
        for ed in edus:
            if ed.count("@") != 2:
                return u.inv(tid, "bad_input")
            sch, deg, yr_s = [x.strip() for x in ed.split("@")]
            yr = u.csv_int(yr_s, 1950, 2035)
            if not sch or not deg or len(sch) > 30 or len(deg) > 30 or yr is None:
                return u.inv(tid, "bad_input")
            if yr > max_yr:
                max_yr = yr
            edu_out.append(f"{sch}|{deg}|{yr}")
        sk_raw = [x.strip().lower() for x in hdr["SKILLS"].split(",")]
        if not sk_raw or len(sk_raw) > 15 or any(not x or len(x) > 30 for x in sk_raw):
            return u.inv(tid, "bad_input")
        skills = sorted(set(sk_raw))
        return {
            "task_id": tid,
            "status": "valid",
            "name": name,
            "email": em,
            "exp_count": len(work_out),
            "total_exp_months": tot_months,
            "edu_count": len(edu_out),
            "latest_grad_year": max_yr,
            "skill_count": len(skills),
            "skills": skills,
            "work_entries": work_out,
            "edu_entries": edu_out,
        }

    def fn_render_tax_div(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["tax_text"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        hdr = {}
        lots = []
        for seg in raw.strip().split("|"):
            tok = seg.strip()
            if not tok or "=" not in tok:
                return u.inv(tid, "bad_input")
            k, v = tok.split("=", 1)
            k, v = k.strip().upper(), v.strip()
            if k == "LOT":
                lots.append(v)
            elif k in ("YEAR", "BROKER", "DIV_ORD", "DIV_QUAL"):
                if k in hdr or not v:
                    return u.inv(tid, "bad_input")
                hdr[k] = v
            else:
                return u.inv(tid, "bad_input")
        if len(hdr) != 4 or not (1 <= len(lots) <= 8):
            return u.inv(tid, "bad_input")
        yr = u.csv_int(hdr["YEAR"], 2000, 2100)
        broker = hdr["BROKER"]
        div_ord = u.csv_int(hdr["DIV_ORD"], 0, 100000000)
        div_qual = u.csv_int(hdr["DIV_QUAL"], 0, 100000000)
        if yr is None or not (2 <= len(broker) <= 40) or div_ord is None or div_qual is None or div_qual > div_ord:
            return u.inv(tid, "bad_input")
        tot_proc = 0
        tot_basis = 0
        tot_wash = 0
        st_gain = 0
        lt_gain = 0
        for lt in lots:
            if lt.count("@") != 5:
                return u.inv(tid, "bad_input")
            sym, acq_s, sell_s, p_s, b_s, w_s = [x.strip() for x in lt.split("@")]
            sym = sym.upper()
            if not (1 <= len(sym) <= 10) or not all(c.isalnum() or c == "." for c in sym):
                return u.inv(tid, "bad_input")
            acq_d = u.parse_date(acq_s)
            sell_d = u.parse_date(sell_s)
            p_c = u.csv_int(p_s, 0, 100000000)
            b_c = u.csv_int(b_s, 0, 100000000)
            w_c = u.csv_int(w_s, 0, 100000000)
            if acq_d is None or sell_d is None or sell_d < acq_d or sell_d.year != yr or None in (p_c, b_c, w_c):
                return u.inv(tid, "bad_input")
            gl = p_c - b_c + w_c
            if (sell_d - acq_d).days > 365:
                lt_gain += gl
            else:
                st_gain += gl
            tot_proc += p_c
            tot_basis += b_c
            tot_wash += w_c
        return {
            "task_id": tid,
            "status": "valid",
            "tax_year": yr,
            "broker": broker,
            "lot_count": len(lots),
            "total_proceeds_c": tot_proc,
            "total_basis_c": tot_basis,
            "total_wash_c": tot_wash,
            "st_gain_c": st_gain,
            "lt_gain_c": lt_gain,
            "net_gain_c": st_gain + lt_gain,
            "div_ord_c": div_ord,
            "div_qual_c": div_qual,
            "div_nonqual_c": div_ord - div_qual,
        }

    def fn_render_met_taf(tid, d, u):
        def parse_temp(s):
            if s.startswith("M"):
                v = u.csv_int(s[1:], 0, 80)
                return -v if (v is not None and len(s) == 3) else None
            if len(s) != 2:
                return None
            return u.csv_int(s, 0, 60)

        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["bulletin"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 220):
            return u.inv(tid, "bad_input")
        toks = raw.strip().upper().split()
        if len(toks) < 4 or len(toks) > 20:
            return u.inv(tid, "bad_input")
        rtype = toks[0]
        if rtype not in ("METAR", "TAF"):
            return u.inv(tid, "bad_input")
        icao = toks[1]
        if len(icao) != 4 or not icao.isalpha():
            return u.inv(tid, "bad_input")
        it = toks[2]
        if len(it) != 7 or it[6] != "Z" or not u.digits(it[:6]):
            return u.inv(tid, "bad_input")
        if not (1 <= int(it[0:2]) <= 31 and 0 <= int(it[2:4]) <= 23 and 0 <= int(it[4:6]) <= 59):
            return u.inv(tid, "bad_input")
        idx = 3
        valid_p = ""
        if rtype == "TAF":
            if idx >= len(toks):
                return u.inv(tid, "bad_input")
            vp = toks[idx]
            if len(vp) != 9 or vp[4] != "/" or not (u.digits(vp[:4]) and u.digits(vp[5:])):
                return u.inv(tid, "bad_input")
            if not (1 <= int(vp[0:2]) <= 31 and 0 <= int(vp[2:4]) <= 24 and 1 <= int(vp[5:7]) <= 31 and 0 <= int(vp[7:9]) <= 24):
                return u.inv(tid, "bad_input")
            valid_p = vp
            idx += 1
        wind_dir = None
        wind_kt = None
        gust_kt = 0
        vis_m = None
        clouds = []
        ceiling_ft = -1
        has_temp = False
        temp_c = 0
        dew_c = 0
        altim_hpa = 0
        has_altim = False
        for tok in toks[idx:]:
            if tok.endswith("KT"):
                if wind_dir is not None:
                    return u.inv(tid, "bad_input")
                body = tok[:-2]
                if body.startswith("VRB"):
                    wdir = -1
                    rest = body[3:]
                elif len(body) >= 5 and u.digits(body[:3]):
                    wdir = int(body[:3])
                    if wdir > 360:
                        return u.inv(tid, "bad_input")
                    rest = body[3:]
                else:
                    return u.inv(tid, "bad_input")
                if "G" in rest:
                    if rest.count("G") != 1:
                        return u.inv(tid, "bad_input")
                    ws_s, gs_s = rest.split("G", 1)
                    wsp = u.csv_int(ws_s, 0, 199)
                    gsp = u.csv_int(gs_s, 1, 250)
                    if wsp is None or gsp is None or gsp <= wsp or len(ws_s) < 2 or len(gs_s) < 2:
                        return u.inv(tid, "bad_input")
                    gust_kt = gsp
                else:
                    wsp = u.csv_int(rest, 0, 199)
                    if wsp is None or len(rest) < 2:
                        return u.inv(tid, "bad_input")
                wind_dir = wdir
                wind_kt = wsp
            elif tok == "CAVOK":
                if vis_m is not None or clouds:
                    return u.inv(tid, "bad_input")
                vis_m = 9999
                clouds.append("CAVOK")
            elif tok.endswith("SM"):
                if vis_m is not None:
                    return u.inv(tid, "bad_input")
                sm = u.csv_int(tok[:-2], 1, 15)
                if sm is None:
                    return u.inv(tid, "bad_input")
                vis_m = sm * 1609
            elif len(tok) == 4 and u.digits(tok):
                if vis_m is not None:
                    return u.inv(tid, "bad_input")
                vis_m = int(tok)
            elif tok in ("SKC", "CLR"):
                if len(clouds) >= 6:
                    return u.inv(tid, "bad_input")
                clouds.append(tok)
            elif len(tok) == 6 and tok[:3] in ("FEW", "SCT", "BKN", "OVC") and u.digits(tok[3:]):
                if len(clouds) >= 6:
                    return u.inv(tid, "bad_input")
                h_hundreds = int(tok[3:])
                if h_hundreds < 1 or h_hundreds > 500:
                    return u.inv(tid, "bad_input")
                clouds.append(tok)
                if tok[:3] in ("BKN", "OVC"):
                    alt_ft = h_hundreds * 100
                    if ceiling_ft == -1 or alt_ft < ceiling_ft:
                        ceiling_ft = alt_ft
            elif "/" in tok and tok.count("/") == 1:
                if has_temp:
                    return u.inv(tid, "bad_input")
                ts_p, ds_p = tok.split("/", 1)
                tv = parse_temp(ts_p)
                dv = parse_temp(ds_p)
                if tv is None or dv is None or dv > tv:
                    return u.inv(tid, "bad_input")
                has_temp = True
                temp_c = tv
                dew_c = dv
            elif len(tok) == 5 and tok[0] in ("Q", "A") and u.digits(tok[1:]):
                if has_altim:
                    return u.inv(tid, "bad_input")
                num = int(tok[1:])
                if tok[0] == "Q":
                    if not (850 <= num <= 1100):
                        return u.inv(tid, "bad_input")
                    altim_hpa = num
                else:
                    if not (2750 <= num <= 3200):
                        return u.inv(tid, "bad_input")
                    altim_hpa = u.div_he(num * 338639, 1000000)
                has_altim = True
            else:
                return u.inv(tid, "bad_input")
        if wind_dir is None or vis_m is None:
            return u.inv(tid, "bad_input")
        if rtype == "METAR" and (not has_temp or not has_altim):
            return u.inv(tid, "bad_input")
        if (ceiling_ft != -1 and ceiling_ft < 500) or vis_m < 1609:
            fcat = "LIFR"
        elif (ceiling_ft != -1 and ceiling_ft < 1000) or vis_m < 4827:
            fcat = "IFR"
        elif (ceiling_ft != -1 and ceiling_ft <= 3000) or vis_m <= 8045:
            fcat = "MVFR"
        else:
            fcat = "VFR"
        return {
            "task_id": tid,
            "status": "valid",
            "report_type": rtype,
            "icao": icao,
            "issue_time": it,
            "valid_period": valid_p,
            "wind_dir_deg": wind_dir,
            "wind_kt": wind_kt,
            "gust_kt": gust_kt,
            "vis_m": vis_m,
            "ceiling_ft": ceiling_ft,
            "clouds": clouds,
            "has_temp": has_temp,
            "temp_c": temp_c,
            "dew_c": dew_c,
            "altim_hpa": altim_hpa,
            "flight_cat": fcat,
        }

    RENDER_FNS = {
        "payment-posting-remittance": fn_render_pay_rem,
        "product-spec-matrix": fn_render_prd_mat,
        "resume-to-json": fn_render_rsm_jsn,
        "std-1098-1099div-b-extract": fn_render_tax_div,
        "std-aircraft-metar-taf-decode": fn_render_met_taf,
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
