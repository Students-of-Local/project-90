#!/usr/bin/env python3
"""Independent two-layer checker for the 12-standard raw network/identifier/financial/calendar suite.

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

_OCTET_OR_PREFIX = re.compile(r"0|[1-9][0-9]{0,2}")
_HOST_COUNT = re.compile(r"[1-9][0-9]{0,9}")
_HEX_GROUP_RE = re.compile(r"^[0-9A-Fa-f]{1,4}$", re.ASCII)
_MAC_COLON_RE = re.compile(r"^(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$", re.ASCII)
_MAC_HYPHEN_RE = re.compile(r"^(?:[0-9A-Fa-f]{2}-){5}[0-9A-Fa-f]{2}$", re.ASCII)
_MAC_CISCO_RE = re.compile(r"^(?:[0-9A-Fa-f]{4}\.){2}[0-9A-Fa-f]{4}$", re.ASCII)
_MAC_BARE_RE = re.compile(r"^[0-9A-Fa-f]{12}$", re.ASCII)
_ISBN_ALLOWED_RE = re.compile(r"^[0-9Xx -]+$", re.ASCII)
_ISSN_PREFIX_RE = re.compile(r"(?i)^ISSN(?:-L)?(?:\s*:\s*|\s+)", re.ASCII)
_ISSN_BODY_RE = re.compile(r"^(\d{4})[- ]?(\d{3})([0-9Xx])$", re.ASCII)
_GTIN_ALLOWED_RE = re.compile(r"^[0-9 -]+$", re.ASCII)
_IBAN_CHARS_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]+$", re.ASCII)
_ISIN_RE = re.compile(r"^([A-Z]{2})([A-Z0-9]{9})([0-9])$", re.ASCII)
_LEI_STRICT_RE = re.compile(r"^[0-9A-Z]{18}[0-9]{2}$", re.ASCII)
_LEI_LABEL_RE = re.compile(r"(?i)\bLEI\s*[:=]\s*([A-Za-z0-9-]+)", re.ASCII)
_LEI_TOKEN_RE = re.compile(r"[A-Z0-9]{18}[0-9]{2}")
_NPI_ALLOWED_RE = re.compile(r"^[0-9 -]+$", re.ASCII)
_NDC_PREFIX_RE = re.compile(r"(?i)^NDC\s*[: ]?\s*", re.ASCII)
_NDC_SEG_RE = re.compile(r"^(\d+)-(\d+)-(\d+)$", re.ASCII)
_NDC_BARE10_RE = re.compile(r"^\d{10}$", re.ASCII)
_GREG_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$", re.ASCII)
_ISOWEEK_RE = re.compile(r"^(\d{4})-W(\d{2})-(\d)$", re.ASCII)
_ORDINAL_RE = re.compile(r"^(\d{4})-(\d{3})$", re.ASCII)

_IBAN_LEN: dict[str, int] = {
    "AD": 24, "AE": 23, "AL": 28, "AT": 20, "AZ": 28, "BA": 20, "BE": 16, "BG": 22,
    "BH": 22, "BI": 27, "BR": 29, "BY": 28, "CH": 21, "CR": 22, "CY": 28, "CZ": 24,
    "DE": 22, "DJ": 27, "DK": 18, "DO": 28, "EE": 20, "EG": 29, "ES": 24, "FI": 18,
    "FK": 18, "FO": 18, "FR": 27, "GB": 22, "GE": 22, "GI": 23, "GL": 18, "GR": 27,
    "GT": 28, "HR": 21, "HU": 28, "IE": 22, "IL": 23, "IQ": 23, "IS": 26, "IT": 27,
    "JO": 30, "KW": 30, "KZ": 20, "LB": 28, "LC": 32, "LI": 21, "LT": 20, "LU": 20,
    "LV": 21, "LY": 25, "MC": 27, "MD": 24, "ME": 22, "MK": 19, "MN": 20, "MR": 27,
    "MT": 31, "MU": 30, "NI": 28, "NL": 18, "NO": 15, "OM": 23, "PK": 24, "PL": 28,
    "PS": 29, "PT": 25, "QA": 29, "RO": 24, "RS": 22, "RU": 33, "SA": 24, "SC": 31,
    "SD": 18, "SE": 24, "SI": 19, "SK": 24, "SM": 27, "SO": 23, "ST": 25, "SV": 28,
    "TL": 23, "TN": 24, "TR": 26, "UA": 29, "VA": 22, "VG": 24, "XK": 20, "YE": 30,
}

_IBAN_BBAN: dict[str, str] = {
    "AD": r"\d{8}[A-Z0-9]{12}", "AE": r"\d{19}", "AL": r"\d{8}[A-Z0-9]{16}", "AT": r"\d{16}",
    "AZ": r"[A-Z]{4}[A-Z0-9]{20}", "BA": r"\d{16}", "BE": r"\d{12}", "BG": r"[A-Z]{4}\d{6}[A-Z0-9]{8}",
    "BH": r"[A-Z]{4}[A-Z0-9]{14}", "BI": r"\d{23}", "BR": r"\d{23}[A-Z][A-Z0-9]", "BY": r"[A-Z0-9]{4}\d{4}[A-Z0-9]{16}",
    "CH": r"\d{5}[A-Z0-9]{12}", "CR": r"\d{18}", "CY": r"\d{8}[A-Z0-9]{16}", "CZ": r"\d{20}",
    "DE": r"\d{18}", "DJ": r"\d{23}", "DK": r"\d{14}", "DO": r"[A-Z0-9]{4}\d{20}",
    "EE": r"\d{16}", "EG": r"\d{25}", "ES": r"\d{20}", "FI": r"\d{14}",
    "FK": r"[A-Z]{2}\d{12}", "FO": r"\d{14}", "FR": r"\d{10}[A-Z0-9]{11}\d{2}", "GB": r"[A-Z]{4}\d{14}",
    "GE": r"[A-Z]{2}\d{16}", "GI": r"[A-Z]{4}[A-Z0-9]{15}", "GL": r"\d{14}", "GR": r"\d{7}[A-Z0-9]{16}",
    "GT": r"[A-Z0-9]{24}", "HR": r"\d{17}", "HU": r"\d{24}", "IE": r"[A-Z]{4}\d{14}",
    "IL": r"\d{19}", "IQ": r"[A-Z]{4}\d{15}", "IS": r"\d{22}", "IT": r"[A-Z]\d{10}[A-Z0-9]{12}",
    "JO": r"[A-Z]{4}\d{4}[A-Z0-9]{18}", "KW": r"[A-Z]{4}[A-Z0-9]{22}", "KZ": r"\d{3}[A-Z0-9]{13}", "LB": r"\d{4}[A-Z0-9]{20}",
    "LC": r"[A-Z]{4}[A-Z0-9]{24}", "LI": r"\d{5}[A-Z0-9]{12}", "LT": r"\d{16}", "LU": r"\d{3}[A-Z0-9]{13}",
    "LV": r"[A-Z]{4}[A-Z0-9]{13}", "LY": r"\d{21}", "MC": r"\d{10}[A-Z0-9]{11}\d{2}", "MD": r"[A-Z0-9]{20}",
    "ME": r"\d{18}", "MK": r"\d{3}[A-Z0-9]{10}\d{2}", "MN": r"\d{16}", "MR": r"\d{23}",
    "MT": r"[A-Z]{4}\d{5}[A-Z0-9]{18}", "MU": r"[A-Z]{4}\d{19}[A-Z]{3}", "NI": r"[A-Z]{4}\d{20}", "NL": r"[A-Z]{4}\d{10}",
    "NO": r"\d{11}", "OM": r"\d{3}[A-Z0-9]{16}", "PK": r"[A-Z]{4}[A-Z0-9]{16}", "PL": r"\d{24}",
    "PS": r"[A-Z]{4}[A-Z0-9]{21}", "PT": r"\d{21}", "QA": r"[A-Z]{4}[A-Z0-9]{21}", "RO": r"[A-Z]{4}[A-Z0-9]{16}",
    "RS": r"\d{18}", "RU": r"\d{14}[A-Z0-9]{15}", "SA": r"\d{2}[A-Z0-9]{18}", "SC": r"[A-Z]{4}\d{20}[A-Z]{3}",
    "SD": r"\d{14}", "SE": r"\d{20}", "SI": r"\d{15}", "SK": r"\d{20}",
    "SM": r"[A-Z]\d{10}[A-Z0-9]{12}", "SO": r"\d{19}", "ST": r"\d{21}", "SV": r"[A-Z]{4}\d{20}",
    "TL": r"\d{19}", "TN": r"\d{20}", "TR": r"\d{6}[A-Z0-9]{16}", "UA": r"\d{6}[A-Z0-9]{19}",
    "VA": r"\d{18}", "VG": r"[A-Z]{4}\d{16}", "XK": r"\d{16}", "YE": r"[A-Z]{4}\d{4}[A-Z0-9]{18}",
}

_ISO_CC = frozenset(
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ "
    "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR "
    "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP "
    "KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT "
    "MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW "
    "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG "
    "UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW XS".split()
)

_WDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _strict_loads(raw: str) -> Any:
    def _deny(tok: str) -> Any:
        raise ValueError(f"bad token {tok}")

    return json.loads(raw, parse_constant=_deny)


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _detect(raw_input: str) -> str | None:
    norm = raw_input.replace("\r\n", "\n").replace("\r", "\n")
    first = ""
    for ln in norm.split("\n"):
        if ln.strip() and not ln.lstrip().startswith("#"):
            first = ln.strip()
            break
    mapping = {
        "CIDR_PLAN": "cidr-subnet-calc",
        "IPV6_LITERALS": "ipv6-canonical-text",
        "MAC_ADDRESSES": "mac-eui48-normalize",
        "ISBN_RECORDS": "isbn-10-13-convert",
        "ISSN_RECORDS": "issn-check-digit",
        "GTIN_CODES": "gtin-check-digit",
        "IBAN_RECORDS": "iban-normalize-validate",
        "ISIN_CODES": "isin-check-digit",
        "LEI_FILING": "lei-validate-extract",
        "NPI_RECORDS": "npi-check-digit",
        "NDC_CODES": "ndc-10-to-11",
        "ISO_WEEK_DATES": "iso-week-date",
    }
    return mapping.get(first)


def _v4_int(raw: str) -> int | None:
    ps = raw.split(".")
    if len(ps) != 4:
        return None
    acc = 0
    for p in ps:
        if not _OCTET_OR_PREFIX.fullmatch(p):
            return None
        v = int(p)
        if v > 255:
            return None
        acc = (acc << 8) | v
    return acc


def _v4_str(val: int) -> str:
    return f"{(val >> 24) & 255}.{(val >> 16) & 255}.{(val >> 8) & 255}.{val & 255}"


def _luhn(digits: str) -> int:
    tot = 0
    for idx, ch in enumerate(reversed(digits)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        tot += d
    return (10 - (tot % 10)) % 10


def _m97(s: str) -> int:
    remainder = 0
    for ch in s:
        digit = int(ch, 36)
        remainder = (remainder * (10 if digit < 10 else 100) + digit) % 97
    return remainder


def _ean13(d12: str) -> int:
    return (10 - (sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(d12)) % 10)) % 10


def _v6_u128(addr: str) -> int | None:
    if not addr or "%" in addr or "[" in addr or "]" in addr or ":::" in addr:
        return None
    has_dc = "::" in addr
    if has_dc:
        if addr.count("::") > 1:
            return None
        ls, rs = addr.split("::", 1)
        lp = ls.split(":") if ls else []
        rp = rs.split(":") if rs else []
    else:
        lp, rp = addr.split(":"), []

    def _side(parts: list[str], allow_v4: bool) -> list[int] | None:
        res: list[int] = []
        for idx, tok in enumerate(parts):
            if allow_v4 and idx == len(parts) - 1 and "." in tok:
                v4 = _v4_int(tok)
                if v4 is None:
                    return None
                res.extend([(v4 >> 16) & 0xFFFF, v4 & 0xFFFF])
            else:
                if not _HEX_GROUP_RE.fullmatch(tok):
                    return None
                res.append(int(tok, 16))
        return res

    lh = _side(lp, not has_dc)
    rh = _side(rp, has_dc)
    if lh is None or rh is None:
        return None
    if has_dc:
        miss = 8 - (len(lh) + len(rh))
        if miss < 1:
            return None
        hs = lh + ([0] * miss) + rh
    else:
        if len(lh) != 8:
            return None
        hs = lh
    acc = 0
    for h in hs:
        acc = (acc << 16) | h
    return acc


def _v6_canon(u128: int, keep_v4: bool = False) -> str:
    hs = [(u128 >> (16 * (7 - i))) & 0xFFFF for i in range(8)]
    if (hs[:5] == [0, 0, 0, 0, 0] and hs[5] == 0xFFFF) or keep_v4:
        v4s = _v4_str((hs[6] << 16) | hs[7])
        hd = hs[:6]
        bs = bl = 0
        cs, cl = -1, 0
        for i, h in enumerate(hd):
            if h == 0:
                if cs == -1:
                    cs, cl = i, 1
                else:
                    cl += 1
                if cl > bl:
                    bs, bl = cs, cl
            else:
                cs, cl = -1, 0
        if bl < 2:
            return ":".join(f"{h:x}" for h in hd) + ":" + v4s
        l = ":".join(f"{h:x}" for h in hd[:bs])
        r = ":".join(f"{h:x}" for h in hd[bs + bl :])
        return f"{l}::{r}:{v4s}" if r else f"{l}::{v4s}"
    bs = bl = 0
    cs = -1
    cl = 0
    for i, h in enumerate(hs):
        if h == 0:
            if cs == -1:
                cs, cl = i, 1
            else:
                cl += 1
            if cl > bl:
                bs, bl = cs, cl
        else:
            cs, cl = -1, 0
    if bl < 2:
        return ":".join(f"{h:x}" for h in hs)
    return f"{':'.join(f'{h:x}' for h in hs[:bs])}::{':'.join(f'{h:x}' for h in hs[bs + bl :])}"


def _recompute_cidr(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "CIDR_PLAN":
        return {"task_id": "cidr-subnet-calc", "status": "needs_more_data", "block": None, "vlsm_allocations": [], "errors": ["MISSING_CIDR_HEADER"]}
    blocks: list[str] = []
    reqs: list[tuple[str, int]] = []
    seen: set[str] = set()
    errors: list[str] = []
    for ln in lines[1:]:
        if ln.startswith("BLOCK:"):
            blocks.append(ln[6:].strip())
        elif ln.startswith("SUBNET:"):
            ps = ln[7:].strip().split()
            if len(ps) != 2 or not _HOST_COUNT.fullmatch(ps[1]):
                errors.append("INVALID_SUBNET_REQUEST")
                continue
            if ps[0] in seen:
                errors.append(f"DUPLICATE_SUBNET_NAME:{ps[0]}")
                continue
            seen.add(ps[0])
            reqs.append((ps[0], int(ps[1])))
        else:
            errors.append("UNKNOWN_CIDR_DIRECTIVE")
    if not blocks:
        return {"task_id": "cidr-subnet-calc", "status": "needs_more_data", "block": None, "vlsm_allocations": [], "errors": ["MISSING_CIDR_BLOCK"]}
    if len(blocks) > 1:
        errors.append("DUPLICATE_BLOCK")
    rb = blocks[0]
    if "/" not in rb:
        errors.append("INVALID_CIDR_BLOCK")
        return {"task_id": "cidr-subnet-calc", "status": "invalid", "block": None, "vlsm_allocations": [], "errors": sorted(set(errors))}
    ips, prs = rb.split("/", 1)
    ipi = _v4_int(ips)
    if ipi is None or len(prs) > 2 or not _OCTET_OR_PREFIX.fullmatch(prs) or int(prs) > 32:
        errors.append("INVALID_CIDR_BLOCK")
        return {"task_id": "cidr-subnet-calc", "status": "invalid", "block": None, "vlsm_allocations": [], "errors": sorted(set(errors))}
    pref = int(prs)
    mask = ((0xFFFFFFFF << (32 - pref)) & 0xFFFFFFFF) if pref > 0 else 0
    wild = mask ^ 0xFFFFFFFF
    net = ipi & mask
    bcast = net | wild
    tot = 1 << (32 - pref)
    if pref == 32:
        us, fu, lu = 1, net, net
    elif pref == 31:
        us, fu, lu = 2, net, bcast
    else:
        us, fu, lu = tot - 2, net + 1, bcast - 1
    binfo = {
        "input": rb,
        "cidr": f"{_v4_str(net)}/{pref}",
        "network": _v4_str(net),
        "broadcast": _v4_str(bcast),
        "netmask": _v4_str(mask),
        "wildcard": _v4_str(wild),
        "prefix_len": pref,
        "total_addresses": tot,
        "usable_hosts": us,
        "first_usable": _v4_str(fu),
        "last_usable": _v4_str(lu),
        "host_bits_nonzero": ipi != net,
    }
    allocs: list[dict[str, Any]] = []
    if reqs:
        sized: list[tuple[int, int, str, int, int]] = []
        for idx, (nm, h) in enumerate(reqs):
            k = max(2, (h + 1).bit_length())
            if k > 32:
                errors.append("VLSM_CAPACITY_EXCEEDED")
                continue
            sized.append((-(1 << k), idx, nm, h, 32 - k))
        sized.sort()
        cur = net
        end = bcast + 1
        for ns, _, nm, h, sp in sized:
            sz = -ns
            al = -(-cur // sz) * sz
            sb = al + sz - 1
            if al + sz > end:
                errors.append("VLSM_CAPACITY_EXCEEDED")
                continue
            sm = (0xFFFFFFFF << (32 - sp)) & 0xFFFFFFFF
            allocs.append({"name": nm, "requested_hosts": h, "cidr": f"{_v4_str(al)}/{sp}", "network": _v4_str(al), "broadcast": _v4_str(sb), "netmask": _v4_str(sm), "usable_hosts": sz - 2, "first_usable": _v4_str(al + 1), "last_usable": _v4_str(sb - 1)})
            cur = al + sz
    errs = sorted(set(errors))
    return {"task_id": "cidr-subnet-calc", "status": "invalid" if errs else "valid", "block": binfo, "vlsm_allocations": allocs, "errors": errs}


def _recompute_ipv6(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IPV6_LITERALS":
        return {"task_id": "ipv6-canonical-text", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_IPV6_LITERALS"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        ap = raw
        pl: int | None = None
        if "/" in raw:
            if raw.count("/") != 1:
                recs.append({"raw": raw, "valid": False, "canonical": None, "expanded": None, "prefix_len": None, "error": "INVALID_IPV6_PREFIX"})
                errors.append("INVALID_IPV6_PREFIX")
                ic += 1
                continue
            ap, ps = raw.split("/", 1)
            if not _OCTET_OR_PREFIX.fullmatch(ps) or int(ps) > 128:
                recs.append({"raw": raw, "valid": False, "canonical": None, "expanded": None, "prefix_len": None, "error": "INVALID_IPV6_PREFIX"})
                errors.append("INVALID_IPV6_PREFIX")
                ic += 1
                continue
            pl = int(ps)
        u = _v6_u128(ap)
        if u is None:
            recs.append({"raw": raw, "valid": False, "canonical": None, "expanded": None, "prefix_len": pl, "error": "INVALID_IPV6_LITERAL"})
            errors.append("INVALID_IPV6_LITERAL")
            ic += 1
            continue
        ca = _v6_canon(u, keep_v4=("." in ap))
        ex = ":".join(f"{(u >> (16 * (7 - i))) & 0xFFFF:04x}" for i in range(8))
        vc += 1
        recs.append({"raw": raw, "valid": True, "canonical": f"{ca}/{pl}" if pl is not None else ca, "expanded": ex, "prefix_len": pl, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "ipv6-canonical-text", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_mac(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "MAC_ADDRESSES":
        return {"task_id": "mac-eui48-normalize", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_MAC_ADDRESSES"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        if _MAC_COLON_RE.fullmatch(raw):
            h12 = raw.replace(":", "").lower()
        elif _MAC_HYPHEN_RE.fullmatch(raw):
            h12 = raw.replace("-", "").lower()
        elif _MAC_CISCO_RE.fullmatch(raw):
            h12 = raw.replace(".", "").lower()
        elif _MAC_BARE_RE.fullmatch(raw):
            h12 = raw.lower()
        else:
            recs.append({"raw": raw, "valid": False, "error": "INVALID_MAC_FORMAT"})
            errors.append("INVALID_MAC_FORMAT")
            ic += 1
            continue
        bs = [int(h12[i : i + 2], 16) for i in range(0, 12, 2)]
        cast = "broadcast" if all(b == 0xFF for b in bs) else ("multicast" if (bs[0] & 1) else "unicast")
        adm = "laa" if (bs[0] & 2) else "uaa"
        e64 = [bs[0], bs[1], bs[2], 0xFF, 0xFE, bs[3], bs[4], bs[5]]
        m64 = [bs[0] ^ 0x02, bs[1], bs[2], 0xFF, 0xFE, bs[3], bs[4], bs[5]]
        iid = 0
        for b in m64:
            iid = (iid << 8) | b
        vc += 1
        recs.append({"raw": raw, "valid": True, "canonical": ":".join(f"{b:02x}" for b in bs), "oui": ":".join(f"{b:02X}" for b in bs[:3]), "cast": cast, "admin": adm, "eui64": ":".join(f"{b:02x}" for b in e64), "modified_eui64": ":".join(f"{b:02x}" for b in m64), "link_local_ipv6": _v6_canon((0xFE80 << 112) | iid), "error": None})
    errs = sorted(set(errors))
    return {"task_id": "mac-eui48-normalize", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_isbn(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISBN_RECORDS":
        return {"task_id": "isbn-10-13-convert", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_ISBN_RECORDS"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        cl = re.sub(r"(?i)^ISBN(?:-10|-13)?\s*[: ]?\s*", "", raw, count=1).strip()
        if not cl or not _ISBN_ALLOWED_RE.fullmatch(cl) or cl.startswith("-") or cl.endswith("-") or "--" in cl:
            recs.append({"raw": raw, "valid": False, "input_kind": None, "isbn10": None, "isbn13": None, "expected_check": None, "error": "INVALID_ISBN_FORMAT"})
            errors.append("INVALID_ISBN_FORMAT")
            ic += 1
            continue
        cp = cl.replace("-", "").replace(" ", "").upper()
        if len(cp) == 10 and re.fullmatch(r"\d{9}[0-9X]", cp, re.ASCII):
            r = (11 - (sum((10 - i) * int(cp[i]) for i in range(9)) % 11)) % 11
            ec = "X" if r == 10 else str(r)
            if cp[9] != ec:
                recs.append({"raw": raw, "valid": False, "input_kind": "ISBN-10", "isbn10": None, "isbn13": None, "expected_check": ec, "error": "BAD_ISBN10_CHECK_DIGIT"})
                errors.append("BAD_ISBN10_CHECK_DIGIT")
                ic += 1
                continue
            b12 = "978" + cp[:9]
            vc += 1
            recs.append({"raw": raw, "valid": True, "input_kind": "ISBN-10", "isbn10": cp, "isbn13": f"{b12}{_ean13(b12)}", "expected_check": ec, "error": None})
        elif len(cp) == 13 and re.fullmatch(r"\d{13}", cp, re.ASCII):
            if not cp.startswith(("978", "979")):
                recs.append({"raw": raw, "valid": False, "input_kind": "ISBN-13", "isbn10": None, "isbn13": None, "expected_check": None, "error": "INVALID_ISBN_PREFIX"})
                errors.append("INVALID_ISBN_PREFIX")
                ic += 1
                continue
            ec = str(_ean13(cp[:12]))
            if cp[12] != ec:
                recs.append({"raw": raw, "valid": False, "input_kind": "ISBN-13", "isbn10": None, "isbn13": None, "expected_check": ec, "error": "BAD_ISBN13_CHECK_DIGIT"})
                errors.append("BAD_ISBN13_CHECK_DIGIT")
                ic += 1
                continue
            i10 = None
            if cp.startswith("978"):
                b9 = cp[3:12]
                r10 = (11 - (sum((10 - i) * int(b9[i]) for i in range(9)) % 11)) % 11
                i10 = b9 + ("X" if r10 == 10 else str(r10))
            vc += 1
            recs.append({"raw": raw, "valid": True, "input_kind": "ISBN-13", "isbn10": i10, "isbn13": cp, "expected_check": ec, "error": None})
        else:
            recs.append({"raw": raw, "valid": False, "input_kind": None, "isbn10": None, "isbn13": None, "expected_check": None, "error": "INVALID_ISBN_FORMAT"})
            errors.append("INVALID_ISBN_FORMAT")
            ic += 1
    errs = sorted(set(errors))
    return {"task_id": "isbn-10-13-convert", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_issn(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISSN_RECORDS":
        return {"task_id": "issn-check-digit", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_ISSN_RECORDS"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        m = _ISSN_BODY_RE.fullmatch(_ISSN_PREFIX_RE.sub("", raw).strip())
        if not m:
            recs.append({"raw": raw, "valid": False, "canonical": None, "ean13": None, "expected_check": None, "error": "INVALID_ISSN_FORMAT"})
            errors.append("INVALID_ISSN_FORMAT")
            ic += 1
            continue
        d7 = m.group(1) + m.group(2)
        ck = m.group(3).upper()
        r = -sum(weight * int(digit) for weight, digit in enumerate(reversed(d7), 2)) % 11
        ec = "X" if r == 10 else str(r)
        if ck != ec:
            recs.append({"raw": raw, "valid": False, "canonical": None, "ean13": None, "expected_check": ec, "error": "BAD_ISSN_CHECK_DIGIT"})
            errors.append("BAD_ISSN_CHECK_DIGIT")
            ic += 1
            continue
        eb = "977" + d7 + "00"
        vc += 1
        recs.append({"raw": raw, "valid": True, "canonical": f"{d7[:4]}-{d7[4:]}{ck}", "ean13": f"{eb}{_ean13(eb)}", "expected_check": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "issn-check-digit", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_gtin(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "GTIN_CODES":
        return {"task_id": "gtin-check-digit", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_GTIN_CODES"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        if not _GTIN_ALLOWED_RE.fullmatch(raw) or raw.startswith("-") or raw.endswith("-") or "--" in raw:
            recs.append({"raw": raw, "valid": False, "format": None, "gtin14": None, "expected_check": None, "error": "INVALID_GTIN_FORMAT"})
            errors.append("INVALID_GTIN_FORMAT")
            ic += 1
            continue
        ds = raw.replace("-", "").replace(" ", "")
        if len(ds) not in (8, 12, 13, 14):
            recs.append({"raw": raw, "valid": False, "format": None, "gtin14": None, "expected_check": None, "error": "INVALID_GTIN_LENGTH"})
            errors.append("INVALID_GTIN_LENGTH")
            ic += 1
            continue
        fmt = f"GTIN-{len(ds)}"
        w = sum(int(ch) * (3 if i % 2 == 0 else 1) for i, ch in enumerate(reversed(ds[:-1])))
        ec = str((10 - (w % 10)) % 10)
        if ds[-1] != ec:
            recs.append({"raw": raw, "valid": False, "format": fmt, "gtin14": None, "expected_check": ec, "error": "BAD_GTIN_CHECK_DIGIT"})
            errors.append("BAD_GTIN_CHECK_DIGIT")
            ic += 1
            continue
        vc += 1
        recs.append({"raw": raw, "valid": True, "format": fmt, "gtin14": ds.zfill(14), "expected_check": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "gtin-check-digit", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_iban(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IBAN_RECORDS":
        return {"task_id": "iban-normalize-validate", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_IBAN_RECORDS"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        if not raw.isascii() or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 " for ch in raw):
            recs.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": None, "error": "INVALID_IBAN_CHARS"})
            errors.append("INVALID_IBAN_CHARS")
            ic += 1
            continue
        cp = raw.replace(" ", "").upper()
        if not _IBAN_CHARS_RE.fullmatch(cp):
            recs.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": None, "error": "INVALID_IBAN_FORMAT"})
            errors.append("INVALID_IBAN_FORMAT")
            ic += 1
            continue
        cc = cp[:2]
        el = _IBAN_LEN.get(cc)
        if el is None:
            recs.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "UNKNOWN_IBAN_COUNTRY"})
            errors.append("UNKNOWN_IBAN_COUNTRY")
            ic += 1
            continue
        if len(cp) != el:
            recs.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "INVALID_IBAN_LENGTH"})
            errors.append("INVALID_IBAN_LENGTH")
            ic += 1
            continue
        bp = _IBAN_BBAN.get(cc)
        if bp is not None and not re.fullmatch(bp, cp[4:], re.ASCII):
            recs.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "INVALID_IBAN_FORMAT"})
            errors.append("INVALID_IBAN_FORMAT")
            ic += 1
            continue
        if not (2 <= int(cp[2:4]) <= 98) or _m97(cp[4:] + cp[:4]) != 1:
            recs.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "BAD_IBAN_MOD97"})
            errors.append("BAD_IBAN_MOD97")
            ic += 1
            continue
        vc += 1
        recs.append({"raw": raw, "valid": True, "electronic": cp, "print_format": " ".join(cp[i : i + 4] for i in range(0, len(cp), 4)), "country": cc, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "iban-normalize-validate", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_isin(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISIN_CODES":
        return {"task_id": "isin-check-digit", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_ISIN_CODES"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        up = raw.upper()
        m = _ISIN_RE.fullmatch(up)
        if not m:
            recs.append({"raw": raw, "valid": False, "canonical": None, "country": None, "nsin": None, "expected_check": None, "error": "INVALID_ISIN_FORMAT"})
            errors.append("INVALID_ISIN_FORMAT")
            ic += 1
            continue
        cc, nsin, ck = m.group(1), m.group(2), m.group(3)
        if cc not in _ISO_CC:
            recs.append({"raw": raw, "valid": False, "canonical": None, "country": cc, "nsin": nsin, "expected_check": None, "error": "UNKNOWN_ISIN_COUNTRY"})
            errors.append("UNKNOWN_ISIN_COUNTRY")
            ic += 1
            continue
        exp = "".join(str(ord(ch) - 55) if "A" <= ch <= "Z" else ch for ch in (cc + nsin))
        ec = str(_luhn(exp))
        if ck != ec:
            recs.append({"raw": raw, "valid": False, "canonical": None, "country": cc, "nsin": nsin, "expected_check": ec, "error": "BAD_ISIN_CHECK_DIGIT"})
            errors.append("BAD_ISIN_CHECK_DIGIT")
            ic += 1
            continue
        vc += 1
        recs.append({"raw": raw, "valid": True, "canonical": up, "country": cc, "nsin": nsin, "expected_check": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "isin-check-digit", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_lei(doc: str) -> dict[str, Any]:
    lines = [ln for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0].strip() != "LEI_FILING":
        return {"task_id": "lei-validate-extract", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_LEI_CANDIDATES"]}
    body = "\n".join(lines[1:])
    cands: list[str] = []
    seen: set[str] = set()
    for m in _LEI_LABEL_RE.finditer(body):
        t = m.group(1).upper()
        if t not in seen:
            seen.add(t)
            cands.append(t)
    for t in re.findall(r"[A-Za-z0-9-]+", body):
        if not _LEI_TOKEN_RE.fullmatch(t):
            continue
        if any("A" <= ch <= "Z" for ch in t) and t not in seen:
            seen.add(t)
            cands.append(t)
    if not cands:
        return {"task_id": "lei-validate-extract", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_LEI_CANDIDATES"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for t in cands:
        if not _LEI_STRICT_RE.fullmatch(t):
            recs.append({"lei": t, "valid": False, "lou": None, "reserved": None, "entity_id": None, "check_digits": None, "error": "INVALID_LEI_FORMAT"})
            errors.append("INVALID_LEI_FORMAT")
            ic += 1
            continue
        if not (2 <= int(t[18:20]) <= 98) or _m97(t) != 1:
            recs.append({"lei": t, "valid": False, "lou": t[:4], "reserved": t[4:6], "entity_id": t[6:18], "check_digits": t[18:20], "error": "BAD_LEI_MOD97"})
            errors.append("BAD_LEI_MOD97")
            ic += 1
            continue
        vc += 1
        recs.append({"lei": t, "valid": True, "lou": t[:4], "reserved": t[4:6], "entity_id": t[6:18], "check_digits": t[18:20], "error": None})
    errs = sorted(set(errors))
    return {"task_id": "lei-validate-extract", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_npi(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "NPI_RECORDS":
        return {"task_id": "npi-check-digit", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_NPI_RECORDS"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        if not _NPI_ALLOWED_RE.fullmatch(raw) or raw.startswith("-") or raw.endswith("-") or "--" in raw:
            recs.append({"raw": raw, "valid": False, "npi": None, "expected_check": None, "error": "INVALID_NPI_FORMAT"})
            errors.append("INVALID_NPI_FORMAT")
            ic += 1
            continue
        ds = raw.replace("-", "").replace(" ", "")
        if len(ds) != 10:
            recs.append({"raw": raw, "valid": False, "npi": None, "expected_check": None, "error": "INVALID_NPI_LENGTH"})
            errors.append("INVALID_NPI_LENGTH")
            ic += 1
            continue
        if ds[0] not in ("1", "2"):
            recs.append({"raw": raw, "valid": False, "npi": None, "expected_check": None, "error": "INVALID_NPI_PREFIX"})
            errors.append("INVALID_NPI_PREFIX")
            ic += 1
            continue
        ec = str(_luhn("80840" + ds[:9]))
        if ds[9] != ec:
            recs.append({"raw": raw, "valid": False, "npi": None, "expected_check": ec, "error": "BAD_NPI_CHECK_DIGIT"})
            errors.append("BAD_NPI_CHECK_DIGIT")
            ic += 1
            continue
        vc += 1
        recs.append({"raw": raw, "valid": True, "npi": ds, "expected_check": ec, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "npi-check-digit", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_ndc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "NDC_CODES":
        return {"task_id": "ndc-10-to-11", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_NDC_CODES"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        cl = _NDC_PREFIX_RE.sub("", raw).strip()
        if _NDC_BARE10_RE.fullmatch(cl):
            recs.append({"raw": raw, "valid": False, "input_format": None, "hipaa_11_hyphen": None, "hipaa_11_compact": None, "error": "AMBIGUOUS_UNHYPHENATED_NDC"})
            errors.append("AMBIGUOUS_UNHYPHENATED_NDC")
            ic += 1
            continue
        m = _NDC_SEG_RE.fullmatch(cl)
        if not m:
            recs.append({"raw": raw, "valid": False, "input_format": None, "hipaa_11_hyphen": None, "hipaa_11_compact": None, "error": "INVALID_NDC_FORMAT"})
            errors.append("INVALID_NDC_FORMAT")
            ic += 1
            continue
        a, b, c = m.group(1), m.group(2), m.group(3)
        sh = (len(a), len(b), len(c))
        if sh == (4, 4, 2):
            p1, p2, p3, fmt = "0" + a, b, c, "4-4-2"
        elif sh == (5, 3, 2):
            p1, p2, p3, fmt = a, "0" + b, c, "5-3-2"
        elif sh == (5, 4, 1):
            p1, p2, p3, fmt = a, b, "0" + c, "5-4-1"
        elif sh == (5, 4, 2):
            p1, p2, p3, fmt = a, b, c, "5-4-2"
        else:
            recs.append({"raw": raw, "valid": False, "input_format": None, "hipaa_11_hyphen": None, "hipaa_11_compact": None, "error": "INVALID_NDC_LAYOUT"})
            errors.append("INVALID_NDC_LAYOUT")
            ic += 1
            continue
        vc += 1
        recs.append({"raw": raw, "valid": True, "input_format": fmt, "hipaa_11_hyphen": f"{p1}-{p2}-{p3}", "hipaa_11_compact": f"{p1}{p2}{p3}", "error": None})
    errs = sorted(set(errors))
    return {"task_id": "ndc-10-to-11", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


def _recompute_iso_week(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISO_WEEK_DATES":
        return {"task_id": "iso-week-date", "status": "needs_more_data", "total": 0, "valid_count": 0, "invalid_count": 0, "records": [], "errors": ["NO_DATE_RECORDS"]}
    recs: list[dict[str, Any]] = []
    errors: list[str] = []
    vc = ic = 0
    for raw in lines[1:]:
        ps = raw.split()
        if len(ps) != 2 or ps[0] not in ("GREGORIAN", "WEEK", "ORDINAL"):
            recs.append({"raw": raw, "valid": False, "error": "UNKNOWN_DATE_OP"})
            errors.append("UNKNOWN_DATE_OP")
            ic += 1
            continue
        op, val = ps
        dt: datetime.date | None = None
        ec = "INVALID_DATE_VALUE"
        if op == "GREGORIAN":
            ec = "INVALID_GREGORIAN_DATE"
            m = _GREG_RE.fullmatch(val)
            if m:
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if 1 <= y <= 9999:
                    try:
                        dt = datetime.date(y, mo, d)
                    except ValueError:
                        dt = None
        elif op == "WEEK":
            ec = "INVALID_ISO_WEEK_DATE"
            m = _ISOWEEK_RE.fullmatch(val)
            if m:
                iy, iw, wd = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if 1 <= iy <= 9999 and 1 <= wd <= 7 and 1 <= iw <= datetime.date(iy, 12, 28).isocalendar().week:
                    try:
                        dt = datetime.date.fromisocalendar(iy, iw, wd)
                    except ValueError:
                        dt = None
        elif op == "ORDINAL":
            ec = "INVALID_ORDINAL_DATE"
            m = _ORDINAL_RE.fullmatch(val)
            if m:
                y, doy = int(m.group(1)), int(m.group(2))
                lp = (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
                if 1 <= y <= 9999 and 1 <= doy <= (366 if lp else 365):
                    dt = datetime.date(y, 1, 1) + datetime.timedelta(days=doy - 1)
        if dt is None:
            recs.append({"raw": raw, "op": op, "valid": False, "error": ec})
            errors.append(ec)
            ic += 1
            continue
        iso = dt.isocalendar()
        doy = (dt - datetime.date(dt.year, 1, 1)).days + 1
        lp = (dt.year % 4 == 0 and dt.year % 100 != 0) or (dt.year % 400 == 0)
        vc += 1
        recs.append({"raw": raw, "op": op, "valid": True, "gregorian": dt.isoformat(), "iso_week": f"{iso.year:04d}-W{iso.week:02d}-{iso.weekday}", "ordinal": f"{dt.year:04d}-{doy:03d}", "iso_year": iso.year, "iso_week_num": iso.week, "iso_weekday": iso.weekday, "weekday_name": _WDAYS[iso.weekday - 1], "is_leap_year": lp, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "iso-week-date", "status": "invalid" if errs else "valid", "total": len(recs), "valid_count": vc, "invalid_count": ic, "records": recs, "errors": errs}


RECOMPUTERS = {
    "cidr-subnet-calc": _recompute_cidr,
    "ipv6-canonical-text": _recompute_ipv6,
    "mac-eui48-normalize": _recompute_mac,
    "isbn-10-13-convert": _recompute_isbn,
    "issn-check-digit": _recompute_issn,
    "gtin-check-digit": _recompute_gtin,
    "iban-normalize-validate": _recompute_iban,
    "isin-check-digit": _recompute_isin,
    "lei-validate-extract": _recompute_lei,
    "npi-check-digit": _recompute_npi,
    "ndc-10-to-11": _recompute_ndc,
    "iso-week-date": _recompute_iso_week,
}


def _consistent(result: dict[str, Any]) -> bool:
    """Verify independently after strict comparison establishes the output shape."""
    if result["task_id"] == "cidr-subnet-calc" and result["block"]:
        block = result["block"]
        cursor, last = _v4_int(block["network"]), _v4_int(block["broadcast"])
        if cursor is None or last is None or last - cursor + 1 != block["total_addresses"]:
            return False
        for row in result["vlsm_allocations"]:
            a, b = _v4_int(row["network"]), _v4_int(row["broadcast"])
            if a is None or b is None or not cursor <= a <= b <= last:
                return False
            width = b - a + 1
            if width & (width - 1) or a % width or not 0 < row["requested_hosts"] <= width - 2:
                return False
            cursor = b + 1
    if result["task_id"] == "ipv6-canonical-text":
        for row in result["records"]:
            if row["valid"]:
                value = int(row["expanded"].replace(":", ""), 16)
                if any(_v6_u128(row[key].partition("/")[0]) != value for key in ("raw", "canonical")):
                    return False
    return True


def check_runtime(case_input: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: output must be a non-empty JSON payload."]
    try:
        actual = _strict_loads(text)
    except ValueError:
        return ["FIX: output must be RFC 8259 JSON without markdown fences."]
    if not isinstance(actual, dict):
        return ["FIX: output must be a top-level JSON mapping."]
    tid = actual.get("task_id")
    if not isinstance(tid, str) or tid not in RECOMPUTERS:
        return ["FIX: choose one exact task_id from the routing table."]
    if not isinstance(case_input, str):
        return ["FIX: source artifact must be plain text."]
    detected = _detect(case_input)
    if detected is not None and detected != tid:
        return ["FIX: task_id does not match the input banner; re-check the routing table."]
    computed = RECOMPUTERS[detected or tid](case_input)
    if _canonical_json(actual) != _canonical_json(computed):
        return ["FIX: copy the input text verbatim between BEGIN_DOC and END_DOC without modifying any character or line."]
    if not _consistent(actual):
        return ["FIX: verify address ranges and representations against the input."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: expected payload missing or malformed."]
    if _canonical_json(_strict_loads(output.strip())) != _canonical_json(expected):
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
