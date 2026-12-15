#!/usr/bin/env python3
"""Independent two-layer checker for the 16-standard financial/media/barcode/telecom/maritime/tax check-digit suite.

Layer 1 (runtime) reads ONLY case["input"] and the rendered JSON output, independently
recomputes the exact domain result, and emits static rule-only FIX lines on failure.
Layer 2 (grade) runs Layer 1 and verifies canonical JSON equality against case["expected"].
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

_AD = re.compile(r"^[0-9]+$", re.ASCII)
_HX = re.compile(r"[0-9A-Fa-f]{2}", re.ASCII)
_ISO = frozenset((
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ "
    "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR "
    "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP "
    "KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ "
    "NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW "
    "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ "
    "UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW"
).split())
_ISRC_X = frozenset(("QM", "QZ", "ZZ", "GX", "UK", "CP", "DG", "FX", "BX", "BC", "BK", "BP", "QT"))
_FIGI_CONS = frozenset("BCDFGHJKLMNPQRSTVWXYZ")
_FIGI_C = frozenset("0123456789BCDFGHJKLMNPQRSTVWXYZ")
_FIGI_R = frozenset(("BS", "BM", "GG", "GB", "GH", "KY", "VG"))
_M36A = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_M36V = {c: i for i, c in enumerate(_M36A)}
_CV = {c: i for i, c in enumerate("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ*@#")}
_EIN_BAD = frozenset((0, 7, 8, 9, 17, 18, 19, 28, 29, 49, 69, 70, 78, 79, 89, 96, 97))
_EIN_MAP: dict[int, str] = {}
for _p in (10, 12): _EIN_MAP[_p] = "andover"
for _p in (60, 67): _EIN_MAP[_p] = "atlanta"
for _p in (50, 53): _EIN_MAP[_p] = "austin"
for _p in (1, 2, 3, 4, 5, 6, 11, 13, 14, 16, 21, 22, 23, 25, 34, 51, 52, 54, 55, 56, 57, 58, 59, 65): _EIN_MAP[_p] = "brookhaven"
for _p in (30, 32, 35, 36, 37, 38, 61): _EIN_MAP[_p] = "cincinnati"
for _p in (15, 24): _EIN_MAP[_p] = "fresno"
for _p in (20, 26, 27, 45, 46, 47, 81, 82, 83, 84, 85, 86, 87, 88, 92, 93): _EIN_MAP[_p] = "internet"
for _p in (40, 44): _EIN_MAP[_p] = "kansas_city"
for _p in (94, 95): _EIN_MAP[_p] = "memphis"
for _p in (80, 90): _EIN_MAP[_p] = "ogden"
for _p in (33, 39, 41, 42, 43, 48, 62, 63, 64, 66, 68, 71, 72, 73, 74, 75, 76, 77, 91, 98, 99): _EIN_MAP[_p] = "philadelphia"
for _p in (31,): _EIN_MAP[_p] = "sba"
_CRA_P = {"RC": "corporate_income_tax", "RP": "payroll", "RM": "import_export", "RT": "gst_hst", "RR": "registered_charity", "RZ": "information_returns"}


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


def _gs1c(p: str) -> int:
    return (10 - (sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(p))) % 10)) % 10


def _m3736(s: str) -> str:
    p = 36
    for c in s:
        a = ((p % 37) + _M36V[c]) % 36
        if a == 0:
            a = 36
        p = (a * 2) % 37
    return _M36A[(37 - p) % 36]


def _detect(raw: str) -> str | None:
    for ln in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        banner = ln.strip(" \t")
        if banner and not banner.startswith("#"):
            return {
                "ABA_ROUTING": "std-aba-routing-check-digit",
                "CUSIP_CINS": "std-cusip-cins-check-digit",
                "OPENFIGI_ID": "std-figi-openfigi-check-digit",
                "SWIFT_BIC": "std-bic-swift-iso9362-parse",
                "ISNI_ID": "std-isni-check-digit",
                "DOI_NORM": "std-doi-syntax-normalize",
                "ISRC_CODE": "std-isrc-iso3901-parse",
                "ISWC_CODE": "std-iswc-iso15707-check",
                "ISAN_EIDR": "std-isan-eidr-validate",
                "UPC_CODEC": "std-upca-upce-expand-check",
                "GS1_128": "std-gs1-128-ai-parse",
                "IMEI_CHECK": "std-imei-imeisv-luhn-parse",
                "IMO_SHIP": "std-imo-ship-number-check",
                "US_EIN": "std-us-ein-prefix-validate",
                "CA_SIN_BN": "std-ca-sin-bn-validate",
                "AU_ABN_ACN": "std-au-abn-acn-tfn-check",
            }.get(banner)
    return None


def _rc_aba(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ABA_ROUTING":
        return {"task_id": "std-aba-routing-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_ABA_NUMBERS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if len(raw) != 9 or not _AD.fullmatch(raw):
            errors.append("INVALID_ABA_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ABA_FORMAT"})
            continue
        p = int(raw[:2])
        pt = "primary" if 0 <= p <= 12 else ("thrift" if 21 <= p <= 32 else ("electronic" if 61 <= p <= 72 else ("travelers_check" if p == 80 else None)))
        if pt is None:
            errors.append("INVALID_ABA_PREFIX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ABA_PREFIX"})
            continue
        ds = [int(c) for c in raw]
        if (3 * (ds[0] + ds[3] + ds[6]) + 7 * (ds[1] + ds[4] + ds[7]) + (ds[2] + ds[5] + ds[8])) % 10 != 0:
            errors.append("INVALID_ABA_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ABA_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "prefix": raw[:2], "prefix_type": pt, "fed_district": p % 20 if p != 80 else 0, "check_digit": ds[8], "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-aba-routing-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_cusip(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "CUSIP_CINS":
        return {"task_id": "std-cusip-cins-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_CUSIP_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        if len(u) != 9 or any(c not in _CV for c in u[:8]) or not _AD.fullmatch(u[8]) or u[0] in "*@#":
            errors.append("INVALID_CUSIP_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CUSIP_FORMAT"})
            continue
        t = sum(((_CV[c] * (2 if i % 2 else 1)) // 10) + ((_CV[c] * (2 if i % 2 else 1)) % 10) for i, c in enumerate(u[:8]))
        ec = (10 - (t % 10)) % 10
        if int(u[8]) != ec:
            errors.append("INVALID_CUSIP_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CUSIP_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": u, "kind": "CINS" if u[0].isalpha() else "CUSIP", "issuer": u[:6], "issue": u[6:8], "check_digit": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-cusip-cins-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_figi(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "OPENFIGI_ID":
        return {"task_id": "std-figi-openfigi-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_FIGI_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        if len(u) != 12 or u[0] not in _FIGI_CONS or u[1] not in _FIGI_CONS or u[2] != "G" or any(c not in _FIGI_C for c in u[3:11]) or not _AD.fullmatch(u[11]):
            errors.append("INVALID_FIGI_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_FIGI_FORMAT"})
            continue
        if u[:2] in _FIGI_R:
            errors.append("RESERVED_FIGI_PREFIX")
            recs.append({"raw": raw, "valid": False, "error": "RESERVED_FIGI_PREFIX"})
            continue
        t = sum(((_M36V[c] * (2 if i % 2 else 1)) // 10) + ((_M36V[c] * (2 if i % 2 else 1)) % 10) for i, c in enumerate(u[:11]))
        ec = (10 - (t % 10)) % 10
        if int(u[11]) != ec:
            errors.append("INVALID_FIGI_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_FIGI_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": u, "provider_prefix": u[:2], "check_digit": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-figi-openfigi-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_bic(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SWIFT_BIC":
        return {"task_id": "std-bic-swift-iso9362-parse", "status": "needs_more_data", "records": [], "errors": ["NO_BIC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        if not re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z2-9][A-NP-Z0-9](?:[A-Z0-9]{3})?", u, re.ASCII):
            errors.append("INVALID_BIC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_BIC_FORMAT"})
            continue
        cc = u[4:6]
        if cc not in _ISO:
            errors.append("INVALID_BIC_COUNTRY")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_BIC_COUNTRY"})
            continue
        br = u[8:11] if len(u) == 11 else "XXX"
        recs.append({"raw": raw, "valid": True, "bic8": u[:8], "bic11": u[:8] + br, "bank_code": u[:4], "country_code": cc, "location_code": u[6:8], "branch_code": br, "is_primary_office": br == "XXX", "is_test": u[7] == "0", "is_passive": u[7] == "1", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-bic-swift-iso9362-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_isni(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISNI_ID":
        return {"task_id": "std-isni-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_ISNI_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        if not re.fullmatch(r"[0-9]{4}(?:[ -]?[0-9]{4}){2}[ -]?[0-9]{3}[0-9X]", u, re.ASCII):
            errors.append("INVALID_ISNI_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISNI_FORMAT"})
            continue
        cp = u.replace(" ", "").replace("-", "")
        t = 0
        for c in cp[:15]:
            t = (t + int(c)) * 2
        k = (12 - (t % 11)) % 11
        ec = "X" if k == 10 else str(k)
        if cp[15] != ec:
            errors.append("INVALID_ISNI_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISNI_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"{cp[:4]} {cp[4:8]} {cp[8:12]} {cp[12:]}", "compact": cp, "check_char": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-isni-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_doi(doc: str) -> dict[str, Any]:
    def _dec(s: str) -> str | None:
        b, i, n = bytearray(), 0, len(s)
        while i < n:
            if s[i] == "%":
                if i + 2 >= n or not _HX.fullmatch(s[i + 1 : i + 3]):
                    return None
                b.append(int(s[i + 1 : i + 3], 16))
                i += 3
            else:
                b.extend(s[i].encode("utf-8"))
                i += 1
        try:
            return b.decode("utf-8")
        except UnicodeDecodeError:
            return None

    def _enc(s: str) -> str:
        out = []
        for ch in s:
            b = ch.encode("utf-8")
            if len(b) > 1 or ch in '#?%"<>\\`{}|^[]' or ord(ch) <= 0x20 or ord(ch) == 0x7F:
                out.append("".join(f"%{x:02X}" for x in b))
            else:
                out.append(ch)
        return "".join(out)

    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "DOI_NORM":
        return {"task_id": "std-doi-syntax-normalize", "status": "needs_more_data", "records": [], "errors": ["NO_DOIS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        mu = re.match(r"^https?://(?:dx\.)?doi\.org/", raw, re.ASCII | re.IGNORECASE)
        if mu:
            s = raw[mu.end() :].split("#", 1)[0].split("?", 1)[0]
        else:
            s = re.sub(r"^doi:\s*", "", raw, flags=re.ASCII | re.IGNORECASE)
        d = _dec(s)
        if d is None or "/" not in d or any(ord(c) <= 0x20 or ord(c) == 0x7F for c in d):
            errors.append("INVALID_DOI_SYNTAX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_DOI_SYNTAX"})
            continue
        pf, sf = d.split("/", 1)
        if not re.fullmatch(r"10\.[0-9]{4,}(?:\.[0-9]+)*", pf, re.ASCII) or not sf:
            errors.append("INVALID_DOI_SYNTAX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_DOI_SYNTAX"})
            continue
        cn = f"{pf}/{sf}"
        recs.append({"raw": raw, "valid": True, "prefix": pf, "suffix": sf, "canonical": cn, "resolver_url": f"https://doi.org/{pf}/{_enc(sf)}", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-doi-syntax-normalize", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_isrc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISRC_CODE":
        return {"task_id": "std-isrc-iso3901-parse", "status": "needs_more_data", "records": [], "errors": ["NO_ISRC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = ((raw[5:].strip() if raw.upper().startswith("ISRC ") else raw).upper()) if raw.isascii() else ""
        m = re.fullmatch(r"([A-Z]{2})-([A-Z0-9]{3})-([0-9]{2})-([0-9]{5})", u, re.ASCII) or re.fullmatch(r"([A-Z]{2})([A-Z0-9]{3})([0-9]{2})([0-9]{5})", u, re.ASCII)
        if not m:
            errors.append("INVALID_ISRC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISRC_FORMAT"})
            continue
        cc, rg, yy, ds = m.groups()
        if cc not in _ISO and cc not in _ISRC_X:
            errors.append("INVALID_ISRC_COUNTRY")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISRC_COUNTRY"})
            continue
        yi = int(yy)
        recs.append({"raw": raw, "valid": True, "canonical": f"{cc}-{rg}-{yy}-{ds}", "compact": f"{cc}{rg}{yy}{ds}", "country_code": cc, "registrant": rg, "year_2digit": yy, "year": 1900 + yi if yi >= 40 else 2000 + yi, "designation": ds, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-isrc-iso3901-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_iswc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISWC_CODE":
        return {"task_id": "std-iswc-iso15707-check", "status": "needs_more_data", "records": [], "errors": ["NO_ISWC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        m = re.fullmatch(r"T-([0-9]{3})\.([0-9]{3})\.([0-9]{3})-([0-9])", u, re.ASCII) or re.fullmatch(r"T-([0-9]{3})([0-9]{3})([0-9]{3})-([0-9])", u, re.ASCII) or re.fullmatch(r"T([0-9]{3})([0-9]{3})([0-9]{3})([0-9])", u, re.ASCII)
        if not m:
            errors.append("INVALID_ISWC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISWC_FORMAT"})
            continue
        g1, g2, g3, cd = m.groups()
        d9 = g1 + g2 + g3
        ec = (10 - ((1 + sum((i + 1) * int(d) for i, d in enumerate(d9))) % 10)) % 10
        if int(cd) != ec:
            errors.append("INVALID_ISWC_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISWC_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"T-{g1}.{g2}.{g3}-{ec}", "work_digits": d9, "check_digit": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-iswc-iso15707-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_isan(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISAN_EIDR":
        return {"task_id": "std-isan-eidr-validate", "status": "needs_more_data", "records": [], "errors": ["NO_ISAN_EIDR"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        if u.startswith("10.5240/"):
            m = re.fullmatch(r"([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])", u[8:], re.ASCII)
            if not m:
                errors.append("INVALID_EIDR_FORMAT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_EIDR_FORMAT"})
                continue
            ec = _m3736("".join(m.groups()[:5]))
            if m.group(6) != ec:
                errors.append("INVALID_EIDR_CHECK_CHAR")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_EIDR_CHECK_CHAR"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "EIDR", "canonical": f"10.5240/{'-'.join(m.groups()[:5])}-{ec}", "check_char": ec, "error": None})
            continue
        s = u[5:].strip() if u.startswith("ISAN ") else u
        mv = re.fullmatch(r"([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])", s, re.ASCII)
        mb = re.fullmatch(r"([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-Z])", s, re.ASCII)
        if mv:
            r16, c1, v8, c2 = "".join(mv.groups()[:4]), mv.group(5), mv.group(6) + mv.group(7), mv.group(8)
            if c1 != _m3736(r16) or c2 != _m3736(r16 + v8):
                errors.append("INVALID_ISAN_CHECK_CHAR")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISAN_CHECK_CHAR"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "V-ISAN", "root": r16[:12], "episode": r16[12:], "version": v8, "check1": c1, "check2": c2, "canonical": f"ISAN {s}", "error": None})
        elif mb:
            r16, c1 = "".join(mb.groups()[:4]), mb.group(5)
            if c1 != _m3736(r16):
                errors.append("INVALID_ISAN_CHECK_CHAR")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ISAN_CHECK_CHAR"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "ISAN", "root": r16[:12], "episode": r16[12:], "version": None, "check1": c1, "check2": None, "canonical": f"ISAN {s}", "error": None})
        else:
            errors.append("INVALID_ISAN_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_ISAN_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-isan-eidr-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_upc(doc: str) -> dict[str, Any]:
    def _e2a(e: str) -> str | None:
        ns, d1, d2, d3, d4, d5, d6, ck = e
        if ns not in ("0", "1"):
            return None
        if d6 in ("0", "1", "2"):
            return f"{ns}{d1}{d2}{d6}0000{d3}{d4}{d5}{ck}"
        if d6 == "3":
            return None if d3 in ("0", "1", "2") else f"{ns}{d1}{d2}{d3}00000{d4}{d5}{ck}"
        if d6 == "4":
            return None if d4 == "0" else f"{ns}{d1}{d2}{d3}{d4}00000{d5}{ck}"
        return None if d5 == "0" else f"{ns}{d1}{d2}{d3}{d4}{d5}0000{d6}{ck}"

    def _a2e(a: str) -> str | None:
        ns, m, it, ck = a[0], a[1:6], a[6:11], a[11]
        if ns not in ("0", "1"):
            return None
        if m[2:] in ("000", "100", "200") and it[:2] == "00":
            return f"{ns}{m[:2]}{it[2:]}{m[2]}{ck}"
        if m[3:] == "00" and m[2] not in ("0", "1", "2") and it[:3] == "000":
            return f"{ns}{m[:3]}{it[3:]}3{ck}"
        if m[4] == "0" and m[3] != "0" and it[:4] == "0000":
            return f"{ns}{m[:4]}{it[4]}4{ck}"
        if m[4] != "0" and it[:4] == "0000" and it[4] in ("5", "6", "7", "8", "9"):
            return f"{ns}{m}{it[4]}{ck}"
        return None

    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "UPC_CODEC":
        return {"task_id": "std-upca-upce-expand-check", "status": "needs_more_data", "records": [], "errors": ["NO_UPC_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        if not _AD.fullmatch(raw) or len(raw) not in (8, 12):
            errors.append("INVALID_UPC_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_UPC_FORMAT"})
            continue
        if len(raw) == 8:
            ua = _e2a(raw)
            if ua is None:
                errors.append("INVALID_UPCE_STRUCTURE")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UPCE_STRUCTURE"})
                continue
            ec = _gs1c(ua[:11])
            if int(ua[11]) != ec:
                errors.append("INVALID_UPC_CHECK_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UPC_CHECK_DIGIT"})
                continue
            recs.append({"raw": raw, "valid": True, "input_kind": "UPC-E", "upca": ua, "upce": raw, "check_digit": ec, "error": None})
        else:
            ec = _gs1c(raw[:11])
            if int(raw[11]) != ec:
                errors.append("INVALID_UPC_CHECK_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_UPC_CHECK_DIGIT"})
                continue
            recs.append({"raw": raw, "valid": True, "input_kind": "UPC-A", "upca": raw, "upce": _a2e(raw), "check_digit": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-upca-upce-expand-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_gs1(doc: str) -> dict[str, Any]:
    fx = {"00": 18, "01": 14, "11": 6, "13": 6, "15": 6, "17": 6}
    vr = {"10": 20, "21": 20, "30": 8}

    def _toks(raw: str) -> tuple[list[tuple[str, str]], str | None]:
        s = raw.replace("<GS>", "\x1d")
        out: list[tuple[str, str]] = []
        i, n = 0, len(s)
        if s.startswith("("):
            while i < n:
                if s[i] != "(":
                    return [], "INVALID_GS1_SYNTAX"
                j = s.find(")", i + 1)
                if j == -1:
                    return [], "INVALID_GS1_SYNTAX"
                ai = s[i + 1 : j]
                if not _AD.fullmatch(ai):
                    return [], "INVALID_GS1_SYNTAX"
                k = s.find("(", j + 1)
                v = s[j + 1 :] if k == -1 else s[j + 1 : k]
                if not v or "\x1d" in v:
                    return [], "INVALID_GS1_VALUE"
                out.append((ai, v))
                i = n if k == -1 else k
            return out, None
        while i < n:
            if s[i] == "\x1d":
                return [], "INVALID_GS1_SYNTAX"
            a2, a4 = s[i : i + 2], s[i : i + 4]
            if a2 in fx:
                ln = fx[a2]
                if i + 2 + ln > n or "\x1d" in s[i + 2 : i + 2 + ln]:
                    return [], "INVALID_GS1_LENGTH"
                out.append((a2, s[i + 2 : i + 2 + ln]))
                i += 2 + ln
            elif re.fullmatch(r"3[12]0[0-5]", a4, re.ASCII):
                if i + 10 > n or "\x1d" in s[i + 4 : i + 10]:
                    return [], "INVALID_GS1_LENGTH"
                out.append((a4, s[i + 4 : i + 10]))
                i += 10
            elif a2 in vr:
                g = s.find("\x1d", i + 2)
                v = s[i + 2 :] if g == -1 else s[i + 2 : g]
                if not v:
                    return [], "INVALID_GS1_VALUE"
                out.append((a2, v))
                i = n if g == -1 else g + 1
            else:
                return [], "UNKNOWN_GS1_AI"
        return out, None

    # U+001D is an in-band GS1 delimiter even at the start or end of a record.
    rows = (ln.strip(" \t") for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n"))
    lines = [row for row in rows if row and not row.startswith("#")]
    if len(lines) < 2 or lines[0] != "GS1_128":
        return {"task_id": "std-gs1-128-ai-parse", "status": "needs_more_data", "records": [], "errors": ["NO_GS1_STRINGS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        tks, er = _toks(raw)
        if er is not None:
            errors.append(er)
            recs.append({"raw": raw, "valid": False, "error": er})
            continue
        el: dict[str, Any] = {}
        re_ = None
        for ai, v in tks:
            if ai in el:
                re_ = "DUPLICATE_GS1_AI"
                break
            if ai == "00":
                if len(v) != 18 or not _AD.fullmatch(v) or int(v[17]) != _gs1c(v[:17]):
                    re_ = "INVALID_GS1_CHECK_DIGIT"
                    break
                el["00"] = {"name": "sscc", "value": v}
            elif ai == "01":
                if len(v) != 14 or not _AD.fullmatch(v) or int(v[13]) != _gs1c(v[:13]):
                    re_ = "INVALID_GS1_CHECK_DIGIT"
                    break
                el["01"] = {"name": "gtin14", "value": v}
            elif ai in ("11", "13", "15", "17"):
                if len(v) != 6 or not _AD.fullmatch(v) or not (1 <= int(v[2:4]) <= 12):
                    re_ = "INVALID_GS1_DATE"
                    break
                yr, mo, dy = 2000 + int(v[:2]), int(v[2:4]), int(v[4:6])
                if dy != 0:
                    try:
                        datetime.date(yr, mo, dy)
                    except ValueError:
                        re_ = "INVALID_GS1_DATE"
                        break
                nm = {"11": "prod_date", "13": "pack_date", "15": "best_before", "17": "expiry_date"}[ai]
                el[ai] = {"name": nm, "value": f"{yr:04d}-{mo:02d}-{dy:02d}"}
            elif ai in ("10", "21"):
                if not (1 <= len(v) <= 20) or any(ord(c) < 0x21 or ord(c) > 0x7E for c in v):
                    re_ = "INVALID_GS1_VALUE"
                    break
                el[ai] = {"name": "lot" if ai == "10" else "serial", "value": v}
            elif ai == "30":
                if not (1 <= len(v) <= 8) or not _AD.fullmatch(v):
                    re_ = "INVALID_GS1_VALUE"
                    break
                el["30"] = {"name": "count", "value": int(v)}
            elif re.fullmatch(r"3[12]0[0-5]", ai, re.ASCII):
                if len(v) != 6 or not _AD.fullmatch(v):
                    re_ = "INVALID_GS1_VALUE"
                    break
                dc = int(ai[3])
                un = "kg" if ai.startswith("310") else "lb"
                ws = str(int(v)) if dc == 0 else f"{int(v[:-dc])}.{v[-dc:]}"
                el[ai] = {"name": f"net_weight_{un}", "value": ws, "unit": un}
            else:
                re_ = "UNKNOWN_GS1_AI"
                break
        if re_ is not None:
            errors.append(re_)
            recs.append({"raw": raw, "valid": False, "error": re_})
        else:
            recs.append({"raw": raw, "valid": True, "elements": el, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-gs1-128-ai-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_imei(doc: str) -> dict[str, Any]:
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
            if not _luhn(d):
                errors.append("INVALID_IMEI_LUHN")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_IMEI_LUHN"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "IMEI", "canonical": d, "tac": d[:8], "snr": d[8:14], "check_digit": int(d[14]), "svn": None, "error": None})
        else:
            recs.append({"raw": raw, "valid": True, "kind": "IMEISV", "canonical": d, "tac": d[:8], "snr": d[8:14], "check_digit": None, "svn": d[14:16], "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-imei-imeisv-luhn-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_imo(doc: str) -> dict[str, Any]:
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
        ck = sum((7 - i) * int(d[i]) for i in range(6)) % 10
        if int(d[6]) != ck:
            errors.append("INVALID_IMO_CHECK_DIGIT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_IMO_CHECK_DIGIT"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"IMO {d}", "digits": d, "check_digit": ck, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-imo-ship-number-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_ein(doc: str) -> dict[str, Any]:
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
        ps, sr = m.groups()
        p = int(ps)
        if p in _EIN_BAD or p not in _EIN_MAP:
            errors.append("INVALID_EIN_PREFIX")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_EIN_PREFIX"})
            continue
        recs.append({"raw": raw, "valid": True, "canonical": f"{ps}-{sr}", "prefix": ps, "campus": _EIN_MAP[p], "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-us-ein-prefix-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_ca(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "CA_SIN_BN":
        return {"task_id": "std-ca-sin-bn-validate", "status": "needs_more_data", "records": [], "errors": ["NO_CA_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        u = raw.upper() if raw.isascii() else ""
        mb = re.fullmatch(r"([0-9]{9})[\s-]?([A-Z]{2})[\s-]?([0-9]{4})", u, re.ASCII)
        ms = re.fullmatch(r"([0-9]{3})([ -]?)([0-9]{3})\2([0-9]{3})", u, re.ASCII)
        if mb:
            bn, pg, rf = mb.groups()
            if pg not in _CRA_P:
                errors.append("INVALID_CRA_PROGRAM")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CRA_PROGRAM"})
                continue
            if not _luhn(bn):
                errors.append("INVALID_CRA_BN_LUHN")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_CRA_BN_LUHN"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "CRA_BN15", "canonical": f"{bn}{pg}{rf}", "business_number": bn, "program_id": pg, "program_name": _CRA_P[pg], "reference_number": rf, "error": None})
        elif ms:
            sn = ms.group(1) + ms.group(3) + ms.group(4)
            if sn[0] in ("0", "8"):
                errors.append("INVALID_SIN_FIRST_DIGIT")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIN_FIRST_DIGIT"})
                continue
            if not _luhn(sn):
                errors.append("INVALID_SIN_LUHN")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIN_LUHN"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "SIN", "canonical": f"{sn[:3]}-{sn[3:6]}-{sn[6:]}", "is_temporary_resident": sn[0] == "9", "error": None})
        else:
            errors.append("INVALID_CA_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_CA_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-ca-sin-bn-validate", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _rc_au(doc: str) -> dict[str, Any]:
    abw = (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19)
    acw = (8, 7, 6, 5, 4, 3, 2, 1)
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "AU_ABN_ACN":
        return {"task_id": "std-au-abn-acn-tfn-check", "status": "needs_more_data", "records": [], "errors": ["NO_AU_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        mab = re.fullmatch(r"([0-9]{2})\s?([0-9]{3})\s?([0-9]{3})\s?([0-9]{3})", raw, re.ASCII)
        mac = re.fullmatch(r"([0-9]{3})\s?([0-9]{3})\s?([0-9]{3})", raw, re.ASCII)
        if mab:
            d = "".join(mab.groups())
            if d[0] == "0":
                errors.append("INVALID_ABN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ABN_CHECK"})
                continue
            ds = [int(c) for c in d]
            ds[0] -= 1
            if sum(x * w for x, w in zip(ds, abw)) % 89 != 0:
                errors.append("INVALID_ABN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ABN_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "ABN", "canonical": f"{d[:2]} {d[2:5]} {d[5:8]} {d[8:]}", "digits": d, "error": None})
        elif mac:
            d = "".join(mac.groups())
            ec = (10 - (sum(int(d[i]) * acw[i] for i in range(8)) % 10)) % 10
            if int(d[8]) != ec:
                errors.append("INVALID_ACN_CHECK")
                recs.append({"raw": raw, "valid": False, "error": "INVALID_ACN_CHECK"})
                continue
            recs.append({"raw": raw, "valid": True, "kind": "ACN", "canonical": f"{d[:3]} {d[3:6]} {d[6:]}", "digits": d, "check_digit": ec, "error": None})
        else:
            errors.append("INVALID_AU_ID_FORMAT")
            recs.append({"raw": raw, "valid": False, "error": "INVALID_AU_ID_FORMAT"})
    errs = sorted(set(errors))
    return {"task_id": "std-au-abn-acn-tfn-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


RECOMPUTE = {
    "std-aba-routing-check-digit": _rc_aba,
    "std-cusip-cins-check-digit": _rc_cusip,
    "std-figi-openfigi-check-digit": _rc_figi,
    "std-bic-swift-iso9362-parse": _rc_bic,
    "std-isni-check-digit": _rc_isni,
    "std-doi-syntax-normalize": _rc_doi,
    "std-isrc-iso3901-parse": _rc_isrc,
    "std-iswc-iso15707-check": _rc_iswc,
    "std-isan-eidr-validate": _rc_isan,
    "std-upca-upce-expand-check": _rc_upc,
    "std-gs1-128-ai-parse": _rc_gs1,
    "std-imei-imeisv-luhn-parse": _rc_imei,
    "std-imo-ship-number-check": _rc_imo,
    "std-us-ein-prefix-validate": _rc_ein,
    "std-ca-sin-bn-validate": _rc_ca,
    "std-au-abn-acn-tfn-check": _rc_au,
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
    if detected != tid:
        return ["FIX: task_id does not match the input banner; re-check the routing table."]
    computed = RECOMPUTE[tid](case_input)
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
