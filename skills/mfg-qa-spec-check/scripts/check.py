#!/usr/bin/env python3
"""Deterministic two-layer checker for the mfg-qa-spec-check Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and the rendered inspection report.
It verifies the exact report schema, recomputes USL/LSL, per-sample status, counts,
yield, mean, min, max and disposition, and proves every copied identifier and reading
really appears in the source sheet.
Layer 2 (`grade`):   runs Layer 1, then compares every report field against the hidden
expected record with exact decimal comparison.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REPORT_KEYS = {
    "lot_id",
    "part_number",
    "unit",
    "nominal",
    "tol_plus",
    "tol_minus",
    "usl",
    "lsl",
    "samples",
    "pass_count",
    "fail_count",
    "yield_pct",
    "mean",
    "min_val",
    "max_val",
    "lot_disposition",
}
SAMPLE_KEYS = {"sample_id", "measured", "status"}
CARD_KEYS = {
    "lot_id",
    "part_number",
    "nominal",
    "tol_plus",
    "tol_minus",
    "unit",
    "measurements",
}
VALID_STATUS = {"PASS", "OOS_HIGH", "OOS_LOW"}
YIELD_QUANT = Decimal("0.01")
MEAN_QUANT = Decimal("0.0001")
NUMBER_RE = re.compile(
    r"[+\-]?\d+\s+\d+/\d+|[+\-]?\d+/\d+|[+\-]?\d+(?:,\d{3})*(?:\.\d+)?"
)
TOKEN_RE = re.compile(
    r"(?<![\w\-])\d+\s+\d+/\d+|[+\-]?\d+/\d+|[+\-]?\d+(?:,\d{3})*(?:\.\d+)?"
)
MICRO = ("\u00b5", "\u03bc")


def _clean_text(raw: object) -> str:
    text = str(raw)
    for ch in ("\u2212", "\u2013", "\u2014", "\u2015"):
        text = text.replace(ch, "-")
    text = text.replace("\u00b1", " ")
    return text.replace(",", "").strip()


def _parse_number(raw: object) -> Decimal | None:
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


def _input_numbers(input_text: str) -> set[Decimal]:
    """Every number on the source sheet, signed and absolute, plus fraction values."""
    text = _clean_text(input_text)
    found: set[Decimal] = set()
    for match in TOKEN_RE.finditer(text):
        token = match.group(0).strip()
        value: Decimal | None
        if "/" in token:
            try:
                if " " in token:
                    whole_text, frac_text = token.split(None, 1)
                    numerator, denominator = frac_text.split("/")
                    value = Decimal(whole_text) + Decimal(numerator) / Decimal(
                        denominator
                    )
                else:
                    numerator, denominator = token.split("/")
                    value = Decimal(numerator) / Decimal(denominator)
            except (ArithmeticError, ValueError):
                value = None
        else:
            try:
                value = Decimal(token)
            except (ArithmeticError, ValueError):
                value = None
        if value is None:
            continue
        found.add(value)
        found.add(abs(value))
    return found


def _fmt(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0", "-"} else text


def _sample_status(measured: Decimal, usl: Decimal, lsl: Decimal) -> str:
    if measured > usl:
        return "OOS_HIGH"
    if measured < lsl:
        return "OOS_LOW"
    return "PASS"


def _load_report(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Transcribe the sheet into one raw JSON card with keys "
            + ", ".join(sorted(CARD_KEYS))
            + "."
        ]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONE raw JSON object."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one raw JSON object starting with { and ending with }."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The top-level JSON value must be an object."]
    if CARD_KEYS <= set(data) and "samples" not in data:
        return None, [
            "FIX: This is the transcription card, not the finished report. The renderer rejected "
            "the card, so fix the field its FIX line names and resend the card with exactly the "
            "7 keys: " + ", ".join(sorted(CARD_KEYS)) + "."
        ]
    return data, []


def check_runtime(input_text: str, output: str) -> list[str]:
    report, fixes = _load_report(output)
    if report is None:
        return fixes

    missing = sorted(REPORT_KEYS - set(report))
    if missing:
        return [f"FIX: Report is missing required keys: {', '.join(missing)}."]
    extra = sorted(set(report) - REPORT_KEYS)
    if extra:
        return [
            f"FIX: Report has unexpected keys: {', '.join(extra)}. Output exactly the 16 report keys."
        ]

    lot_id = str(report["lot_id"]).strip()
    part_number = str(report["part_number"]).strip()
    unit = _norm_unit(report["unit"])
    if not lot_id or not part_number or not unit:
        return [
            "FIX: lot_id, part_number and unit must all carry text copied from the sheet."
        ]

    numbers: dict[str, Decimal] = {}
    for field in (
        "nominal",
        "tol_plus",
        "tol_minus",
        "usl",
        "lsl",
        "yield_pct",
        "mean",
        "min_val",
        "max_val",
    ):
        value = _parse_number(report[field])
        if value is None:
            return [f"FIX: `{field}` must be a decimal number (got {report[field]!r})."]
        numbers[field] = value

    samples = report["samples"]
    if not isinstance(samples, list) or not samples:
        return ["FIX: `samples` must be a non-empty list with one object per reading."]

    parsed: list[tuple[str, Decimal, str]] = []
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict) or set(sample) != SAMPLE_KEYS:
            return [
                f"FIX: samples[{index}] must have exactly sample_id, measured and status "
                f"(got {sorted(sample) if isinstance(sample, dict) else type(sample).__name__})."
            ]
        sample_id = str(sample["sample_id"]).strip()
        measured = _parse_number(sample["measured"])
        status = str(sample["status"]).strip()
        if not sample_id or measured is None:
            return [
                f"FIX: samples[{index}] needs a non-empty sample_id and a numeric measured value."
            ]
        if status not in VALID_STATUS:
            return [
                f"FIX: samples[{index}].status must be PASS, OOS_HIGH or OOS_LOW (got {status!r})."
            ]
        parsed.append((sample_id, measured, status))

    nominal, tol_plus, tol_minus = (
        numbers["nominal"],
        numbers["tol_plus"],
        numbers["tol_minus"],
    )
    if tol_plus < 0 or tol_minus < 0:
        return ["FIX: tol_plus and tol_minus are magnitudes and can never be negative."]
    usl, lsl = nominal + tol_plus, nominal - tol_minus
    if numbers["usl"] != usl or numbers["lsl"] != lsl:
        return [
            f"FIX: The spec limits are wrong. usl must be {_fmt(usl)} and lsl must be {_fmt(lsl)} "
            f"from nominal {_fmt(nominal)} with tol_plus {_fmt(tol_plus)} and tol_minus {_fmt(tol_minus)}."
        ]

    for index, (sample_id, measured, status) in enumerate(parsed):
        if status != _sample_status(measured, usl, lsl):
            return [
                f"FIX: samples[{index}] ({sample_id}) is {_fmt(measured)} against lsl {_fmt(lsl)} and usl "
                f"{_fmt(usl)}, so its status must be {_sample_status(measured, usl, lsl)}."
            ]

    total = Decimal(len(parsed))
    pass_count = sum(1 for _sid, _m, status in parsed if status == "PASS")
    fail_count = len(parsed) - pass_count
    yield_pct = (Decimal(100) * Decimal(pass_count) / total).quantize(
        YIELD_QUANT, rounding=ROUND_HALF_UP
    )
    mean = (
        sum((value for _sid, value, _state in parsed), Decimal(0)) / total
    ).quantize(MEAN_QUANT, rounding=ROUND_HALF_UP)
    min_val = min(value for _sid, value, _state in parsed)
    max_val = max(value for _sid, value, _state in parsed)
    disposition = "ACCEPT" if fail_count == 0 else "QUARANTINE"

    counted = {"pass_count": pass_count, "fail_count": fail_count}
    for field, expected_int in counted.items():
        got = report[field]
        if isinstance(got, bool) or not isinstance(got, int) or got != expected_int:
            return [
                f"FIX: `{field}` must be the integer {expected_int} for these samples."
            ]

    expectations = {
        "yield_pct": yield_pct,
        "mean": mean,
        "min_val": min_val,
        "max_val": max_val,
    }
    for field, expected_value in expectations.items():
        if numbers[field] != expected_value:
            return [
                f"FIX: `{field}` must be {_fmt(expected_value)}, not {report[field]!r}."
            ]

    disposition_got = str(report["lot_disposition"]).strip().upper()
    if disposition_got != disposition:
        return [
            f"FIX: `lot_disposition` must be {disposition}: {fail_count} failing reading(s) out of "
            f"{len(parsed)}. ACCEPT only when fail_count is 0."
        ]

    lowered = " ".join(_clean_text(input_text).lower().split())
    for field, value in (("lot_id", lot_id), ("part_number", part_number)):
        needle = " ".join(value.lower().split())
        if needle not in lowered:
            return [
                f"FIX: `{field}` value {value!r} does not appear on the sheet. Copy it exactly as printed."
            ]

    known = _input_numbers(input_text)
    for index, (sample_id, measured, _state) in enumerate(parsed):
        sid = " ".join(sample_id.lower().split())
        if sid not in lowered:
            return [
                f"FIX: samples[{index}].sample_id {sample_id!r} is not a label on the sheet. Copy it exactly."
            ]
        if measured not in known and abs(measured) not in known:
            return [
                f"FIX: samples[{index}] ({sample_id}) measured value {_fmt(measured)} does not appear on the "
                "sheet. Re-read that row and copy the reading exactly. A fraction reading stays "
                "exactly as printed on the sheet; never convert it to a decimal."
            ]
    for field in ("nominal", "tol_plus", "tol_minus"):
        if numbers[field] not in known and abs(numbers[field]) not in known:
            return [
                f"FIX: `{field}` value {_fmt(numbers[field])} does not appear on the sheet. Copy it exactly."
            ]

    return []


def _compare_decimal(errors: list[str], label: str, got: Any, expected: Any) -> None:
    got_value = _parse_number(got)
    expected_value = _parse_number(expected)
    if got_value is None or expected_value is None or got_value != expected_value:
        errors.append(f"FAIL: {label} got {got!r}, expected {expected!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    report, _fixes = _load_report(output)
    expected = case["expected"]
    if report is None or not isinstance(expected, dict):
        return ["FAIL: Output or expected value is not a report object."]

    for field in ("lot_id", "part_number"):
        if str(report[field]).strip() != str(expected[field]).strip():
            errors.append(
                f"FAIL: {field} got {report[field]!r}, expected {expected[field]!r}."
            )
    if _norm_unit(report["unit"]) != _norm_unit(expected["unit"]):
        errors.append(
            f"FAIL: unit got {report['unit']!r}, expected {expected['unit']!r}."
        )

    for field in (
        "nominal",
        "tol_plus",
        "tol_minus",
        "usl",
        "lsl",
        "yield_pct",
        "mean",
        "min_val",
        "max_val",
    ):
        _compare_decimal(errors, field, report[field], expected[field])

    for field in ("pass_count", "fail_count"):
        if report[field] != expected[field]:
            errors.append(
                f"FAIL: {field} got {report[field]!r}, expected {expected[field]!r}."
            )

    if (
        str(report["lot_disposition"]).strip().upper()
        != str(expected["lot_disposition"]).strip().upper()
    ):
        errors.append(
            f"FAIL: lot_disposition got {report['lot_disposition']!r}, expected {expected['lot_disposition']!r}."
        )

    got_samples, exp_samples = report["samples"], expected["samples"]
    if not isinstance(exp_samples, list) or len(got_samples) != len(exp_samples):
        errors.append(
            f"FAIL: samples got {len(got_samples)} rows, expected {len(exp_samples)}."
        )
        return errors
    for index, (got, exp) in enumerate(zip(got_samples, exp_samples)):
        if str(got["sample_id"]).strip() != str(exp["sample_id"]).strip():
            errors.append(
                f"FAIL: samples[{index}].sample_id got {got['sample_id']!r}, expected {exp['sample_id']!r}."
            )
        _compare_decimal(
            errors, f"samples[{index}].measured", got["measured"], exp["measured"]
        )
        if str(got["status"]).strip() != str(exp["status"]).strip():
            errors.append(
                f"FAIL: samples[{index}].status got {got['status']!r}, expected {exp['status']!r}."
            )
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
        check_runtime(str(case["input"]), output)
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
