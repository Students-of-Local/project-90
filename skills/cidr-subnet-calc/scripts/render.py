#!/usr/bin/env python3
"""Deterministic renderer for the 12-standard raw network/identifier/financial/calendar suite.

Reads a raw TASK / BEGIN_DOC / END_DOC envelope from --input (raw UTF-8 bytes) and emits
canonical compact RFC 8259 JSON for the target standard. No external libraries; pure stdlib.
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
    "cidr-subnet-calc",
    "ipv6-canonical-text",
    "mac-eui48-normalize",
    "isbn-10-13-convert",
    "issn-check-digit",
    "gtin-check-digit",
    "iban-normalize-validate",
    "isin-check-digit",
    "lei-validate-extract",
    "npi-check-digit",
    "ndc-10-to-11",
    "iso-week-date",
)

_ASCII_INT_RE = re.compile(r"^(?:0|[1-9]\d*)$", re.ASCII)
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
_LEI_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9-])[A-Z0-9]{18}[0-9]{2}(?![A-Za-z0-9-])", re.ASCII)
_NPI_ALLOWED_RE = re.compile(r"^[0-9 -]+$", re.ASCII)
_NDC_PREFIX_RE = re.compile(r"(?i)^NDC\s*[: ]?\s*", re.ASCII)
_NDC_SEG_RE = re.compile(r"^(\d+)-(\d+)-(\d+)$", re.ASCII)
_NDC_BARE10_RE = re.compile(r"^\d{10}$", re.ASCII)
_GREG_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$", re.ASCII)
_ISOWEEK_RE = re.compile(r"^(\d{4})-W(\d{2})-(\d)$", re.ASCII)
_ORDINAL_RE = re.compile(r"^(\d{4})-(\d{3})$", re.ASCII)

_IBAN_LENGTHS: dict[str, int] = {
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

_IBAN_BBAN_PAT: dict[str, str] = {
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

_ISO3166_AND_XS = frozenset(
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ "
    "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR "
    "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP "
    "KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT "
    "MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW "
    "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG "
    "UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW XS".split()
)

_WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class EnvelopeError(ValueError):
    pass


def _parse_envelope(raw: str) -> tuple[str, str]:
    lines = raw.splitlines(keepends=True)
    if (len(lines) < 3 or not lines[0].startswith("TASK:")
            or lines[1].strip() != "BEGIN_DOC" or lines[-1].strip() != "END_DOC"
            or any(line.strip() in {"BEGIN_DOC", "END_DOC"} or line.strip().startswith("TASK:")
                   for line in lines[2:-1])):
        raise EnvelopeError(
            "FIX: Return one block only. Start with TASK: <id>, then BEGIN_DOC, "
            "then the original input. Finish with END_DOC on its own line and stop."
        )
    task_id = lines[0][len("TASK:"):].strip()
    if task_id not in TASKS:
        raise EnvelopeError("FIX: unknown TASK id; choose one exact id from: " + ", ".join(TASKS))
    body = "".join(lines[2:-1])
    if body.endswith("\r\n"):
        body = body[:-2]
    elif body.endswith("\n"):
        body = body[:-1]
    return task_id, body


def _parse_ipv4_strict(raw: str) -> int | None:
    parts = raw.split(".")
    if len(parts) != 4:
        return None
    acc = 0
    for part in parts:
        if len(part) > 3 or not _ASCII_INT_RE.fullmatch(part):
            return None
        val = int(part)
        if val > 255:
            return None
        acc = (acc << 8) | val
    return acc


def _fmt_ipv4(val: int) -> str:
    return f"{(val >> 24) & 255}.{(val >> 16) & 255}.{(val >> 8) & 255}.{val & 255}"


def _luhn_check_digit(payload_digits: str) -> int:
    total = 0
    for idx, ch in enumerate(reversed(payload_digits)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - (total % 10)) % 10


def _mod97_str(alnum: str) -> int:
    expanded: list[str] = []
    for ch in alnum:
        if "0" <= ch <= "9":
            expanded.append(ch)
        else:
            expanded.append(str(ord(ch) - 55))
    return int("".join(expanded)) % 97


def _ean13_check_digit(digits12: str) -> int:
    total = 0
    for idx, ch in enumerate(digits12):
        total += int(ch) * (1 if idx % 2 == 0 else 3)
    return (10 - (total % 10)) % 10


# --- 1. IPv4 CIDR & VLSM subnet calculator ---
def _render_cidr(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "CIDR_PLAN":
        return {
            "task_id": "cidr-subnet-calc",
            "status": "needs_more_data",
            "block": None,
            "vlsm_allocations": [],
            "errors": ["MISSING_CIDR_HEADER"],
        }
    blocks: list[str] = []
    subnet_reqs: list[tuple[str, int]] = []
    seen_names: set[str] = set()
    errors: list[str] = []
    for ln in lines[1:]:
        if ln.startswith("BLOCK:"):
            blocks.append(ln[len("BLOCK:") :].strip())
        elif ln.startswith("SUBNET:"):
            parts = ln[len("SUBNET:") :].strip().split()
            if len(parts) != 2 or len(parts[1]) > 10 or not _ASCII_INT_RE.fullmatch(parts[1]) or int(parts[1]) < 1:
                errors.append("INVALID_SUBNET_REQUEST")
                continue
            name, hosts = parts[0], int(parts[1])
            if name in seen_names:
                errors.append(f"DUPLICATE_SUBNET_NAME:{name}")
                continue
            seen_names.add(name)
            subnet_reqs.append((name, hosts))
        else:
            errors.append("UNKNOWN_CIDR_DIRECTIVE")
    if not blocks:
        return {
            "task_id": "cidr-subnet-calc",
            "status": "needs_more_data",
            "block": None,
            "vlsm_allocations": [],
            "errors": ["MISSING_CIDR_BLOCK"],
        }
    if len(blocks) > 1:
        errors.append("DUPLICATE_BLOCK")

    raw_block = blocks[0]
    if "/" not in raw_block:
        errors.append("INVALID_CIDR_BLOCK")
        return {
            "task_id": "cidr-subnet-calc",
            "status": "invalid",
            "block": None,
            "vlsm_allocations": [],
            "errors": sorted(set(errors)),
        }
    ip_s, pref_s = raw_block.split("/", 1)
    ip_int = _parse_ipv4_strict(ip_s)
    if ip_int is None or len(pref_s) > 2 or not _ASCII_INT_RE.fullmatch(pref_s) or int(pref_s) > 32:
        errors.append("INVALID_CIDR_BLOCK")
        return {
            "task_id": "cidr-subnet-calc",
            "status": "invalid",
            "block": None,
            "vlsm_allocations": [],
            "errors": sorted(set(errors)),
        }
    prefix = int(pref_s)
    mask = ((0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF) if prefix > 0 else 0
    wildcard = mask ^ 0xFFFFFFFF
    network = ip_int & mask
    broadcast = network | wildcard
    total = 1 << (32 - prefix)
    if prefix == 32:
        usable, first_u, last_u = 1, network, network
    elif prefix == 31:
        usable, first_u, last_u = 2, network, broadcast
    else:
        usable, first_u, last_u = total - 2, network + 1, broadcast - 1

    block_info = {
        "input": raw_block,
        "cidr": f"{_fmt_ipv4(network)}/{prefix}",
        "network": _fmt_ipv4(network),
        "broadcast": _fmt_ipv4(broadcast),
        "netmask": _fmt_ipv4(mask),
        "wildcard": _fmt_ipv4(wildcard),
        "prefix_len": prefix,
        "total_addresses": total,
        "usable_hosts": usable,
        "first_usable": _fmt_ipv4(first_u),
        "last_usable": _fmt_ipv4(last_u),
        "host_bits_nonzero": ip_int != network,
    }

    vlsm_allocations: list[dict[str, Any]] = []
    if subnet_reqs:
        sized: list[tuple[int, int, str, int, int]] = []
        for order_idx, (name, hosts) in enumerate(subnet_reqs):
            k = 2
            while (1 << k) - 2 < hosts:
                k += 1
                if k > 32:
                    break
            if k > 32:
                errors.append("VLSM_CAPACITY_EXCEEDED")
                continue
            sized.append((-(1 << k), order_idx, name, hosts, 32 - k))
        sized.sort()
        cursor = network
        block_end = broadcast + 1
        for neg_size, _, name, hosts, sub_pref in sized:
            sub_size = -neg_size
            aligned = (cursor + sub_size - 1) & ~(sub_size - 1)
            sub_bcast = aligned + sub_size - 1
            if aligned + sub_size > block_end:
                errors.append("VLSM_CAPACITY_EXCEEDED")
                continue
            sub_mask = (0xFFFFFFFF << (32 - sub_pref)) & 0xFFFFFFFF
            vlsm_allocations.append(
                {
                    "name": name,
                    "requested_hosts": hosts,
                    "cidr": f"{_fmt_ipv4(aligned)}/{sub_pref}",
                    "network": _fmt_ipv4(aligned),
                    "broadcast": _fmt_ipv4(sub_bcast),
                    "netmask": _fmt_ipv4(sub_mask),
                    "usable_hosts": sub_size - 2,
                    "first_usable": _fmt_ipv4(aligned + 1),
                    "last_usable": _fmt_ipv4(sub_bcast - 1),
                }
            )
            cursor = aligned + sub_size

    errs = sorted(set(errors))
    return {
        "task_id": "cidr-subnet-calc",
        "status": "invalid" if errs else "valid",
        "block": block_info,
        "vlsm_allocations": vlsm_allocations,
        "errors": errs,
    }


# --- 2. IPv6 RFC 5952 canonical text ---
def _parse_ipv6_u128(addr: str) -> int | None:
    if not addr or "%" in addr or "[" in addr or "]" in addr:
        return None
    if ":::" in addr:
        return None
    if "::" in addr:
        if addr.count("::") > 1:
            return None
        left_s, right_s = addr.split("::", 1)
        left_parts = left_s.split(":") if left_s else []
        right_parts = right_s.split(":") if right_s else []
    else:
        left_parts = addr.split(":")
        right_parts = []

    def _expand_side(parts: list[str], allow_v4_tail: bool) -> list[int] | None:
        out: list[int] = []
        for idx, tok in enumerate(parts):
            if allow_v4_tail and idx == len(parts) - 1 and "." in tok:
                v4 = _parse_ipv4_strict(tok)
                if v4 is None:
                    return None
                out.append((v4 >> 16) & 0xFFFF)
                out.append(v4 & 0xFFFF)
            else:
                if not _HEX_GROUP_RE.fullmatch(tok):
                    return None
                out.append(int(tok, 16))
        return out

    has_dcolon = "::" in addr
    left_h = _expand_side(left_parts, allow_v4_tail=(not has_dcolon))
    right_h = _expand_side(right_parts, allow_v4_tail=has_dcolon)
    if left_h is None or right_h is None:
        return None
    if has_dcolon:
        missing = 8 - (len(left_h) + len(right_h))
        if missing < 1:
            return None
        hextets = left_h + ([0] * missing) + right_h
    else:
        if len(left_h) != 8:
            return None
        hextets = left_h
    val = 0
    for h in hextets:
        val = (val << 16) | h
    return val


def _format_ipv6_rfc5952(u128: int, keep_v4: bool = False) -> str:
    hextets = [(u128 >> (16 * (7 - i))) & 0xFFFF for i in range(8)]
    if (hextets[:5] == [0, 0, 0, 0, 0] and hextets[5] == 0xFFFF) or keep_v4:
        v4_str = _fmt_ipv4((hextets[6] << 16) | hextets[7])
        head = hextets[:6]
        best_start = -1
        best_len = 0
        cur_start = -1
        cur_len = 0
        for idx, h in enumerate(head):
            if h == 0:
                if cur_start == -1:
                    cur_start = idx
                    cur_len = 1
                else:
                    cur_len += 1
                if cur_len > best_len:
                    best_start = cur_start
                    best_len = cur_len
            else:
                cur_start = -1
                cur_len = 0
        if best_len < 2:
            return ":".join(f"{h:x}" for h in head) + ":" + v4_str
        left = ":".join(f"{h:x}" for h in head[:best_start])
        right = ":".join(f"{h:x}" for h in head[best_start + best_len :])
        if right:
            return f"{left}::{right}:{v4_str}"
        return f"{left}::{v4_str}"
    best_start = -1
    best_len = 0
    cur_start = -1
    cur_len = 0
    for idx, h in enumerate(hextets):
        if h == 0:
            if cur_start == -1:
                cur_start = idx
                cur_len = 1
            else:
                cur_len += 1
            if cur_len > best_len:
                best_start = cur_start
                best_len = cur_len
        else:
            cur_start = -1
            cur_len = 0
    if best_len < 2:
        return ":".join(f"{h:x}" for h in hextets)
    left = ":".join(f"{h:x}" for h in hextets[:best_start])
    right = ":".join(f"{h:x}" for h in hextets[best_start + best_len :])
    return f"{left}::{right}"


def _render_ipv6(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IPV6_LITERALS":
        return {
            "task_id": "ipv6-canonical-text",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_IPV6_LITERALS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        addr_part = raw
        prefix_len: int | None = None
        if "/" in raw:
            if raw.count("/") != 1:
                records.append({"raw": raw, "valid": False, "canonical": None, "expanded": None, "prefix_len": None, "error": "INVALID_IPV6_PREFIX"})
                errors.append("INVALID_IPV6_PREFIX")
                invalid_count += 1
                continue
            addr_part, pref_s = raw.split("/", 1)
            if len(pref_s) > 3 or not _ASCII_INT_RE.fullmatch(pref_s) or int(pref_s) > 128:
                records.append({"raw": raw, "valid": False, "canonical": None, "expanded": None, "prefix_len": None, "error": "INVALID_IPV6_PREFIX"})
                errors.append("INVALID_IPV6_PREFIX")
                invalid_count += 1
                continue
            prefix_len = int(pref_s)
        u128 = _parse_ipv6_u128(addr_part)
        if u128 is None:
            records.append({"raw": raw, "valid": False, "canonical": None, "expanded": None, "prefix_len": prefix_len, "error": "INVALID_IPV6_LITERAL"})
            errors.append("INVALID_IPV6_LITERAL")
            invalid_count += 1
            continue
        canon_addr = _format_ipv6_rfc5952(u128, keep_v4=("." in addr_part))
        expanded_addr = ":".join(f"{(u128 >> (16 * (7 - i))) & 0xFFFF:04x}" for i in range(8))
        canon = f"{canon_addr}/{prefix_len}" if prefix_len is not None else canon_addr
        valid_count += 1
        records.append(
            {
                "raw": raw,
                "valid": True,
                "canonical": canon,
                "expanded": expanded_addr,
                "prefix_len": prefix_len,
                "error": None,
            }
        )
    errs = sorted(set(errors))
    return {
        "task_id": "ipv6-canonical-text",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 3. IEEE 802 MAC / EUI-48 & SLAAC EUI-64 ---
def _render_mac(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "MAC_ADDRESSES":
        return {
            "task_id": "mac-eui48-normalize",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_MAC_ADDRESSES"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        if _MAC_COLON_RE.fullmatch(raw):
            hex12 = raw.replace(":", "").lower()
        elif _MAC_HYPHEN_RE.fullmatch(raw):
            hex12 = raw.replace("-", "").lower()
        elif _MAC_CISCO_RE.fullmatch(raw):
            hex12 = raw.replace(".", "").lower()
        elif _MAC_BARE_RE.fullmatch(raw):
            hex12 = raw.lower()
        else:
            records.append({"raw": raw, "valid": False, "error": "INVALID_MAC_FORMAT"})
            errors.append("INVALID_MAC_FORMAT")
            invalid_count += 1
            continue
        octets = [int(hex12[i : i + 2], 16) for i in range(0, 12, 2)]
        canon = ":".join(f"{b:02x}" for b in octets)
        oui = ":".join(f"{b:02X}" for b in octets[:3])
        if all(b == 0xFF for b in octets):
            cast = "broadcast"
        elif octets[0] & 1:
            cast = "multicast"
        else:
            cast = "unicast"
        admin = "laa" if (octets[0] & 2) else "uaa"
        eui64_bytes = [octets[0], octets[1], octets[2], 0xFF, 0xFE, octets[3], octets[4], octets[5]]
        mod_bytes = [octets[0] ^ 0x02, octets[1], octets[2], 0xFF, 0xFE, octets[3], octets[4], octets[5]]
        eui64_s = ":".join(f"{b:02x}" for b in eui64_bytes)
        mod_s = ":".join(f"{b:02x}" for b in mod_bytes)
        iid_u64 = 0
        for b in mod_bytes:
            iid_u64 = (iid_u64 << 8) | b
        link_local = _format_ipv6_rfc5952((0xFE80 << 112) | iid_u64)
        valid_count += 1
        records.append(
            {
                "raw": raw,
                "valid": True,
                "canonical": canon,
                "oui": oui,
                "cast": cast,
                "admin": admin,
                "eui64": eui64_s,
                "modified_eui64": mod_s,
                "link_local_ipv6": link_local,
                "error": None,
            }
        )
    errs = sorted(set(errors))
    return {
        "task_id": "mac-eui48-normalize",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 4. ISO 2108 ISBN-10 <-> ISBN-13 ---
def _render_isbn(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISBN_RECORDS":
        return {
            "task_id": "isbn-10-13-convert",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_ISBN_RECORDS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        cleaned = re.sub(r"(?i)^ISBN(?:-10|-13)?\s*[: ]?\s*", "", raw, count=1).strip()
        if (
            not cleaned
            or not _ISBN_ALLOWED_RE.fullmatch(cleaned)
            or cleaned.startswith("-")
            or cleaned.endswith("-")
            or "--" in cleaned
        ):
            records.append({"raw": raw, "valid": False, "input_kind": None, "isbn10": None, "isbn13": None, "expected_check": None, "error": "INVALID_ISBN_FORMAT"})
            errors.append("INVALID_ISBN_FORMAT")
            invalid_count += 1
            continue
        compact = cleaned.replace("-", "").replace(" ", "").upper()
        if len(compact) == 10 and re.fullmatch(r"\d{9}[0-9X]", compact, re.ASCII):
            s = sum((10 - i) * int(compact[i]) for i in range(9))
            rem = (11 - (s % 11)) % 11
            exp_ck = "X" if rem == 10 else str(rem)
            if compact[9] != exp_ck:
                records.append({"raw": raw, "valid": False, "input_kind": "ISBN-10", "isbn10": None, "isbn13": None, "expected_check": exp_ck, "error": "BAD_ISBN10_CHECK_DIGIT"})
                errors.append("BAD_ISBN10_CHECK_DIGIT")
                invalid_count += 1
                continue
            body12 = "978" + compact[:9]
            ck13 = _ean13_check_digit(body12)
            valid_count += 1
            records.append({"raw": raw, "valid": True, "input_kind": "ISBN-10", "isbn10": compact, "isbn13": f"{body12}{ck13}", "expected_check": exp_ck, "error": None})
        elif len(compact) == 13 and re.fullmatch(r"\d{13}", compact, re.ASCII):
            if not compact.startswith(("978", "979")):
                records.append({"raw": raw, "valid": False, "input_kind": "ISBN-13", "isbn10": None, "isbn13": None, "expected_check": None, "error": "INVALID_ISBN_PREFIX"})
                errors.append("INVALID_ISBN_PREFIX")
                invalid_count += 1
                continue
            exp_ck = str(_ean13_check_digit(compact[:12]))
            if compact[12] != exp_ck:
                records.append({"raw": raw, "valid": False, "input_kind": "ISBN-13", "isbn10": None, "isbn13": None, "expected_check": exp_ck, "error": "BAD_ISBN13_CHECK_DIGIT"})
                errors.append("BAD_ISBN13_CHECK_DIGIT")
                invalid_count += 1
                continue
            isbn10: str | None = None
            if compact.startswith("978"):
                b9 = compact[3:12]
                s10 = sum((10 - i) * int(b9[i]) for i in range(9))
                r10 = (11 - (s10 % 11)) % 11
                isbn10 = b9 + ("X" if r10 == 10 else str(r10))
            valid_count += 1
            records.append({"raw": raw, "valid": True, "input_kind": "ISBN-13", "isbn10": isbn10, "isbn13": compact, "expected_check": exp_ck, "error": None})
        else:
            records.append({"raw": raw, "valid": False, "input_kind": None, "isbn10": None, "isbn13": None, "expected_check": None, "error": "INVALID_ISBN_FORMAT"})
            errors.append("INVALID_ISBN_FORMAT")
            invalid_count += 1
    errs = sorted(set(errors))
    return {
        "task_id": "isbn-10-13-convert",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 5. ISO 3297 ISSN Mod-11 & EAN-13 977 ---
def _render_issn(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISSN_RECORDS":
        return {
            "task_id": "issn-check-digit",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_ISSN_RECORDS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        body = _ISSN_PREFIX_RE.sub("", raw).strip()
        m = _ISSN_BODY_RE.fullmatch(body)
        if not m:
            records.append({"raw": raw, "valid": False, "canonical": None, "ean13": None, "expected_check": None, "error": "INVALID_ISSN_FORMAT"})
            errors.append("INVALID_ISSN_FORMAT")
            invalid_count += 1
            continue
        d7 = m.group(1) + m.group(2)
        ck = m.group(3).upper()
        s = sum((8 - i) * int(d7[i]) for i in range(7))
        rem = (11 - (s % 11)) % 11
        exp_ck = "X" if rem == 10 else str(rem)
        if ck != exp_ck:
            records.append({"raw": raw, "valid": False, "canonical": None, "ean13": None, "expected_check": exp_ck, "error": "BAD_ISSN_CHECK_DIGIT"})
            errors.append("BAD_ISSN_CHECK_DIGIT")
            invalid_count += 1
            continue
        canon = f"{d7[:4]}-{d7[4:]}{ck}"
        ean_body = "977" + d7 + "00"
        ean13 = f"{ean_body}{_ean13_check_digit(ean_body)}"
        valid_count += 1
        records.append({"raw": raw, "valid": True, "canonical": canon, "ean13": ean13, "expected_check": exp_ck, "error": None})
    errs = sorted(set(errors))
    return {
        "task_id": "issn-check-digit",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 6. GS1 GTIN-8/12/13/14 Mod-10 & GTIN-14 pad ---
def _render_gtin(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "GTIN_CODES":
        return {
            "task_id": "gtin-check-digit",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_GTIN_CODES"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        if not _GTIN_ALLOWED_RE.fullmatch(raw) or raw.startswith("-") or raw.endswith("-") or "--" in raw:
            records.append({"raw": raw, "valid": False, "format": None, "gtin14": None, "expected_check": None, "error": "INVALID_GTIN_FORMAT"})
            errors.append("INVALID_GTIN_FORMAT")
            invalid_count += 1
            continue
        digits = raw.replace("-", "").replace(" ", "")
        if len(digits) not in (8, 12, 13, 14):
            records.append({"raw": raw, "valid": False, "format": None, "gtin14": None, "expected_check": None, "error": "INVALID_GTIN_LENGTH"})
            errors.append("INVALID_GTIN_LENGTH")
            invalid_count += 1
            continue
        fmt = f"GTIN-{len(digits)}"
        payload = digits[:-1]
        weighted = 0
        for idx, ch in enumerate(reversed(payload)):
            weighted += int(ch) * (3 if idx % 2 == 0 else 1)
        exp_ck = str((10 - (weighted % 10)) % 10)
        if digits[-1] != exp_ck:
            records.append({"raw": raw, "valid": False, "format": fmt, "gtin14": None, "expected_check": exp_ck, "error": "BAD_GTIN_CHECK_DIGIT"})
            errors.append("BAD_GTIN_CHECK_DIGIT")
            invalid_count += 1
            continue
        valid_count += 1
        records.append({"raw": raw, "valid": True, "format": fmt, "gtin14": digits.zfill(14), "expected_check": exp_ck, "error": None})
    errs = sorted(set(errors))
    return {
        "task_id": "gtin-check-digit",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 7. ISO 13616 IBAN cleaner, length check & Mod-97-10 ---
def _render_iban(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "IBAN_RECORDS":
        return {
            "task_id": "iban-normalize-validate",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_IBAN_RECORDS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        if not raw.isascii() or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 " for ch in raw):
            records.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": None, "error": "INVALID_IBAN_CHARS"})
            errors.append("INVALID_IBAN_CHARS")
            invalid_count += 1
            continue
        compact = raw.replace(" ", "").upper()
        if not _IBAN_CHARS_RE.fullmatch(compact):
            records.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": None, "error": "INVALID_IBAN_FORMAT"})
            errors.append("INVALID_IBAN_FORMAT")
            invalid_count += 1
            continue
        cc = compact[:2]
        exp_len = _IBAN_LENGTHS.get(cc)
        if exp_len is None:
            records.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "UNKNOWN_IBAN_COUNTRY"})
            errors.append("UNKNOWN_IBAN_COUNTRY")
            invalid_count += 1
            continue
        if len(compact) != exp_len:
            records.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "INVALID_IBAN_LENGTH"})
            errors.append("INVALID_IBAN_LENGTH")
            invalid_count += 1
            continue
        bban_pat = _IBAN_BBAN_PAT.get(cc)
        if bban_pat is not None and not re.fullmatch(bban_pat, compact[4:], re.ASCII):
            records.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "INVALID_IBAN_FORMAT"})
            errors.append("INVALID_IBAN_FORMAT")
            invalid_count += 1
            continue
        ck_num = int(compact[2:4])
        if not (2 <= ck_num <= 98) or _mod97_str(compact[4:] + compact[:4]) != 1:
            records.append({"raw": raw, "valid": False, "electronic": None, "print_format": None, "country": cc, "error": "BAD_IBAN_MOD97"})
            errors.append("BAD_IBAN_MOD97")
            invalid_count += 1
            continue
        pfmt = " ".join(compact[i : i + 4] for i in range(0, len(compact), 4))
        valid_count += 1
        records.append({"raw": raw, "valid": True, "electronic": compact, "print_format": pfmt, "country": cc, "error": None})
    errs = sorted(set(errors))
    return {
        "task_id": "iban-normalize-validate",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 8. ISO 6166 ISIN Luhn Mod-10 ---
def _render_isin(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISIN_CODES":
        return {
            "task_id": "isin-check-digit",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_ISIN_CODES"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        up = raw.upper()
        m = _ISIN_RE.fullmatch(up)
        if not m:
            records.append({"raw": raw, "valid": False, "canonical": None, "country": None, "nsin": None, "expected_check": None, "error": "INVALID_ISIN_FORMAT"})
            errors.append("INVALID_ISIN_FORMAT")
            invalid_count += 1
            continue
        cc, nsin, ck = m.group(1), m.group(2), m.group(3)
        if cc not in _ISO3166_AND_XS:
            records.append({"raw": raw, "valid": False, "canonical": None, "country": cc, "nsin": nsin, "expected_check": None, "error": "UNKNOWN_ISIN_COUNTRY"})
            errors.append("UNKNOWN_ISIN_COUNTRY")
            invalid_count += 1
            continue
        expanded = "".join(str(ord(ch) - 55) if "A" <= ch <= "Z" else ch for ch in (cc + nsin))
        exp_ck = str(_luhn_check_digit(expanded))
        if ck != exp_ck:
            records.append({"raw": raw, "valid": False, "canonical": None, "country": cc, "nsin": nsin, "expected_check": exp_ck, "error": "BAD_ISIN_CHECK_DIGIT"})
            errors.append("BAD_ISIN_CHECK_DIGIT")
            invalid_count += 1
            continue
        valid_count += 1
        records.append({"raw": raw, "valid": True, "canonical": up, "country": cc, "nsin": nsin, "expected_check": exp_ck, "error": None})
    errs = sorted(set(errors))
    return {
        "task_id": "isin-check-digit",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 9. ISO 17442 LEI extraction & Mod-97-10 proof ---
def _render_lei(doc: str) -> dict[str, Any]:
    norm = doc.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln for ln in norm.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0].strip() != "LEI_FILING":
        return {
            "task_id": "lei-validate-extract",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_LEI_CANDIDATES"],
        }
    body = "\n".join(lines[1:])
    candidates: list[str] = []
    seen: set[str] = set()
    for m in _LEI_LABEL_RE.finditer(body):
        tok = m.group(1).upper()
        if tok not in seen:
            seen.add(tok)
            candidates.append(tok)
    for m in _LEI_TOKEN_RE.finditer(body):
        tok = m.group(0).upper()
        if any("A" <= ch <= "Z" for ch in tok) and tok not in seen:
            seen.add(tok)
            candidates.append(tok)
    if not candidates:
        return {
            "task_id": "lei-validate-extract",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_LEI_CANDIDATES"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for tok in candidates:
        if not _LEI_STRICT_RE.fullmatch(tok):
            records.append({"lei": tok, "valid": False, "lou": None, "reserved": None, "entity_id": None, "check_digits": None, "error": "INVALID_LEI_FORMAT"})
            errors.append("INVALID_LEI_FORMAT")
            invalid_count += 1
            continue
        ck = int(tok[18:20])
        if not (2 <= ck <= 98) or _mod97_str(tok) != 1:
            records.append({"lei": tok, "valid": False, "lou": tok[:4], "reserved": tok[4:6], "entity_id": tok[6:18], "check_digits": tok[18:20], "error": "BAD_LEI_MOD97"})
            errors.append("BAD_LEI_MOD97")
            invalid_count += 1
            continue
        valid_count += 1
        records.append({"lei": tok, "valid": True, "lou": tok[:4], "reserved": tok[4:6], "entity_id": tok[6:18], "check_digits": tok[18:20], "error": None})
    errs = sorted(set(errors))
    return {
        "task_id": "lei-validate-extract",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 10. CMS 10-digit NPI Luhn 80840 ---
def _render_npi(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "NPI_RECORDS":
        return {
            "task_id": "npi-check-digit",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_NPI_RECORDS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        if not _NPI_ALLOWED_RE.fullmatch(raw) or raw.startswith("-") or raw.endswith("-") or "--" in raw:
            records.append({"raw": raw, "valid": False, "npi": None, "expected_check": None, "error": "INVALID_NPI_FORMAT"})
            errors.append("INVALID_NPI_FORMAT")
            invalid_count += 1
            continue
        digits = raw.replace("-", "").replace(" ", "")
        if len(digits) != 10:
            records.append({"raw": raw, "valid": False, "npi": None, "expected_check": None, "error": "INVALID_NPI_LENGTH"})
            errors.append("INVALID_NPI_LENGTH")
            invalid_count += 1
            continue
        if digits[0] not in ("1", "2"):
            records.append({"raw": raw, "valid": False, "npi": None, "expected_check": None, "error": "INVALID_NPI_PREFIX"})
            errors.append("INVALID_NPI_PREFIX")
            invalid_count += 1
            continue
        exp_ck = str(_luhn_check_digit("80840" + digits[:9]))
        if digits[9] != exp_ck:
            records.append({"raw": raw, "valid": False, "npi": None, "expected_check": exp_ck, "error": "BAD_NPI_CHECK_DIGIT"})
            errors.append("BAD_NPI_CHECK_DIGIT")
            invalid_count += 1
            continue
        valid_count += 1
        records.append({"raw": raw, "valid": True, "npi": digits, "expected_check": exp_ck, "error": None})
    errs = sorted(set(errors))
    return {
        "task_id": "npi-check-digit",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 11. FDA 10-digit NDC to HIPAA 11-digit 5-4-2 ---
def _render_ndc(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "NDC_CODES":
        return {
            "task_id": "ndc-10-to-11",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_NDC_CODES"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        cleaned = _NDC_PREFIX_RE.sub("", raw).strip()
        if _NDC_BARE10_RE.fullmatch(cleaned):
            records.append({"raw": raw, "valid": False, "input_format": None, "hipaa_11_hyphen": None, "hipaa_11_compact": None, "error": "AMBIGUOUS_UNHYPHENATED_NDC"})
            errors.append("AMBIGUOUS_UNHYPHENATED_NDC")
            invalid_count += 1
            continue
        m = _NDC_SEG_RE.fullmatch(cleaned)
        if not m:
            records.append({"raw": raw, "valid": False, "input_format": None, "hipaa_11_hyphen": None, "hipaa_11_compact": None, "error": "INVALID_NDC_FORMAT"})
            errors.append("INVALID_NDC_FORMAT")
            invalid_count += 1
            continue
        a, b, c = m.group(1), m.group(2), m.group(3)
        shape = (len(a), len(b), len(c))
        if shape == (4, 4, 2):
            p1, p2, p3 = "0" + a, b, c
            fmt = "4-4-2"
        elif shape == (5, 3, 2):
            p1, p2, p3 = a, "0" + b, c
            fmt = "5-3-2"
        elif shape == (5, 4, 1):
            p1, p2, p3 = a, b, "0" + c
            fmt = "5-4-1"
        elif shape == (5, 4, 2):
            p1, p2, p3 = a, b, c
            fmt = "5-4-2"
        else:
            records.append({"raw": raw, "valid": False, "input_format": None, "hipaa_11_hyphen": None, "hipaa_11_compact": None, "error": "INVALID_NDC_LAYOUT"})
            errors.append("INVALID_NDC_LAYOUT")
            invalid_count += 1
            continue
        valid_count += 1
        records.append({"raw": raw, "valid": True, "input_format": fmt, "hipaa_11_hyphen": f"{p1}-{p2}-{p3}", "hipaa_11_compact": f"{p1}{p2}{p3}", "error": None})
    errs = sorted(set(errors))
    return {
        "task_id": "ndc-10-to-11",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


# --- 12. ISO 8601 Gregorian <-> Week-Date <-> Ordinal ---
def _is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def _render_iso_week(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "ISO_WEEK_DATES":
        return {
            "task_id": "iso-week-date",
            "status": "needs_more_data",
            "total": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "records": [],
            "errors": ["NO_DATE_RECORDS"],
        }
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    valid_count = 0
    invalid_count = 0
    for raw in lines[1:]:
        parts = raw.split()
        if len(parts) != 2 or parts[0] not in ("GREGORIAN", "WEEK", "ORDINAL"):
            records.append({"raw": raw, "valid": False, "error": "UNKNOWN_DATE_OP"})
            errors.append("UNKNOWN_DATE_OP")
            invalid_count += 1
            continue
        op, val = parts
        dt: datetime.date | None = None
        err_code = "INVALID_DATE_VALUE"
        if op == "GREGORIAN":
            err_code = "INVALID_GREGORIAN_DATE"
            m = _GREG_RE.fullmatch(val)
            if m:
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if 1 <= y <= 9999:
                    try:
                        dt = datetime.date(y, mo, d)
                    except ValueError:
                        dt = None
        elif op == "WEEK":
            err_code = "INVALID_ISO_WEEK_DATE"
            m = _ISOWEEK_RE.fullmatch(val)
            if m:
                iy, iw, wd = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if 1 <= iy <= 9999 and 1 <= wd <= 7:
                    max_w = datetime.date(iy, 12, 28).isocalendar().week
                    if 1 <= iw <= max_w:
                        try:
                            dt = datetime.date.fromisocalendar(iy, iw, wd)
                        except ValueError:
                            dt = None
        elif op == "ORDINAL":
            err_code = "INVALID_ORDINAL_DATE"
            m = _ORDINAL_RE.fullmatch(val)
            if m:
                y, doy = int(m.group(1)), int(m.group(2))
                max_d = 366 if _is_leap_year(y) else 365
                if 1 <= y <= 9999 and 1 <= doy <= max_d:
                    dt = datetime.date(y, 1, 1) + datetime.timedelta(days=doy - 1)
        if dt is None:
            records.append({"raw": raw, "op": op, "valid": False, "error": err_code})
            errors.append(err_code)
            invalid_count += 1
            continue
        iso = dt.isocalendar()
        doy = (dt - datetime.date(dt.year, 1, 1)).days + 1
        valid_count += 1
        records.append(
            {
                "raw": raw,
                "op": op,
                "valid": True,
                "gregorian": dt.isoformat(),
                "iso_week": f"{iso.year:04d}-W{iso.week:02d}-{iso.weekday}",
                "ordinal": f"{dt.year:04d}-{doy:03d}",
                "iso_year": iso.year,
                "iso_week_num": iso.week,
                "iso_weekday": iso.weekday,
                "weekday_name": _WEEKDAY_NAMES[iso.weekday - 1],
                "is_leap_year": _is_leap_year(dt.year),
                "error": None,
            }
        )
    errs = sorted(set(errors))
    return {
        "task_id": "iso-week-date",
        "status": "invalid" if errs else "valid",
        "total": len(records),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "records": records,
        "errors": errs,
    }


DISPATCH = {
    "cidr-subnet-calc": _render_cidr,
    "ipv6-canonical-text": _render_ipv6,
    "mac-eui48-normalize": _render_mac,
    "isbn-10-13-convert": _render_isbn,
    "issn-check-digit": _render_issn,
    "gtin-check-digit": _render_gtin,
    "iban-normalize-validate": _render_iban,
    "isin-check-digit": _render_isin,
    "lei-validate-extract": _render_lei,
    "npi-check-digit": _render_npi,
    "ndc-10-to-11": _render_ndc,
    "iso-week-date": _render_iso_week,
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
