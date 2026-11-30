#!/usr/bin/env python3
"""Deterministic renderer for shipping-tracking-extract.

Pure function of --input ONLY: normalizes bounded semantic JSON from a <=3B
student model into canonical, carrier-validated shipping tracking JSON.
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

REQUIRED_BASE_KEYS = {"merchant", "order_id", "carrier", "tracking_number"}
ALLOWED_KEYS = REQUIRED_BASE_KEYS | {"eta_text", "eta_date", "date_order"}

CARRIER_PATTERNS: dict[str, re.Pattern[str]] = {
    "UPS": re.compile(r"^1Z[0-9A-Z]{16}$"),
    "FedEx": re.compile(r"^(?:\d{12}|\d{15}|96\d{18,20})$"),
    "USPS": re.compile(r"^(?:9[1-5]\d{18,20}|[A-Z]{2}\d{9}US)$"),
    "DHL": re.compile(r"^(?:\d{10}|JJ?D\d{16,18})$"),
}

CARRIER_ORDER = ("UPS", "FedEx", "USPS", "DHL")

DATE_LIKE_RE = re.compile(r"^(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4})$")
UNICODE_DASHES_RE = re.compile(r"[\u2010-\u2015\u2212]")

PLACEHOLDER_MERCHANTS = {
    "unknown", "n/a", "na", "none", "null", "tbd", "merchant", "store", "vendor",
    "seller", "ups", "fedex", "usps", "dhl",
}

LOWER_CONNECTORS = {
    "and", "or", "of", "the", "for", "in", "on", "at", "to", "by",
    "de", "la", "du", "von", "van",
}
UPPER_ACRONYMS = {"LLC", "LLP", "USA", "UK", "EU"}
APOSTROPHE_SUFFIXES = {"s", "t", "d", "re", "ve", "ll", "m"}

MONTHS: dict[str, int] = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

NULL_ETA_VALUES = {
    "", "none", "null", "n/a", "na", "tbd", "pending", "unknown",
    "unavailable", "not available", "pending carrier scan", "-", "--",
}

WEEKDAY_PREFIX_RE = re.compile(
    r"^(?:mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)\s*,?\s+",
    re.I,
)


def _strip_wrappers(text: str) -> str:
    s = unicodedata.normalize("NFC", text)
    s = re.sub(r"\s+", " ", s).strip()
    quote_pairs = {
        '"': '"',
        "'": "'",
        "`": "`",
        "*": "*",
        "\u201c": "\u201d",
        "\u2018": "\u2019",
    }
    for _ in range(4):
        prev = s
        if len(s) >= 4 and s.startswith("**") and s.endswith("**"):
            s = s[2:-2].strip()
        elif len(s) >= 4 and s.startswith("__") and s.endswith("__"):
            s = s[2:-2].strip()
        elif len(s) >= 2 and s[0] in quote_pairs and s[-1] == quote_pairs[s[0]]:
            s = s[1:-1].strip()
        s = re.sub(r"\s+", " ", s).strip()
        if s == prev:
            break
    return s


def _title_segment(seg: str) -> str:
    if not seg:
        return seg
    if "'" in seg:
        parts = seg.split("'")
        head = _title_segment(parts[0])
        out_parts = [head]
        for sub in parts[1:]:
            if sub.lower() in APOSTROPHE_SUFFIXES:
                out_parts.append(sub.lower())
            else:
                out_parts.append(_title_segment(sub))
        return "'".join(out_parts)

    chars = list(seg.lower())
    for i, ch in enumerate(chars):
        if ch.isalpha():
            chars[i] = ch.upper()
            break
    return "".join(chars)


def _normalize_merchant_case(text: str) -> str:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return text
    has_lower = any(ch.islower() for ch in letters)
    has_upper = any(ch.isupper() for ch in letters)
    if has_lower and has_upper:
        return text

    words = text.split(" ")
    if not has_lower and len(words) == 1 and len(letters) <= 4:
        return text

    total = len(words)
    styled: list[str] = []
    for idx, word in enumerate(words):
        if not any(ch.isalpha() for ch in word):
            styled.append(word)
            continue
        upper_clean = word.rstrip(".,;")
        if not has_lower and upper_clean in UPPER_ACRONYMS:
            styled.append(word)
            continue
        low = word.lower()
        if 0 < idx < total - 1 and low in LOWER_CONNECTORS:
            styled.append(low)
            continue
        styled.append("-".join(_title_segment(part) for part in word.split("-")))
    return " ".join(styled)


def _normalize_merchant(raw_merchant: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw_merchant, str):
        return None, "FIX: `merchant` must be a non-empty string."
    s = _strip_wrappers(raw_merchant)
    s = re.sub(r"^(?:merchant|seller|vendor|store|from|shop)\s*(?::|->)\s*", "", s, flags=re.I)
    s = re.sub(r"\s*<[^<>@\s]+@[^<>@\s]+>\s*$", "", s)
    s = _strip_wrappers(s).rstrip(",;")
    if not s or len(s) < 2:
        return None, "FIX: `merchant` must be a non-empty string."
    if "@" in s or "<" in s or ">" in s:
        return None, "FIX: `merchant` must be the store name only, without email addresses or angle brackets."
    if s.lower() in PLACEHOLDER_MERCHANTS:
        return None, f"FIX: `merchant` ({s!r}) is a placeholder or carrier, not the merchant name."
    s = _normalize_merchant_case(s)
    return s, None


def _normalize_order_id(raw_order: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw_order, str):
        return None, "FIX: `order_id` must be a non-empty string."
    s = UNICODE_DASHES_RE.sub("-", unicodedata.normalize("NFC", raw_order))
    s = _strip_wrappers(s)
    s = re.sub(
        r"^(?:order\s*(?:id|no\.?|number|#)?|confirmation\s*(?:id|no\.?|number|#)?)\s*(?::|->)?\s*",
        "",
        s,
        flags=re.I,
    )
    s = _strip_wrappers(s).lstrip("#").strip()
    s = re.sub(r"\s+", "", s).upper()
    if not s:
        return None, "FIX: `order_id` must be a non-empty order identifier."
    if DATE_LIKE_RE.match(s):
        return None, f"FIX: `order_id` ({s!r}) looks like a date, not an order ID."
    return s, None


def _normalize_carrier(raw_carrier: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw_carrier, str):
        return None, "FIX: `carrier` must be one of UPS, FedEx, USPS, DHL."
    s = _strip_wrappers(raw_carrier)
    s = re.sub(
        r"^(?:carrier|courier|shipped\s+via|shipping\s+method|shipper|provider)\s*(?::|->)\s*",
        "",
        s,
        flags=re.I,
    )
    s = _strip_wrappers(s)
    low = s.lower()

    hits: list[str] = []
    if re.search(r"\bu\.?p\.?s\.?\b", low) or "united parcel service" in low:
        hits.append("UPS")
    if re.search(r"\bfed\s*ex\b", low) or "federal express" in low:
        hits.append("FedEx")
    if (
        re.search(r"\bu\.?s\.?p\.?s\.?\b", low)
        or "postal service" in low
        or "priority mail" in low
        or "ground advantage" in low
    ):
        hits.append("USPS")
    if re.search(r"\bd\.?h\.?l\.?\b", low):
        hits.append("DHL")

    if len(hits) == 1:
        return hits[0], None
    if len(hits) > 1:
        return None, f"FIX: Ambiguous `carrier` {s!r}; choose exactly one of UPS, FedEx, USPS, DHL."

    return None, f"FIX: Unsupported `carrier` {s!r}; choose exactly one of UPS, FedEx, USPS, DHL."


def _normalize_tracking(raw_tracking: Any, carrier: str) -> tuple[str | None, str | None]:
    if not isinstance(raw_tracking, str):
        return None, "FIX: `tracking_number` must be a non-empty string."
    s = UNICODE_DASHES_RE.sub("-", unicodedata.normalize("NFC", raw_tracking))
    s = _strip_wrappers(s)
    s = re.sub(
        r"^(?:tracking\s*(?:id|no\.?|number|#)?|waybill\s*(?:id|no\.?|number|#)?)\s*(?::|->)?\s*",
        "",
        s,
        flags=re.I,
    )
    s = _strip_wrappers(s).lstrip("#")
    s = re.sub(r"[\s-]+", "", s).upper()
    if not s:
        return None, "FIX: `tracking_number` must be a non-empty string."

    pat = CARRIER_PATTERNS[carrier]
    if not pat.match(s):
        matched_other = [c for c in CARRIER_ORDER if c != carrier and CARRIER_PATTERNS[c].match(s)]
        if matched_other:
            return None, (
                f"FIX: `tracking_number` {s!r} matches {matched_other[0]} format, not {carrier}. "
                "Verify `carrier` and the active `tracking_number`."
            )
        return None, f"FIX: `tracking_number` {s!r} does not match a valid {carrier} tracking pattern."
    return s, None


def _normalize_date_order(raw_order: Any) -> tuple[str | None, str | None]:
    if raw_order is None:
        return "MDY", None
    if not isinstance(raw_order, str):
        return None, 'FIX: `date_order` must be "MDY" or "DMY".'
    s = _strip_wrappers(raw_order).upper()
    if s in {"MDY", "US"}:
        return "MDY", None
    if s in {"DMY", "EU", "UK"}:
        return "DMY", None
    return None, f'FIX: `date_order` must be "MDY" or "DMY", got {raw_order!r}.'


def _build_iso(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _parse_eta_text(raw_eta: Any, date_order: str = "MDY") -> tuple[str | None, bool, str | None]:
    """Return (iso_date_or_none, is_valid, fix_msg_or_none)."""
    if raw_eta is None:
        return None, True, None
    if not isinstance(raw_eta, str):
        return None, False, "FIX: `eta_text` must be a string (or empty string when unavailable)."

    s = UNICODE_DASHES_RE.sub("-", unicodedata.normalize("NFC", raw_eta))
    s = _strip_wrappers(s)
    s = re.sub(
        r"^(?:eta|estimated\s+(?:delivery|arrival)|expected\s+(?:delivery|arrival)|delivery\s+(?:date|window)|arrives(?:\s+by|\s+on)?)\s*(?::|->)?\s*",
        "",
        s,
        flags=re.I,
    )
    s = _strip_wrappers(s)
    low = s.lower()
    if low in NULL_ETA_VALUES or (
        not re.search(r"\d", s) and any(tok in low for tok in ("tbd", "pending", "unavailable", "unknown", "awaiting", "n/a"))
    ):
        return None, True, None

    s = WEEKDAY_PREFIX_RE.sub("", s).strip()
    s = re.sub(r"\s*\((?:estimated|by\s+[^)]+)\)\s*$", "", s, flags=re.I).strip()

    # 1. YYYY-MM-DD, YYYY/MM/DD, or YYYY.MM.DD
    m_iso = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m_iso:
        iso = _build_iso(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        if iso is None:
            return None, False, f"FIX: `eta_text` {raw_eta!r} is not a real calendar date."
        return iso, True, None

    # 2. DD.MM.YYYY
    m_dot = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", s)
    if m_dot:
        iso = _build_iso(int(m_dot.group(3)), int(m_dot.group(2)), int(m_dot.group(1)))
        if iso is None:
            return None, False, f"FIX: `eta_text` {raw_eta!r} is not a real calendar date."
        return iso, True, None

    # 3. A/B/YYYY or A-B-YYYY
    m_slash = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", s)
    if m_slash:
        a, b, y = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
        if a > 12:
            iso = _build_iso(y, b, a)
        elif b > 12:
            iso = _build_iso(y, a, b)
        elif date_order == "DMY":
            iso = _build_iso(y, b, a)
        else:
            iso = _build_iso(y, a, b)
        if iso is None:
            return None, False, f"FIX: `eta_text` {raw_eta!r} is not a real calendar date."
        return iso, True, None

    # 4. Month DD, YYYY
    m_mdy = re.fullmatch(r"([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", s)
    if m_mdy:
        mon = MONTHS.get(m_mdy.group(1).lower())
        if mon is not None:
            iso = _build_iso(int(m_mdy.group(3)), mon, int(m_mdy.group(2)))
            if iso is None:
                return None, False, f"FIX: `eta_text` {raw_eta!r} is not a real calendar date."
            return iso, True, None

    # 5. DD Month YYYY
    m_dmy = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s+(\d{4})", s)
    if m_dmy:
        mon = MONTHS.get(m_dmy.group(2).lower())
        if mon is not None:
            iso = _build_iso(int(m_dmy.group(3)), mon, int(m_dmy.group(1)))
            if iso is None:
                return None, False, f"FIX: `eta_text` {raw_eta!r} is not a real calendar date."
            return iso, True, None

    return None, False, f"FIX: `eta_text` {raw_eta!r} could not be parsed as a calendar date. Provide the exact date phrase or empty string."


def render_tracking_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with keys: merchant, order_id, carrier, tracking_number, eta_text, date_order."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` with no extra prose."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    keys = set(data.keys())
    missing = sorted(REQUIRED_BASE_KEYS - keys)
    extra = sorted(keys - ALLOWED_KEYS)
    if "eta_text" not in keys and "eta_date" not in keys:
        missing.append("eta_text")
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(sorted(set(missing)))}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra)}."]

    fixes: list[str] = []
    merchant, err = _normalize_merchant(data["merchant"])
    if err:
        fixes.append(err)

    order_id, err = _normalize_order_id(data["order_id"])
    if err:
        fixes.append(err)

    carrier, err = _normalize_carrier(data["carrier"])
    if err:
        fixes.append(err)

    tracking_number: str | None = None
    if carrier is not None:
        tracking_number, err = _normalize_tracking(data["tracking_number"], carrier)
        if err:
            fixes.append(err)

    if order_id is not None and tracking_number is not None and tracking_number == order_id:
        fixes.append("FIX: `tracking_number` must not be identical to `order_id`.")

    date_order, err = _normalize_date_order(data.get("date_order"))
    if err:
        fixes.append(err)

    raw_eta = data["eta_text"] if "eta_text" in data else data.get("eta_date")
    eta_date, eta_ok, err = _parse_eta_text(raw_eta, date_order=date_order or "MDY")
    if not eta_ok and err:
        fixes.append(err)

    if fixes or merchant is None or order_id is None or carrier is None or tracking_number is None:
        return None, fixes

    rendered = {
        "merchant": merchant,
        "order_id": order_id,
        "carrier": carrier,
        "tracking_number": tracking_number,
        "eta_date": eta_date,
    }
    return json.dumps(rendered, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None, help="Accepted for CLI compatibility; ignored by pure renderer.")
    args = ap.parse_args()

    if args.case:
        pass

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_tracking_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
