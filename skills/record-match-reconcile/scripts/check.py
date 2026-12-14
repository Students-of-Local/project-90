#!/usr/bin/env python3
"""Deterministic two-layer checker for the record-match-reconcile Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and the rendered reconciliation.
  It re-parses both CSV row lists and the matching options, then requires the
  rendered object to be structurally legal: every input id appears exactly once
  across matches and unmatched lists, every match obeys its stated rule, every
  amount and delta ties out to the input cents, and every total ties out.
Layer 2 (`grade`):   runs Layer 1 plus an exact structural comparison against
  case["expected"].

stdlib only; no network, no subprocess.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TOP_KEYS = {"matches", "unmatched_left", "unmatched_right", "totals", "notes"}
MATCH_KEYS = {"left_ids", "right_ids", "amount", "delta", "rule"}
TOTAL_KEYS = {"left", "right", "matched", "delta"}
INPUT_KEYS = {"left", "right", "key", "tolerance", "mode", "normalize"}
TOLERANCE_KEYS = {"amount", "date_days"}
NORMALIZE_KEYS = {"case", "trim"}
KEYS = {"date+amount", "ref+amount", "amount"}
MODES = {"one_to_one", "many_to_one"}
RULES = {"exact_key", "amount_date_tolerance", "fuzzy_reference", "many_to_one"}
RULE_ORDER = ("exact_key", "amount_date_tolerance", "fuzzy_reference", "many_to_one")
CURRENCY_WORDS = ("USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF")
CURRENCY_SYMBOLS = ("$", "\u20ac", "\u00a3", "\u00a5", "\u00a0", "\u2212")


def _to_cents(value: Any) -> int | None:
    """Exact cents for a JSON number, or None when it is not cent-exact."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        dec = Decimal(str(value))
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    if dec != dec.quantize(Decimal("0.01")):
        return None
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _money_to_cents(text: str) -> int | None:
    raw = str(text).strip()
    if not raw:
        return None
    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative = True
        raw = raw[1:-1].strip()
    for symbol in CURRENCY_SYMBOLS:
        raw = raw.replace(symbol, "")
    upper = raw.upper()
    for word in CURRENCY_WORDS:
        upper = upper.replace(word, "")
    raw = upper.replace(",", "").replace(" ", "").replace("+", "")
    if not raw:
        return None
    body = raw[1:] if raw.startswith("-") else raw
    whole, dot, frac = body.partition(".")
    if not body or not whole.isdigit() or (dot and not frac.isdigit()):
        return None
    try:
        dec = Decimal(raw)
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    cents = int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return -cents if negative else cents


def _parse_date(text: str) -> date | None:
    raw = str(text).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%m/%d/%Y", "%m-%d-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def _normalize_ref(text: str, *, trim: bool, fold: bool) -> str:
    value = str(text).strip() if trim else str(text)
    return value.casefold() if fold else value


def _alnum_prefix(text: str) -> str:
    chars: list[str] = []
    for ch in text:
        if ch.isalnum():
            chars.append(ch)
        if len(chars) >= 4:
            break
    return "".join(chars)


def _digit_runs(text: str) -> set[str]:
    runs: set[str] = set()
    current: list[str] = []
    for ch in text:
        if ch.isdigit():
            current.append(ch)
        else:
            if len(current) >= 4:
                runs.add("".join(current))
            current = []
    if len(current) >= 4:
        runs.add("".join(current))
    return runs


def _fuzzy_ref(left: str, right: str) -> bool:
    if not left or not right:
        return False
    prefix_left = _alnum_prefix(left)
    prefix_right = _alnum_prefix(right)
    if len(prefix_left) >= 4 and prefix_left == prefix_right:
        return True
    return bool(_digit_runs(left) & _digit_runs(right))


def _parse_input(case_input: Any) -> tuple[dict[str, Any] | None, list[str]]:
    if isinstance(case_input, dict):
        data = case_input
    elif isinstance(case_input, str):
        try:
            data = json.loads(case_input)
        except json.JSONDecodeError as exc:
            return None, [f"FIX: Case input is not valid JSON ({exc})."]
    else:
        return None, ["FIX: Case input must be a JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Case input must be a JSON object."]
    missing = sorted(INPUT_KEYS - set(data.keys()))
    if missing:
        return None, [f"FIX: Case input is missing: {', '.join(missing)}."]
    if data["key"] not in KEYS:
        return None, ["FIX: Case input key is not supported."]
    if data["mode"] not in MODES:
        return None, ["FIX: Case input mode is not supported."]
    tolerance = data["tolerance"]
    normalize = data["normalize"]
    if not isinstance(tolerance, dict) or not isinstance(normalize, dict):
        return None, ["FIX: Case input tolerance and normalize must be objects."]
    trim = bool(normalize.get("trim", True))
    fold = bool(normalize.get("case", True))
    parsed_sides: dict[str, list[dict[str, Any]]] = {}
    for side in ("left", "right"):
        rows = data[side]
        if not isinstance(rows, list):
            return None, [f"FIX: Case input `{side}` must be an array of CSV rows."]
        records: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in rows:
            if not isinstance(row, str) or not row.strip():
                continue
            try:
                cells = next(csv.reader([row]))
            except (csv.Error, StopIteration):
                return None, [f"FIX: Case input `{side}` has an unreadable CSV row."]
            if len(cells) != 4:
                return None, [f"FIX: Case input `{side}` row does not have 4 cells."]
            rec_id = cells[0].strip() if trim else cells[0]
            if rec_id.lower() == "id":
                continue
            if not rec_id or rec_id in seen:
                return None, [f"FIX: Case input `{side}` has an empty or repeated id."]
            seen.add(rec_id)
            when = _parse_date(cells[1])
            cents = _money_to_cents(cells[2])
            if when is None or cents is None:
                return None, [
                    f"FIX: Case input `{side}` has an unreadable date or amount."
                ]
            records.append(
                {
                    "id": rec_id,
                    "date": when,
                    "cents": cents,
                    "ref": _normalize_ref(cells[3], trim=trim, fold=fold),
                }
            )
        parsed_sides[side] = records
    amount = tolerance.get("amount")
    days = tolerance.get("date_days")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount < 0:
        return None, ["FIX: Case input tolerance.amount is invalid."]
    if isinstance(days, bool) or not isinstance(days, int) or days < 0:
        return None, ["FIX: Case input tolerance.date_days is invalid."]
    tol_cents = int(
        (Decimal(str(amount)) * Decimal("100")).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    return {
        "key": data["key"],
        "mode": data["mode"],
        "tol_cents": tol_cents,
        "date_days": days,
        "left": parsed_sides["left"],
        "right": parsed_sides["right"],
    }, []


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one reconciliation JSON object with matches, unmatched_left, unmatched_right, totals, notes."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences (```). Output ONLY the reconciliation JSON object."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _read_ids(value: Any, label: str, fixes: list[str]) -> list[str]:
    if not isinstance(value, list) or not value:
        fixes.append(f"FIX: `{label}` must be a non-empty JSON array of id strings.")
        return []
    ids: list[str] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, str) or not item:
            fixes.append(f"FIX: `{label}[{index}]` must be a non-empty id string.")
            continue
        if item in ids:
            fixes.append(f"FIX: `{label}` repeats an id.")
            continue
        ids.append(item)
    return ids


def _key_match(left: dict[str, Any], right: dict[str, Any], key: str) -> bool:
    if left["cents"] != right["cents"]:
        return False
    if key == "date+amount":
        return left["date"] == right["date"]
    if key == "ref+amount":
        return left["ref"] == right["ref"]
    return True


def _date_gap(left: dict[str, Any], right: dict[str, Any]) -> int:
    return abs((left["date"] - right["date"]).days)


def _validate_match_rule(
    left: list[dict[str, Any]],
    right: list[dict[str, Any]],
    rule: str,
    parsed: dict[str, Any],
    label: str,
    fixes: list[str],
) -> None:
    if rule == "exact_key":
        if len(left) != 1 or len(right) != 1:
            fixes.append(
                f"FIX: `{label}` must match one left id to one right id for a one-to-one key match."
            )
        elif not _key_match(left[0], right[0], parsed["key"]):
            fixes.append(
                f"FIX: `{label}` is not a valid one-to-one key match for its inputs."
            )
    elif rule == "amount_date_tolerance":
        if len(left) != 1 or len(right) != 1:
            fixes.append(
                f"FIX: `{label}` must match one left id to one right id for a one-to-one tolerance match."
            )
        else:
            gap = abs(left[0]["cents"] - right[0]["cents"])
            days = _date_gap(left[0], right[0])
            if gap > parsed["tol_cents"] or days > parsed["date_days"]:
                fixes.append(
                    f"FIX: `{label}` exceeds the stated amount or date tolerance for its inputs."
                )
    elif rule == "fuzzy_reference":
        if len(left) != 1 or len(right) != 1:
            fixes.append(
                f"FIX: `{label}` must match one left id to one right id for a one-to-one reference match."
            )
        else:
            gap = abs(left[0]["cents"] - right[0]["cents"])
            if gap > parsed["tol_cents"] or not _fuzzy_ref(
                left[0]["ref"], right[0]["ref"]
            ):
                fixes.append(
                    f"FIX: `{label}` does not share a reference token and amount within tolerance."
                )
    elif rule == "many_to_one":
        if parsed["mode"] != "many_to_one":
            fixes.append(
                f"FIX: `{label}` uses a grouped rule, but the case mode is one-to-one."
            )
        elif len(left) < 2 or len(right) != 1:
            fixes.append(
                f"FIX: `{label}` a grouped match needs at least 2 left ids and exactly 1 right id."
            )
        else:
            gap = abs(sum(rec["cents"] for rec in left) - right[0]["cents"])
            if gap > parsed["tol_cents"]:
                fixes.append(
                    f"FIX: `{label}` grouped left sum does not equal its right amount."
                )
            if any(_date_gap(rec, right[0]) > parsed["date_days"] for rec in left):
                fixes.append(
                    f"FIX: `{label}` grouped match has a date outside the stated tolerance."
                )


def check_runtime(case_input: Any, output: str) -> list[str]:
    parsed, fixes = _parse_input(case_input)
    data, out_fixes = _parse_output(output)
    fixes.extend(out_fixes)
    if fixes or parsed is None or data is None:
        return fixes

    missing = sorted(TOP_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - TOP_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected JSON keys: {', '.join(extra)}.")
    if fixes:
        return fixes

    left_by_id = {rec["id"]: rec for rec in parsed["left"]}
    right_by_id = {rec["id"]: rec for rec in parsed["right"]}
    all_ids = set(left_by_id) | set(right_by_id)

    seen: dict[str, str] = {}

    def claim(rec_id: str, where: str) -> bool:
        if rec_id not in all_ids:
            fixes.append(f"FIX: `{where}` names an id that is not in the input.")
            return False
        if rec_id in seen:
            fixes.append(
                f"FIX: An id appears more than once across matches and unmatched lists (in {seen[rec_id]} and {where})."
            )
            return False
        seen[rec_id] = where
        return True

    raw_matches = data["matches"]
    if not isinstance(raw_matches, list):
        fixes.append("FIX: `matches` must be a JSON array.")
        raw_matches = []
    matches: list[dict[str, Any]] = []
    matched_left_cents = 0
    for index, item in enumerate(raw_matches, start=1):
        label = f"matches[{index}]"
        if not isinstance(item, dict):
            fixes.append(
                f"FIX: `{label}` must be an object with left_ids, right_ids, amount, delta, rule."
            )
            continue
        m_missing = sorted(MATCH_KEYS - set(item.keys()))
        m_extra = sorted(set(item.keys()) - MATCH_KEYS)
        if m_missing:
            fixes.append(f"FIX: `{label}` is missing: {', '.join(m_missing)}.")
        if m_extra:
            fixes.append(f"FIX: `{label}` has extra keys: {', '.join(m_extra)}.")
        if m_missing or m_extra:
            continue
        left_ids = _read_ids(item["left_ids"], label + ".left_ids", fixes)
        right_ids = _read_ids(item["right_ids"], label + ".right_ids", fixes)
        rule = item["rule"]
        if not isinstance(rule, str) or rule not in RULES:
            fixes.append(
                f"FIX: `{label}.rule` must be one of the four allowed matching rules."
            )
            continue
        amount = _to_cents(item["amount"])
        delta = _to_cents(item["delta"])
        if amount is None:
            fixes.append(f"FIX: `{label}.amount` must be a cent-exact JSON number.")
        if delta is None:
            fixes.append(f"FIX: `{label}.delta` must be a cent-exact JSON number.")
        if not left_ids or not right_ids:
            continue
        if not all(claim(rec_id, label + ".left_ids") for rec_id in left_ids):
            continue
        if not all(claim(rec_id, label + ".right_ids") for rec_id in right_ids):
            continue
        left_recs = [left_by_id[rec_id] for rec_id in left_ids if rec_id in left_by_id]
        right_recs = [
            right_by_id[rec_id] for rec_id in right_ids if rec_id in right_by_id
        ]
        if len(left_recs) != len(left_ids) or len(right_recs) != len(right_ids):
            continue
        left_sum = sum(rec["cents"] for rec in left_recs)
        right_sum = sum(rec["cents"] for rec in right_recs)
        if amount is not None and amount != left_sum:
            fixes.append(
                f"FIX: `{label}.amount` must equal the sum of its left id amounts."
            )
        if delta is not None and amount is not None and delta != left_sum - right_sum:
            fixes.append(
                f"FIX: `{label}.delta` must equal its left sum minus its right sum."
            )
        _validate_match_rule(left_recs, right_recs, rule, parsed, label, fixes)
        matched_left_cents += left_sum
        matches.append(item)

    for key, side_map in (
        ("unmatched_left", left_by_id),
        ("unmatched_right", right_by_id),
    ):
        value = data[key]
        if not isinstance(value, list):
            fixes.append(f"FIX: `{key}` must be a JSON array of id strings.")
            continue
        for index, rec_id in enumerate(value, start=1):
            if not isinstance(rec_id, str) or not rec_id:
                fixes.append(f"FIX: `{key}[{index}]` must be a non-empty id string.")
                continue
            if rec_id not in side_map:
                fixes.append(
                    f"FIX: `{key}` names an id that is not in that side of the input."
                )
                continue
            claim(rec_id, key)

    missing_ids = sorted(all_ids - set(seen))
    if missing_ids:
        fixes.append(
            "FIX: Every input id must appear exactly once across matches and unmatched lists; one or more ids are missing."
        )

    totals = data["totals"]
    if not isinstance(totals, dict):
        fixes.append(
            "FIX: `totals` must be an object with left, right, matched, delta."
        )
    else:
        t_missing = sorted(TOTAL_KEYS - set(totals.keys()))
        t_extra = sorted(set(totals.keys()) - TOTAL_KEYS)
        if t_missing:
            fixes.append(f"FIX: `totals` is missing: {', '.join(t_missing)}.")
        if t_extra:
            fixes.append(f"FIX: `totals` has extra keys: {', '.join(t_extra)}.")
        if not t_missing and not t_extra:
            left_total = sum(rec["cents"] for rec in parsed["left"])
            right_total = sum(rec["cents"] for rec in parsed["right"])
            values: dict[str, int] = {}
            for field in ("left", "right", "matched", "delta"):
                cents = _to_cents(totals[field])
                if cents is None:
                    fixes.append(
                        f"FIX: `totals.{field}` must be a cent-exact JSON number."
                    )
                else:
                    values[field] = cents
            if len(values) == 4:
                if values["left"] != left_total:
                    fixes.append(
                        "FIX: `totals.left` must equal the sum of all left input amounts."
                    )
                if values["right"] != right_total:
                    fixes.append(
                        "FIX: `totals.right` must equal the sum of all right input amounts."
                    )
                if values["matched"] != matched_left_cents:
                    fixes.append(
                        "FIX: `totals.matched` must equal the sum of the matched left amounts."
                    )
                if values["delta"] != left_total - right_total:
                    fixes.append(
                        "FIX: `totals.delta` must equal the left total minus the right total."
                    )

    raw_notes = data["notes"]
    if not isinstance(raw_notes, list) or not all(
        isinstance(n, str) for n in raw_notes
    ):
        fixes.append("FIX: `notes` must be a JSON array of strings.")
    else:
        expected_notes = [
            f"{rule} used"
            for rule in RULE_ORDER
            if any(m.get("rule") == rule for m in matches)
        ]
        if raw_notes != expected_notes:
            fixes.append(
                "FIX: `notes` must name exactly the rules that fired, in rule order."
            )
    return fixes


def _diff_expected(data: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(expected, dict):
        return ["FAIL: case expected value is not an object."]
    if set(expected.keys()) != TOP_KEYS:
        errors.append(f"FAIL: expected object keys are {sorted(expected.keys())}.")
    got_matches = data.get("matches")
    exp_matches = expected.get("matches")
    if not isinstance(got_matches, list) or not isinstance(exp_matches, list):
        return errors + ["FAIL: matches must be an array on both sides."]
    if len(got_matches) != len(exp_matches):
        errors.append(
            f"FAIL: matches has {len(got_matches)} rows, expected {len(exp_matches)}."
        )
    for index, (got, exp) in enumerate(zip(got_matches, exp_matches), start=1):
        label = f"matches[{index}]"
        if not isinstance(got, dict) or not isinstance(exp, dict):
            errors.append(f"FAIL: {label} must be an object.")
            continue
        if got.get("left_ids") != exp.get("left_ids"):
            errors.append(
                f"FAIL: {label}.left_ids={got.get('left_ids')!r} expected {exp.get('left_ids')!r}"
            )
        if got.get("right_ids") != exp.get("right_ids"):
            errors.append(
                f"FAIL: {label}.right_ids={got.get('right_ids')!r} expected {exp.get('right_ids')!r}"
            )
        if got.get("rule") != exp.get("rule"):
            errors.append(
                f"FAIL: {label}.rule={got.get('rule')!r} expected {exp.get('rule')!r}"
            )
        for field in ("amount", "delta"):
            got_cents = _to_cents(got.get(field))
            exp_cents = _to_cents(exp.get(field))
            if got_cents is None or exp_cents is None or got_cents != exp_cents:
                errors.append(
                    f"FAIL: {label}.{field}={got.get(field)!r} expected {exp.get(field)!r}"
                )
    for field in ("unmatched_left", "unmatched_right", "notes"):
        if data.get(field) != expected.get(field):
            errors.append(
                f"FAIL: {field}={data.get(field)!r} expected {expected.get(field)!r}"
            )
    got_totals = data.get("totals")
    exp_totals = expected.get("totals")
    if not isinstance(got_totals, dict) or not isinstance(exp_totals, dict):
        errors.append("FAIL: totals must be an object on both sides.")
    else:
        for field in ("left", "right", "matched", "delta"):
            got_cents = _to_cents(got_totals.get(field))
            exp_cents = _to_cents(exp_totals.get(field))
            if got_cents is None or exp_cents is None or got_cents != exp_cents:
                errors.append(
                    f"FAIL: totals.{field}={got_totals.get(field)!r} expected {exp_totals.get(field)!r}"
                )
    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    try:
        data = json.loads(output.strip())
    except json.JSONDecodeError:
        return ["FAIL: output is not valid JSON."]
    return _diff_expected(data, case.get("expected", {}))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(case.get("input"), output)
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
