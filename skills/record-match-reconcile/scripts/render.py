#!/usr/bin/env python3
"""Deterministic matching engine for the record-match-reconcile Project 90 skill.

The <=3B student does ONE bounded job: copy the two CSV row lists and the four
matching options out of the input object into a flat JSON card.  This script owns
every mechanical step after that: CSV row parsing, id/date/amount/ref
normalization, the ordered matching passes, many-to-one grouping, the exact cent
totals, and the notes list.

Pure function of `--input` only (the student's JSON card).  No ground truth, no
case payload, no prose.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from itertools import combinations
from pathlib import Path
from typing import Any

CARD_KEYS = {"left", "right", "key", "tolerance", "mode", "normalize"}
TOLERANCE_KEYS = {"amount", "date_days"}
NORMALIZE_KEYS = {"case", "trim"}
KEYS = {"date+amount", "ref+amount", "amount"}
MODES = {"one_to_one", "many_to_one"}
RULE_ORDER = ("exact_key", "amount_date_tolerance", "fuzzy_reference", "many_to_one")
CURRENCY_WORDS = ("USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF")
CURRENCY_SYMBOLS = ("$", "\u20ac", "\u00a3", "\u00a5", "\u00a0", "\u2212")
MAX_MANY_LEFT = 4
MAX_MANY_SIZE = 3
FENCE_RE = r"^```(?:json)?\s*\n(.*)\n```\s*$"
NUMERIC_RE = r"^-?\d+(?:\.\d+)?$"


def _parse_card(raw_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with left, right, key, tolerance, mode, normalize."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences (```). Output ONLY one raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one raw JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _check_options(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    missing = sorted(CARD_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - CARD_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected JSON keys: {', '.join(extra)}.")
    if fixes:
        return fixes

    if data["key"] not in KEYS:
        fixes.append("FIX: `key` must be one of date+amount, ref+amount, amount.")
    if data["mode"] not in MODES:
        fixes.append("FIX: `mode` must be one_to_one or many_to_one.")

    tolerance = data["tolerance"]
    if not isinstance(tolerance, dict):
        fixes.append("FIX: `tolerance` must be an object with amount and date_days.")
    else:
        t_missing = sorted(TOLERANCE_KEYS - set(tolerance.keys()))
        t_extra = sorted(set(tolerance.keys()) - TOLERANCE_KEYS)
        if t_missing:
            fixes.append(f"FIX: `tolerance` is missing: {', '.join(t_missing)}.")
        if t_extra:
            fixes.append(f"FIX: `tolerance` has extra keys: {', '.join(t_extra)}.")
        if not t_missing and not t_extra:
            amount = tolerance["amount"]
            days = tolerance["date_days"]
            if (
                isinstance(amount, bool)
                or not isinstance(amount, (int, float))
                or amount < 0
            ):
                fixes.append("FIX: `tolerance.amount` must be a non-negative number.")
            if isinstance(days, bool) or not isinstance(days, int) or days < 0:
                fixes.append(
                    "FIX: `tolerance.date_days` must be a non-negative integer."
                )

    normalize = data["normalize"]
    if not isinstance(normalize, dict):
        fixes.append("FIX: `normalize` must be an object with case and trim booleans.")
    else:
        n_missing = sorted(NORMALIZE_KEYS - set(normalize.keys()))
        n_extra = sorted(set(normalize.keys()) - NORMALIZE_KEYS)
        if n_missing:
            fixes.append(f"FIX: `normalize` is missing: {', '.join(n_missing)}.")
        if n_extra:
            fixes.append(f"FIX: `normalize` has extra keys: {', '.join(n_extra)}.")
        if not n_missing and not n_extra:
            for name in ("case", "trim"):
                if not isinstance(normalize[name], bool):
                    fixes.append(f"FIX: `normalize.{name}` must be true or false.")
    return fixes


def _money_to_cents(text: str) -> int | None:
    """Reduce a printed money token to exact cents, or None when it is not money."""
    raw = text.strip()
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
    if not _is_numeric(raw):
        return None
    try:
        dec = Decimal(raw)
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    cents = int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return -cents if negative else cents


def _is_numeric(text: str) -> bool:
    body = text[1:] if text.startswith("-") else text
    if not body:
        return False
    whole, dot, frac = body.partition(".")
    if not whole.isdigit() or (dot and not frac.isdigit()):
        return False
    return True


def _parse_date(text: str) -> date | None:
    raw = text.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%m/%d/%Y", "%m-%d-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def _normalize_ref(text: str, *, trim: bool, fold: bool) -> str:
    value = text.strip() if trim else text
    return value.casefold() if fold else value


def _fuzzy_ref(left: str, right: str) -> bool:
    if not left or not right:
        return False
    prefix_left = _alnum_prefix(left)
    prefix_right = _alnum_prefix(right)
    if len(prefix_left) >= 4 and prefix_left == prefix_right:
        return True
    return bool(_digit_runs(left) & _digit_runs(right))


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


def _parse_rows(
    rows: Any,
    side: str,
    *,
    trim: bool,
    fold: bool,
) -> tuple[list[dict[str, Any]] | None, list[str]]:
    if not isinstance(rows, list):
        return None, [f"FIX: `{side}` must be a JSON array of CSV row strings."]
    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    fixes: list[str] = []
    for index, row in enumerate(rows, start=1):
        label = f"{side}[{index}]"
        if not isinstance(row, str):
            fixes.append(f"FIX: `{label}` must be one CSV row string.")
            continue
        if not row.strip():
            continue
        try:
            cells = next(csv.reader([row]))
        except (csv.Error, StopIteration):
            fixes.append(f"FIX: `{label}` is not a readable CSV row.")
            continue
        if len(cells) != 4:
            fixes.append(
                f"FIX: `{label}` must have exactly 4 comma-separated cells: id,date,amount,ref."
            )
            continue
        raw_id = cells[0].strip() if trim else cells[0]
        if raw_id.lower() == "id":
            continue
        if not raw_id:
            fixes.append(f"FIX: `{label}` has an empty id.")
            continue
        if raw_id in seen:
            fixes.append(f"FIX: `{side}` repeats id {raw_id!r}.")
            continue
        seen.add(raw_id)
        when = _parse_date(cells[1])
        if when is None:
            fixes.append(f"FIX: `{label}` date {cells[1]!r} is not a readable date.")
            continue
        cents = _money_to_cents(cells[2])
        if cents is None:
            fixes.append(
                f"FIX: `{label}` amount {cells[2]!r} is not a readable money amount."
            )
            continue
        ref = _normalize_ref(cells[3], trim=trim, fold=fold)
        parsed.append(
            {
                "id": raw_id,
                "date": when,
                "cents": cents,
                "ref": ref,
                "index": len(parsed),
            }
        )
    if not parsed and not fixes:
        fixes.append(f"FIX: `{side}` has no data rows.")
    return parsed, fixes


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


def _build_match(
    left: list[dict[str, Any]],
    right: list[dict[str, Any]],
    left_idx: list[int],
    right_idx: list[int],
    rule: str,
) -> dict[str, Any]:
    left_sum = sum(left[i]["cents"] for i in left_idx)
    right_sum = sum(right[j]["cents"] for j in right_idx)
    return {
        "left_ids": [left[i]["id"] for i in left_idx],
        "right_ids": [right[j]["id"] for j in right_idx],
        "amount": _num(left_sum),
        "delta": _num(left_sum - right_sum),
        "rule": rule,
    }


def _num(cents: int) -> float:
    return float(Decimal(cents) / Decimal("100"))


def match_records(
    left: list[dict[str, Any]],
    right: list[dict[str, Any]],
    *,
    key: str,
    amount_tol_cents: int,
    date_days: int,
    mode: str,
) -> dict[str, Any]:
    """Run the ordered passes and return the canonical reconciliation object."""
    used_left = [False] * len(left)
    used_right = [False] * len(right)
    groups: list[tuple[list[int], list[int], str]] = []

    # Pass 1: exact key.
    for i, lrec in enumerate(left):
        if used_left[i]:
            continue
        for j, rrec in enumerate(right):
            if used_right[j]:
                continue
            if _key_match(lrec, rrec, key):
                used_left[i] = True
                used_right[j] = True
                groups.append(([i], [j], "exact_key"))
                break

    # Pass 2: amount and date tolerance.
    for i, lrec in enumerate(left):
        if used_left[i]:
            continue
        best: tuple[int, int, int] | None = None
        for j, rrec in enumerate(right):
            if used_right[j]:
                continue
            amount_gap = abs(lrec["cents"] - rrec["cents"])
            day_gap = _date_gap(lrec, rrec)
            if amount_gap > amount_tol_cents or day_gap > date_days:
                continue
            candidate = (amount_gap, day_gap, j)
            if best is None or candidate < best:
                best = candidate
        if best is not None:
            j = best[2]
            used_left[i] = True
            used_right[j] = True
            groups.append(([i], [j], "amount_date_tolerance"))

    # Pass 3: fuzzy reference with amount tolerance.
    for i, lrec in enumerate(left):
        if used_left[i]:
            continue
        best: tuple[int, int] | None = None
        for j, rrec in enumerate(right):
            if used_right[j]:
                continue
            if abs(lrec["cents"] - rrec["cents"]) > amount_tol_cents:
                continue
            if not _fuzzy_ref(lrec["ref"], rrec["ref"]):
                continue
            candidate = (abs(lrec["cents"] - rrec["cents"]), j)
            if best is None or candidate < best:
                best = candidate
        if best is not None:
            j = best[1]
            used_left[i] = True
            used_right[j] = True
            groups.append(([i], [j], "fuzzy_reference"))

    # Pass 4: many_to_one (only when requested).
    if mode == "many_to_one":
        for j, rrec in enumerate(right):
            if used_right[j]:
                continue
            candidates = [
                i
                for i, lrec in enumerate(left)
                if not used_left[i] and _date_gap(lrec, rrec) <= date_days
            ][:MAX_MANY_LEFT]
            best: tuple[int, int, tuple[int, ...]] | None = None
            for size in range(2, min(MAX_MANY_SIZE, len(candidates)) + 1):
                for combo in combinations(candidates, size):
                    gap = abs(sum(left[i]["cents"] for i in combo) - rrec["cents"])
                    if gap > amount_tol_cents:
                        continue
                    candidate = (gap, size, combo)
                    if best is None or candidate < best:
                        best = candidate
            if best is not None:
                combo = list(best[2])
                for i in combo:
                    used_left[i] = True
                used_right[j] = True
                groups.append((combo, [j], "many_to_one"))

    matches = [_build_match(left, right, li, ri, rule) for li, ri, rule in groups]
    unmatched_left = [left[i]["id"] for i, used in enumerate(used_left) if not used]
    unmatched_right = [right[j]["id"] for j, used in enumerate(used_right) if not used]
    total_left = sum(rec["cents"] for rec in left)
    total_right = sum(rec["cents"] for rec in right)
    matched_cents = sum(sum(left[i]["cents"] for i in li) for li, _ri, _rule in groups)
    notes = [
        f"{rule} used" for rule in RULE_ORDER if any(m["rule"] == rule for m in matches)
    ]
    return {
        "matches": matches,
        "unmatched_left": unmatched_left,
        "unmatched_right": unmatched_right,
        "totals": {
            "left": _num(total_left),
            "right": _num(total_right),
            "matched": _num(matched_cents),
            "delta": _num(total_left - total_right),
        },
        "notes": notes,
    }


def render_reconciliation(raw_text: str) -> tuple[str | None, list[str]]:
    data, fixes = _parse_card(raw_text)
    if data is None:
        return None, fixes
    fixes.extend(_check_options(data))
    if fixes:
        return None, fixes

    trim = bool(data["normalize"]["trim"])
    fold = bool(data["normalize"]["case"])
    left, left_fixes = _parse_rows(data["left"], "left", trim=trim, fold=fold)
    right, right_fixes = _parse_rows(data["right"], "right", trim=trim, fold=fold)
    fixes.extend(left_fixes)
    fixes.extend(right_fixes)
    if fixes or left is None or right is None:
        return None, fixes

    tol_amount = data["tolerance"]["amount"]
    tol_cents = int(
        (Decimal(str(tol_amount)) * Decimal("100")).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    result = match_records(
        left,
        right,
        key=data["key"],
        amount_tol_cents=tol_cents,
        date_days=int(data["tolerance"]["date_days"]),
        mode=data["mode"],
    )
    return json.dumps(result, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_reconciliation(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
