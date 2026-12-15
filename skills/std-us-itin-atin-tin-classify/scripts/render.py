#!/usr/bin/env python3
"""Deterministic renderer for the 16-standard tax/check-system/logistics/chemical/postal/payment/PCI/InChI suite.

Reads a raw TASK / BEGIN_DOC / END_DOC envelope from --input (raw UTF-8 bytes) and emits
canonical compact RFC 8259 JSON for the target standard. Pure stdlib; allowlist-clean.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TASKS = (
    "std-us-itin-atin-tin-classify",
    "std-uk-utr-nino-iban-check",
    "std-in-gstin-pan-ifsc-check",
    "std-br-cpf-cnpj-check-digit",
    "std-iso7064-mod97-10-calc",
    "std-verhoeff-damm-check-digit",
    "std-bic-iso6346-container",
    "std-uic-rail-wagon-check",
    "std-cas-rn-check-digit",
    "std-ec-number-einecs-check",
    "std-uk-postcode-bs7666-parse",
    "std-ca-postal-fsa-ldu-check",
    "std-iso20022-uetr-uuid4-check",
    "std-clabe-mexican-bank-check",
    "std-card-cvv-track-redact",
    "std-inchi-inchikey-validate",
)

_AD = re.compile(r"^[0-9]+$", re.ASCII)
_M36_ALPHA = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_M36_VAL = {c: i for i, c in enumerate(_M36_ALPHA)}
_EIN_INVALID_PREFIX = frozenset((0, 7, 8, 9, 17, 18, 19, 28, 29, 49, 69, 70, 78, 79, 89, 96, 97))
_UK_UTR_WEIGHTS = (6, 7, 8, 9, 10, 5, 4, 3, 2)
_UK_UTR_LOOKUP = "21987654321"
_UK_NINO_BAD_PREFIX = frozenset(("BG", "GB", "KN", "NK", "NT", "TN", "ZZ"))
_IN_PAN_ENTITY = {
    "A": "association_of_persons",
    "B": "body_of_individuals",
    "C": "company",
    "F": "firm",
    "G": "government",
    "H": "huf",
    "J": "artificial_juridical_person",
    "L": "local_authority",
    "P": "individual",
    "T": "trust",
}
_IN_VALID_STATES = frozenset({f"{i:02d}" for i in range(1, 39)} | {"97", "99"})

# Verhoeff D5 dihedral group tables
_V_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_V_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)
_V_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)

# Damm order-10 anti-symmetric quasigroup table
_DAMM_T = (
    (0, 3, 1, 7, 5, 9, 8, 6, 4, 2),
    (7, 0, 9, 2, 1, 5, 4, 8, 6, 3),
    (4, 2, 0, 6, 8, 7, 1, 3, 5, 9),
    (1, 7, 5, 0, 9, 8, 3, 4, 2, 6),
    (6, 1, 2, 3, 0, 4, 5, 9, 7, 8),
    (3, 6, 7, 4, 2, 0, 9, 5, 8, 1),
    (5, 8, 6, 9, 7, 2, 0, 1, 3, 4),
    (8, 9, 4, 5, 3, 6, 2, 0, 1, 7),
    (9, 4, 3, 8, 6, 1, 7, 2, 0, 5),
    (2, 5, 8, 1, 4, 3, 6, 7, 9, 0),
)

_ISO6346_VAL: dict[str, int] = {}
_v = 10
for _ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    if _v % 11 == 0:
        _v += 1
    _ISO6346_VAL[_ch] = _v
    _v += 1

_CA_PROVINCE = {
    "A": "NL", "B": "NS", "C": "PE", "E": "NB", "G": "QC", "H": "QC", "J": "QC",
    "K": "ON", "L": "ON", "M": "ON", "N": "ON", "P": "ON", "R": "MB", "S": "SK",
    "T": "AB", "V": "BC", "X": "NT_NU", "Y": "YT",
}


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


# --- 1. US 9-digit TIN classifier (masks digits, never persists raw) ---
def _render_us_tin(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "US_TIN_CLASS":
        return {"task_id": "std-us-itin-atin-tin-classify", "status": "needs_more_data", "records": [], "errors": ["NO_TIN_VALUES"]}
    recs, errors = [], []
    for idx, raw in enumerate(lines[1:]):
        m_ein = re.fullmatch(r"([0-9]{2})-([0-9]{7})", raw, re.ASCII)
        m_ssn = re.fullmatch(r"([0-9]{3})-([0-9]{2})-([0-9]{4})", raw, re.ASCII)
        if m_ein:
            pref = int(m_ein.group(1))
            last4 = m_ein.group(2)[-4:]
            masked = f"XX-XXX{last4}"
            if pref in _EIN_INVALID_PREFIX:
                errors.append("INVALID_TIN_PATTERN")
                recs.append({"index": idx, "valid": False, "classification": None, "masked": masked, "error": "INVALID_TIN_PATTERN"})
            else:
                recs.append({"index": idx, "valid": True, "classification": "EIN", "masked": masked, "error": None})
        elif m_ssn:
            area_s, grp_s, ser_s = m_ssn.groups()
            area, grp, ser = int(area_s), int(grp_s), int(ser_s)
            masked = f"XXX-XX-{ser_s}"
            if area >= 900:
                if grp == 93:
                    recs.append({"index": idx, "valid": True, "classification": "ATIN", "masked": masked, "error": None})
                elif (50 <= grp <= 65) or (70 <= grp <= 88) or (90 <= grp <= 92) or (94 <= grp <= 99):
                    recs.append({"index": idx, "valid": True, "classification": "ITIN", "masked": masked, "error": None})
                else:
                    errors.append("INVALID_TIN_PATTERN")
                    recs.append({"index": idx, "valid": False, "classification": None, "masked": masked, "error": "INVALID_TIN_PATTERN"})
            elif area == 0 or area == 666 or grp == 0 or ser == 0:
                errors.append("INVALID_TIN_PATTERN")
                recs.append({"index": idx, "valid": False, "classification": None, "masked": masked, "error": "INVALID_TIN_PATTERN"})
            else:
                recs.append({"index": idx, "valid": True, "classification": "SSN", "masked": masked, "error": None})
        else:
            errors.append("INVALID_TIN_FORMAT")
            recs.append({"index": idx, "valid": False, "classification": None, "masked": "REDACTED", "error": "INVALID_TIN_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-us-itin-atin-tin-classify", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 2. UK 10-digit UTR Mod-11, NINO prefix rules & 6-digit sort-code ---
def _render_uk_tax(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "UK_TAX_IDS":
        return {"task_id": "std-uk-utr-nino-iban-check", "status": "needs_more_data", "records": [], "errors": ["NO_UK_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        m_utr = re.fullmatch(r"([0-9]{5})\s?([0-9]{5})", up, re.ASCII)
        m_sc = re.fullmatch(r"([0-9]{2})([ -]?)([0-9]{2})\2([0-9]{2})", up, re.ASCII)
        m_ni = re.fullmatch(r"([A-Z]{2})\s?([0-9]{2})\s?([0-9]{2})\s?([0-9]{2})\s?([A-Z])", up, re.ASCII)
        if m_utr:
            d = m_utr.group(1) + m_utr.group(2)
            s = sum(int(d[i + 1]) * _UK_UTR_WEIGHTS[i] for i in range(9))
            exp = _UK_UTR_LOOKUP[s % 11]
            if d[0] != exp:
                errors.append("INVALID_UTR_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UTR_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "UTR", "canonical": d, "check_digit": int(exp), "error": None})
        elif m_sc:
            d = m_sc.group(1) + m_sc.group(3) + m_sc.group(4)
            recs.append({"raw": raw, "valid": True, "kind": "SORT_CODE", "canonical": f"{d[:2]}-{d[2:4]}-{d[4:]}", "digits": d, "error": None})
        elif m_ni:
            pre, g1, g2, g3, suf = m_ni.groups()
            if pre[0] in "DFIQUV" or pre[1] in "DFIOQUV" or pre in _UK_NINO_BAD_PREFIX or suf not in "ABCD":
                errors.append("INVALID_NINO_RULES")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_NINO_RULES"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "NINO", "canonical": f"{pre} {g1} {g2} {g3} {suf}", "prefix": pre, "suffix": suf, "error": None})
        else:
            errors.append("INVALID_UK_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UK_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-uk-utr-nino-iban-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 3. Indian 15-char GSTIN (Mod-36), 10-char PAN & 11-char IFSC ---
def _gstin_check(g14: str) -> str:
    total = 0
    for i, ch in enumerate(g14):
        p = _M36_VAL[ch] * (1 if i % 2 == 0 else 2)
        total += (p // 36) + (p % 36)
    return _M36_ALPHA[(36 - (total % 36)) % 36]


def _render_in_tax(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IN_TAX_IDS":
        return {"task_id": "std-in-gstin-pan-ifsc-check", "status": "needs_more_data", "records": [], "errors": ["NO_IN_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        if len(up) == 15:
            m = re.fullmatch(r"([0-9]{2})([A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z])([1-9A-Z])Z([0-9A-Z])", up, re.ASCII)
            if not m or m.group(1) not in _IN_VALID_STATES:
                errors.append("INVALID_GSTIN_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_GSTIN_FORMAT"})
                continue
            exp = _gstin_check(up[:14])
            if up[14] != exp:
                errors.append("INVALID_GSTIN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_GSTIN_CHECK"})
                continue
            pan = m.group(2)
            recs.append({"raw": raw, "valid": True, "kind": "GSTIN", "canonical": up, "state_code": m.group(1), "pan": pan, "entity_type": _IN_PAN_ENTITY[pan[3]], "check_char": exp, "error": None})
        elif len(up) == 10:
            if not re.fullmatch(r"[A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z]", up, re.ASCII):
                errors.append("INVALID_PAN_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_PAN_FORMAT"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "PAN", "canonical": up, "entity_type": _IN_PAN_ENTITY[up[3]], "error": None})
        elif len(up) == 11:
            if not re.fullmatch(r"([A-Z]{4})0([A-Z0-9]{6})", up, re.ASCII):
                errors.append("INVALID_IFSC_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_IFSC_FORMAT"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "IFSC", "canonical": up, "bank_code": up[:4], "branch_code": up[5:], "error": None})
        else:
            errors.append("INVALID_IN_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_IN_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-in-gstin-pan-ifsc-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 4. Brazilian CPF & CNPJ dual Mod-11 ---
def _render_br_tax(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "BR_CPF_CNPJ":
        return {"task_id": "std-br-cpf-cnpj-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_BR_IDS"]}
    recs, errors = [], []
    w1_cnpj = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    w2_cnpj = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    for raw in lines[1:]:
        m_cpf = re.fullmatch(r"([0-9]{3})\.([0-9]{3})\.([0-9]{3})-([0-9]{2})", raw, re.ASCII) or re.fullmatch(r"([0-9]{11})", raw, re.ASCII)
        m_cnpj = re.fullmatch(r"([0-9]{2})\.([0-9]{3})\.([0-9]{3})/([0-9]{4})-([0-9]{2})", raw, re.ASCII) or re.fullmatch(r"([0-9]{14})", raw, re.ASCII)
        if m_cpf:
            d = "".join(m_cpf.groups())
            if len(set(d)) == 1:
                errors.append("REPEATED_DIGITS_REJECTED")
                recs.append({"raw": raw, "valid": False, "error": "REPEATED_DIGITS_REJECTED"})
                continue
            r1 = (sum(int(d[i]) * (10 - i) for i in range(9)) * 10) % 11
            c1 = 0 if r1 == 10 else r1
            r2 = (sum(int(d[i]) * (11 - i) for i in range(10)) * 10) % 11
            c2 = 0 if r2 == 10 else r2
            if int(d[9]) != c1 or int(d[10]) != c2:
                errors.append("INVALID_CPF_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CPF_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "CPF", "canonical": f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}", "digits": d, "error": None})
        elif m_cnpj:
            d = "".join(m_cnpj.groups())
            if len(set(d)) == 1:
                errors.append("REPEATED_DIGITS_REJECTED")
                recs.append({"raw": raw, "valid": False, "error": "REPEATED_DIGITS_REJECTED"})
                continue
            r1 = sum(int(d[i]) * w1_cnpj[i] for i in range(12)) % 11
            c1 = 0 if r1 < 2 else 11 - r1
            r2 = sum(int(d[i]) * w2_cnpj[i] for i in range(13)) % 11
            c2 = 0 if r2 < 2 else 11 - r2
            if int(d[12]) != c1 or int(d[13]) != c2:
                errors.append("INVALID_CNPJ_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CNPJ_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "CNPJ", "canonical": f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}", "digits": d, "error": None})
        else:
            errors.append("INVALID_BR_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_BR_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-br-cpf-cnpj-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 5. ISO/IEC 7064 pure & hybrid check systems ---
def _iso7064_compute(sys_name: str, payload: str) -> str | None:
    if not payload:
        return None
    if sys_name == "MOD_11_2":
        if not _AD.fullmatch(payload):
            return None
        s = 0
        for ch in payload:
            s = (s + int(ch)) * 2 % 11
        c = (1 - s) % 11
        return "X" if c == 10 else str(c)
    if sys_name == "MOD_37_2":
        if not re.fullmatch(r"[0-9A-Z]+", payload, re.ASCII):
            return None
        s = 0
        for ch in payload:
            s = (s + _M36_VAL[ch]) * 2 % 37
        c = (1 - s) % 37
        return "*" if c == 36 else _M36_ALPHA[c]
    if sys_name == "MOD_97_10":
        if not _AD.fullmatch(payload):
            return None
        # Canonical check digits span 02..98. Avoid converting long strings to int.
        rem = 0
        for digit in payload:
            rem = (rem * 10 + int(digit)) % 97
        return f"{98 - (rem * 100) % 97:02d}"
    if sys_name == "MOD_11_10":
        if not _AD.fullmatch(payload):
            return None
        p = 10
        for ch in payload:
            a = (p + int(ch)) % 10
            if a == 0:
                a = 10
            p = (a * 2) % 11
        return str((11 - p) % 10)
    if sys_name == "MOD_37_36":
        if not re.fullmatch(r"[0-9A-Z]+", payload, re.ASCII):
            return None
        p = 36
        for ch in payload:
            a = ((p % 37) + _M36_VAL[ch]) % 36
            if a == 0:
                a = 36
            p = (a * 2) % 37
        return _M36_ALPHA[(37 - p) % 36]
    return None


def _render_iso7064(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "ISO7064_CALC":
        return {"task_id": "std-iso7064-mod97-10-calc", "status": "needs_more_data", "records": [], "errors": ["MISSING_ISO7064_HEADER"]}
    sys_name: str | None = None
    op: str | None = None
    items: list[str] = []
    errors: list[str] = []
    for ln in lines[1:]:
        if ln.startswith("SYSTEM:"):
            if sys_name is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                sys_name = ln[7:].strip().upper()
        elif ln.startswith("OP:"):
            if op is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                op = ln[3:].strip().upper()
        else:
            items.append(ln)
    if not sys_name or not op or not items:
        if errors:
            return {"task_id": "std-iso7064-mod97-10-calc", "status": "invalid", "records": [], "errors": sorted(set(errors))}
        return {"task_id": "std-iso7064-mod97-10-calc", "status": "needs_more_data", "records": [], "errors": ["MISSING_SYSTEM_OP_OR_ITEMS"]}
    if sys_name not in ("MOD_11_2", "MOD_37_2", "MOD_97_10", "MOD_11_10", "MOD_37_36"):
        errors.append("UNSUPPORTED_ISO7064_SYSTEM")
    if op not in ("COMPUTE", "VERIFY"):
        errors.append("UNSUPPORTED_OP")
    if errors:
        return {"task_id": "std-iso7064-mod97-10-calc", "status": "invalid", "records": [], "errors": sorted(set(errors))}
    clen = 2 if sys_name == "MOD_97_10" else 1
    recs = []
    for raw in items:
        up = raw.upper() if raw.isascii() else ""
        if op == "COMPUTE":
            chk = _iso7064_compute(sys_name, up)
            if chk is None:
                errors.append("INVALID_ISO7064_CHARSET")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_CHARSET"})
            else:
                recs.append({"raw": raw, "valid": True, "check": chk, "protected": up + chk, "error": None})
        else:
            if len(up) <= clen:
                errors.append("INVALID_ISO7064_LENGTH")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_LENGTH"})
                continue
            pay, got = up[:-clen], up[-clen:]
            exp = _iso7064_compute(sys_name, pay)
            if exp is None:
                errors.append("INVALID_ISO7064_CHARSET")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_CHARSET"})
            elif got != exp:
                errors.append("INVALID_ISO7064_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_CHECK"})
            else:
                recs.append({"raw": raw, "valid": True, "payload": pay, "check": got, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-iso7064-mod97-10-calc", "status": "invalid" if errs else "valid", "system": sys_name, "op": op, "records": recs, "errors": errs}


# --- 6. Verhoeff D5 & Damm quasigroup decimal check-digit ---
def _verhoeff_check(digits: str) -> int:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _V_D[c][_V_P[(i + 1) % 8][int(ch)]]
    return _V_INV[c]


def _verhoeff_verify(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _V_D[c][_V_P[i % 8][int(ch)]]
    return c == 0


def _damm_interim(digits: str) -> int:
    c = 0
    for ch in digits:
        c = _DAMM_T[c][int(ch)]
    return c


def _render_verhoeff_damm(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "VERHOEFF_DAMM":
        return {"task_id": "std-verhoeff-damm-check-digit", "status": "needs_more_data", "records": [], "errors": ["MISSING_VD_HEADER"]}
    algo: str | None = None
    op: str | None = None
    items: list[str] = []
    errors: list[str] = []
    for ln in lines[1:]:
        if ln.startswith("ALGO:"):
            if algo is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                algo = ln[5:].strip().upper()
        elif ln.startswith("OP:"):
            if op is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                op = ln[3:].strip().upper()
        else:
            items.append(ln)
    if not algo or not op or not items:
        if errors:
            return {"task_id": "std-verhoeff-damm-check-digit", "status": "invalid", "records": [], "errors": sorted(set(errors))}
        return {"task_id": "std-verhoeff-damm-check-digit", "status": "needs_more_data", "records": [], "errors": ["MISSING_ALGO_OP_OR_ITEMS"]}
    if algo not in ("VERHOEFF", "DAMM"):
        errors.append("UNSUPPORTED_ALGO")
    if op not in ("COMPUTE", "VERIFY"):
        errors.append("UNSUPPORTED_OP")
    if errors:
        return {"task_id": "std-verhoeff-damm-check-digit", "status": "invalid", "records": [], "errors": sorted(set(errors))}
    recs = []
    for raw in items:
        if not _AD.fullmatch(raw) or (op == "VERIFY" and len(raw) < 2):
            errors.append("INVALID_DECIMAL_INPUT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_DECIMAL_INPUT"})
            continue
        if op == "COMPUTE":
            cd = _verhoeff_check(raw) if algo == "VERHOEFF" else _damm_interim(raw)
            recs.append({"raw": raw, "valid": True, "check_digit": cd, "protected": raw + str(cd), "error": None})
        else:
            ok = _verhoeff_verify(raw) if algo == "VERHOEFF" else (_damm_interim(raw) == 0)
            if not ok:
                errors.append("INVALID_CHECK_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CHECK_DIGIT"})
            else:
                recs.append({"raw": raw, "valid": True, "payload": raw[:-1], "check_digit": int(raw[-1]), "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-verhoeff-damm-check-digit", "status": "invalid" if errs else "valid", "algo": algo, "op": op, "records": recs, "errors": errs}


# --- 7. ISO 6346 intermodal shipping container ID ---
def _render_iso6346(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISO6346_BOX":
        return {"task_id": "std-bic-iso6346-container", "status": "needs_more_data", "records": [], "errors": ["NO_CONTAINER_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        m = re.fullmatch(r"([A-Z]{3})([UJZ])[\s-]?([0-9]{6})[\s-]?([0-9])", up, re.ASCII)
        if not m:
            errors.append("INVALID_ISO6346_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO6346_FORMAT"})
            continue
        own, cat, ser, cd_s = m.groups()
        core = own + cat + ser
        total = sum((_ISO6346_VAL[c] if c.isalpha() else int(c)) * (1 << i) for i, c in enumerate(core))
        exp = (total % 11) % 10
        if int(cd_s) != exp:
            errors.append("INVALID_ISO6346_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO6346_CHECK"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"{own}{cat}{ser}{exp}", "owner_code": own, "category": cat, "serial": ser, "check_digit": exp, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-bic-iso6346-container", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 8. 12-digit UIC railway wagon number ---
def _render_uic(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "UIC_WAGON":
        return {"task_id": "std-uic-rail-wagon-check", "status": "needs_more_data", "records": [], "errors": ["NO_UIC_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = re.fullmatch(r"([0-9]{2})[\s-]?([0-9]{2})[\s-]?([0-9]{4})[\s-]?([0-9]{3})[\s-]?([0-9])", raw, re.ASCII)
        if not m:
            errors.append("INVALID_UIC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UIC_FORMAT"})
            continue
        reg, cc, vtype, ser, cd = m.groups()
        d12 = reg + cc + vtype + ser + cd
        if not _luhn_ok(d12):
            errors.append("INVALID_UIC_LUHN")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UIC_LUHN"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"{reg} {cc} {vtype} {ser}-{cd}", "exchange_regime": reg, "country_code": cc, "vehicle_type": vtype, "serial": ser, "check_digit": int(cd), "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-uic-rail-wagon-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 9. CAS Registry Number ---
def _render_cas(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "CAS_RN":
        return {"task_id": "std-cas-rn-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_CAS_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = re.fullmatch(r"([1-9][0-9]{1,6})-([0-9]{2})-([0-9])", raw, re.ASCII)
        if not m:
            errors.append("INVALID_CAS_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CAS_FORMAT"})
            continue
        g1, g2, cd = m.groups()
        pay = g1 + g2
        exp = sum((i + 1) * int(ch) for i, ch in enumerate(reversed(pay))) % 10
        if int(cd) != exp:
            errors.append("INVALID_CAS_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CAS_CHECK"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"{g1}-{g2}-{exp}", "check_digit": exp, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-cas-rn-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 10. European EC Chemical Number (EINECS/ELINCS/NLP) ---
def _render_ec_chem(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "EC_CHEMICAL":
        return {"task_id": "std-ec-number-einecs-check", "status": "needs_more_data", "records": [], "errors": ["NO_EC_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = re.fullmatch(r"([2-9][0-9]{2})-([0-9]{3})-([0-9])", raw, re.ASCII)
        if not m:
            errors.append("INVALID_EC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_EC_FORMAT"})
            continue
        g1, g2, cd = m.groups()
        d6 = g1 + g2
        rem = sum((i + 1) * int(d6[i]) for i in range(6)) % 11
        if rem == 10 or int(cd) != rem:
            errors.append("INVALID_EC_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_EC_CHECK"})
            continue
        p = int(g1)
        inv = "EINECS" if 200 <= p <= 399 else ("ELINCS" if 400 <= p <= 499 else ("NLP" if 500 <= p <= 599 else "ECHA_LIST"))
        recs.append({"raw": raw, "valid": True, "canonical": f"{g1}-{g2}-{rem}", "inventory": inv, "check_digit": rem, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-ec-number-einecs-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 11. BS 7666 UK Postcode ---
_UK_PC_RE = re.compile(
    r"^(GIR)\s*(0AA)$|^((?:[A-PR-UWYZ][0-9][0-9]?|[A-PR-UWYZ][A-HK-Y][0-9][0-9]?|[A-PR-UWYZ][0-9][A-HJKPSTUW]|[A-PR-UWYZ][A-HK-Y][0-9][ABEHMNPRVWXY]))\s*([0-9][ABD-HJLNP-UW-Z]{2})$",
    re.ASCII,
)


def _render_uk_pc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "UK_POSTCODE":
        return {"task_id": "std-uk-postcode-bs7666-parse", "status": "needs_more_data", "records": [], "errors": ["NO_UK_POSTCODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        m = _UK_PC_RE.fullmatch(up)
        if not m:
            errors.append("INVALID_UK_POSTCODE")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UK_POSTCODE"})
            continue
        outw = m.group(1) or m.group(3)
        inw = m.group(2) or m.group(4)
        assert outw is not None and inw is not None
        recs.append({"raw": raw, "valid": True, "canonical": f"{outw} {inw}", "outward": outw, "inward": inw, "is_gir": outw == "GIR", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-uk-postcode-bs7666-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 12. Canada Post FSA/LDU ---
_CA_PC_RE = re.compile(r"^([A-CEGHJ-NPR-TVXY][0-9][A-CEGHJ-NPR-TV-Z])[\s-]?([0-9][A-CEGHJ-NPR-TV-Z][0-9])$", re.ASCII)


def _render_ca_pc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "CA_POSTAL":
        return {"task_id": "std-ca-postal-fsa-ldu-check", "status": "needs_more_data", "records": [], "errors": ["NO_CA_POSTALS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        up = raw.upper() if raw.isascii() else ""
        m = _CA_PC_RE.fullmatch(up)
        if not m:
            errors.append("INVALID_CA_POSTAL")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CA_POSTAL"})
            continue
        fsa, ldu = m.groups()
        recs.append({"raw": raw, "valid": True, "canonical": f"{fsa} {ldu}", "fsa": fsa, "ldu": ldu, "province": _CA_PROVINCE[fsa[0]], "is_rural": fsa[1] == "0", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-ca-postal-fsa-ldu-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 13. SWIFT gpi ISO 20022 UETR (strict lowercase RFC 4122 v4 variant-1) ---
_UETR_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.ASCII)


def _render_uetr(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SWIFT_UETR":
        return {"task_id": "std-iso20022-uetr-uuid4-check", "status": "needs_more_data", "records": [], "errors": ["NO_UETR_VALUES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if not _UETR_RE.fullmatch(raw):
            errors.append("INVALID_UETR_UUID4")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UETR_UUID4"})
            continue
        recs.append({"raw": raw, "valid": True, "uetr": raw, "version": 4, "variant": "rfc4122", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-iso20022-uetr-uuid4-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 14. Mexican 18-digit CLABE ---
def _render_clabe(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "MX_CLABE":
        return {"task_id": "std-clabe-mexican-bank-check", "status": "needs_more_data", "records": [], "errors": ["NO_CLABE_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if len(raw) != 18 or not _AD.fullmatch(raw):
            errors.append("INVALID_CLABE_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CLABE_FORMAT"})
            continue
        tot = sum((int(raw[i]) * (3, 7, 1)[i % 3]) % 10 for i in range(17)) % 10
        exp = (10 - tot) % 10
        if int(raw[17]) != exp:
            errors.append("INVALID_CLABE_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CLABE_CHECK"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": raw, "bank_code": raw[:3], "plaza_code": raw[3:6], "account": raw[6:17], "check_digit": exp, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-clabe-mexican-bank-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


# --- 15. PCI-DSS Track-1 / Track-2 / CVV / PAN redactor ---
_T1_RE = re.compile(r"%B[0-9]{13,19}\^[^^\r\n?]*\^[0-9]{4}[^?\s\r\n]*\?", re.ASCII)
_T2_RE = re.compile(r";[0-9]{13,19}=[0-9]{4}[^?\s\r\n]*\?", re.ASCII)
_UNTERM_T_RE = re.compile(
    r"(?:%B[0-9]{13,19}\^[^^\r\n?]*\^[^\s\r\n?]*|%B[0-9]{13,19}\^[^\s\r\n?]*|;[0-9]{13,19}=[^\s\r\n?]*)",
    re.ASCII,
)
_CVV_KEY_RE = re.compile(r"(?<![A-Za-z0-9])(cvv2?|cvc2?|cid|security[ _-]?code)(?![A-Za-z0-9])", re.IGNORECASE | re.ASCII)
_CVV_RE = re.compile(
    r"""(?<![A-Za-z0-9])(cvv2?|cvc2?|cid|security[ _-]?code)(["']?(?:\s*[:=]\s*|\s+)(?:["'][ \t]*)?)([0-9]{3,4})(?![0-9])""",
    re.IGNORECASE | re.ASCII,
)
_CVV_VAL_STR_RE = re.compile(r"^\s*[0-9]{3,4}\s*$", re.ASCII)
_DIGIT_RUN = re.compile(r"[0-9]+")
_CARD_GAP = re.compile(r"[\s-]+")
_RFC4180_CSV_RE = re.compile(r'^(?:"(?:[^"]|"")*"|[^",]*)(?:,(?:"(?:[^"]|"")*"|[^",]*))+$')
_MASK_PREFIX = "****-****-****-"
_MAX_JSON_DEPTH = 64


class _AmbiguousJsonError(ValueError):
    pass


def _has_surrogate(s: str) -> bool:
    return any(0xD800 <= ord(c) <= 0xDFFF for c in s)


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise _AmbiguousJsonError("DUPLICATE_KEY")
        if _has_surrogate(k):
            raise _AmbiguousJsonError("UNPAIRED_SURROGATE")
        out[k] = v
    return out


def _strict_pci_json_loads(text: str) -> tuple[str, Any]:
    """Return ('ok', obj), ('not_json', None), or ('ambiguous', None)."""
    st = text.lstrip()
    if not st or st[0] not in ("{", "["):
        return "not_json", None

    def _bad_const(c: str) -> Any:
        raise _AmbiguousJsonError(f"NONFINITE:{c}")

    def _finite_float(s: str) -> float:
        v = float(s)
        if not math.isfinite(v):
            raise _AmbiguousJsonError("NONFINITE_FLOAT")
        return v

    # Iterative nesting depth pre-check before json.loads so deep inputs never crash
    depth = 0
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch in "{[":
                depth += 1
                if depth > _MAX_JSON_DEPTH:
                    return "ambiguous", None
            elif ch in "}]":
                depth -= 1

    try:
        obj = json.loads(text, object_pairs_hook=_no_dup_pairs, parse_constant=_bad_const, parse_float=_finite_float)
    except (_AmbiguousJsonError, RecursionError):
        return "ambiguous", None
    except ValueError:
        return "not_json", None

    # Validate no unpaired surrogates anywhere in decoded values
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str):
            if _has_surrogate(cur):
                return "ambiguous", None
        elif isinstance(cur, dict):
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
    return "ok", obj


def _hide_code(m: re.Match[str]) -> str:
    sep = m[2]
    token = "[REDACTED_CVV]"
    if sep.startswith('"') and sep.rstrip().endswith(":"):
        token = '"' + token + '"'
    return m[1] + sep + token


def _hide_cards(line: str) -> tuple[str, int]:
    # Scan raw input digit runs without skipping ****-****-****- prefixes;
    # structured JSON/CSV/plain paths only pass each leaf through once.
    runs = list(_DIGIT_RUN.finditer(line))
    spans: list[tuple[int, int, str]] = []
    for i, first in enumerate(runs):
        start = end = first.start()
        digits = ""
        for j in range(i, min(i + 19, len(runs))):
            group = runs[j]
            if j > i and not _CARD_GAP.fullmatch(line[end:group.start()]):
                break
            if len(digits) + len(group[0]) > 19:
                break
            digits += group[0]
            end = group.end()
            if len(digits) >= 13 and digits.isdigit() and _luhn_ok(digits):
                if spans and start < spans[-1][1]:
                    if end > spans[-1][1]:
                        spans[-1] = (spans[-1][0], end, digits[-4:])
                else:
                    spans.append((start, end, digits[-4:]))
    chunks, pos = [], 0
    for start, end, last in spans:
        chunks.extend((line[pos:start], _MASK_PREFIX + last))
        pos = end
    return "".join(chunks) + line[pos:], len(spans)


def _is_cvv_val(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return 100 <= v <= 9999
    if isinstance(v, str):
        return _CVV_VAL_STR_RE.fullmatch(v) is not None
    return False


def _redact_plain(text: str, counts: dict[str, int], errors: list[str]) -> str:
    s, n1 = _T1_RE.subn("[REDACTED_TRACK1]", text)
    counts["track1"] += n1
    s, n2 = _T2_RE.subn("[REDACTED_TRACK2]", s)
    counts["track2"] += n2
    s, nu = _UNTERM_T_RE.subn("[REDACTED_UNTERMINATED_TRACK]", s)
    if nu:
        errors.append("UNTERMINATED_TRACK_SENTINEL")
    s, n3 = _CVV_RE.subn(_hide_code, s)
    counts["cvv"] += n3
    s, n4 = _hide_cards(s)
    counts["pan"] += n4
    return s


def _find_embedded_json(text: str) -> tuple[str, str, Any]:
    """Check if text is pure JSON or prefix + JSON (after '=' / ':' / whitespace).
    Returns ('ok', prefix, obj), ('ambiguous', '', None), or ('none', '', None).
    """
    st, obj = _strict_pci_json_loads(text)
    if st == "ok":
        return "ok", "", obj
    if st == "ambiguous":
        return "ambiguous", "", None
    # Scan candidate '{' or '[' positions preceded by '=' or ':' or whitespace
    for idx, ch in enumerate(text):
        if ch not in "{[" or idx == 0:
            continue
        prev = text[idx - 1]
        if prev not in "=: \t":
            continue
        sub = text[idx:]
        st2, obj2 = _strict_pci_json_loads(sub)
        if st2 == "ok":
            return "ok", text[:idx], obj2
        if st2 == "ambiguous":
            return "ambiguous", "", None
    return "none", "", None


def _redact_json_obj(
    obj: Any,
    counts: dict[str, int],
    errors: list[str],
    *,
    in_cvv_key: bool = False,
    depth: int = 0,
) -> tuple[Any, bool]:
    if depth > _MAX_JSON_DEPTH:
        raise _AmbiguousJsonError("NESTING_LIMIT")
    if isinstance(obj, dict):
        changed = False
        out: dict[str, Any] = {}
        for k, v in obj.items():
            # Preserve integer telemetry counters and millisecond durations.
            metric = type(v) is int and k.lower().endswith(("_count", "_ms"))
            is_cvv = not metric and _CVV_KEY_RE.search(k) is not None
            red_k = _redact_plain(k, counts, errors)
            if red_k in out:
                raise _AmbiguousJsonError("REDACTED_KEY_COLLISION")
            if red_k != k:
                changed = True
            if is_cvv and _is_cvv_val(v):
                out[red_k] = "[REDACTED_CVV]"
                counts["cvv"] += 1
                changed = True
            else:
                nv, ch = _redact_json_obj(v, counts, errors, in_cvv_key=is_cvv, depth=depth + 1)
                out[red_k] = nv
                changed = changed or ch
        return out, changed
    if isinstance(obj, list):
        changed = False
        out_l: list[Any] = []
        for item in obj:
            if in_cvv_key and _is_cvv_val(item):
                out_l.append("[REDACTED_CVV]")
                counts["cvv"] += 1
                changed = True
            else:
                ni, ch = _redact_json_obj(item, counts, errors, in_cvv_key=in_cvv_key, depth=depth + 1)
                out_l.append(ni)
                changed = changed or ch
        return out_l, changed
    if isinstance(obj, int) and not isinstance(obj, bool):
        if obj >= 0:
            ds = str(obj)
            if 13 <= len(ds) <= 19 and _luhn_ok(ds):
                counts["pan"] += 1
                return _MASK_PREFIX + ds[-4:], True
        return obj, False
    if isinstance(obj, str):
        kind, pref, inner = _find_embedded_json(obj)
        if kind == "ambiguous":
            raise _AmbiguousJsonError("AMBIGUOUS_NESTED_JSON")
        if kind == "ok":
            red_pref = _redact_plain(pref, counts, errors) if pref else ""
            red_inner, ch = _redact_json_obj(inner, counts, errors, depth=depth + 1)
            if ch or red_pref != pref:
                return red_pref + json.dumps(red_inner, ensure_ascii=False, allow_nan=False), True
            return obj, False
        red_s = _redact_plain(obj, counts, errors)
        return red_s, (red_s != obj)
    return obj, False


def _redact_line(ln: str, counts: dict[str, int], errors: list[str]) -> str:
    if _has_surrogate(ln):
        raise _AmbiguousJsonError("UNPAIRED_SURROGATE")
    # 1. Pure JSON or prefixed JSON log line (e.g. tx1={...} or info=KEEP event={...})
    kind, pref, parsed = _find_embedded_json(ln)
    if kind == "ambiguous":
        raise _AmbiguousJsonError("AMBIGUOUS_JSON")
    if kind == "ok":
        red_pref = _redact_plain(pref, counts, errors) if pref else ""
        red_obj, ch = _redact_json_obj(parsed, counts, errors)
        if ch or red_pref != pref:
            return red_pref + (json.dumps(red_obj, ensure_ascii=False, allow_nan=False) if ch else ln[len(pref):])
        return ln
    # 2. Strict RFC 4180 CSV row with quoted cells
    if '"' in ln and "," in ln and _RFC4180_CSV_RE.fullmatch(ln):
        try:
            cells = next(csv.reader([ln], strict=True))
        except (csv.Error, StopIteration):
            cells = []
        if len(cells) >= 2:
            all_quoted = ln.startswith('"') and ln.endswith('"') and '","' in ln
            new_cells: list[str] = []
            changed = False
            for cell in cells:
                ckind, cpref, c_obj = _find_embedded_json(cell)
                if ckind == "ambiguous":
                    raise _AmbiguousJsonError("AMBIGUOUS_CSV_JSON")
                if ckind == "ok":
                    rp = _redact_plain(cpref, counts, errors) if cpref else ""
                    rc, ch = _redact_json_obj(c_obj, counts, errors)
                    if ch or rp != cpref:
                        new_cells.append(rp + (json.dumps(rc, ensure_ascii=False, allow_nan=False) if ch else cell[len(cpref):]))
                        changed = True
                    else:
                        new_cells.append(cell)
                else:
                    rc_s = _redact_plain(cell, counts, errors)
                    new_cells.append(rc_s)
                    if rc_s != cell:
                        changed = True
            if changed:
                buf = io.StringIO()
                csv.writer(buf, quoting=(csv.QUOTE_ALL if all_quoted else csv.QUOTE_MINIMAL), lineterminator="").writerow(new_cells)
                return buf.getvalue()
            return ln
    # 3. Plain text / key-value log line
    return _redact_plain(ln, counts, errors)


def _render_pci_redact(doc: str) -> dict[str, Any]:
    raw_lines = doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    raw_lines = [ln for ln in raw_lines if ln.strip() and not ln.lstrip().startswith("#")]
    if not raw_lines or raw_lines[0].strip() != "PCI_REDACT":
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["MISSING_PCI_HEADER"]}
    body = raw_lines[1:]
    if not body:
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["NO_PCI_LINES"]}
    counts = {"track1": 0, "track2": 0, "cvv": 0, "pan": 0}
    errors: list[str] = []
    try:
        out_lines = [_redact_line(ln, counts, errors) for ln in body]
    except (_AmbiguousJsonError, RecursionError):
        return {
            "task_id": "std-card-cvv-track-redact",
            "status": "invalid",
            "redacted_lines": [],
            "counts": {"track1": 0, "track2": 0, "cvv": 0, "pan": 0},
            "findings_total": 0,
            "errors": ["AMBIGUOUS_OR_UNSAFE_JSON"],
        }
    total = sum(counts.values())
    errs = sorted(set(errors))
    return {"task_id": "std-card-cvv-track-redact", "status": "invalid" if errs else "valid", "redacted_lines": out_lines, "counts": counts, "findings_total": total, "errors": errs}


# --- 16. IUPAC InChI & InChIKey validator ---
_INCHI_ORDER = ("c", "h", "q", "p", "b", "t", "m", "s", "i", "f", "r")
_INCHI_RANK = {k: i for i, k in enumerate(_INCHI_ORDER)}
_INCHI_SUB_ORDER = {
    "i": {k: i for i, k in enumerate(("h", "b", "t", "m", "s"))},
    "f": {k: i for i, k in enumerate(("h", "q", "b", "t", "m", "s", "i"))},
}
_INCHIKEY_RE = re.compile(r"^([A-Z]{14})-([A-Z]{8})([SN])([A-Z])-([A-Z])$", re.ASCII)


def _render_inchi(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "INCHI_CHECK":
        return {"task_id": "std-inchi-inchikey-validate", "status": "needs_more_data", "records": [], "errors": ["NO_INCHI_RECORDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if raw.startswith("InChI="):
            m = re.fullmatch(r"InChI=1(S?)/(.+)", raw, re.ASCII)
            if not m:
                errors.append("INVALID_INCHI_SYNTAX")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_INCHI_SYNTAX"})
                continue
            is_std = m.group(1) == "S"
            parts = m.group(2).split("/")
            formula = parts[0]
            if not re.fullmatch(r"[A-Za-z0-9.]+", formula, re.ASCII) or not re.search(r"[A-Z]", formula, re.ASCII):
                errors.append("INVALID_INCHI_FORMULA")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_INCHI_FORMULA"})
                continue
            last_rank = -1
            section: str | None = None
            sub_rank = -1
            layers: list[str] = []
            bad_layer: str | None = None
            for seg in parts[1:]:
                if not seg or seg[0] not in _INCHI_RANK or any(ord(c) <= 0x20 or ord(c) > 0x7E for c in seg):
                    bad_layer = "INVALID_INCHI_LAYER"
                    break
                ch = seg[0]
                if len(seg) < 2 and ch != "f":
                    bad_layer = "INVALID_INCHI_LAYER"
                    break
                if is_std and ch in ("f", "r"):
                    bad_layer = "NONSTANDARD_LAYER_IN_1S"
                    break
                if section is not None and ch in _INCHI_SUB_ORDER[section]:
                    sr = _INCHI_SUB_ORDER[section][ch]
                    if sr <= sub_rank:
                        bad_layer = "INCHI_LAYER_OUT_OF_ORDER"
                        break
                    sub_rank = sr
                    if ch == "i":
                        section = "i"
                        sub_rank = -1
                else:
                    rk = _INCHI_RANK[ch]
                    if rk <= last_rank:
                        bad_layer = "INCHI_LAYER_OUT_OF_ORDER"
                        break
                    last_rank = rk
                    if ch in ("i", "f"):
                        section = ch
                        sub_rank = -1
                    else:
                        section = None
                        sub_rank = -1
                layers.append(ch)
            if bad_layer is not None:
                errors.append(bad_layer)
                recs.append({"raw": raw, "valid": False, "error": bad_layer})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "INCHI", "is_standard": is_std, "formula": formula, "layers": layers, "error": None})
        else:
            mk = _INCHIKEY_RE.fullmatch(raw)
            if not mk:
                errors.append("INVALID_INCHIKEY_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_INCHIKEY_FORMAT"})
                continue
            conn, stereo, std_flag, ver, prot = mk.groups()
            recs.append({"raw": raw, "valid": True, "kind": "INCHIKEY", "connectivity": conn, "stereo_block": stereo, "is_standard": std_flag == "S", "version": ver, "protonation": prot, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-inchi-inchikey-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


DISPATCH = {
    "std-us-itin-atin-tin-classify": _render_us_tin,
    "std-uk-utr-nino-iban-check": _render_uk_tax,
    "std-in-gstin-pan-ifsc-check": _render_in_tax,
    "std-br-cpf-cnpj-check-digit": _render_br_tax,
    "std-iso7064-mod97-10-calc": _render_iso7064,
    "std-verhoeff-damm-check-digit": _render_verhoeff_damm,
    "std-bic-iso6346-container": _render_iso6346,
    "std-uic-rail-wagon-check": _render_uic,
    "std-cas-rn-check-digit": _render_cas,
    "std-ec-number-einecs-check": _render_ec_chem,
    "std-uk-postcode-bs7666-parse": _render_uk_pc,
    "std-ca-postal-fsa-ldu-check": _render_ca_pc,
    "std-iso20022-uetr-uuid4-check": _render_uetr,
    "std-clabe-mexican-bank-check": _render_clabe,
    "std-card-cvv-track-redact": _render_pci_redact,
    "std-inchi-inchikey-validate": _render_inchi,
}


def render(raw: str) -> str:
    task_id, doc = _parse_envelope(raw)
    result = DISPATCH[task_id](doc)
    return json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_bytes().decode("utf-8")
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except EnvelopeError as exc:
        sys.stdout.write(str(exc) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
