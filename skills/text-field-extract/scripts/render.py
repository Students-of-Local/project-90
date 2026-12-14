#!/usr/bin/env python3
"""Deterministic renderer for text-field-extract.

The student copies one printed substring per field into `values` plus the TEXT's
`region`. This script does every mechanical step: E.164 phone (US/CA 10-digit gains
`+1`), ISO date, decimal amount, postal casing and spacing, email case, and ID
cleanup. Evidence is the copied printed substring. It reads only the reply file
from --input, never a case or an expected answer.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any

CALLING_CODES = {
    "US": "1",
    "CA": "1",
    "GB": "44",
    "FR": "33",
    "DE": "49",
    "AU": "61",
    "NL": "31",
    "IE": "353",
    "ES": "34",
    "IT": "39",
    "AT": "43",
    "BE": "32",
    "CH": "41",
    "SE": "46",
    "NO": "47",
    "DK": "45",
    "FI": "358",
    "PT": "351",
    "PL": "48",
}
REGION_ALIASES = {"UK": "GB"}
# Countries whose printed national number drops one trunk `0` in E.164.
TRUNK_ZERO = {"GB", "FR", "DE", "AU", "NL", "IE", "ES", "IT", "AT", "BE", "CH", "SE"}
MDY_REGIONS = {"US", "CA", "PH", "PR"}
MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "decembre": 12,
    "januar": 1, "februar": 2, "marz": 3, "juni": 6, "juli": 7, "oktober": 10,
    "dezember": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11,
    "diciembre": 12,
}
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
NUMERIC_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})(?!\d)")
DAY_MONTH_RE = re.compile(
    r"(?<!\d)(\d{1,2})\s+([A-Za-z\u00c0-\u024f]+)\.?,?\s+(\d{4})(?!\d)"
)
MONTH_DAY_RE = re.compile(
    r"([A-Za-z\u00c0-\u024f]+)\.?\s+(\d{1,2}),?\s+(\d{4})(?!\d)"
)
NUM_TOKEN_RE = re.compile(r"[-+]?\d[\d.,\u00a0 ]*\d|[-+]?\d")
EXTENSION_RE = re.compile(r"(?i)\s*(?:x|ext\.?|extension|poste)\s*\d+\s*$")
LABEL_RE = re.compile(r"^[^:]{1,40}:\s*")
GB_POSTAL_RE = re.compile(r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}")
NL_POSTAL_RE = re.compile(r"\d{4}\s?[A-Z]{2}")
IE_POSTAL_RE = re.compile(r"[A-Z]\d{2}\s?[A-Z\d]{4}")
CA_POSTAL_RE = re.compile(r"[A-Z]\d[A-Z]\s?\d[A-Z]\d")
KNOWN_KEYS = {"email", "phone", "amount", "date", "id", "postal"}


class Fix(Exception):
    """A student reply this renderer cannot turn into a valid card."""


def _clean(raw: Any, key: str) -> str | None:
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise Fix(f"'{key}' must be a printed substring or null.")
    if isinstance(raw, (int, float)):
        raw = str(raw)
    if not isinstance(raw, str):
        raise Fix(f"'{key}' must be a printed substring or null.")
    text = raw.strip()
    return text or None


def _email(raw: Any) -> str | None:
    text = _clean(raw, "email")
    if text is None:
        return None
    text = re.sub(r"(?i)^mailto:", "", text)
    text = text.strip("<>[]()").strip(".,;:").lower()
    if not EMAIL_RE.match(text):
        raise Fix("'email' must be one plain address copied from the text.")
    return text


def _phone(raw: Any, region: str) -> str | None:
    text = _clean(raw, "phone")
    if text is None:
        return None
    text = EXTENSION_RE.sub("", text)
    has_plus = text.lstrip("(").startswith("+") or text.startswith("00")
    digits = re.sub(r"\D", "", text)
    if not digits:
        raise Fix("'phone' has no digits; copy the printed number.")
    if digits.startswith("00"):
        digits = digits[2:]
        has_plus = True
    code = CALLING_CODES.get(region, "1")
    if region in {"US", "CA"}:
        if has_plus:
            if len(digits) == 10:
                digits = "1" + digits
        elif len(digits) == 10:
            digits = "1" + digits
        elif len(digits) == 11 and digits.startswith("1"):
            pass
    elif has_plus:
        if digits.startswith(code + "0") and region in TRUNK_ZERO:
            digits = code + digits[len(code) + 1 :]
        elif not digits.startswith(code):
            digits = code + digits.lstrip("0")
    else:
        digits = digits.lstrip("0") if region in TRUNK_ZERO else digits
        if not digits.startswith(code):
            digits = code + digits
    value = "+" + digits
    if not re.fullmatch(r"\+[1-9]\d{7,14}", value):
        raise Fix("'phone' does not give a full number; copy every printed digit.")
    return value


def _amount(raw: Any) -> float | None:
    text = _clean(raw, "amount")
    if text is None:
        return None
    match = NUM_TOKEN_RE.search(text)
    if not match:
        raise Fix("'amount' has no digits; copy the printed total.")
    token = re.sub(r"[\s\u00a0]", "", match.group(0))
    negative = token.startswith("-")
    token = token.lstrip("+-")
    if "," in token and "." in token:
        if token.rfind(",") > token.rfind("."):
            token = token.replace(".", "").replace(",", ".")
        else:
            token = token.replace(",", "")
    elif "," in token:
        parts = token.split(",")
        token = token.replace(",", ".") if len(parts) == 2 and len(parts[1]) in (1, 2) else token.replace(",", "")
    elif "." in token and token.count(".") > 1:
        head, _, tail = token.rpartition(".")
        token = head.replace(".", "") + "." + tail if len(tail) in (1, 2) else token.replace(".", "")
    try:
        value = float(token)
    except ValueError as exc:
        raise Fix("'amount' must be the printed total.") from exc
    return -value if negative else value


def _month_number(name: str) -> int | None:
    key = (
        unicodedata.normalize("NFKD", name)
        .encode("ascii", "ignore")
        .decode()
        .lower()
        .strip(".")
    )
    return MONTHS.get(key)


def _make_date(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _expand_year(year: int) -> int:
    if year >= 100:
        return year
    return 2000 + year if year <= 68 else 1900 + year


def _date(raw: Any, region: str) -> str | None:
    text = _clean(raw, "date")
    if text is None:
        return None
    for iso_match in re.finditer(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)", text):
        iso = _make_date(
            int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3))
        )
        if iso:
            return iso
    for numeric in NUMERIC_DATE_RE.finditer(text):
        first, second = int(numeric.group(1)), int(numeric.group(2))
        year = _expand_year(int(numeric.group(3)))
        if first > 12:
            month, day = second, first
        elif second > 12:
            month, day = first, second
        elif region in MDY_REGIONS:
            month, day = first, second
        else:
            month, day = second, first
        iso = _make_date(year, month, day)
        if iso:
            return iso
    for named in DAY_MONTH_RE.finditer(text):
        month = _month_number(named.group(2))
        if month:
            iso = _make_date(int(named.group(3)), month, int(named.group(1)))
            if iso:
                return iso
    for named in MONTH_DAY_RE.finditer(text):
        month = _month_number(named.group(1))
        if month:
            iso = _make_date(int(named.group(3)), month, int(named.group(2)))
            if iso:
                return iso
    raise Fix("'date' must be a printed document date.")


def _postal(raw: Any, region: str) -> str | None:
    text = _clean(raw, "postal")
    if text is None:
        return None
    upper = " ".join(text.upper().split())
    if region == "US":
        match = re.search(r"\d{5}(?:-\d{4})?", upper)
        if match:
            return match.group(0)
    elif region == "CA":
        match = CA_POSTAL_RE.search(upper)
        if match:
            compact = match.group(0).replace(" ", "")
            return compact[:3] + " " + compact[3:]
    elif region == "GB":
        compact = re.sub(r"[^A-Z0-9]", "", upper)
        match = GB_POSTAL_RE.search(compact)
        if match:
            code = match.group(0)
            return code[:-3] + " " + code[-3:]
    elif region in {"DE", "FR", "ES", "IT", "AT", "BE"}:
        match = re.search(r"\d{5}", upper)
        if match:
            return match.group(0)
    elif region == "AU":
        match = re.search(r"\d{4}", upper)
        if match:
            return match.group(0)
    elif region == "NL":
        match = NL_POSTAL_RE.search(upper)
        if match:
            return " ".join(match.group(0).split())
    elif region == "IE":
        match = IE_POSTAL_RE.search(upper)
        if match:
            return match.group(0)
    else:
        match = re.search(r"[A-Z0-9][A-Z0-9 -]{2,9}", upper)
        if match:
            return match.group(0).strip()
    raise Fix(f"'postal' must be a printed {region} postal code.")


def _id(raw: Any) -> str | None:
    text = _clean(raw, "id")
    if text is None:
        return None
    text = LABEL_RE.sub("", text).strip()
    text = text.lstrip("#").strip().strip(".,;:")
    if not 2 <= len(text) <= 40 or not ID_RE.match(text) or not any(ch.isdigit() for ch in text):
        raise Fix("'id' must be the printed labelled identifier.")
    return text


def _kind(key: str) -> str | None:
    lowered = key.strip().lower()
    if lowered in KNOWN_KEYS:
        return lowered
    aliases = {
        "email": "email", "mail": "email",
        "phone": "phone", "telephone": "phone", "tel": "phone", "mobile": "phone",
        "amount": "amount", "total": "amount", "currency": "amount", "money": "amount",
        "date": "date",
        "id": "id", "identifier": "id", "reference": "id", "ref": "id",
        "postal": "postal", "postcode": "postal", "zip": "postal", "zipcode": "postal",
    }
    return aliases.get(lowered)


def render_reply(text: str) -> str:
    """Normalize one student reply into the graded `values`/`evidence` card."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise Fix("input is not valid JSON.") from exc
    if not isinstance(data, dict):
        raise Fix("input must be a JSON object.")
    raw_values = data.get("values")
    if not isinstance(raw_values, dict) or not raw_values:
        raise Fix("input must carry a non-empty `values` object.")
    region = data.get("region")
    region = region.strip().upper() if isinstance(region, str) else "US"
    region = REGION_ALIASES.get(region, region)
    if not re.fullmatch(r"[A-Z]{2}", region):
        region = "US"

    values: dict[str, Any] = {}
    evidence: dict[str, Any] = {}
    for key, raw in raw_values.items():
        kind = _kind(str(key))
        printed = _clean(raw, str(key))
        if printed is None:
            values[key] = None
            evidence[key] = None
            continue
        if kind == "email":
            values[key] = _email(printed)
        elif kind == "phone":
            values[key] = _phone(printed, region)
        elif kind == "amount":
            values[key] = _amount(printed)
        elif kind == "date":
            values[key] = _date(printed, region)
        elif kind == "id":
            values[key] = _id(printed)
        elif kind == "postal":
            values[key] = _postal(printed, region)
        else:
            values[key] = printed
        evidence[key] = printed
    return json.dumps({"values": values, "evidence": evidence}, ensure_ascii=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
        rendered = render_reply(raw)
    except Fix as exc:
        print(f"FIX: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"FIX: cannot read input ({exc.__class__.__name__}).", file=sys.stderr)
        return 1
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
