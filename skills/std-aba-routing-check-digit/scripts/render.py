#!/usr/bin/env python3
"""Deterministic renderer for the 16-standard financial/media/barcode/telecom/maritime/tax check-digit suite.

Reads a raw TASK / BEGIN_DOC / END_DOC envelope from --input (raw UTF-8 bytes) and emits
canonical compact RFC 8259 JSON for the target standard. Pure stdlib; allowlist-clean.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

TASKS = (
    "std-aba-routing-check-digit",
    "std-cusip-cins-check-digit",
    "std-figi-openfigi-check-digit",
    "std-bic-swift-iso9362-parse",
    "std-isni-check-digit",
    "std-doi-syntax-normalize",
    "std-isrc-iso3901-parse",
    "std-iswc-iso15707-check",
    "std-isan-eidr-validate",
    "std-upca-upce-expand-check",
    "std-gs1-128-ai-parse",
    "std-imei-imeisv-luhn-parse",
    "std-imo-ship-number-check",
    "std-us-ein-prefix-validate",
    "std-ca-sin-bn-validate",
    "std-au-abn-acn-tfn-check",
)

_ASCII_DIGITS = re.compile(r"^[0-9]+$", re.ASCII)
_HEX_RE = re.compile(r"[0-9A-Fa-f]{2}", re.ASCII)

# Official 249 ISO 3166-1 alpha-2 country codes
_ISO3166 = frozenset((
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ "
    "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR "
    "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP "
    "KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ "
    "NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW "
    "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ "
    "UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW"
).split())

# Official IFPI ISRC agency-assigned prefixes (in addition to ISO 3166-1 alpha-2)
_ISRC_EXTRA = frozenset(("QM", "QZ", "ZZ", "GX", "UK", "CP", "DG", "FX", "BX", "BC", "BK", "BP", "QT"))

_FIGI_CONSONANTS = frozenset("BCDFGHJKLMNPQRSTVWXYZ")
_FIGI_CHARS = frozenset("0123456789BCDFGHJKLMNPQRSTVWXYZ")
_FIGI_RESERVED_PREFIX = frozenset(("BS", "BM", "GG", "GB", "GH", "KY", "VG"))
_MOD36_ALPHA = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_MOD36_VAL = {c: i for i, c in enumerate(_MOD36_ALPHA)}

_EIN_INVALID_PREFIX = frozenset((0, 7, 8, 9, 17, 18, 19, 28, 29, 49, 69, 70, 78, 79, 89, 96, 97))
_EIN_CAMPUS: dict[int, str] = {}
for _p in (10, 12): _EIN_CAMPUS[_p] = "andover"
for _p in (60, 67): _EIN_CAMPUS[_p] = "atlanta"
for _p in (50, 53): _EIN_CAMPUS[_p] = "austin"
for _p in (1, 2, 3, 4, 5, 6, 11, 13, 14, 16, 21, 22, 23, 25, 34, 51, 52, 54, 55, 56, 57, 58, 59, 65): _EIN_CAMPUS[_p] = "brookhaven"
for _p in (30, 32, 35, 36, 37, 38, 61): _EIN_CAMPUS[_p] = "cincinnati"
for _p in (15, 24): _EIN_CAMPUS[_p] = "fresno"
for _p in (20, 26, 27, 45, 46, 47, 81, 82, 83, 84, 85, 86, 87, 88, 92, 93): _EIN_CAMPUS[_p] = "internet"
for _p in (40, 44): _EIN_CAMPUS[_p] = "kansas_city"
for _p in (94, 95): _EIN_CAMPUS[_p] = "memphis"
for _p in (80, 90): _EIN_CAMPUS[_p] = "ogden"
for _p in (33, 39, 41, 42, 43, 48, 62, 63, 64, 66, 68, 71, 72, 73, 74, 75, 76, 77, 91, 98, 99): _EIN_CAMPUS[_p] = "philadelphia"
for _p in (31,): _EIN_CAMPUS[_p] = "sba"


class EnvelopeError(ValueError):
    pass


def _parse_envelope(raw: str) -> tuple[str, str]:
    lines = raw.splitlines(keepends=True)
    if (
        len(lines) < 3
        or not lines[0].startswith("TASK:")
        or lines[1].strip() != "BEGIN_DOC"
        or lines[-1].strip() != "END_DOC"
        or any(
            line.strip() in {"BEGIN_DOC", "END_DOC"} or line.strip().startswith("TASK:")
            for line in lines[2:-1]
        )
    ):
        raise EnvelopeError(
            "FIX: Return one block only. Start with TASK: <id>, then BEGIN_DOC, "
            "then the original input verbatim (including its first banner line). Finish with END_DOC on its own line and stop."
        )
    task_id = lines[0][len("TASK:") :].strip()
    if task_id not in TASKS:
        raise EnvelopeError("FIX: unknown TASK id; choose one exact id from: " + ", ".join(TASKS))
    body = "".join(lines[2:-1])
    if body.endswith("\r\n"):
        body = body[:-2]
    elif body.endswith("\n"):
        body = body[:-1]
    return task_id, body


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _gs1_check_digit(payload: str) -> int:
    total = 0
    for i, ch in enumerate(reversed(payload)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return (10 - (total % 10)) % 10


def _iso7064_mod37_36(s: str) -> str:
    p = 36
    for ch in s:
        a = (p % 37) + _MOD36_VAL[ch]
        a %= 36
        if a == 0:
            a = 36
        p = (a * 2) % 37
    return _MOD36_ALPHA[(37 - p) % 36]


# --- 1. US 9-digit ABA routing transit number ---
def _render_aba(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ABA_ROUTING":
        return {"task_id": "std-aba-routing-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_ABA_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if len(raw) != 9 or not _ASCII_DIGITS.fullmatch(raw):
            errors.append("INVALID_ABA_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ABA_FORMAT"})
            continue
        pref = int(raw[:2])
        if 0 <= pref <= 12:
            ptype = "primary"
        elif 21 <= pref <= 32:
            ptype = "thrift"
        elif 61 <= pref <= 72:
            ptype = "electronic"
        elif pref == 80:
            ptype = "travelers_check"
        else:
            errors.append("INVALID_ABA_PREFIX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ABA_PREFIX"})
            continue
        ds = [int(c) for c in raw]
        s = 3 * (ds[0] + ds[3] + ds[6]) + 7 * (ds[1] + ds[4] + ds[7]) + (ds[2] + ds[5] + ds[8])
        if s % 10 != 0:
            errors.append("INVALID_ABA_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ABA_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "prefix": raw[:2], "prefix_type": ptype, "fed_district": pref % 20 if pref != 80 else 0, "check_digit": ds[8], "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-aba-routing-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 2. 9-char CUSIP / CINS ---
_CUSIP_VAL = {c: i for i, c in enumerate("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ*@#")}


def _render_cusip(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "CUSIP_CINS":
        return {"task_id": "std-cusip-cins-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_CUSIP_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        if len(up) != 9 or any(c not in _CUSIP_VAL for c in up[:8]) or not _ASCII_DIGITS.fullmatch(up[8]) or up[0] in "*@#":
            errors.append("INVALID_CUSIP_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CUSIP_FORMAT"})
            continue
        total = 0
        for i, ch in enumerate(up[:8]):
            v = _CUSIP_VAL[ch]
            if i % 2 == 1:
                v *= 2
            total += (v // 10) + (v % 10)
        exp_c = (10 - (total % 10)) % 10
        if int(up[8]) != exp_c:
            errors.append("INVALID_CUSIP_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CUSIP_CHECK_DIGIT"})
            continue
        kind = "CINS" if up[0].isalpha() else "CUSIP"
        recs.append({"raw": raw, "valid": True, "canonical": up, "kind": kind, "issuer": up[:6], "issue": up[6:8], "check_digit": exp_c, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-cusip-cins-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 3. 12-char OpenFIGI ---
def _render_figi(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "OPENFIGI_ID":
        return {"task_id": "std-figi-openfigi-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_FIGI_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        if (
            len(up) != 12
            or up[0] not in _FIGI_CONSONANTS
            or up[1] not in _FIGI_CONSONANTS
            or up[2] != "G"
            or any(c not in _FIGI_CHARS for c in up[3:11])
            or not _ASCII_DIGITS.fullmatch(up[11])
        ):
            errors.append("INVALID_FIGI_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_FIGI_FORMAT"})
            continue
        if up[:2] in _FIGI_RESERVED_PREFIX:
            errors.append("RESERVED_FIGI_PREFIX")
            recs.append({"raw": raw, "valid": False, "error": "RESERVED_FIGI_PREFIX"})
            continue
        total = 0
        for i, ch in enumerate(up[:11]):
            v = _MOD36_VAL[ch]
            if i % 2 == 1:
                v *= 2
            total += (v // 10) + (v % 10)
        exp_c = (10 - (total % 10)) % 10
        if int(up[11]) != exp_c:
            errors.append("INVALID_FIGI_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_FIGI_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": up, "provider_prefix": up[:2], "check_digit": exp_c, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-figi-openfigi-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 4. ISO 9362 SWIFT/BIC ---
def _render_bic(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SWIFT_BIC":
        return {"task_id": "std-bic-swift-iso9362-parse", "status": "needs_more_data", "records": [], "errors": ["NO_BIC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        if not re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z2-9][A-NP-Z0-9](?:[A-Z0-9]{3})?", up, re.ASCII):
            errors.append("INVALID_BIC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_BIC_FORMAT"})
            continue
        cc = up[4:6]
        if cc not in _ISO3166:
            errors.append("INVALID_BIC_COUNTRY")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_BIC_COUNTRY"})
            continue
        branch = up[8:11] if len(up) == 11 else "XXX"
        recs.append({
            "raw": raw,
            "valid": True,
            "bic8": up[:8],
            "bic11": up[:8] + branch,
            "bank_code": up[:4],
            "country_code": cc,
            "location_code": up[6:8],
            "branch_code": branch,
            "is_primary_office": branch == "XXX",
            "is_test": up[7] == "0",
            "is_passive": up[7] == "1",
            "error": None,
        })
    errs = sorted(set(errors))
    return {"task_id": "std-bic-swift-iso9362-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 5. ISO 27729 ISNI (ISO 7064 Mod 11-2) ---
def _render_isni(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISNI_ID":
        return {"task_id": "std-isni-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_ISNI_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        s = raw.upper() if raw.isascii() else ""
        if not re.fullmatch(r"[0-9]{4}(?:[ -]?[0-9]{4}){2}[ -]?[0-9]{3}[0-9X]", s, re.ASCII):
            errors.append("INVALID_ISNI_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISNI_FORMAT"})
            continue
        compact = s.replace(" ", "").replace("-", "")
        total = 0
        for ch in compact[:15]:
            total = (total + int(ch)) * 2
        rem = total % 11
        chk = (12 - rem) % 11
        exp_c = "X" if chk == 10 else str(chk)
        if compact[15] != exp_c:
            errors.append("INVALID_ISNI_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISNI_CHECK_DIGIT"})
            continue
        canon = f"{compact[0:4]} {compact[4:8]} {compact[8:12]} {compact[12:16]}"
        recs.append({"raw": raw, "valid": True, "canonical": canon, "compact": compact, "check_char": exp_c, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-isni-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 6. ISO 26324 DOI normalizer ---
def _pct_decode_utf8(s: str) -> str | None:
    buf = bytearray()
    i = 0
    n = len(s)
    while i < n:
        if s[i] == "%":
            if i + 2 >= n or not _HEX_RE.fullmatch(s[i + 1 : i + 3]):
                return None
            buf.append(int(s[i + 1 : i + 3], 16))
            i += 3
        else:
            buf.extend(s[i].encode("utf-8"))
            i += 1
    try:
        return buf.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _pct_encode_doi_suffix(s: str) -> str:
    out: list[str] = []
    for ch in s:
        b = ch.encode("utf-8")
        if len(b) > 1 or ch in '#?%"<>\\`{}|^[]' or ord(ch) <= 0x20 or ord(ch) == 0x7F:
            out.append("".join(f"%{x:02X}" for x in b))
        else:
            out.append(ch)
    return "".join(out)


def _render_doi(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "DOI_NORM":
        return {"task_id": "std-doi-syntax-normalize", "status": "needs_more_data", "records": [], "errors": ["NO_DOIS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        s = raw
        m_url = re.match(r"^https?://(?:dx\.)?doi\.org/", s, re.ASCII | re.IGNORECASE)
        if m_url:
            s = s[m_url.end() :].split("#", 1)[0].split("?", 1)[0]
        else:
            m_doi = re.match(r"^doi:\s*", s, re.ASCII | re.IGNORECASE)
            if m_doi:
                s = s[m_doi.end() :]
        dec = _pct_decode_utf8(s)
        if dec is None or "/" not in dec or any(ord(c) <= 0x20 or ord(c) == 0x7F for c in dec):
            errors.append("INVALID_DOI_SYNTAX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_DOI_SYNTAX"})
            continue
        pref, suff = dec.split("/", 1)
        if not re.fullmatch(r"10\.[0-9]{4,}(?:\.[0-9]+)*", pref, re.ASCII) or not suff:
            errors.append("INVALID_DOI_SYNTAX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_DOI_SYNTAX"})
            continue
        canon = f"{pref}/{suff}"
        resolver = f"https://doi.org/{pref}/{_pct_encode_doi_suffix(suff)}"
        recs.append({"raw": raw, "valid": True, "prefix": pref, "suffix": suff, "canonical": canon, "resolver_url": resolver, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-doi-syntax-normalize", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 7. ISO 3901 ISRC ---
def _render_isrc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISRC_CODE":
        return {"task_id": "std-isrc-iso3901-parse", "status": "needs_more_data", "records": [], "errors": ["NO_ISRC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if not raw.isascii():
            errors.append("INVALID_ISRC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISRC_FORMAT"})
            continue
        s = raw
        if s.upper().startswith("ISRC "):
            s = s[5:].strip()
        up = s.upper()
        m = re.fullmatch(r"([A-Z]{2})-([A-Z0-9]{3})-([0-9]{2})-([0-9]{5})", up, re.ASCII) or re.fullmatch(r"([A-Z]{2})([A-Z0-9]{3})([0-9]{2})([0-9]{5})", up, re.ASCII)
        if not m:
            errors.append("INVALID_ISRC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISRC_FORMAT"})
            continue
        cc, reg, yy_s, des = m.groups()
        if cc not in _ISO3166 and cc not in _ISRC_EXTRA:
            errors.append("INVALID_ISRC_COUNTRY")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISRC_COUNTRY"})
            continue
        yy = int(yy_s)
        full_year = 1900 + yy if yy >= 40 else 2000 + yy
        recs.append({"raw": raw, "valid": True, "canonical": f"{cc}-{reg}-{yy_s}-{des}", "compact": f"{cc}{reg}{yy_s}{des}", "country_code": cc, "registrant": reg, "year_2digit": yy_s, "year": full_year, "designation": des, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-isrc-iso3901-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 8. ISO 15707 ISWC ---
def _render_iswc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISWC_CODE":
        return {"task_id": "std-iswc-iso15707-check", "status": "needs_more_data", "records": [], "errors": ["NO_ISWC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        m = (
            re.fullmatch(r"T-([0-9]{3})\.([0-9]{3})\.([0-9]{3})-([0-9])", up, re.ASCII)
            or re.fullmatch(r"T-([0-9]{3})([0-9]{3})([0-9]{3})-([0-9])", up, re.ASCII)
            or re.fullmatch(r"T([0-9]{3})([0-9]{3})([0-9]{3})([0-9])", up, re.ASCII)
        )
        if not m:
            errors.append("INVALID_ISWC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISWC_FORMAT"})
            continue
        g1, g2, g3, cd_s = m.groups()
        d9 = g1 + g2 + g3
        total = 1 + sum((i + 1) * int(d) for i, d in enumerate(d9))
        exp_c = (10 - (total % 10)) % 10
        if int(cd_s) != exp_c:
            errors.append("INVALID_ISWC_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISWC_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"T-{g1}.{g2}.{g3}-{exp_c}", "work_digits": d9, "check_digit": exp_c, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-iswc-iso15707-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 9. ISO 15706 ISAN & EIDR (ISO 7064 Mod 37,36) ---
def _render_isan_eidr(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISAN_EIDR":
        return {"task_id": "std-isan-eidr-validate", "status": "needs_more_data", "records": [], "errors": ["NO_ISAN_EIDR"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        if up.startswith("10.5240/"):
            body = up[8:]
            m = re.fullmatch(r"([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])", body, re.ASCII)
            if not m:
                errors.append("INVALID_EIDR_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_EIDR_FORMAT"})
                continue
            hex20 = "".join(m.groups()[:5])
            chk = m.group(6)
            exp_c = _iso7064_mod37_36(hex20)
            if chk != exp_c:
                errors.append("INVALID_EIDR_CHECK_CHAR")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_EIDR_CHECK_CHAR"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "EIDR", "canonical": f"10.5240/{'-'.join(m.groups()[:5])}-{exp_c}", "check_char": exp_c, "error": None})
            continue
        s = up[5:].strip() if up.startswith("ISAN ") else up
        m_v = re.fullmatch(r"([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])", s, re.ASCII)
        m_b = re.fullmatch(r"([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])", s, re.ASCII)
        if m_v:
            r16 = "".join(m_v.groups()[:4])
            c1 = m_v.group(5)
            v8 = m_v.group(6) + m_v.group(7)
            c2 = m_v.group(8)
            if c1 != _iso7064_mod37_36(r16) or c2 != _iso7064_mod37_36(r16 + v8):
                errors.append("INVALID_ISAN_CHECK_CHAR")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISAN_CHECK_CHAR"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "V-ISAN", "root": r16[:12], "episode": r16[12:16], "version": v8, "check1": c1, "check2": c2, "canonical": f"ISAN {s}", "error": None})
        elif m_b:
            r16 = "".join(m_b.groups()[:4])
            c1 = m_b.group(5)
            if c1 != _iso7064_mod37_36(r16):
                errors.append("INVALID_ISAN_CHECK_CHAR")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISAN_CHECK_CHAR"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "ISAN", "root": r16[:12], "episode": r16[12:16], "version": None, "check1": c1, "check2": None, "canonical": f"ISAN {s}", "error": None})
        else:
            errors.append("INVALID_ISAN_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISAN_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-isan-eidr-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 10. GS1 UPC-A <-> UPC-E codec ---
def _upce_to_upca(e: str) -> str | None:
    ns, d1, d2, d3, d4, d5, d6, chk = e[0], e[1], e[2], e[3], e[4], e[5], e[6], e[7]
    if ns not in ("0", "1"):
        return None
    if d6 in ("0", "1", "2"):
        body = f"{ns}{d1}{d2}{d6}0000{d3}{d4}{d5}"
    elif d6 == "3":
        if d3 in ("0", "1", "2"):
            return None
        body = f"{ns}{d1}{d2}{d3}00000{d4}{d5}"
    elif d6 == "4":
        if d4 == "0":
            return None
        body = f"{ns}{d1}{d2}{d3}{d4}00000{d5}"
    else:
        if d5 == "0":
            return None
        body = f"{ns}{d1}{d2}{d3}{d4}{d5}0000{d6}"
    return body + chk


def _upca_to_upce(a: str) -> str | None:
    ns, mfr, item, chk = a[0], a[1:6], a[6:11], a[11]
    if ns not in ("0", "1"):
        return None
    if mfr[2:] in ("000", "100", "200") and item[:2] == "00":
        return f"{ns}{mfr[:2]}{item[2:]}{mfr[2]}{chk}"
    if mfr[3:] == "00" and mfr[2] not in ("0", "1", "2") and item[:3] == "000":
        return f"{ns}{mfr[:3]}{item[3:]}3{chk}"
    if mfr[4] == "0" and mfr[3] != "0" and item[:4] == "0000":
        return f"{ns}{mfr[:4]}{item[4]}4{chk}"
    if mfr[4] != "0" and item[:4] == "0000" and item[4] in ("5", "6", "7", "8", "9"):
        return f"{ns}{mfr}{item[4]}{chk}"
    return None


def _render_upc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "UPC_CODEC":
        return {"task_id": "std-upca-upce-expand-check", "status": "needs_more_data", "records": [], "errors": ["NO_UPC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if not _ASCII_DIGITS.fullmatch(raw) or len(raw) not in (8, 12):
            errors.append("INVALID_UPC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UPC_FORMAT"})
            continue
        if len(raw) == 8:
            upca = _upce_to_upca(raw)
            if upca is None:
                errors.append("INVALID_UPCE_STRUCTURE")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UPCE_STRUCTURE"})
                continue
            exp_c = _gs1_check_digit(upca[:11])
            if int(upca[11]) != exp_c:
                errors.append("INVALID_UPC_CHECK_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UPC_CHECK_DIGIT"})
                continue
            recs.append({"raw": raw, "valid": True, "input_kind": "UPC-E", "upca": upca, "upce": raw, "check_digit": exp_c, "error": None})
        else:
            exp_c = _gs1_check_digit(raw[:11])
            if int(raw[11]) != exp_c:
                errors.append("INVALID_UPC_CHECK_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UPC_CHECK_DIGIT"})
                continue
            upce = _upca_to_upce(raw)
            recs.append({"raw": raw, "valid": True, "input_kind": "UPC-A", "upca": raw, "upce": upce, "check_digit": exp_c, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-upca-upce-expand-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 11. GS1-128 Application Identifier parser ---
_GS1_FIXED = {"00": 18, "01": 14, "11": 6, "13": 6, "15": 6, "17": 6}
_GS1_VAR = {"10": 20, "21": 20, "30": 8}


def _gs1_validate_date(yymmdd: str) -> str | None:
    if len(yymmdd) != 6 or not _ASCII_DIGITS.fullmatch(yymmdd):
        return None
    yy, mm, dd = int(yymmdd[:2]), int(yymmdd[2:4]), int(yymmdd[4:6])
    yr = 2000 + yy
    if not (1 <= mm <= 12):
        return None
    if dd == 0:
        return f"{yr:04d}-{mm:02d}-00"
    try:
        datetime.date(yr, mm, dd)
    except ValueError:
        return None
    return f"{yr:04d}-{mm:02d}-{dd:02d}"


def _parse_gs1_tokens(raw: str) -> tuple[list[tuple[str, str]], str | None]:
    s = raw.replace("<GS>", "\x1d")
    if s.startswith("("):
        tokens: list[tuple[str, str]] = []
        i = 0
        n = len(s)
        while i < n:
            if s[i] != "(":
                return [], "INVALID_GS1_SYNTAX"
            j = s.find(")", i + 1)
            if j == -1:
                return [], "INVALID_GS1_SYNTAX"
            ai = s[i + 1 : j]
            if not _ASCII_DIGITS.fullmatch(ai):
                return [], "INVALID_GS1_SYNTAX"
            k = s.find("(", j + 1)
            val = s[j + 1 :] if k == -1 else s[j + 1 : k]
            if not val or "\x1d" in val:
                return [], "INVALID_GS1_VALUE"
            tokens.append((ai, val))
            i = n if k == -1 else k
        return tokens, None
    # FNC1 raw stream
    tokens = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == "\x1d":
            return [], "INVALID_GS1_SYNTAX"
        ai2 = s[i : i + 2]
        ai4 = s[i : i + 4]
        if ai2 in _GS1_FIXED:
            ln = _GS1_FIXED[ai2]
            if i + 2 + ln > n:
                return [], "INVALID_GS1_LENGTH"
            val = s[i + 2 : i + 2 + ln]
            if "\x1d" in val:
                return [], "INVALID_GS1_LENGTH"
            tokens.append((ai2, val))
            i += 2 + ln
        elif re.fullmatch(r"3[12]0[0-5]", ai4, re.ASCII):
            if i + 4 + 6 > n:
                return [], "INVALID_GS1_LENGTH"
            val = s[i + 4 : i + 4 + 6]
            if "\x1d" in val:
                return [], "INVALID_GS1_LENGTH"
            tokens.append((ai4, val))
            i += 10
        elif ai2 in _GS1_VAR:
            gs = s.find("\x1d", i + 2)
            val = s[i + 2 :] if gs == -1 else s[i + 2 : gs]
            if not val:
                return [], "INVALID_GS1_VALUE"
            tokens.append((ai2, val))
            i = n if gs == -1 else gs + 1
        else:
            return [], "UNKNOWN_GS1_AI"
    return tokens, None


def _render_gs1_128(doc: str) -> dict[str, Any]:
    # U+001D is an in-band GS1 delimiter even at the start or end of a record.
    rows = (ln.strip(" \t") for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n"))
    lines = [row for row in rows if row and not row.startswith("#")]
    if len(lines) < 2 or lines[0] != "GS1_128":
        return {"task_id": "std-gs1-128-ai-parse", "status": "needs_more_data", "records": [], "errors": ["NO_GS1_STRINGS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        toks, err = _parse_gs1_tokens(raw)
        if err is not None:
            errors.append(err)
            recs.append({"raw": raw, "valid": False, "error": err})
            continue
        parsed: dict[str, Any] = {}
        r_err: str | None = None
        for ai, val in toks:
            if ai in parsed:
                r_err = "DUPLICATE_GS1_AI"
                break
            if ai == "00":
                if len(val) != 18 or not _ASCII_DIGITS.fullmatch(val) or int(val[17]) != _gs1_check_digit(val[:17]):
                    r_err = "INVALID_GS1_CHECK_DIGIT"
                    break
                parsed["00"] = {"name": "sscc", "value": val}
            elif ai == "01":
                if len(val) != 14 or not _ASCII_DIGITS.fullmatch(val) or int(val[13]) != _gs1_check_digit(val[:13]):
                    r_err = "INVALID_GS1_CHECK_DIGIT"
                    break
                parsed["01"] = {"name": "gtin14", "value": val}
            elif ai in ("11", "13", "15", "17"):
                dt = _gs1_validate_date(val)
                if dt is None:
                    r_err = "INVALID_GS1_DATE"
                    break
                nm = {"11": "prod_date", "13": "pack_date", "15": "best_before", "17": "expiry_date"}[ai]
                parsed[ai] = {"name": nm, "value": dt}
            elif ai in ("10", "21"):
                if not (1 <= len(val) <= 20) or any(ord(c) < 0x21 or ord(c) > 0x7E for c in val):
                    r_err = "INVALID_GS1_VALUE"
                    break
                parsed[ai] = {"name": "lot" if ai == "10" else "serial", "value": val}
            elif ai == "30":
                if not (1 <= len(val) <= 8) or not _ASCII_DIGITS.fullmatch(val):
                    r_err = "INVALID_GS1_VALUE"
                    break
                parsed["30"] = {"name": "count", "value": int(val)}
            elif re.fullmatch(r"3[12]0[0-5]", ai, re.ASCII):
                if len(val) != 6 or not _ASCII_DIGITS.fullmatch(val):
                    r_err = "INVALID_GS1_VALUE"
                    break
                dec = int(ai[3])
                unit = "kg" if ai.startswith("310") else "lb"
                if dec == 0:
                    w_str = str(int(val))
                else:
                    whole = str(int(val[:-dec]))
                    frac = val[-dec:]
                    w_str = f"{whole}.{frac}"
                parsed[ai] = {"name": f"net_weight_{unit}", "value": w_str, "unit": unit}
            else:
                r_err = "UNKNOWN_GS1_AI"
                break
        if r_err is not None:
            errors.append(r_err)
            recs.append({"raw": raw, "valid": False, "error": r_err})
            continue
        recs.append({"raw": raw, "valid": True, "elements": parsed, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-gs1-128-ai-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 12. 3GPP IMEI & IMEISV ---
def _render_imei(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IMEI_CHECK":
        return {"task_id": "std-imei-imeisv-luhn-parse", "status": "needs_more_data", "records": [], "errors": ["NO_IMEI_VALUES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if not re.fullmatch(r"(?:[0-9]{15}|[0-9]{16}|[0-9]{2}[ -][0-9]{6}[ -][0-9]{6}[ -][0-9]{1,2})", raw, re.ASCII):
            errors.append("INVALID_IMEI_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_IMEI_FORMAT"})
            continue
        d = raw.replace("-", "").replace(" ", "")
        if len(d) == 15:
            if not _luhn_ok(d):
                errors.append("INVALID_IMEI_LUHN")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_IMEI_LUHN"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "IMEI", "canonical": d, "tac": d[:8], "snr": d[8:14], "check_digit": int(d[14]), "svn": None, "error": None})
        else:
            recs.append({"raw": raw, "valid": True, "kind": "IMEISV", "canonical": d, "tac": d[:8], "snr": d[8:14], "check_digit": None, "svn": d[14:16], "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-imei-imeisv-luhn-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 13. IMO 7-digit ship number ---
def _render_imo(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IMO_SHIP":
        return {"task_id": "std-imo-ship-number-check", "status": "needs_more_data", "records": [], "errors": ["NO_IMO_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = re.fullmatch(r"(?:IMO\s*)?([0-9]{7})", raw, re.ASCII | re.IGNORECASE)
        if not m:
            errors.append("INVALID_IMO_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_IMO_FORMAT"})
            continue
        d = m.group(1)
        chk = sum((7 - i) * int(d[i]) for i in range(6)) % 10
        if int(d[6]) != chk:
            errors.append("INVALID_IMO_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_IMO_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"IMO {d}", "digits": d, "check_digit": chk, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-imo-ship-number-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 14. US IRS EIN prefix & format validator ---
def _render_ein(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "US_EIN":
        return {"task_id": "std-us-ein-prefix-validate", "status": "needs_more_data", "records": [], "errors": ["NO_EIN_VALUES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = re.fullmatch(r"([0-9]{2})-([0-9]{7})", raw, re.ASCII)
        if not m:
            errors.append("INVALID_EIN_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_EIN_FORMAT"})
            continue
        pref_s, serial = m.groups()
        pref = int(pref_s)
        if pref in _EIN_INVALID_PREFIX or pref not in _EIN_CAMPUS:
            errors.append("INVALID_EIN_PREFIX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_EIN_PREFIX"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"{pref_s}-{serial}", "prefix": pref_s, "campus": _EIN_CAMPUS[pref], "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-us-ein-prefix-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 15. Canadian SIN (Luhn) & CRA 15-char Business Number ---
_CRA_PROG = {"RC": "corporate_income_tax", "RP": "payroll", "RM": "import_export", "RT": "gst_hst", "RR": "registered_charity", "RZ": "information_returns"}


def _render_ca_sin_bn(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "CA_SIN_BN":
        return {"task_id": "std-ca-sin-bn-validate", "status": "needs_more_data", "records": [], "errors": ["NO_CA_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        m_bn = re.fullmatch(r"([0-9]{9})[\s-]?([A-Z]{2})[\s-]?([0-9]{4})", up, re.ASCII)
        m_sin = re.fullmatch(r"([0-9]{3})([ -]?)([0-9]{3})\2([0-9]{3})", up, re.ASCII)
        if m_bn:
            bn9, prog, ref = m_bn.groups()
            if prog not in _CRA_PROG:
                errors.append("INVALID_CRA_PROGRAM")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CRA_PROGRAM"})
                continue
            if not _luhn_ok(bn9):
                errors.append("INVALID_CRA_BN_LUHN")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CRA_BN_LUHN"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "CRA_BN15", "canonical": f"{bn9}{prog}{ref}", "business_number": bn9, "program_id": prog, "program_name": _CRA_PROG[prog], "reference_number": ref, "error": None})
        elif m_sin:
            sin = m_sin.group(1) + m_sin.group(3) + m_sin.group(4)
            if sin[0] in ("0", "8"):
                errors.append("INVALID_SIN_FIRST_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIN_FIRST_DIGIT"})
                continue
            if not _luhn_ok(sin):
                errors.append("INVALID_SIN_LUHN")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIN_LUHN"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "SIN", "canonical": f"{sin[:3]}-{sin[3:6]}-{sin[6:]}", "is_temporary_resident": sin[0] == "9", "error": None})
        else:
            errors.append("INVALID_CA_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CA_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-ca-sin-bn-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 16. Australian 11-digit ABN (Mod-89) & 9-digit ACN (Mod-10) ---
_ABN_W = (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19)
_ACN_W = (8, 7, 6, 5, 4, 3, 2, 1)


def _render_au_abn_acn(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "AU_ABN_ACN":
        return {"task_id": "std-au-abn-acn-tfn-check", "status": "needs_more_data", "records": [], "errors": ["NO_AU_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m_abn = re.fullmatch(r"([0-9]{2})\s?([0-9]{3})\s?([0-9]{3})\s?([0-9]{3})", raw, re.ASCII)
        m_acn = re.fullmatch(r"([0-9]{3})\s?([0-9]{3})\s?([0-9]{3})", raw, re.ASCII)
        if m_abn:
            d = "".join(m_abn.groups())
            if d[0] == "0":
                errors.append("INVALID_ABN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ABN_CHECK"})
                continue
            ds = [int(c) for c in d]
            ds[0] -= 1
            if sum(x * w for x, w in zip(ds, _ABN_W)) % 89 != 0:
                errors.append("INVALID_ABN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ABN_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "ABN", "canonical": f"{d[:2]} {d[2:5]} {d[5:8]} {d[8:]}", "digits": d, "error": None})
        elif m_acn:
            d = "".join(m_acn.groups())
            total = sum(int(d[i]) * _ACN_W[i] for i in range(8))
            exp_c = (10 - (total % 10)) % 10
            if int(d[8]) != exp_c:
                errors.append("INVALID_ACN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ACN_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "ACN", "canonical": f"{d[:3]} {d[3:6]} {d[6:]}", "digits": d, "check_digit": exp_c, "error": None})
        else:
            errors.append("INVALID_AU_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_AU_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-au-abn-acn-tfn-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


DISPATCH = {
    "std-aba-routing-check-digit": _render_aba,
    "std-cusip-cins-check-digit": _render_cusip,
    "std-figi-openfigi-check-digit": _render_figi,
    "std-bic-swift-iso9362-parse": _render_bic,
    "std-isni-check-digit": _render_isni,
    "std-doi-syntax-normalize": _render_doi,
    "std-isrc-iso3901-parse": _render_isrc,
    "std-iswc-iso15707-check": _render_iswc,
    "std-isan-eidr-validate": _render_isan_eidr,
    "std-upca-upce-expand-check": _render_upc,
    "std-gs1-128-ai-parse": _render_gs1_128,
    "std-imei-imeisv-luhn-parse": _render_imei,
    "std-imo-ship-number-check": _render_imo,
    "std-us-ein-prefix-validate": _render_ein,
    "std-ca-sin-bn-validate": _render_ca_sin_bn,
    "std-au-abn-acn-tfn-check": _render_au_abn_acn,
}


def render(raw: str) -> str:
    task_id, doc = _parse_envelope(raw)
    result = DISPATCH[task_id](doc)
    return json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        sys.stdout.write("FIX: supply a UTF-8 document.\n")
        return 1
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except EnvelopeError as exc:
        sys.stdout.write(str(exc) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
