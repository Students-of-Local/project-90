#!/usr/bin/env python3
"""Deterministic eval generator for the record-match-reconcile Project 90 skill.

The generator owns its own reference reconciliation (CSV row parsing, ordered
matching passes, many-to-one grouping, exact cent totals, rule notes).  It builds
the input object from the same record tuples, so `expected` is computed from its
own records and is never produced by running the skill, its renderer, or its
checker.

Usage:
  python3 scripts/eval_generators/record-match-reconcile.py --split dev
  python3 scripts/eval_generators/record-match-reconcile.py --split heldout
  python3 scripts/eval_generators/record-match-reconcile.py --split both
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from itertools import combinations
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS = ROOT / "skills" / "record-match-reconcile" / "evals"

DEV_SEED = 20260301
HELDOUT_SEED = 20260901
HUNDRED = Decimal("100")
RULE_ORDER = ("exact_key", "amount_date_tolerance", "fuzzy_reference", "many_to_one")
CURRENCY_WORDS = ("USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF")
CURRENCY_SYMBOLS = ("$", "\u20ac", "\u00a3", "\u00a5", "\u00a0", "\u2212")
MAX_MANY_LEFT = 4
MAX_MANY_SIZE = 3


# ---------------------------------------------------------------------------
# Independent reference engine
# ---------------------------------------------------------------------------


def _money_to_cents(text: str) -> int:
    raw = str(text).strip()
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
    body = raw[1:] if raw.startswith("-") else raw
    whole, dot, frac = body.partition(".")
    if not body or not whole.isdigit() or (dot and not frac.isdigit()):
        raise ValueError(f"not money: {text!r}")
    dec = Decimal(raw)
    cents = int((dec * HUNDRED).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return -cents if negative else cents


def _parse_date(text: str) -> date:
    raw = str(text).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%m/%d/%Y", "%m-%d-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"not a date: {text!r}")


def _normalize_ref(text: str, trim: bool, fold: bool) -> str:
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
    a = _alnum_prefix(left)
    b = _alnum_prefix(right)
    if len(a) >= 4 and a == b:
        return True
    return bool(_digit_runs(left) & _digit_runs(right))


def _csv_row(rec_id: str, when: str, amount: str, ref: str) -> str:
    cells = [rec_id, when, amount, ref]
    out: list[str] = []
    for cell in cells:
        if any(ch in cell for ch in ',"\n'):
            out.append('"' + cell.replace('"', '""') + '"')
        else:
            out.append(cell)
    return ",".join(out)


def _parse_rows(rows: list[str], trim: bool, fold: bool) -> list[dict[str, Any]]:
    parsed: list[dict[str, Any]] = []
    for row in rows:
        cells = next(csv.reader([row]))
        rec_id = cells[0].strip() if trim else cells[0]
        if rec_id.lower() == "id":
            continue
        parsed.append(
            {
                "id": rec_id,
                "date": _parse_date(cells[1]),
                "cents": _money_to_cents(cells[2]),
                "ref": _normalize_ref(cells[3], trim, fold),
            }
        )
    return parsed


def _num(cents: int) -> float:
    return float(Decimal(cents) / HUNDRED)


def _key_match(left: dict[str, Any], right: dict[str, Any], key: str) -> bool:
    if left["cents"] != right["cents"]:
        return False
    if key == "date+amount":
        return left["date"] == right["date"]
    if key == "ref+amount":
        return left["ref"] == right["ref"]
    return True


def _gap_days(left: dict[str, Any], right: dict[str, Any]) -> int:
    return abs((left["date"] - right["date"]).days)


def reconcile(
    left: list[dict[str, Any]],
    right: list[dict[str, Any]],
    key: str,
    tol_cents: int,
    date_days: int,
    mode: str,
) -> dict[str, Any]:
    used_left = [False] * len(left)
    used_right = [False] * len(right)
    groups: list[tuple[list[int], list[int], str]] = []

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

    for i, lrec in enumerate(left):
        if used_left[i]:
            continue
        best: tuple[int, int, int] | None = None
        for j, rrec in enumerate(right):
            if used_right[j]:
                continue
            amount_gap = abs(lrec["cents"] - rrec["cents"])
            day_gap = _gap_days(lrec, rrec)
            if amount_gap > tol_cents or day_gap > date_days:
                continue
            candidate = (amount_gap, day_gap, j)
            if best is None or candidate < best:
                best = candidate
        if best is not None:
            j = best[2]
            used_left[i] = True
            used_right[j] = True
            groups.append(([i], [j], "amount_date_tolerance"))

    for i, lrec in enumerate(left):
        if used_left[i]:
            continue
        best: tuple[int, int] | None = None
        for j, rrec in enumerate(right):
            if used_right[j]:
                continue
            if abs(lrec["cents"] - rrec["cents"]) > tol_cents:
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

    if mode == "many_to_one":
        for j, rrec in enumerate(right):
            if used_right[j]:
                continue
            candidates = [
                i
                for i, lrec in enumerate(left)
                if not used_left[i] and _gap_days(lrec, rrec) <= date_days
            ][:MAX_MANY_LEFT]
            best: tuple[int, int, tuple[int, ...]] | None = None
            for size in range(2, min(MAX_MANY_SIZE, len(candidates)) + 1):
                for combo in combinations(candidates, size):
                    gap = abs(sum(left[i]["cents"] for i in combo) - rrec["cents"])
                    if gap > tol_cents:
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

    matches = []
    for left_idx, right_idx, rule in groups:
        left_sum = sum(left[i]["cents"] for i in left_idx)
        right_sum = sum(right[j]["cents"] for j in right_idx)
        matches.append(
            {
                "left_ids": [left[i]["id"] for i in left_idx],
                "right_ids": [right[j]["id"] for j in right_idx],
                "amount": _num(left_sum),
                "delta": _num(left_sum - right_sum),
                "rule": rule,
            }
        )

    unmatched_left = [left[i]["id"] for i, used in enumerate(used_left) if not used]
    unmatched_right = [right[j]["id"] for j, used in enumerate(used_right) if not used]
    total_left = sum(rec["cents"] for rec in left)
    total_right = sum(rec["cents"] for rec in right)
    matched = sum(sum(left[i]["cents"] for i in li) for li, _ri, _rule in groups)
    notes = [
        f"{rule} used" for rule in RULE_ORDER if any(m["rule"] == rule for m in matches)
    ]
    result = {
        "matches": matches,
        "unmatched_left": unmatched_left,
        "unmatched_right": unmatched_right,
        "totals": {
            "left": _num(total_left),
            "right": _num(total_right),
            "matched": _num(matched),
            "delta": _num(total_left - total_right),
        },
        "notes": notes,
    }
    _assert_invariants(result, left, right)
    return result


def _assert_invariants(
    result: dict[str, Any], left: list[dict[str, Any]], right: list[dict[str, Any]]
) -> None:
    """Fail loudly if the generator ever builds a double match or a broken total."""
    seen: set[str] = set()
    matched_left = 0
    for match in result["matches"]:
        for rec_id in match["left_ids"] + match["right_ids"]:
            assert rec_id not in seen, f"double match: {rec_id}"
            seen.add(rec_id)
        matched_left += round(match["amount"] * 100)
    for rec_id in result["unmatched_left"] + result["unmatched_right"]:
        assert rec_id not in seen, f"id both matched and unmatched: {rec_id}"
        seen.add(rec_id)
    all_ids = {rec["id"] for rec in left} | {rec["id"] for rec in right}
    assert seen == all_ids, f"partition broken: missing {sorted(all_ids - seen)}"
    assert round(result["totals"]["left"] * 100) == sum(rec["cents"] for rec in left)
    assert round(result["totals"]["right"] * 100) == sum(rec["cents"] for rec in right)
    assert round(result["totals"]["matched"] * 100) == matched_left
    assert round(result["totals"]["delta"] * 100) == sum(
        rec["cents"] for rec in left
    ) - sum(rec["cents"] for rec in right)


# ---------------------------------------------------------------------------
# Case specs
# ---------------------------------------------------------------------------


def _spec(
    case_id: str,
    left: list[tuple[str, str, str, str]],
    right: list[tuple[str, str, str, str]],
    *,
    key: str = "date+amount",
    amount: float = 0.01,
    days: int = 1,
    mode: str = "one_to_one",
    case_fold: bool = True,
    trim: bool = True,
) -> dict[str, Any]:
    return {
        "id": case_id,
        "left": left,
        "right": right,
        "key": key,
        "tolerance": {"amount": amount, "date_days": days},
        "mode": mode,
        "normalize": {"case": case_fold, "trim": trim},
    }


DEV_SPECS = [
    _spec(
        "dev-bank-gl-clean",
        [
            ("L-1001", "2026-01-05", "1250.00", "ACME PAYROLL"),
            ("L-1002", "2026-01-06", "88.50", "OFFICE CO"),
            ("L-1003", "2026-01-07", "420.00", "RENT JAN"),
            ("L-1004", "2026-01-08", "35.25", "COFFEE"),
        ],
        [
            ("R-71", "2026-01-05", "1250.00", "ACME PAYROLL"),
            ("R-72", "2026-01-06", "88.50", "OFFICE CO"),
            ("R-73", "2026-01-07", "420.00", "RENT JAN"),
            ("R-74", "2026-01-08", "35.25", "COFFEE"),
        ],
    ),
    _spec(
        "dev-invoice-payment-partial",
        [
            ("I-201", "2026-02-01", "1200.00", "INV 201 NORTH"),
            ("I-202", "2026-02-01", "300.00", "INV 202 SOUTH"),
            ("I-203", "2026-02-02", "75.00", "INV 203 EAST"),
            ("I-204", "2026-02-03", "60.00", "INV 204 WEST"),
        ],
        [
            ("P-900", "2026-02-01", "1200.00", "PAY NORTH 201"),
            ("P-901", "2026-02-01", "300.00", "PAY SOUTH 202"),
            ("P-902", "2026-02-02", "74.99", "PAY EAST 203"),
        ],
    ),
    _spec(
        "dev-po-receipt-date-skew",
        [
            ("PO-1", "2026-03-10", "500.00", "PO 7001"),
            ("PO-2", "2026-03-11", "250.00", "PO 7002"),
            ("PO-3", "2026-03-12", "125.00", "PO 7003"),
        ],
        [
            ("RC-1", "2026-03-11", "500.00", "RC 7001"),
            ("RC-2", "2026-03-12", "250.00", "RC 7002"),
            ("RC-3", "2026-03-13", "125.00", "RC 7003"),
        ],
    ),
    _spec(
        "dev-amount-tolerance",
        [
            ("A-1", "2026-04-01", "100.00", "FUEL"),
            ("A-2", "2026-04-02", "200.00", "TOLLS"),
        ],
        [
            ("B-1", "2026-04-01", "100.01", "FUEL"),
            ("B-2", "2026-04-02", "200.04", "TOLLS"),
        ],
    ),
    _spec(
        "dev-fuzzy-reference",
        [
            ("INV-7001", "2026-05-01", "640.00", "ACME-7001"),
            ("INV-7002", "2026-05-01", "220.00", "BETA-7002"),
        ],
        [
            ("CHK7001", "2026-05-06", "640.00", "acme 7001 payment"),
            ("PAY-7002", "2026-05-02", "220.00", "beta 7002"),
        ],
    ),
    _spec(
        "dev-duplicate-vendors",
        [
            ("V-1", "2026-06-01", "950.00", "NORTHBRIDGE SUPPLY"),
            ("V-2", "2026-06-01", "950.00", "NORTHBRIDGE SUPPLY"),
            ("V-3", "2026-06-02", "300.00", "NORTHBRIDGE SUPPLY"),
        ],
        [
            ("PV-1", "2026-06-01", "950.00", "NORTHBRIDGE SUPPLY"),
            ("PV-2", "2026-06-02", "300.00", "NORTHBRIDGE SUPPLY"),
        ],
    ),
    _spec(
        "dev-many-to-one-payment",
        [
            ("INV-11", "2026-07-01", "100.00", "INV 11"),
            ("INV-12", "2026-07-01", "50.00", "INV 12"),
            ("INV-13", "2026-07-02", "75.00", "INV 13"),
        ],
        [
            ("PAY-1", "2026-07-02", "150.00", "WIRE 11 12"),
            ("PAY-2", "2026-07-02", "75.00", "WIRE 13"),
        ],
        mode="many_to_one",
    ),
    _spec(
        "dev-no-matches",
        [
            ("N-1", "2026-08-01", "111.11", "ALPHA"),
            ("N-2", "2026-08-02", "222.22", "BETA"),
        ],
        [
            ("M-1", "2026-08-10", "999.99", "GAMMA"),
            ("M-2", "2026-08-11", "888.88", "DELTA"),
        ],
    ),
    _spec(
        "dev-currency-all-match",
        [
            ("C-1", "2026-09-01", "$1250.00", "ACME"),
            ("C-2", "2026-09-02", "USD 99.50", "BETA"),
        ],
        [
            ("D-1", "2026-09-01", "1250.00", "ACME"),
            ("D-2", "2026-09-02", "$99.50", "BETA"),
        ],
    ),
    _spec(
        "dev-mixed-remainder",
        [
            ("X-1", "2026-10-01", "400.00", "INV 8001"),
            ("X-2", "2026-10-02", "150.00", "INV 8002"),
            ("X-3", "2026-10-03", "60.00", "INV 8003"),
            ("X-4", "2026-10-04", "25.00", "INV 8004"),
        ],
        [
            ("Y-1", "2026-10-01", "400.00", "INV8001"),
            ("Y-2", "2026-10-03", "150.01", "INV 8002"),
            ("Y-3", "2026-10-09", "60.00", "ref 8003"),
            ("Y-4", "2026-10-04", "25.50", "misc"),
        ],
    ),
]


HELDOUT_SPECS = [
    _spec(
        "heldout-bank-gl-exact",
        [
            ("BK-441", "2026-11-02", "3120.40", "PAYROLL NOV"),
            ("BK-442", "2026-11-03", "76.10", "UTILITY"),
            ("BK-443", "2026-11-04", "1100.00", "RENT NOV"),
            ("BK-444", "2026-11-05", "19.99", "SOFTWARE"),
            ("BK-445", "2026-11-06", "245.75", "FREIGHT"),
        ],
        [
            ("GL-90", "2026-11-02", "3120.40", "PAYROLL NOV"),
            ("GL-91", "2026-11-03", "76.10", "UTILITY"),
            ("GL-92", "2026-11-04", "1100.00", "RENT NOV"),
            ("GL-93", "2026-11-05", "19.99", "SOFTWARE"),
            ("GL-94", "2026-11-06", "245.75", "FREIGHT"),
        ],
    ),
    _spec(
        "heldout-bank-gl-mixed",
        [
            ("BK-501", "2026-11-10", "640.00", "VENDOR A"),
            ("BK-502", "2026-11-11", "315.20", "VENDOR B"),
            ("BK-503", "2026-11-12", "88.00", "VENDOR C"),
            ("BK-504", "2026-11-13", "42.00", "VENDOR D"),
        ],
        [
            ("GL-101", "2026-11-10", "640.00", "VENDOR A"),
            ("GL-102", "2026-11-12", "315.21", "VENDOR B"),
            ("GL-103", "2026-11-15", "88.00", "ref 503"),
        ],
    ),
    _spec(
        "heldout-invoice-payment-shortpay",
        [
            ("IV-310", "2026-12-01", "980.00", "INV 310"),
            ("IV-311", "2026-12-02", "240.50", "INV 311"),
            ("IV-312", "2026-12-03", "65.00", "INV 312"),
        ],
        [
            ("PM-810", "2026-12-01", "980.01", "PAY 310"),
            ("PM-811", "2026-12-03", "240.50", "PAY 311"),
            ("PM-812", "2026-12-03", "64.50", "PAY 312"),
        ],
    ),
    _spec(
        "heldout-invoice-payment-fuzzy",
        [
            ("INV-5501", "2026-12-05", "440.00", "DELTA-5501"),
            ("INV-5502", "2026-12-05", "125.00", "OMEGA-5502"),
        ],
        [
            ("CHK-5501", "2026-12-12", "440.00", "delta 5501 settlement"),
            ("WIRE-5502", "2026-12-11", "125.00", "omega 5502 settlement"),
        ],
    ),
    _spec(
        "heldout-po-receipt-skew",
        [
            ("PO-8801", "2026-12-10", "760.00", "PO 8801"),
            ("PO-8802", "2026-12-10", "80.00", "PO 8802"),
            ("PO-8803", "2026-12-11", "42.50", "PO 8803"),
        ],
        [
            ("RC-8801", "2026-12-11", "760.00", "RC 8801"),
            ("RC-8802", "2026-12-11", "80.00", "RC 8802"),
            ("RC-8803", "2026-12-12", "42.50", "RC 8803"),
        ],
    ),
    _spec(
        "heldout-po-receipt-partial",
        [
            ("PO-9001", "2026-12-15", "310.00", "PO 9001"),
            ("PO-9002", "2026-12-15", "120.00", "PO 9002"),
            ("PO-9003", "2026-12-16", "64.00", "PO 9003"),
            ("PO-9004", "2026-12-17", "18.00", "PO 9004"),
        ],
        [
            ("RC-9001", "2026-12-15", "310.00", "RC 9001"),
            ("RC-9002", "2026-12-16", "120.00", "RC 9002"),
        ],
    ),
    _spec(
        "heldout-vendor-dupes",
        [
            ("DV-1", "2026-10-20", "700.00", "SUMMIT PARTS"),
            ("DV-2", "2026-10-20", "700.00", "SUMMIT PARTS"),
            ("DV-3", "2026-10-20", "700.00", "SUMMIT PARTS"),
        ],
        [
            ("DP-1", "2026-10-20", "700.00", "SUMMIT PARTS"),
            ("DP-2", "2026-10-20", "700.00", "SUMMIT PARTS"),
        ],
    ),
    _spec(
        "heldout-vendor-dupes-two-sided",
        [
            ("DV-11", "2026-10-22", "315.00", "RIVER TOOLS"),
            ("DV-12", "2026-10-22", "315.00", "RIVER TOOLS"),
        ],
        [
            ("DP-11", "2026-10-22", "315.00", "RIVER TOOLS"),
            ("DP-12", "2026-10-22", "315.00", "RIVER TOOLS"),
            ("DP-13", "2026-10-22", "315.00", "RIVER TOOLS"),
        ],
    ),
    _spec(
        "heldout-many-two-groups",
        [
            ("MI-1", "2026-09-10", "200.00", "INV 1"),
            ("MI-2", "2026-09-10", "100.00", "INV 2"),
            ("MI-3", "2026-09-11", "90.00", "INV 3"),
            ("MI-4", "2026-09-11", "60.00", "INV 4"),
        ],
        [
            ("MP-1", "2026-09-11", "300.00", "BATCH 1 2"),
            ("MP-2", "2026-09-11", "150.00", "BATCH 3 4"),
        ],
        mode="many_to_one",
    ),
    _spec(
        "heldout-many-three",
        [
            ("TI-1", "2026-09-20", "100.00", "INV 1"),
            ("TI-2", "2026-09-20", "75.00", "INV 2"),
            ("TI-3", "2026-09-21", "25.00", "INV 3"),
        ],
        [
            ("TP-1", "2026-09-21", "200.00", "ONE WIRE"),
        ],
        mode="many_to_one",
    ),
    _spec(
        "heldout-no-matches",
        [
            ("NM-1", "2026-08-20", "17.00", "ALPHA"),
            ("NM-2", "2026-08-21", "29.00", "BETA"),
        ],
        [
            ("NR-1", "2026-09-20", "17.50", "GAMMA"),
            ("NR-2", "2026-09-21", "29.50", "DELTA"),
        ],
    ),
    _spec(
        "heldout-currency-all-match",
        [
            ("FC-1", "2026-07-15", "EUR 1450.00", "EURO VENDOR"),
            ("FC-2", "2026-07-16", "GBP 220.00", "POUND VENDOR"),
        ],
        [
            ("GC-1", "2026-07-15", "1450.00", "EURO VENDOR"),
            ("GC-2", "2026-07-16", "220.00", "POUND VENDOR"),
        ],
    ),
    _spec(
        "heldout-ref-key",
        [
            ("RK-1", "2026-06-10", "500.00", "ORDER 5150"),
            ("RK-2", "2026-06-11", "125.00", "ORDER 5151"),
        ],
        [
            ("RG-1", "2026-06-20", "500.00", "ORDER 5150"),
            ("RG-2", "2026-06-21", "125.00", "ORDER 5151"),
        ],
        key="ref+amount",
        days=0,
    ),
    _spec(
        "heldout-amount-key",
        [
            ("AK-1", "2026-05-10", "88.00", "ONE"),
            ("AK-2", "2026-05-11", "44.00", "TWO"),
        ],
        [
            ("AG-1", "2026-06-01", "88.00", "THREE"),
            ("AG-2", "2026-06-02", "44.00", "FOUR"),
        ],
        key="amount",
        days=0,
    ),
    _spec(
        "heldout-trim-case",
        [
            ("TC-1", "2026-04-10", "300.00", "  ACME  "),
            ("TC-2", "2026-04-11", "150.00", "  BETA  "),
        ],
        [
            ("TG-1", "2026-04-10", "300.00", "acme"),
            ("TG-2", "2026-04-11", "150.00", "beta"),
        ],
    ),
    _spec(
        "heldout-zero-tolerance",
        [
            ("ZT-1", "2026-03-10", "90.00", "ONE"),
            ("ZT-2", "2026-03-11", "45.00", "TWO"),
        ],
        [
            ("ZG-1", "2026-03-10", "90.00", "ONE"),
            ("ZG-2", "2026-03-11", "45.01", "TWO"),
        ],
        amount=0.0,
        days=0,
    ),
    _spec(
        "heldout-date-skew-two",
        [
            ("DS-1", "2026-02-10", "210.00", "SHIP 610"),
            ("DS-2", "2026-02-11", "45.00", "SHIP 611"),
        ],
        [
            ("DG-1", "2026-02-12", "210.00", "SHIP 610"),
            ("DG-2", "2026-02-13", "45.00", "SHIP 611"),
        ],
        days=2,
    ),
    _spec(
        "heldout-mixed-all-rules",
        [
            ("MX-1", "2026-01-10", "600.00", "INV 9001"),
            ("MX-2", "2026-01-11", "300.00", "INV 9002"),
            ("MX-3", "2026-01-12", "120.00", "INV 9003"),
            ("MX-4", "2026-01-13", "80.00", "INV 9004"),
            ("MX-5", "2026-01-13", "40.00", "INV 9005"),
        ],
        [
            ("MY-1", "2026-01-10", "600.00", "INV9001"),
            ("MY-2", "2026-01-12", "300.01", "INV 9002"),
            ("MY-3", "2026-01-20", "120.00", "ref 9003"),
            ("MY-4", "2026-01-14", "120.00", "BATCH 4 5"),
        ],
        mode="many_to_one",
        days=1,
    ),
]


def _build_case(spec: dict[str, Any]) -> dict[str, Any]:
    left = _parse_rows(
        [_csv_row(*rec) for rec in spec["left"]],
        spec["normalize"]["trim"],
        spec["normalize"]["case"],
    )
    right = _parse_rows(
        [_csv_row(*rec) for rec in spec["right"]],
        spec["normalize"]["trim"],
        spec["normalize"]["case"],
    )
    tol_cents = int(
        (Decimal(str(spec["tolerance"]["amount"])) * HUNDRED).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    expected = reconcile(
        left,
        right,
        spec["key"],
        tol_cents,
        spec["tolerance"]["date_days"],
        spec["mode"],
    )
    input_obj = {
        "left": [_csv_row(*rec) for rec in spec["left"]],
        "right": [_csv_row(*rec) for rec in spec["right"]],
        "key": spec["key"],
        "tolerance": spec["tolerance"],
        "mode": spec["mode"],
        "normalize": spec["normalize"],
    }
    return {"id": spec["id"], "input": input_obj, "expected": expected}


def write_split(split: str) -> int:
    specs = DEV_SPECS if split == "dev" else HELDOUT_SPECS
    cases = [_build_case(spec) for spec in specs]
    EVALS.mkdir(parents=True, exist_ok=True)
    path = EVALS / f"{split}.jsonl"
    path.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} {split} cases to {path}")
    return len(cases)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "heldout", "both"], default="both")
    args = ap.parse_args()
    if args.split in {"dev", "both"}:
        write_split("dev")
    if args.split in {"heldout", "both"}:
        write_split("heldout")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
