#!/usr/bin/env python3
"""Deterministic two-layer checker for the text-field-extract Project 90 skill.

Layer 1 (`runtime`): reads only the FIELDS/TEXT card in case["input"] and the candidate
output. It enforces one raw JSON object with `values` and `evidence`, the declared key set,
the declared value types, each normalized format (email, E.164, decimal amount, ISO date,
labelled ID, regional postal), exact evidence grounding in TEXT, and null/evidence
consistency.
Layer 2 (`grade`): runs Layer 1, then compares every value against the hidden expected
record. Email is case-insensitive; postal ignores case and separators; amount allows
1e-6; everything else is exact.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any

MAIN_KEYS = {"values", "evidence"}
KIND_ALIASES = {
    "email": "email",
    "e-mail": "email",
    "mail": "email",
    "phone": "phone",
    "telephone": "phone",
    "tel": "phone",
    "mobile": "phone",
    "amount": "amount",
    "currency": "amount",
    "money": "amount",
    "total": "amount",
    "number": "amount",
    "date": "date",
    "id": "id",
    "identifier": "id",
    "reference": "id",
    "ref": "id",
    "postal": "postal",
    "postcode": "postal",
    "zip": "postal",
    "zipcode": "postal",
    "zip_code": "postal",
}
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
EMAIL_SEARCH_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
REGION_RE = re.compile(r"^\s*REGION\s*:\s*([A-Za-z]{2})\b", re.MULTILINE)
ISO_DATE_SEARCH_RE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
NUMERIC_DATE_SEARCH_RE = re.compile(r"(?<!\d)(\d{1,2})[/.](\d{1,2})[/.](\d{2,4})(?!\d)")
DAY_MONTH_SEARCH_RE = re.compile(
    r"(?<!\d)(\d{1,2})\s+([A-Za-z\u00c0-\u024f]+)\.?,?\s+(\d{4})(?!\d)"
)
MONTH_DAY_SEARCH_RE = re.compile(
    r"([A-Za-z\u00c0-\u024f]+)\.?\s+(\d{1,2}),?\s+(\d{4})(?!\d)"
)
NUM_TOKEN_RE = re.compile(r"[-+]?\d[\d.,\u00a0 ]*\d|[-+]?\d")
POSTAL_KEY_RE = re.compile(r"[^A-Z0-9]")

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
MDY_REGIONS = {"US", "CA", "PH", "PR"}
MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
    "janvier": 1,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "januar": 1,
    "februar": 2,
    "marz": 3,
    "juni": 6,
    "juli": 7,
    "oktober": 10,
    "dezember": 12,
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}


def _fail(message: str) -> str:
    return f"FIX: {message}"


def _collapse(text: str) -> str:
    return " ".join(str(text).split())


def _parse_input(raw: Any) -> tuple[dict[str, str], str, str]:
    if isinstance(raw, dict):
        data = raw
    else:
        data = json.loads(str(raw).strip())
    if not isinstance(data, dict):
        raise ValueError("Input must be a JSON object.")
    fields = data.get("FIELDS")
    text = data.get("TEXT")
    if not isinstance(fields, dict) or not fields:
        raise ValueError("Input must contain a non-empty FIELDS object.")
    if not isinstance(text, str):
        raise ValueError("Input must contain a TEXT string.")
    region = "US"
    top_region = data.get("REGION")
    if isinstance(top_region, str) and re.fullmatch(r"[A-Za-z]{2}", top_region.strip()):
        region = top_region.strip().upper()
    else:
        match = REGION_RE.search(text)
        if match:
            region = match.group(1).upper()
    return {str(k): str(v) for k, v in fields.items()}, text, region


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            _fail(
                "Output is empty. Output one raw JSON object with values and evidence."
            )
        ]
    if "```" in raw:
        return None, [
            _fail(
                "Remove the code fence. Output ONLY raw JSON starting with `{` and ending with `}`."
            )
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            _fail(
                "Output must start with `{` and end with `}` with no prose around it."
            )
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [_fail(f"Invalid JSON ({exc}). Output strictly valid JSON.")]
    if not isinstance(data, dict):
        return None, [_fail("Top-level JSON value must be an object `{...}`.")]
    return data, []


def _kind_of(declared: str) -> str | None:
    return KIND_ALIASES.get(declared.strip().lower())


def _valid_email(value: Any) -> bool:
    return (
        isinstance(value, str)
        and 3 <= len(value) <= 254
        and bool(EMAIL_RE.match(value))
    )


def _valid_phone(value: Any) -> bool:
    return isinstance(value, str) and bool(PHONE_RE.match(value))


def _valid_amount(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    return abs(float(value)) <= 1e12


def _valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not ISO_DATE_RE.match(value):
        return False
    try:
        y, m, d = (int(part) for part in value.split("-"))
        date(y, m, d)
    except ValueError:
        return False
    return True


def _valid_id(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not 2 <= len(text) <= 40 or not ID_RE.match(text):
        return False
    if not any(ch.isdigit() for ch in text):
        return False
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    return True


def _postal_key(value: str) -> str:
    return POSTAL_KEY_RE.sub("", value.upper())


def _valid_postal(value: Any, region: str) -> bool:
    if not isinstance(value, str):
        return False
    text = " ".join(value.upper().split())
    reg = region.upper()
    if reg == "US":
        return bool(re.fullmatch(r"\d{5}(?:-\d{4})?", text))
    if reg == "CA":
        return bool(re.fullmatch(r"[A-Z]\d[A-Z] ?\d[A-Z]\d", text))
    if reg == "GB":
        return bool(re.fullmatch(r"[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}", text))
    if reg in {"DE", "FR", "ES", "IT", "AT", "BE"}:
        return bool(re.fullmatch(r"\d{5}", text))
    if reg == "AU":
        return bool(re.fullmatch(r"\d{4}", text))
    if reg == "NL":
        return bool(re.fullmatch(r"\d{4} ?[A-Z]{2}", text))
    if reg == "IE":
        return bool(re.fullmatch(r"[A-Z]\d{2} ?[A-Z\d]{4}", text))
    return bool(re.fullmatch(r"[A-Z0-9][A-Z0-9 -]{2,9}", text))


def _parse_amount_candidates(text: str) -> list[float]:
    values: list[float] = []
    for match in NUM_TOKEN_RE.finditer(text):
        token = match.group(0).replace("\u00a0", " ").replace(" ", "").strip()
        if not token:
            continue
        comma = "," in token
        dot = "." in token
        if comma and dot:
            if token.rfind(",") > token.rfind("."):
                token = token.replace(".", "").replace(",", ".")
            else:
                token = token.replace(",", "")
        elif comma:
            parts = token.split(",")
            if len(parts) == 2 and len(parts[1]) in (1, 2):
                token = token.replace(",", ".")
            else:
                token = token.replace(",", "")
        elif dot and token.count(".") > 1:
            head, _, tail = token.rpartition(".")
            token = (
                head.replace(".", "") + "." + tail
                if len(tail) in (1, 2)
                else token.replace(".", "")
            )
        try:
            values.append(float(token))
        except ValueError:
            continue
    return values


def _ground_amount(value: float, evidence: str) -> bool:
    return any(
        abs(number - value) <= 1e-6 for number in _parse_amount_candidates(evidence)
    )


def _month_number(name: str) -> int | None:
    key = (
        unicodedata.normalize("NFKD", name)
        .encode("ascii", "ignore")
        .decode()
        .lower()
        .strip(".")
    )
    return MONTHS.get(key)


def _expand_year(year: int) -> int:
    if year >= 100:
        return year
    return 2000 + year if year <= 68 else 1900 + year


def _make_date(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _date_candidates(text: str, region: str) -> list[str]:
    found: list[str] = []

    for match in ISO_DATE_SEARCH_RE.finditer(text):
        value = _make_date(
            int(match.group(1)), int(match.group(2)), int(match.group(3))
        )
        if value:
            found.append(value)

    for match in NUMERIC_DATE_SEARCH_RE.finditer(text):
        first = int(match.group(1))
        second = int(match.group(2))
        year = _expand_year(int(match.group(3)))
        if first > 12:
            month, day = second, first
        elif second > 12:
            month, day = first, second
        elif region.upper() in MDY_REGIONS:
            month, day = first, second
        else:
            month, day = second, first
        value = _make_date(year, month, day)
        if value:
            found.append(value)

    for match in DAY_MONTH_SEARCH_RE.finditer(text):
        month = _month_number(match.group(2))
        if month:
            value = _make_date(int(match.group(3)), month, int(match.group(1)))
            if value:
                found.append(value)

    for match in MONTH_DAY_SEARCH_RE.finditer(text):
        month = _month_number(match.group(1))
        if month:
            value = _make_date(int(match.group(3)), month, int(match.group(2)))
            if value:
                found.append(value)

    return found


def _ground_date(value: str, evidence: str, region: str) -> bool:
    return value in _date_candidates(evidence, region)


def _ground_phone(value: str, evidence: str, region: str) -> bool:
    digits = value.lstrip("+")
    seen = re.sub(r"\D", "", evidence)
    if seen == digits:
        return True
    code = CALLING_CODES.get(region.upper(), "")
    if code and digits.startswith(code):
        national = digits[len(code) :]
        if seen == national or seen.lstrip("0") == national:
            return True
    return False


def _ground_postal(value: str, evidence: str) -> bool:
    return _postal_key(value) in _postal_key(evidence)


def _ground_id(value: str, evidence: str) -> bool:
    return value in evidence


def _ground_email(value: str, evidence: str) -> bool:
    return value.lower() in evidence.lower()


def _find_email(text: str) -> bool:
    return bool(EMAIL_SEARCH_RE.search(text))


def _find_phone(text: str) -> bool:
    plus = re.search(r"\+\d[\d ()\u00a0.\-]{6,}\d", text)
    if plus and 8 <= len(re.sub(r"\D", "", plus.group(0))) <= 15:
        return True
    for match in re.finditer(
        r"(?<!\d)(?:\(\d{2,4}\)\s*|\d{2,4}[\s.\-])\d{2,4}[\s.\-]?\d{2,4}(?!\d)", text
    ):
        if 10 <= len(re.sub(r"\D", "", match.group(0))) <= 15:
            return True
    return False


def _find_amount(text: str) -> bool:
    patterns = (
        r"[$€£¥₹]\s?[-+]?\d[\d.,\u00a0 ]*\d",
        r"\b(?:USD|EUR|GBP|CAD|AUD|JPY)\s?[-+]?\d[\d.,\u00a0 ]*\d",
        r"(?i)\b(?:total|amount|balance|montant|gesamtbetrag|summe|importe|totale)\b"
        r"[^\n]{0,24}?[-+]?\d[\d.,\u00a0 ]*\d",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _find_date(text: str) -> bool:
    patterns = (
        r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)",
        r"(?<!\d)\d{1,2}[/.]\d{1,2}[/.]\d{2,4}(?!\d)",
        r"(?<!\d)\d{1,2}\s+[A-Za-z\u00c0-\u024f]{3,}\.?,?\s+\d{4}(?!\d)",
        r"[A-Za-z\u00c0-\u024f]{3,}\.?\s+\d{1,2},?\s+\d{4}(?!\d)",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _find_id(text: str) -> bool:
    label = (
        r"(?i)\b(?:invoice|inv|order|purchase\s+order|po|receipt|account|acct|"
        r"reference|ref|id|bestellung|rechnung|facture|r\u00e9f\u00e9rence|"
        r"referencia|auftrag|auftragsnummer)\b"
    )
    token = r"[A-Za-z]{0,8}[-_/]?\d[A-Za-z0-9._/-]*"
    return bool(
        re.search(
            label + r"\s*(?:no\.?|number|nr\.?|id|code|#)?\s*[:#]?\s*" + token, text
        )
    )


def _find_postal(text: str, region: str) -> bool:
    reg = region.upper()
    if reg == "US":
        return bool(re.search(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b", text))
    if reg == "CA":
        return bool(re.search(r"\b[A-Z]\d[A-Z]\s?\d[A-Z]\d\b", text))
    if reg == "GB":
        return bool(re.search(r"\b[A-Z]{1,2}\d[A-Z\d]?\s+\d[A-Z]{2}\b", text))
    if reg in {"DE", "FR", "ES", "IT", "AT", "BE"}:
        return bool(
            re.search(r"\b\d{5}\s+[A-Z\u00c0-\u00dd][A-Za-z\u00c0-\u00ff-]+", text)
        )
    if reg == "AU":
        return bool(re.search(r"\b\d{4}\s+[A-Z][A-Za-z]+", text))
    if reg == "NL":
        return bool(re.search(r"\b\d{4}\s?[A-Z]{2}\b", text))
    return False


def check_runtime(input_text: Any, output: str) -> list[str]:
    try:
        fields, text, region = _parse_input(input_text)
    except (ValueError, json.JSONDecodeError, TypeError) as exc:
        return [_fail(f"Input is not a valid FIELDS/TEXT card: {exc}")]

    data, fixes = _parse_output(output)
    if data is None:
        return fixes

    if set(data) != MAIN_KEYS:
        fixes.append(
            _fail(
                "Top-level object must have exactly two keys: `values` and `evidence`."
            )
        )
        return fixes
    values = data["values"]
    evidence = data["evidence"]
    if not isinstance(values, dict):
        fixes.append(_fail("`values` must be a JSON object."))
        return fixes
    if not isinstance(evidence, dict):
        fixes.append(_fail("`evidence` must be a JSON object."))
        return fixes

    declared = list(fields)
    missing = [key for key in declared if key not in values]
    extra = [key for key in values if key not in fields]
    if missing:
        fixes.append(_fail(f"`values` is missing keys: {', '.join(missing)}."))
    if extra:
        fixes.append(_fail(f"`values` has unexpected keys: {', '.join(extra)}."))
    missing_ev = [key for key in declared if key not in evidence]
    extra_ev = [key for key in evidence if key not in fields]
    if missing_ev:
        fixes.append(_fail(f"`evidence` is missing keys: {', '.join(missing_ev)}."))
    if extra_ev:
        fixes.append(_fail(f"`evidence` has unexpected keys: {', '.join(extra_ev)}."))
    if missing or extra or missing_ev or extra_ev:
        return fixes

    for key in declared:
        kind = _kind_of(fields[key])
        if kind is None:
            fixes.append(
                _fail(f"`{key}` declares an unsupported kind {fields[key]!r}.")
            )
            continue
        value = values[key]
        ev = evidence[key]

        if value is None:
            if ev is not None:
                fixes.append(
                    _fail(f"`evidence.{key}` must be null when `values.{key}` is null.")
                )
            detected = {
                "email": _find_email,
                "phone": _find_phone,
                "amount": _find_amount,
                "date": _find_date,
                "id": _find_id,
                "postal": lambda t: _find_postal(t, region),
            }[kind]
            if detected(text):
                fixes.append(
                    _fail(
                        f"TEXT contains a value for {kind}; set `values.{key}` and `evidence.{key}` instead of null."
                    )
                )
            continue

        if not isinstance(ev, str) or not ev.strip():
            fixes.append(
                _fail(f"`evidence.{key}` must be a non-empty exact substring of TEXT.")
            )
            continue
        if ev not in text:
            fixes.append(
                _fail(
                    f"`evidence.{key}` is not an exact substring of TEXT. Copy the printed text verbatim."
                )
            )
            continue

        if kind == "email":
            if not _valid_email(value):
                fixes.append(
                    _fail(
                        f"`values.{key}` must be one lowercase email address, got {value!r}."
                    )
                )
            elif not _ground_email(value, ev):
                fixes.append(
                    _fail(
                        f"`evidence.{key}` does not contain the email in `values.{key}`."
                    )
                )
        elif kind == "phone":
            if not _valid_phone(value):
                fixes.append(
                    _fail(
                        f"`values.{key}` must be E.164 (`+` plus 8-15 digits), got {value!r}."
                    )
                )
            elif not _ground_phone(value, ev, region):
                fixes.append(
                    _fail(
                        f"`evidence.{key}` digits do not match the phone in `values.{key}`."
                    )
                )
        elif kind == "amount":
            if not _valid_amount(value):
                fixes.append(
                    _fail(
                        f"`values.{key}` must be a JSON number with no symbols or commas, got {value!r}."
                    )
                )
            elif not _ground_amount(float(value), ev):
                fixes.append(
                    _fail(
                        f"`evidence.{key}` number does not match the amount in `values.{key}`."
                    )
                )
        elif kind == "date":
            if not _valid_date(value):
                fixes.append(
                    _fail(
                        f"`values.{key}` must be a real ISO date YYYY-MM-DD, got {value!r}."
                    )
                )
            elif not _ground_date(value, ev, region):
                fixes.append(
                    _fail(
                        f"`evidence.{key}` date does not match the ISO date in `values.{key}`."
                    )
                )
        elif kind == "id":
            if not _valid_id(value):
                fixes.append(
                    _fail(
                        f"`values.{key}` must be a labelled alphanumeric ID with a digit, got {value!r}."
                    )
                )
            elif not _ground_id(value, ev):
                fixes.append(
                    _fail(
                        f"`evidence.{key}` does not contain the exact ID in `values.{key}`."
                    )
                )
        elif kind == "postal":
            if not _valid_postal(value, region):
                fixes.append(
                    _fail(
                        f"`values.{key}` is not a valid {region} postal code, got {value!r}."
                    )
                )
            elif not _ground_postal(value, ev):
                fixes.append(
                    _fail(
                        f"`evidence.{key}` does not contain the postal code in `values.{key}`."
                    )
                )

    return fixes


def _expected_values(expected: Any) -> dict[str, Any] | None:
    if not isinstance(expected, dict):
        return None
    values = expected.get("values")
    if isinstance(values, dict):
        return values
    return expected


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors

    data, _ = _parse_output(output)
    if data is None:
        return ["FAIL: Output is not a JSON object."]
    got = data["values"]
    expected = _expected_values(case["expected"])
    if expected is None:
        return ["FAIL: The case expected value must be a JSON object."]

    fields, _, _ = _parse_input(case["input"])
    missing = sorted(set(expected) - set(got))
    extra = sorted(set(got) - set(expected))
    if missing:
        errors.append(f"FAIL: Missing keys: {', '.join(missing)}.")
    if extra:
        errors.append(f"FAIL: Unexpected keys: {', '.join(extra)}.")

    for key, exp in expected.items():
        if key not in got:
            continue
        value = got[key]
        kind = _kind_of(fields.get(key, ""))
        if exp is None:
            if value is not None:
                errors.append(f"FAIL: `{key}` = {value!r}, expected null.")
        elif kind == "email":
            if (
                not isinstance(value, str)
                or value.strip().lower() != str(exp).strip().lower()
            ):
                errors.append(f"FAIL: `{key}` = {value!r}, expected {exp!r}.")
        elif kind == "postal":
            if not isinstance(value, str) or _postal_key(value) != _postal_key(
                str(exp)
            ):
                errors.append(f"FAIL: `{key}` = {value!r}, expected {exp!r}.")
        elif kind == "amount":
            try:
                same = abs(float(value) - float(exp)) <= 1e-6
            except (TypeError, ValueError):
                same = False
            if not same:
                errors.append(f"FAIL: `{key}` = {value!r}, expected {exp!r}.")
        else:
            if value != exp:
                errors.append(f"FAIL: `{key}` = {value!r}, expected {exp!r}.")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(case["input"], output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
