#!/usr/bin/env python3
"""Deterministic renderer for the mfg-qa-spec-check Project 90 skill.

The <=3B student only transcribes: lot identity, the drawing size with its two
allowances, the unit, and every measured reading.  This script does all QA math
with exact decimal arithmetic: USL/LSL, per-sample PASS/OOS status, pass and fail
counts, first-pass yield, mean, min, max, and the lot disposition.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

CARD_KEYS = (
    "lot_id",
    "part_number",
    "nominal",
    "tol_plus",
    "tol_minus",
    "unit",
    "measurements",
)
YIELD_QUANT = Decimal("0.01")
MEAN_QUANT = Decimal("0.0001")
NUMBER_RE = re.compile(r"[+\-]?\d+\s+\d+/\d+|[+\-]?\d+/\d+|[+\-]?\d+(?:,\d{3})*(?:\.\d+)?")
MICRO = ("\u00b5", "\u03bc")


def _clean_text(raw: object) -> str:
    """Normalize unicode minus/plus-or-minus signs and strip thousands commas."""
    text = str(raw)
    for ch in ("\u2212", "\u2013", "\u2014", "\u2015"):
        text = text.replace(ch, "-")
    text = text.replace("\u00b1", " ")
    text = text.replace(",", "")
    return text.strip()


def _parse_number(raw: object) -> Decimal | None:
    """Read the first number from a field: decimals, signed values, or inch fractions."""
    text = _clean_text(raw)
    match = NUMBER_RE.search(text)
    if match is None:
        return None
    token = match.group(0).strip()
    sign = Decimal(-1) if token.startswith("-") else Decimal(1)
    token = token.lstrip("+-").strip()
    if "/" in token:
        try:
            if " " in token:
                whole_text, frac_text = token.split(None, 1)
                numerator, denominator = frac_text.split("/")
                return sign * (
                    Decimal(whole_text) + Decimal(numerator) / Decimal(denominator)
                )
            numerator, denominator = token.split("/")
            return sign * (Decimal(numerator) / Decimal(denominator))
        except (ArithmeticError, ValueError):
            return None
    try:
        return sign * Decimal(token)
    except (ArithmeticError, ValueError):
        return None


def _fmt(value: Decimal) -> str:
    """Canonical decimal text: no exponent, no trailing zeros, no negative zero."""
    text = format(value.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in {"", "-0", "-"}:
        return "0"
    return text


def _norm_unit(raw: object) -> str:
    unit = str(raw).strip().lower()
    for ch in MICRO:
        unit = unit.replace(ch, "u")
    unit = unit.replace(".", "").replace(" ", "")
    if unit in {"inch", "inches", "in.", '"'}:
        return "in"
    if unit in {"millimeter", "millimeters", "millimetre", "millimetres"}:
        return "mm"
    return unit


def _sample_status(measured: Decimal, usl: Decimal, lsl: Decimal) -> str:
    if measured > usl:
        return "OOS_HIGH"
    if measured < lsl:
        return "OOS_LOW"
    return "PASS"


def build_report(card: dict) -> tuple[dict | None, list[str]]:
    """Turn the student's transcription card into the graded inspection report."""
    missing = [key for key in CARD_KEYS if key not in card]
    if missing:
        return None, [
            f"FIX: The card is missing required keys: {', '.join(missing)}. Output all 7 keys."
        ]

    lot_id = str(card["lot_id"]).strip()
    if not lot_id:
        return None, [
            "FIX: `lot_id` is empty. Copy the lot or batch number exactly as printed."
        ]
    part_number = str(card["part_number"]).strip()
    if not part_number:
        return None, [
            "FIX: `part_number` is empty. Copy the part or drawing number exactly as printed."
        ]

    unit = _norm_unit(card["unit"])
    if not unit:
        return None, ["FIX: `unit` is empty. Copy the spec unit, for example mm or in."]

    nominal = _parse_number(card["nominal"])
    if nominal is None:
        return None, [
            f"FIX: `nominal` must hold the drawing size number only (got {card['nominal']!r})."
        ]
    tol_plus = _parse_number(card["tol_plus"])
    if tol_plus is None:
        return None, [
            f"FIX: `tol_plus` must hold the upper allowance number only (got {card['tol_plus']!r})."
        ]
    tol_minus = _parse_number(card["tol_minus"])
    if tol_minus is None:
        return None, [
            f"FIX: `tol_minus` must hold the lower allowance number only (got {card['tol_minus']!r})."
        ]
    tol_plus = abs(tol_plus)
    tol_minus = abs(tol_minus)

    rows = card["measurements"]
    if not isinstance(rows, list) or not rows:
        return None, [
            "FIX: `measurements` must be a non-empty list of {sample_id, measured} objects, one per reading."
        ]

    usl = nominal + tol_plus
    lsl = nominal - tol_minus
    samples: list[dict] = []
    values: list[Decimal] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            return None, [
                f"FIX: measurements[{index}] must be an object with keys sample_id and measured."
            ]
        if "sample_id" not in row or "measured" not in row:
            return None, [
                f"FIX: measurements[{index}] is missing `sample_id` or `measured`."
            ]
        sample_id = str(row["sample_id"]).strip()
        if not sample_id:
            return None, [
                f"FIX: measurements[{index}].sample_id is empty. Copy the sample label exactly."
            ]
        measured = _parse_number(row["measured"])
        if measured is None:
            return None, [
                f"FIX: measurements[{index}].measured must be the reading number only "
                f"(got {row['measured']!r})."
            ]
        values.append(measured)
        samples.append(
            {
                "sample_id": sample_id,
                "measured": _fmt(measured),
                "status": _sample_status(measured, usl, lsl),
            }
        )

    total = Decimal(len(values))
    pass_count = sum(1 for sample in samples if sample["status"] == "PASS")
    fail_count = len(samples) - pass_count
    yield_pct = (Decimal(100) * Decimal(pass_count) / total).quantize(
        YIELD_QUANT, rounding=ROUND_HALF_UP
    )
    mean = (sum(values, Decimal(0)) / total).quantize(
        MEAN_QUANT, rounding=ROUND_HALF_UP
    )

    report = {
        "lot_id": lot_id,
        "part_number": part_number,
        "unit": unit,
        "nominal": _fmt(nominal),
        "tol_plus": _fmt(tol_plus),
        "tol_minus": _fmt(tol_minus),
        "usl": _fmt(usl),
        "lsl": _fmt(lsl),
        "samples": samples,
        "pass_count": pass_count,
        "fail_count": fail_count,
        "yield_pct": _fmt(yield_pct),
        "mean": _fmt(mean),
        "min_val": _fmt(min(values)),
        "max_val": _fmt(max(values)),
        "lot_disposition": "ACCEPT" if fail_count == 0 else "QUARANTINE",
    }
    return report, []


def render(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON card with the 7 required keys."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONE raw JSON object starting with {."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one raw JSON object starting with { and ending with }."
        ]
    try:
        card = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [
            f"FIX: Invalid JSON ({exc}). Output strictly valid JSON with double quotes."
        ]
    if not isinstance(card, dict):
        return None, ["FIX: The top-level JSON value must be an object."]
    report, fixes = build_report(card)
    if fixes or report is None:
        return None, fixes
    return json.dumps(report, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    rendered, fixes = render(Path(args.input).read_text(encoding="utf-8"))
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
