#!/usr/bin/env python3
"""Independent two-layer checker for the 16-standard tax/check-system/logistics/chemical/postal/payment/PCI/InChI suite.

Layer 1 (runtime) reads ONLY case["input"] and the rendered JSON output, independently
recomputes the exact domain result, and emits static rule-only FIX lines on failure.
Layer 2 (grade) runs Layer 1 and verifies canonical JSON equality against case["expected"].
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_AD = re.compile(r"^[0-9]+$", re.ASCII)
_M36A = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_M36V = {c: i for i, c in enumerate(_M36A)}
_EIN_BAD = frozenset((0, 7, 8, 9, 17, 18, 19, 28, 29, 49, 69, 70, 78, 79, 89, 96, 97))
_UTRW = (6, 7, 8, 9, 10, 5, 4, 3, 2)
_UTRL = "21987654321"
_NINOB = frozenset(("BG", "GB", "KN", "NK", "NT", "TN", "ZZ"))
_PANE = {"A": "association_of_persons", "B": "body_of_individuals", "C": "company", "F": "firm", "G": "government", "H": "huf", "J": "artificial_juridical_person", "L": "local_authority", "P": "individual", "T": "trust"}
_INST = frozenset({f"{i:02d}" for i in range(1, 39)} | {"97", "99"})
_VD = ((0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 2, 3, 4, 0, 6, 7, 8, 9, 5), (2, 3, 4, 0, 1, 7, 8, 9, 5, 6), (3, 4, 0, 1, 2, 8, 9, 5, 6, 7), (4, 0, 1, 2, 3, 9, 5, 6, 7, 8), (5, 9, 8, 7, 6, 0, 4, 3, 2, 1), (6, 5, 9, 8, 7, 1, 0, 4, 3, 2), (7, 6, 5, 9, 8, 2, 1, 0, 4, 3), (8, 7, 6, 5, 9, 3, 2, 1, 0, 4), (9, 8, 7, 6, 5, 4, 3, 2, 1, 0))
_VP = ((0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 5, 7, 6, 2, 8, 3, 0, 9, 4), (5, 8, 0, 3, 7, 9, 6, 1, 4, 2), (8, 9, 1, 6, 0, 4, 3, 5, 2, 7), (9, 4, 5, 3, 1, 2, 6, 8, 7, 0), (4, 2, 8, 6, 5, 7, 3, 9, 0, 1), (2, 7, 9, 3, 8, 0, 6, 4, 1, 5), (7, 0, 4, 6, 9, 1, 3, 2, 5, 8))
_VI = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)
_DT = ((0, 3, 1, 7, 5, 9, 8, 6, 4, 2), (7, 0, 9, 2, 1, 5, 4, 8, 6, 3), (4, 2, 0, 6, 8, 7, 1, 3, 5, 9), (1, 7, 5, 0, 9, 8, 3, 4, 2, 6), (6, 1, 2, 3, 0, 4, 5, 9, 7, 8), (3, 6, 7, 4, 2, 0, 9, 5, 8, 1), (5, 8, 6, 9, 7, 2, 0, 1, 3, 4), (8, 9, 4, 5, 3, 6, 2, 0, 1, 7), (9, 4, 3, 8, 6, 1, 7, 2, 0, 5), (2, 5, 8, 1, 4, 3, 6, 7, 9, 0))
_I6346 = {c: v for c, v in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [x for x in range(10, 39) if x % 11 != 0])}
_CAP = {"A": "NL", "B": "NS", "C": "PE", "E": "NB", "G": "QC", "H": "QC", "J": "QC", "K": "ON", "L": "ON", "M": "ON", "N": "ON", "P": "ON", "R": "MB", "S": "SK", "T": "AB", "V": "BC", "X": "NT_NU", "Y": "YT"}
_UKPC = re.compile(r"^(GIR)\s*(0AA)$|^((?:[A-PR-UWYZ][0-9][0-9]?|[A-PR-UWYZ][A-HK-Y][0-9][0-9]?|[A-PR-UWYZ][0-9][A-HJKPSTUW]|[A-PR-UWYZ][A-HK-Y][0-9][ABEHMNPRVWXY]))\s*([0-9][ABD-HJLNP-UW-Z]{2})$", re.ASCII)
_CAPC = re.compile(r"^([A-CEGHJ-NPR-TVXY][0-9][A-CEGHJ-NPR-TV-Z])[\s-]?([0-9][A-CEGHJ-NPR-TV-Z][0-9])$", re.ASCII)
_UETR = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.ASCII)
_T1 = re.compile(r"%B[0-9]{13,19}\^[^^\r\n]*\^[0-9]{4}[^?\r\n]*\?", re.ASCII)
_T2 = re.compile(r";[0-9]{13,19}=[0-9]{4}[^?\r\n]*\?", re.ASCII)
_UT = re.compile(r"(?:%B[0-9]{13,19}\^[^?\r\n]*|;[0-9]{13,19}=[^?\r\n]*)$", re.ASCII)
_CVV = re.compile(
    r"""\b(cvv2?|cvc2?|cid|security[ _-]?code)(["']?(?:\s*[:=]\s*|\s+)["']?)([0-9]{3,4})(?![0-9])""",
    re.IGNORECASE | re.ASCII,
)
_DIGIT_RUN = re.compile(r"[0-9]+")
_CARD_GAP = re.compile(r"[\s-]+")
_IRK = {k: i for i, k in enumerate(("c", "h", "q", "p", "b", "t", "m", "s", "i", "f", "r"))}
_IKY = re.compile(r"^([A-Z]{14})-([A-Z]{8})([SN])([A-Z])-([A-Z])$", re.ASCII)


def _sloads(raw: str) -> Any:
    def _deny(tok: str) -> Any:
        raise ValueError(tok)

    def _nd(ps: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in ps:
            if k in d:
                raise ValueError(k)
            d[k] = v
        return d

    return json.loads(raw, parse_constant=_deny, object_pairs_hook=_nd)


def _cjson(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _luhn(s: str) -> bool:
    t = 0
    for i, c in enumerate(reversed(s)):
        d = int(c)
        if i % 2 == 1:
            d = d * 2 - (9 if d * 2 > 9 else 0)
        t += d
    return t % 10 == 0


def _detect(raw: str) -> str | None:
    for ln in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if ln.strip():
            return {
                "US_TIN_CLASS": "std-us-itin-atin-tin-classify",
                "UK_TAX_IDS": "std-uk-utr-nino-iban-check",
                "IN_TAX_IDS": "std-in-gstin-pan-ifsc-check",
                "BR_CPF_CNPJ": "std-br-cpf-cnpj-check-digit",
                "ISO7064_CALC": "std-iso7064-mod97-10-calc",
                "VERHOEFF_DAMM": "std-verhoeff-damm-check-digit",
                "ISO6346_BOX": "std-bic-iso6346-container",
                "UIC_WAGON": "std-uic-rail-wagon-check",
                "CAS_RN": "std-cas-rn-check-digit",
                "EC_CHEMICAL": "std-ec-number-einecs-check",
                "UK_POSTCODE": "std-uk-postcode-bs7666-parse",
                "CA_POSTAL": "std-ca-postal-fsa-ldu-check",
                "SWIFT_UETR": "std-iso20022-uetr-uuid4-check",
                "MX_CLABE": "std-clabe-mexican-bank-check",
                "PCI_REDACT": "std-card-cvv-track-redact",
                "INCHI_CHECK": "std-inchi-inchikey-validate",
            }.get(ln.strip())
    return None


def _rc_ustin(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "US_TIN_CLASS":
        return {"task_id": "std-us-itin-atin-tin-classify", "status": "needs_more_data", "records": [], "errors": ["NO_TIN_VALUES"]}
    recs, errors = [], []
    for i, raw in enumerate(lines[1:]):
        me = re.fullmatch(r"([0-9]{2})-([0-9]{7})", raw, re.ASCII)
        ms = re.fullmatch(r"([0-9]{3})-([0-9]{2})-([0-9]{4})", raw, re.ASCII)
        if me:
            mk = f"XX-XXX{me.group(2)[-4:]}"
            if int(me.group(1)) in _EIN_BAD:
                errors.append("INVALID_TIN_PATTERN")
                recs.append({"index": i, "valid": False, "classification": None, "masked": mk, "error": "INVALID_TIN_PATTERN"})
            else:
                recs.append({"index": i, "valid": True, "classification": "EIN", "masked": mk, "error": None})
        elif ms:
            a, g, s = int(ms.group(1)), int(ms.group(2)), int(ms.group(3))
            mk = f"XXX-XX-{ms.group(3)}"
            if a >= 900:
                if g == 93:
                    recs.append({"index": i, "valid": True, "classification": "ATIN", "masked": mk, "error": None})
                elif (50 <= g <= 65) or (70 <= g <= 88) or (90 <= g <= 92) or (94 <= g <= 99):
                    recs.append({"index": i, "valid": True, "classification": "ITIN", "masked": mk, "error": None})
                else:
                    errors.append("INVALID_TIN_PATTERN")
                    recs.append({"index": i, "valid": False, "classification": None, "masked": mk, "error": "INVALID_TIN_PATTERN"})
            elif a in (0, 666) or g == 0 or s == 0:
                errors.append("INVALID_TIN_PATTERN")
                recs.append({"index": i, "valid": False, "classification": None, "masked": mk, "error": "INVALID_TIN_PATTERN"})
            else:
                recs.append({"index": i, "valid": True, "classification": "SSN", "masked": mk, "error": None})
        else:
            errors.append("INVALID_TIN_FORMAT")
            recs.append({"index": i, "valid": False, "classification": None, "masked": "REDACTED", "error": "INVALID_TIN_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-us-itin-atin-tin-classify", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_uktax(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "UK_TAX_IDS":
        return {"task_id": "std-uk-utr-nino-iban-check", "status": "needs_more_data", "records": [], "errors": ["NO_UK_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        mu = re.fullmatch(r"([0-9]{5})\s?([0-9]{5})", u, re.ASCII)
        ms = re.fullmatch(r"([0-9]{2})([ -]?)([0-9]{2})\2([0-9]{2})", u, re.ASCII)
        mn = re.fullmatch(r"([A-Z]{2})\s?([0-9]{2})\s?([0-9]{2})\s?([0-9]{2})\s?([A-Z])", u, re.ASCII)
        if mu:
            d = mu.group(1) + mu.group(2)
            ex = _UTRL[sum(int(d[i + 1]) * _UTRW[i] for i in range(9)) % 11]
            if d[0] != ex:
                errors.append("INVALID_UTR_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UTR_CHECK"})
            else:
                recs.append({"raw": raw, "valid": True, "kind": "UTR", "canonical": d, "check_digit": int(ex), "error": None})
        elif ms:
            d = ms.group(1) + ms.group(3) + ms.group(4)
            recs.append({"raw": raw, "valid": True, "kind": "SORT_CODE", "canonical": f"{d[:2]}-{d[2:4]}-{d[4:]}", "digits": d, "error": None})
        elif mn:
            pr, g1, g2, g3, sf = mn.groups()
            if pr[0] in "DFIQUV" or pr[1] in "DFIOQUV" or pr in _NINOB or sf not in "ABCD":
                errors.append("INVALID_NINO_RULES")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_NINO_RULES"})
            else:
                recs.append({"raw": raw, "valid": True, "kind": "NINO", "canonical": f"{pr} {g1} {g2} {g3} {sf}", "prefix": pr, "suffix": sf, "error": None})
        else:
            errors.append("INVALID_UK_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UK_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-uk-utr-nino-iban-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_intax(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IN_TAX_IDS":
        return {"task_id": "std-in-gstin-pan-ifsc-check", "status": "needs_more_data", "records": [], "errors": ["NO_IN_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        if len(u) == 15:
            m = re.fullmatch(r"([0-9]{2})([A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z])([1-9A-Z])Z([0-9A-Z])", u, re.ASCII)
            if not m or m.group(1) not in _INST:
                errors.append("INVALID_GSTIN_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_GSTIN_FORMAT"})
                continue
            tot = sum(((_M36V[c] * (1 if i % 2 == 0 else 2)) // 36) + ((_M36V[c] * (1 if i % 2 == 0 else 2)) % 36) for i, c in enumerate(u[:14]))
            ec = _M36A[(36 - (tot % 36)) % 36]
            if u[14] != ec:
                errors.append("INVALID_GSTIN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_GSTIN_CHECK"})
                continue
            pn = m.group(2)
            recs.append({"raw": raw, "valid": True, "kind": "GSTIN", "canonical": u, "state_code": m.group(1), "pan": pn, "entity_type": _PANE[pn[3]], "check_char": ec, "error": None})
        elif len(u) == 10:
            if not re.fullmatch(r"[A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z]", u, re.ASCII):
                errors.append("INVALID_PAN_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_PAN_FORMAT"})
            else:
                recs.append({"raw": raw, "valid": True, "kind": "PAN", "canonical": u, "entity_type": _PANE[u[3]], "error": None})
        elif len(u) == 11:
            if not re.fullmatch(r"([A-Z]{4})0([A-Z0-9]{6})", u, re.ASCII):
                errors.append("INVALID_IFSC_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_IFSC_FORMAT"})
            else:
                recs.append({"raw": raw, "valid": True, "kind": "IFSC", "canonical": u, "bank_code": u[:4], "branch_code": u[5:], "error": None})
        else:
            errors.append("INVALID_IN_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_IN_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-in-gstin-pan-ifsc-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_brtax(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "BR_CPF_CNPJ":
        return {"task_id": "std-br-cpf-cnpj-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_BR_IDS"]}
    w1, w2 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2), (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    recs, errors = [], []
    for raw in lines[1:]:
        mf = re.fullmatch(r"([0-9]{3})\.([0-9]{3})\.([0-9]{3})-([0-9]{2})", raw, re.ASCII) or re.fullmatch(r"([0-9]{11})", raw, re.ASCII)
        mj = re.fullmatch(r"([0-9]{2})\.([0-9]{3})\.([0-9]{3})/([0-9]{4})-([0-9]{2})", raw, re.ASCII) or re.fullmatch(r"([0-9]{14})", raw, re.ASCII)
        if mf:
            d = "".join(mf.groups())
            if len(set(d)) == 1:
                errors.append("REPEATED_DIGITS_REJECTED")
                recs.append({"raw": raw, "valid": False, "error": "REPEATED_DIGITS_REJECTED"})
                continue
            r1 = (sum(int(d[i]) * (10 - i) for i in range(9)) * 10) % 11
            r2 = (sum(int(d[i]) * (11 - i) for i in range(10)) * 10) % 11
            if int(d[9]) != (0 if r1 == 10 else r1) or int(d[10]) != (0 if r2 == 10 else r2):
                errors.append("INVALID_CPF_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CPF_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "CPF", "canonical": f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}", "digits": d, "error": None})
        elif mj:
            d = "".join(mj.groups())
            if len(set(d)) == 1:
                errors.append("REPEATED_DIGITS_REJECTED")
                recs.append({"raw": raw, "valid": False, "error": "REPEATED_DIGITS_REJECTED"})
                continue
            r1, r2 = sum(int(d[i]) * w1[i] for i in range(12)) % 11, sum(int(d[i]) * w2[i] for i in range(13)) % 11
            if int(d[12]) != (0 if r1 < 2 else 11 - r1) or int(d[13]) != (0 if r2 < 2 else 11 - r2):
                errors.append("INVALID_CNPJ_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CNPJ_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "CNPJ", "canonical": f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}", "digits": d, "error": None})
        else:
            errors.append("INVALID_BR_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_BR_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-br-cpf-cnpj-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_7064(doc: str) -> dict[str, Any]:
    def _calc(sn: str, pay: str) -> str | None:
        if not pay:
            return None
        if sn == "MOD_11_2":
            if not _AD.fullmatch(pay):
                return None
            s = 0
            for c in pay:
                s = (s + int(c)) * 2
            k = (12 - (s % 11)) % 11
            return "X" if k == 10 else str(k)
        if sn == "MOD_37_2":
            if not re.fullmatch(r"[0-9A-Z]+", pay, re.ASCII):
                return None
            s = 0
            for c in pay:
                s = (s + _M36V[c]) * 2
            k = (38 - (s % 37)) % 37
            return "*" if k == 36 else _M36A[k]
        if sn == "MOD_97_10":
            if not _AD.fullmatch(pay):
                return None
            remainder = 0
            for ch in pay + "00":
                remainder = (10 * remainder + int(ch)) % 97
            return str(98 - remainder).zfill(2)
        if sn == "MOD_11_10":
            if not _AD.fullmatch(pay):
                return None
            p = 10
            for c in pay:
                a = (p + int(c)) % 10
                p = ((10 if a == 0 else a) * 2) % 11
            return str((11 - p) % 10)
        if sn == "MOD_37_36":
            if not re.fullmatch(r"[0-9A-Z]+", pay, re.ASCII):
                return None
            p = 36
            for c in pay:
                a = ((p % 37) + _M36V[c]) % 36
                p = ((36 if a == 0 else a) * 2) % 37
            return _M36A[(37 - p) % 36]
        return None

    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "ISO7064_CALC":
        return {"task_id": "std-iso7064-mod97-10-calc", "status": "needs_more_data", "records": [], "errors": ["MISSING_ISO7064_HEADER"]}
    sn, op, its, errors = None, None, [], []
    for ln in lines[1:]:
        if ln.startswith("SYSTEM:"):
            if sn is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                sn = ln[7:].strip().upper()
        elif ln.startswith("OP:"):
            if op is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                op = ln[3:].strip().upper()
        else:
            its.append(ln)
    if not sn or not op or not its:
        if errors:
            return {"task_id": "std-iso7064-mod97-10-calc", "status": "invalid", "records": [], "errors": sorted(set(errors))}
        return {"task_id": "std-iso7064-mod97-10-calc", "status": "needs_more_data", "records": [], "errors": ["MISSING_SYSTEM_OP_OR_ITEMS"]}
    if sn not in ("MOD_11_2", "MOD_37_2", "MOD_97_10", "MOD_11_10", "MOD_37_36"):
        errors.append("UNSUPPORTED_ISO7064_SYSTEM")
    if op not in ("COMPUTE", "VERIFY"):
        errors.append("UNSUPPORTED_OP")
    if errors:
        return {"task_id": "std-iso7064-mod97-10-calc", "status": "invalid", "records": [], "errors": sorted(set(errors))}
    cl = 2 if sn == "MOD_97_10" else 1
    recs = []
    for raw in its:
        u = raw.upper() if raw.isascii() else ""
        if op == "COMPUTE":
            ck = _calc(sn, u)
            if ck is None:
                errors.append("INVALID_ISO7064_CHARSET")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_CHARSET"})
            else:
                recs.append({"raw": raw, "valid": True, "check": ck, "protected": u + ck, "error": None})
        else:
            if len(u) <= cl:
                errors.append("INVALID_ISO7064_LENGTH")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_LENGTH"})
                continue
            py, gt = u[:-cl], u[-cl:]
            ex = _calc(sn, py)
            if ex is None:
                errors.append("INVALID_ISO7064_CHARSET")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_CHARSET"})
            elif gt != ex:
                errors.append("INVALID_ISO7064_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO7064_CHECK"})
            else:
                recs.append({"raw": raw, "valid": True, "payload": py, "check": gt, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-iso7064-mod97-10-calc", "status": "invalid" if errs else "valid", "system": sn, "op": op, "records": recs, "errors": errs}


def _rc_vd(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "VERHOEFF_DAMM":
        return {"task_id": "std-verhoeff-damm-check-digit", "status": "needs_more_data", "records": [], "errors": ["MISSING_VD_HEADER"]}
    al, op, its, errors = None, None, [], []
    for ln in lines[1:]:
        if ln.startswith("ALGO:"):
            if al is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                al = ln[5:].strip().upper()
        elif ln.startswith("OP:"):
            if op is not None:
                errors.append("DUPLICATE_DIRECTIVE")
            else:
                op = ln[3:].strip().upper()
        else:
            its.append(ln)
    if not al or not op or not its:
        if errors:
            return {"task_id": "std-verhoeff-damm-check-digit", "status": "invalid", "records": [], "errors": sorted(set(errors))}
        return {"task_id": "std-verhoeff-damm-check-digit", "status": "needs_more_data", "records": [], "errors": ["MISSING_ALGO_OP_OR_ITEMS"]}
    if al not in ("VERHOEFF", "DAMM"):
        errors.append("UNSUPPORTED_ALGO")
    if op not in ("COMPUTE", "VERIFY"):
        errors.append("UNSUPPORTED_OP")
    if errors:
        return {"task_id": "std-verhoeff-damm-check-digit", "status": "invalid", "records": [], "errors": sorted(set(errors))}
    recs = []
    for raw in its:
        if not _AD.fullmatch(raw) or (op == "VERIFY" and len(raw) < 2):
            errors.append("INVALID_DECIMAL_INPUT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_DECIMAL_INPUT"})
            continue
        if op == "COMPUTE":
            if al == "VERHOEFF":
                c = 0
                for i, ch in enumerate(reversed(raw)):
                    c = _VD[c][_VP[(i + 1) % 8][int(ch)]]
                cd = _VI[c]
            else:
                cd = 0
                for ch in raw:
                    cd = _DT[cd][int(ch)]
            recs.append({"raw": raw, "valid": True, "check_digit": cd, "protected": raw + str(cd), "error": None})
        else:
            if al == "VERHOEFF":
                c = 0
                for i, ch in enumerate(reversed(raw)):
                    c = _VD[c][_VP[i % 8][int(ch)]]
                ok = c == 0
            else:
                c = 0
                for ch in raw:
                    c = _DT[c][int(ch)]
                ok = c == 0
            if not ok:
                errors.append("INVALID_CHECK_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CHECK_DIGIT"})
            else:
                recs.append({"raw": raw, "valid": True, "payload": raw[:-1], "check_digit": int(raw[-1]), "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-verhoeff-damm-check-digit", "status": "invalid" if errs else "valid", "algo": al, "op": op, "records": recs, "errors": errs}


def _rc_6346(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISO6346_BOX":
        return {"task_id": "std-bic-iso6346-container", "status": "needs_more_data", "records": [], "errors": ["NO_CONTAINER_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = re.fullmatch(r"([A-Z]{3})([UJZ])[\s-]?([0-9]{6})[\s-]?([0-9])", raw.upper() if raw.isascii() else "", re.ASCII)
        if not m:
            errors.append("INVALID_ISO6346_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO6346_FORMAT"})
            continue
        ow, ct, sr, cd = m.groups()
        ex = (sum((_I6346[c] if c.isalpha() else int(c)) * (1 << i) for i, c in enumerate(ow + ct + sr)) % 11) % 10
        if int(cd) != ex:
            errors.append("INVALID_ISO6346_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISO6346_CHECK"})
        else:
            recs.append({"raw": raw, "valid": True, "canonical": f"{ow}{ct}{sr}{ex}", "owner_code": ow, "category": ct, "serial": sr, "check_digit": ex, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-bic-iso6346-container", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_uic(doc: str) -> dict[str, Any]:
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
        rg, cc, vt, sr, cd = m.groups()
        if not _luhn(rg + cc + vt + sr + cd):
            errors.append("INVALID_UIC_LUHN")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UIC_LUHN"})
        else:
            recs.append({"raw": raw, "valid": True, "canonical": f"{rg} {cc} {vt} {sr}-{cd}", "exchange_regime": rg, "country_code": cc, "vehicle_type": vt, "serial": sr, "check_digit": int(cd), "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-uic-rail-wagon-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_cas(doc: str) -> dict[str, Any]:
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
        ex = sum((i + 1) * int(c) for i, c in enumerate(reversed(g1 + g2))) % 10
        if int(cd) != ex:
            errors.append("INVALID_CAS_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CAS_CHECK"})
        else:
            recs.append({"raw": raw, "valid": True, "canonical": f"{g1}-{g2}-{ex}", "check_digit": ex, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-cas-rn-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_ec(doc: str) -> dict[str, Any]:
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
        rm = sum((i + 1) * int((g1 + g2)[i]) for i in range(6)) % 11
        if rm == 10 or int(cd) != rm:
            errors.append("INVALID_EC_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_EC_CHECK"})
            continue
        p = int(g1)
        iv = "EINECS" if 200 <= p <= 399 else ("ELINCS" if 400 <= p <= 499 else ("NLP" if 500 <= p <= 599 else "ECHA_LIST"))
        recs.append({"raw": raw, "valid": True, "canonical": f"{g1}-{g2}-{rm}", "inventory": iv, "check_digit": rm, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-ec-number-einecs-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_ukpc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "UK_POSTCODE":
        return {"task_id": "std-uk-postcode-bs7666-parse", "status": "needs_more_data", "records": [], "errors": ["NO_UK_POSTCODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = _UKPC.fullmatch(raw.upper() if raw.isascii() else "")
        if not m:
            errors.append("INVALID_UK_POSTCODE")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UK_POSTCODE"})
            continue
        ow, iw = m.group(1) or m.group(3), m.group(2) or m.group(4)
        assert ow is not None and iw is not None
        recs.append({"raw": raw, "valid": True, "canonical": f"{ow} {iw}", "outward": ow, "inward": iw, "is_gir": ow == "GIR", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-uk-postcode-bs7666-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_capc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "CA_POSTAL":
        return {"task_id": "std-ca-postal-fsa-ldu-check", "status": "needs_more_data", "records": [], "errors": ["NO_CA_POSTALS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        m = _CAPC.fullmatch(raw.upper() if raw.isascii() else "")
        if not m:
            errors.append("INVALID_CA_POSTAL")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CA_POSTAL"})
            continue
        fs, ld = m.groups()
        recs.append({"raw": raw, "valid": True, "canonical": f"{fs} {ld}", "fsa": fs, "ldu": ld, "province": _CAP[fs[0]], "is_rural": fs[1] == "0", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-ca-postal-fsa-ldu-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_uetr(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SWIFT_UETR":
        return {"task_id": "std-iso20022-uetr-uuid4-check", "status": "needs_more_data", "records": [], "errors": ["NO_UETR_VALUES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if not _UETR.fullmatch(raw):
            errors.append("INVALID_UETR_UUID4")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UETR_UUID4"})
        else:
            recs.append({"raw": raw, "valid": True, "uetr": raw, "version": 4, "variant": "rfc4122", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-iso20022-uetr-uuid4-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_clabe(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "MX_CLABE":
        return {"task_id": "std-clabe-mexican-bank-check", "status": "needs_more_data", "records": [], "errors": ["NO_CLABE_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if len(raw) != 18 or not _AD.fullmatch(raw):
            errors.append("INVALID_CLABE_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CLABE_FORMAT"})
            continue
        ex = (10 - (sum((int(raw[i]) * (3, 7, 1)[i % 3]) % 10 for i in range(17)) % 10)) % 10
        if int(raw[17]) != ex:
            errors.append("INVALID_CLABE_CHECK")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CLABE_CHECK"})
        else:
            recs.append({"raw": raw, "valid": True, "canonical": raw, "bank_code": raw[:3], "plaza_code": raw[3:6], "account": raw[6:17], "check_digit": ex, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-clabe-mexican-bank-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _hide_code(m: re.Match[str]) -> str:
    # Preserve parseable JSON when an unquoted number becomes a string.
    sep = m[2]
    token = "[REDACTED_CVV]"
    if sep.startswith('"') and sep.rstrip().endswith(":"):
        token = '"' + token + '"'
    return m[1] + sep + token


def _hide_cards(line: str) -> tuple[str, int]:
    # A neighboring ID or amount must not consume the start of a card.
    # Check complete digit groups only, then mask the union of overlapping spans.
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
            if len(digits) >= 13 and _luhn(digits):
                if spans and start < spans[-1][1]:
                    if end > spans[-1][1]:
                        spans[-1] = (spans[-1][0], end, digits[-4:])
                else:
                    spans.append((start, end, digits[-4:]))
    chunks, pos = [], 0
    for start, end, last in spans:
        chunks.extend((line[pos:start], "****-****-****-" + last))
        pos = end
    return "".join(chunks) + line[pos:], len(spans)


_JSON_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')
_JSON_NUMBER = re.compile(r"([:\[,]\s*)([0-9]{13,19})(?=\s*[,}\]])")


def _hide_json_cards(line: str) -> tuple[str, int]:
    # Mask decoded string values, including JSON escapes, while keeping other
    # fields byte-identical. Replace a numeric PAN with a quoted string.
    if not line.lstrip().startswith(("{", "[")):
        return _hide_cards(line)
    chunks, pos, count = [], 0, 0

    def mask_number(m: re.Match[str]) -> str:
        nonlocal count
        masked, hits = _hide_cards(m[2])
        count += hits
        return m[1] + json.dumps(masked) if hits else m[0]

    for token in _JSON_STRING.finditer(line):
        # The number's delimiter can be in a later token, so process the
        # unquoted section between this string and the previous one.
        chunks.append(_JSON_NUMBER.sub(mask_number, line[pos:token.start()]))
        pos = token.end()
        try:
            value = json.loads(token[0])
        except ValueError:
            value = token[0][1:-1]
        masked, hits = _hide_cards(value)
        count += hits
        chunks.append(json.dumps(masked) if hits else token[0])
    chunks.append(_JSON_NUMBER.sub(mask_number, line[pos:]))
    # Also cover malformed and incomplete JSON as ordinary log text.
    result, extra = _hide_cards("".join(chunks))
    return result, count + extra


def _rc_pci(doc: str) -> dict[str, Any]:
    rl = doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not rl or rl[0].strip() != "PCI_REDACT":
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["MISSING_PCI_HEADER"]}
    bd = [ln for ln in rl[1:] if ln.strip() and not ln.strip().startswith("#")]
    if not bd:
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["NO_PCI_LINES"]}
    ct = {"track1": 0, "track2": 0, "cvv": 0, "pan": 0}
    errors, ol = [], []
    for ln in bd:
        s, n1 = _T1.subn("[REDACTED_TRACK1]", ln)
        ct["track1"] += n1
        s, n2 = _T2.subn("[REDACTED_TRACK2]", s)
        ct["track2"] += n2
        s, nu = _UT.subn("[REDACTED_UNTERMINATED_TRACK]", s)
        if nu:
            errors.append("UNTERMINATED_TRACK_SENTINEL")
        s, n3 = _CVV.subn(_hide_code, s)
        ct["cvv"] += n3

        s, count = _hide_json_cards(s)
        ct["pan"] += count
        ol.append(s)
    errs = sorted(set(errors))
    return {"task_id": "std-card-cvv-track-redact", "status": "invalid" if errs else "valid", "redacted_lines": ol, "counts": ct, "findings_total": sum(ct.values()), "errors": errs}


def _rc_inchi(doc: str) -> dict[str, Any]:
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
            ist = m.group(1) == "S"
            ps = m.group(2).split("/")
            fm = ps[0]
            if not re.fullmatch(r"[A-Za-z0-9.]+", fm, re.ASCII) or not re.search(r"[A-Z]", fm, re.ASCII):
                errors.append("INVALID_INCHI_FORMULA")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_INCHI_FORMULA"})
                continue
            lr, lys, bl = -1, [], None
            for sg in ps[1:]:
                if len(sg) < 2 or sg[0] not in _IRK or any(ord(c) <= 0x20 or ord(c) > 0x7E for c in sg):
                    bl = "INVALID_INCHI_LAYER"
                    break
                rk = _IRK[sg[0]]
                if rk <= lr:
                    bl = "INCHI_LAYER_OUT_OF_ORDER"
                    break
                if ist and sg[0] in ("f", "r"):
                    bl = "NONSTANDARD_LAYER_IN_1S"
                    break
                lr = rk
                lys.append(sg[0])
            if bl:
                errors.append(bl)
                recs.append({"raw": raw, "valid": False, "error": bl})
            else:
                recs.append({"raw": raw, "valid": True, "kind": "INCHI", "is_standard": ist, "formula": fm, "layers": lys, "error": None})
        else:
            mk = _IKY.fullmatch(raw)
            if not mk:
                errors.append("INVALID_INCHIKEY_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_INCHIKEY_FORMAT"})
            else:
                cn, st, sf, vr, pr = mk.groups()
                recs.append({"raw": raw, "valid": True, "kind": "INCHIKEY", "connectivity": cn, "stereo_block": st, "is_standard": sf == "S", "version": vr, "protonation": pr, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-inchi-inchikey-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


RECOMPUTE = {
    "std-us-itin-atin-tin-classify": _rc_ustin,
    "std-uk-utr-nino-iban-check": _rc_uktax,
    "std-in-gstin-pan-ifsc-check": _rc_intax,
    "std-br-cpf-cnpj-check-digit": _rc_brtax,
    "std-iso7064-mod97-10-calc": _rc_7064,
    "std-verhoeff-damm-check-digit": _rc_vd,
    "std-bic-iso6346-container": _rc_6346,
    "std-uic-rail-wagon-check": _rc_uic,
    "std-cas-rn-check-digit": _rc_cas,
    "std-ec-number-einecs-check": _rc_ec,
    "std-uk-postcode-bs7666-parse": _rc_ukpc,
    "std-ca-postal-fsa-ldu-check": _rc_capc,
    "std-iso20022-uetr-uuid4-check": _rc_uetr,
    "std-clabe-mexican-bank-check": _rc_clabe,
    "std-card-cvv-track-redact": _rc_pci,
    "std-inchi-inchikey-validate": _rc_inchi,
}


def check_runtime(case_input: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: output must be a non-empty JSON payload."]
    try:
        actual = _sloads(text)
    except ValueError:
        return ["FIX: output must be RFC 8259 JSON without markdown fences."]
    if not isinstance(actual, dict):
        return ["FIX: output must be a top-level JSON mapping."]
    tid = actual.get("task_id")
    if not isinstance(tid, str) or tid not in RECOMPUTE:
        return ["FIX: choose one exact task_id from the routing table."]
    if not isinstance(case_input, str):
        return ["FIX: source artifact must be plain text."]
    detected = _detect(case_input)
    if detected is not None and detected != tid:
        return ["FIX: task_id does not match the input banner; re-check the routing table."]
    computed = RECOMPUTE[detected or tid](case_input)
    if _cjson(actual) != _cjson(computed):
        if actual.get("status") == "needs_more_data" and computed.get("status") != "needs_more_data":
            return ["FIX: keep the exact first banner line and ALL data lines verbatim between BEGIN_DOC and END_DOC, then stop."]
        return ["FIX: Return one block only. Copy EVERY line and character of the user input verbatim (including its first banner line) between BEGIN_DOC and END_DOC, then END_DOC and stop."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: expected payload missing or malformed."]
    if _cjson(_sloads(output.strip())) != _cjson(expected):
        return ["FAIL: rendered output does not match expected domain result."]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if not phase:
        sys.stdout.write("FIX: specify runtime or grade phase.\n")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input", ""), output) if phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            sys.stdout.write(line + "\n")
        return 1
    sys.stdout.write("PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
