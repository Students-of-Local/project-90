#!/usr/bin/env python3
"""Render a pii-redact-audit transcription card into the canonical redaction JSON.

The <=3B student only transports text: it copies every line of the TEXT block, the MODE
word and the preserve-domains switch into one small JSON card. This script owns detection
and token assignment: Luhn-checked card numbers, valid US SSNs, email addresses, phone
numbers, IPv4 addresses and labelled US EINs. The same PII value always gets the same
token, and no raw PII is printed in the findings.

Input  (--input): the student's raw JSON card.
Output (stdout):  the canonical {"redacted_text", "counts", "total_findings", "findings"}
                  JSON, or `FIX: ...` lines with exit 1 when the card is not usable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TYPE_ORDER = ("cc", "ssn", "email", "phone", "ip", "ein")
MODES = ("redact", "audit_only")
CARD_KEYS = {"source_lines", "mode", "preserve_domains"}

# Highest priority first; a lower-priority span never cuts into an accepted higher one.
RANK = {name: index for index, name in enumerate(("email", "cc", "ssn", "ein", "ip", "phone"))}

# A card run: 13 to 19 digits with optional single spaces or hyphens, Luhn-checked later.
CC_RE = re.compile(r"(?<![\w])(\d(?:[ \-]?\d){12,18})(?![\w])")
SSN_RE = re.compile(r"(?<!\w)(\d{3}-\d{2}-\d{4})(?!\w)")
EMAIL_RE = re.compile(
    r"(?<![\w.%+\-'])([A-Za-z0-9._%+\-']+@(?:[A-Za-z0-9\-]+\.)+[A-Za-z]{2,})(?![\w\-])"
)
# North American numbers: (555) 123-4567, 555-123-4567, 555.123.4567.
PHONE_NANP_RE = re.compile(
    r"(?<![\w\-])(?:\(\d{3}\)[\s.\-]?\d{3}[\s.\-]?\d{4}|\d{3}[\s.\-]\d{3}[\s.\-]\d{4})(?![\w\-])"
)
# International numbers keep the leading plus: +44 20 7946 0958, +1-555-123-4567.
PHONE_INTL_RE = re.compile(
    r"(?<![\w\-])\+\d{1,3}(?:[\s.\-]?(?:\(\d{1,4}\)|\d{1,4})){2,5}(?![\w\-])"
)
IP_RE = re.compile(r"(?<![\w.])(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?![\w.])")
EIN_RE = re.compile(
    r"(?<!\w)(?:EIN|FEIN|TAX[\s\-]*ID|EMPLOYER\s+IDENTIFICATION(?:\s+NUMBER)?|TIN)\b"
    r"[^\n]{0,24}?(\d{2}-\d{7})(?!\d)",
    re.IGNORECASE,
)

_INVALID_SSN_AREAS = {"000", "666"}


class CardError(ValueError):
    """The card cannot be rendered; the student must re-emit the whole card."""


def _fail(message: str) -> CardError:
    return CardError(f"FIX: {message}")


def _strict_loads(text: str) -> object:
    def no_constant(name: str) -> object:
        raise _fail("The card is not valid JSON. Output one JSON object only.")

    def unique_pairs(pairs: list[tuple[str, object]]) -> dict:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            raise _fail("The card repeats a key. Keep exactly one of each key.")
        return dict(pairs)

    return json.loads(text, object_pairs_hook=unique_pairs, parse_constant=no_constant)


def load_card(raw: str) -> tuple[list[str], str, bool]:
    text = (raw or "").strip("\ufeff").strip()
    if not text:
        raise _fail(
            "Output is empty. Copy every line of the TEXT block into source_lines and output the JSON card."
        )
    if "```" in text:
        raise _fail("Remove markdown code fences. Output only the JSON card.")
    try:
        data = _strict_loads(text)
    except CardError:
        raise
    except ValueError:
        raise _fail("The card is not valid JSON. Output one JSON object only.") from None
    if not isinstance(data, dict):
        raise _fail("Output must be one JSON object that carries the card fields.")
    extra = sorted(set(data) - CARD_KEYS)
    if extra:
        raise _fail("Remove every key except source_lines, mode and preserve_domains.")
    lines = data.get("source_lines")
    if not isinstance(lines, list) or not lines:
        raise _fail("source_lines must be one non-empty list of strings, one string per TEXT line.")
    if not all(isinstance(line, str) for line in lines):
        raise _fail("Every source_lines entry must be a string copied from the TEXT block.")
    mode = data.get("mode", "redact")
    if not isinstance(mode, str) or mode.strip().lower() not in MODES:
        raise _fail("mode must be the word copied from the MODE line.")
    preserve = data.get("preserve_domains", False)
    if not isinstance(preserve, bool):
        raise _fail("preserve_domains must be true or false.")
    return list(lines), mode.strip().lower(), preserve


def luhn_valid(digits: str) -> bool:
    """True for a card-length digit run that passes the Luhn checksum."""
    if not digits.isdigit() or not 13 <= len(digits) <= 19:
        return False
    if digits[0] == "0" or len(set(digits)) == 1:
        return False
    total = 0
    for index, ch in enumerate(reversed(digits)):
        value = int(ch)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def valid_ssn(text: str) -> bool:
    area, group, serial = text.split("-")
    if area in _INVALID_SSN_AREAS or area.startswith("9"):
        return False
    return group != "00" and serial != "0000"


def valid_ip(text: str) -> bool:
    octets = text.split(".")
    for octet in octets:
        if len(octet) > 1 and octet.startswith("0"):
            return False
        if not 0 <= int(octet) <= 255:
            return False
    return True


def digit_count(text: str) -> int:
    return sum(ch.isdigit() for ch in text)


def identity(kind: str, text: str) -> str:
    """The dedupe key: one value, however it is printed, maps to one token."""
    if kind == "email":
        return text.casefold()
    if kind == "ip":
        return ".".join(str(int(octet)) for octet in text.split("."))
    return "".join(ch for ch in text if ch.isdigit())


def _email_domain(text: str) -> str:
    return text.split("@", 1)[1]


def candidates(line: str) -> list[tuple[int, int, int, str, str]]:
    """(rank, start, end, kind, value) spans found on one line."""
    found: list[tuple[int, int, int, str, str]] = []
    for match in EMAIL_RE.finditer(line):
        found.append((RANK["email"], match.start(1), match.end(1), "email", match.group(1)))
    for match in CC_RE.finditer(line):
        value = match.group(1)
        digits = "".join(ch for ch in value if ch.isdigit())
        if luhn_valid(digits):
            found.append((RANK["cc"], match.start(1), match.end(1), "cc", value))
    for match in SSN_RE.finditer(line):
        value = match.group(1)
        if valid_ssn(value):
            found.append((RANK["ssn"], match.start(1), match.end(1), "ssn", value))
    for match in EIN_RE.finditer(line):
        found.append((RANK["ein"], match.start(1), match.end(1), "ein", match.group(1)))
    for match in IP_RE.finditer(line):
        value = match.group(1)
        if valid_ip(value):
            found.append((RANK["ip"], match.start(1), match.end(1), "ip", value))
    for pattern in (PHONE_INTL_RE, PHONE_NANP_RE):
        for match in pattern.finditer(line):
            start, end = match.span(0)
            if 7 <= digit_count(match.group(0)) <= 15:
                found.append((RANK["phone"], start, end, "phone", match.group(0)))
    return found


def accept_spans(found: list[tuple[int, int, int, str, str]]) -> list[tuple[int, int, str, str]]:
    """Greedy highest-priority, leftmost non-overlapping spans -> (start, end, kind, value)."""
    ordered = sorted(found, key=lambda item: (item[0], item[1], -item[2]))
    taken: list[tuple[int, int, str, str]] = []
    for _, start, end, kind, value in ordered:
        if any(start < other_end and other_start < end for other_start, other_end, _, _ in taken):
            continue
        taken.append((start, end, kind, value))
    taken.sort(key=lambda item: item[0])
    return taken


def render(source_lines: list[str], mode: str, preserve_domains: bool) -> dict[str, object]:
    tokens: dict[tuple[str, str], str] = {}
    numbers: dict[str, int] = {kind: 0 for kind in TYPE_ORDER}
    domains: dict[tuple[str, str], str] = {}
    first_line: dict[tuple[str, str], int] = {}
    redacted: list[str] = []
    for line_number, line in enumerate(source_lines, start=1):
        spans = accept_spans(candidates(line))
        pieces: list[str] = []
        cursor = 0
        for start, end, kind, value in spans:
            key = (kind, identity(kind, value))
            if key not in tokens:
                numbers[kind] += 1
                tokens[key] = f"[PII_{kind.upper()}_{numbers[kind]}]"
                first_line[key] = line_number
                if kind == "email":
                    domains[key] = _email_domain(value)
            pieces.append(line[cursor:start])
            token = tokens[key]
            if kind == "email" and preserve_domains:
                pieces.append(f"{token}@{domains[key]}")
            else:
                pieces.append(token)
            cursor = end
        pieces.append(line[cursor:])
        redacted.append("".join(pieces))

    findings: list[dict[str, object]] = []
    counts: dict[str, int] = {}
    for kind in TYPE_ORDER:
        counts[kind] = numbers[kind]
        keys = [key for key in tokens if key[0] == kind]
        keys.sort(key=lambda key: int(tokens[key].rsplit("_", 1)[1].rstrip("]")))
        for key in keys:
            findings.append(
                {
                    "type": kind,
                    "token": tokens[key],
                    "line": first_line[key],
                    "luhn_valid": True if kind == "cc" else None,
                }
            )

    text = "\n".join(source_lines) if mode == "audit_only" else "\n".join(redacted)
    return {
        "redacted_text": text,
        "counts": counts,
        "total_findings": len(findings),
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        lines, mode, preserve = load_card(raw)
        payload = render(lines, mode, preserve)
    except CardError as exc:
        print(exc)
        return 1
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
