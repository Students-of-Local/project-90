#!/usr/bin/env python3
"""Render a txn-rule-categorize transcription card into the canonical categorization JSON.

The <=3B student only transports text: it copies the BATCH id and every line under
TRANSACTIONS: into one two-key JSON card. This script owns parsing, categorization and every
total: it parses each ID | Date | Merchant | Amount line with Decimal, classifies the merchant
with one priority-ordered closed-enum rule table, and flags review rows.

Input  (--input): the student's raw JSON card.
Output (stdout):  the canonical {"batch_id", "transactions", "category_totals",
                  "total_outflow", "total_inflow", "net_cashflow", "review_ids",
                  "categorized_count", "uncategorized_count"} JSON, or `FIX: ...` lines with
                  exit 1 when the card is not usable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CATEGORY_ORDER = (
    "payroll",
    "cloud_infra",
    "saas_software",
    "travel_lodging",
    "meals_dining",
    "shipping_logistics",
    "office_supplies",
    "utilities_telecom",
    "professional_services",
    "marketing_ads",
    "bank_fees",
    "uncategorized",
)
SORTED_CATEGORIES = tuple(sorted(CATEGORY_ORDER))
CARD_KEYS = {"batch_id", "txn_lines"}

MAX_BATCH_ID_CHARS = 120
MAX_LINES = 200
MAX_ID_CHARS = 64
MAX_MERCHANT_CHARS = 120
MAX_AMOUNT = Decimal("1000000000")
REVIEW_OUTFLOW = Decimal("5000.00")
CENT = Decimal("0.01")

AMOUNT_RE = re.compile(r"^[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Priority order: the first category with a matching merchant rule wins. Specific rules sit
# above general ones, so Google Ads is marketing and Google Cloud is cloud_infra.
CATEGORY_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "payroll",
        (
            r"\bpayroll\b",
            r"\bsalar(?:y|ies)\b",
            r"\bwages?\b",
            r"\bdirect deposit\b",
            r"\bpaychex\b",
            r"\bgusto\b",
            r"\bjustworks\b",
            r"\brippling\b",
            r"\bonpay\b",
            r"\badp\b",
            r"\bpaylocity\b",
            r"\bpaycom\b",
        ),
    ),
    (
        "marketing_ads",
        (
            r"\bgoogle ads\b",
            r"\badwords\b",
            r"\bfacebook ads\b",
            r"\bfb ads\b",
            r"\bmeta (?:platforms|ads)\b",
            r"\binstagram ads\b",
            r"\blinkedin ads\b",
            r"\btiktok ads\b",
            r"\bbing ads\b",
            r"\bmailchimp\b",
            r"\bconstant contact\b",
            r"\bhubspot\b",
            r"\bklaviyo\b",
            r"\bsemrush\b",
            r"\bahrefs\b",
            r"\bcanva\b",
            r"\bhootsuite\b",
            r"\bmarketing\b",
            r"\badvertis(?:ing|ement)\b",
        ),
    ),
    (
        "cloud_infra",
        (
            r"\bamazon web services\b",
            r"\baws\b",
            r"\bmicrosoft azure\b",
            r"\bazure\b",
            r"\bgoogle cloud\b",
            r"\bgcp\b",
            r"\bdigital ?ocean\b",
            r"\blinode\b",
            r"\bheroku\b",
            r"\bcloudflare\b",
            r"\bvercel\b",
            r"\bnetlify\b",
            r"\brackspace\b",
            r"\bhetzner\b",
            r"\bvultr\b",
            r"\bovh\b",
            r"\bakamai\b",
            r"\bfastly\b",
        ),
    ),
    (
        "saas_software",
        (
            r"\bgithub\b",
            r"\bgitlab\b",
            r"\bslack\b",
            r"\bzoom\b",
            r"\bnotion\b",
            r"\batlassian\b",
            r"\bjira\b",
            r"\bfigma\b",
            r"\badobe\b",
            r"\bmicrosoft 365\b",
            r"\boffice 365\b",
            r"\bgoogle workspace\b",
            r"\bdropbox\b",
            r"\b1password\b",
            r"\bone password\b",
            r"\bdatadog\b",
            r"\bsentry\b",
            r"\bopenai\b",
            r"\banthropic\b",
            r"\bcursor\b",
            r"\bjetbrains\b",
            r"\basana\b",
            r"\btrello\b",
            r"\bairtable\b",
            r"\bsalesforce\b",
            r"\bquickbooks\b",
            r"\bxero\b",
            r"\bapple\.com\b",
            r"\bapple store\b",
            r"\bmicrosoft\b",
            r"\bokta\b",
            r"\btwilio\b",
            r"\bshopify\b",
            r"\bsquarespace\b",
            r"\bcalendly\b",
            r"\bgrammarly\b",
        ),
    ),
    (
        "meals_dining",
        (
            r"\buber eats\b",
            r"\bdoordash\b",
            r"\bgrubhub\b",
            r"\bpostmates\b",
            r"\bseamless\b",
            r"\bstarbucks\b",
            r"\bmcdonald",
            r"\bchipotle\b",
            r"\bdunkin",
            r"\bchick[ -]?fil[ -]?a\b",
            r"\bsubway\b",
            r"\bpanera\b",
            r"\bsweetgreen\b",
            r"\bshake shack\b",
            r"\bfive guys\b",
            r"\btaco bell\b",
            r"\bkfc\b",
            r"\bburger\b",
            r"\bpizza\b",
            r"\brestaurant\b",
            r"\bcafe\b",
            r"\bcoffee\b",
            r"\bbakery\b",
            r"\bbistro\b",
            r"\bgrill\b",
            r"\bdiner\b",
            r"\btaqueria\b",
            r"\bsushi\b",
            r"\bnoodle\b",
            r"\bcatering\b",
            r"\bwhole foods\b",
            r"\btrader joe",
            r"\bsafeway\b",
            r"\bkroger\b",
            r"\bpublix\b",
            r"\balbertsons\b",
            r"\bgrocery\b",
        ),
    ),
    (
        "travel_lodging",
        (
            r"\buber\b",
            r"\blyft\b",
            r"\bairbnb\b",
            r"\bmarriott\b",
            r"\bhilton\b",
            r"\bhyatt\b",
            r"\bholiday inn\b",
            r"\bsheraton\b",
            r"\bwestin\b",
            r"\britz\b",
            r"\bbest western\b",
            r"\bcomfort inn\b",
            r"\bexpedia\b",
            r"\bbooking\.com\b",
            r"\bpriceline\b",
            r"\bkayak\b",
            r"\bhertz\b",
            r"\bavis\b",
            r"\benterprise rent",
            r"\bbudget rent",
            r"\bnational car\b",
            r"\bturo\b",
            r"\bamtrak\b",
            r"\bunited airlines\b",
            r"\bdelta air",
            r"\bamerican airlines\b",
            r"\bsouthwest air",
            r"\bjetblue\b",
            r"\balaska air",
            r"\bbritish airways\b",
            r"\blufthansa\b",
            r"\bemirates\b",
            r"\bairlines?\b",
            r"\bairfare\b",
            r"\bhotel\b",
            r"\bmotel\b",
            r"\blodging\b",
            r"\bresort\b",
            r"\bcar rental\b",
        ),
    ),
    (
        "shipping_logistics",
        (
            r"\bfedex\b",
            r"\bups\b",
            r"\busps\b",
            r"\bunited states postal\b",
            r"\bdhl\b",
            r"\bcanada post\b",
            r"\broyal mail\b",
            r"\bpurolator\b",
            r"\bshipstation\b",
            r"\beasypost\b",
            r"\bstamps\.com\b",
            r"\bfreight\b",
            r"\bcourier\b",
            r"\blogistics\b",
            r"\bshipping\b",
        ),
    ),
    (
        "office_supplies",
        (
            r"\bstaples\b",
            r"\boffice depot\b",
            r"\bofficemax\b",
            r"\buline\b",
            r"\bquill\b",
            r"\bamazon\b",
            r"\bpaper\b",
            r"\btoner\b",
            r"\bink cartridge",
            r"\benvelopes?\b",
            r"\bprinter\b",
            r"\bnotebooks?\b",
            r"\bpens?\b",
        ),
    ),
    (
        "utilities_telecom",
        (
            r"\bcomcast\b",
            r"\bxfinity\b",
            r"\bat\s*&\s*t\b|\bat t\b",
            r"\bverizon\b",
            r"\bt[ -]?mobile\b",
            r"\bsprint\b",
            r"\bcenturylink\b",
            r"\bspectrum\b",
            r"\bfrontier\b",
            r"\bpg\s*&\s*e\b",
            r"\bcon ?edison\b",
            r"\bduke energy\b",
            r"\belectric\b",
            r"\bwater district\b",
            r"\butilit(?:y|ies)\b",
            r"\bgas company\b",
            r"\bvodafone\b",
            r"\btelstra\b",
            r"\brogers\b",
            r"\bbell canada\b",
            r"\binternet\b",
            r"\btelecom\b",
            r"\bbroadband\b",
        ),
    ),
    (
        "professional_services",
        (
            r"\blaw (?:firm|office|group)\b",
            r"\blawyer\b",
            r"\battorney\b",
            r"\blegal\b",
            r"\bllp\b",
            r"\bcpa\b",
            r"\baccounting\b",
            r"\bbookkeeping\b",
            r"\bconsult(?:ing|ant)\b",
            r"\badvisory\b",
            r"\bnotary\b",
            r"\btax prep",
            r"\bh\s*&\s*r block\b",
            r"\bdeloitte\b",
            r"\bpwc\b",
            r"\bkpmg\b",
            r"\bernst\b",
            r"\bmckinsey\b",
            r"\bbain\b",
            r"\baccenture\b",
            r"\bsurveyor\b",
            r"\barchitect\b",
        ),
    ),
    (
        "bank_fees",
        (
            r"\bfees?\b",
            r"\bservice charge\b",
            r"\boverdraft\b",
            r"\binterest charge\b",
            r"\breturned payment\b",
            r"\bforeign transaction\b",
            r"\bannual fee\b",
            r"\bmaintenance fee\b",
            r"\bwire fee\b",
            r"\batm fee\b",
            r"\blate fee\b",
            r"\bcard fee\b",
            r"\bmonthly fee\b",
        ),
    ),
)
COMPILED_RULES: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = tuple(
    (category, tuple(re.compile(pattern, re.IGNORECASE) for pattern in patterns))
    for category, patterns in CATEGORY_RULES
)


class CardError(ValueError):
    """The card cannot be rendered; the student must re-emit the whole card."""


def _fail(message: str) -> CardError:
    return CardError(f"FIX: {message}")


def _strict_loads(text: str) -> Any:
    def no_constant(name: str) -> Any:
        raise _fail("The card is not valid JSON. Output one JSON object only.")

    def unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            raise _fail("The card repeats a key. Keep exactly one of each key.")
        return dict(pairs)

    return json.loads(text, object_pairs_hook=unique_pairs, parse_constant=no_constant)


def _has_control(text: str) -> bool:
    return any(ord(ch) < 32 for ch in text)


def _parse_amount(raw: str) -> Decimal:
    text = raw.strip()
    if not text:
        raise _fail("A transaction amount is empty. Copy the amount from the input line.")
    parenthesized = text.startswith("(") and text.endswith(")")
    if parenthesized:
        text = text[1:-1].strip()
    text = re.sub(r"(?i)usd", "", text).replace("$", "")
    text = re.sub(r"\s+", "", text)
    if not AMOUNT_RE.fullmatch(text):
        raise _fail("A transaction amount is not a signed decimal amount. Copy it as printed.")
    if parenthesized and text[:1] in "+-":
        raise _fail("A parenthesized amount must not also carry a sign. Copy it as printed.")
    try:
        value = Decimal(text.replace(",", ""))
    except InvalidOperation:
        raise _fail("A transaction amount is not a valid decimal number.") from None
    if not value.is_finite() or abs(value) > MAX_AMOUNT:
        raise _fail("A transaction amount is outside the supported range.")
    value = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if value == 0:
        return Decimal("0.00")
    return -abs(value) if parenthesized else value


def _parse_date(raw: str) -> str:
    text = raw.strip()
    if not DATE_RE.fullmatch(text):
        raise _fail("A transaction date is not in YYYY-MM-DD form. Copy the date as printed.")
    try:
        date.fromisoformat(text)
    except ValueError:
        raise _fail("A transaction date is not a real calendar date. Copy the date as printed.") from None
    return text


def load_card(raw: str) -> tuple[str, list[str]]:
    text = (raw or "").strip("\ufeff").strip()
    if not text:
        raise _fail("Output is empty. Copy the batch id and every transaction line into the JSON card.")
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
        raise _fail("Remove every key except batch_id and txn_lines.")
    batch = data.get("batch_id")
    if not isinstance(batch, str) or not batch.strip():
        raise _fail("batch_id must be the non-empty text copied from the BATCH line.")
    batch = batch.strip()
    if len(batch) > MAX_BATCH_ID_CHARS or _has_control(batch):
        raise _fail("batch_id is too long or carries a control character. Copy it as printed.")
    lines = data.get("txn_lines")
    if not isinstance(lines, list) or not lines:
        raise _fail("txn_lines must be one non-empty list of transaction lines.")
    if not all(isinstance(line, str) for line in lines):
        raise _fail("Every txn_lines entry must be a string copied from the transaction block.")
    if len(lines) > MAX_LINES:
        raise _fail("txn_lines has too many lines. Copy only this batch's transaction lines.")
    return batch, list(lines)


def parse_line(raw: str, position: int) -> dict[str, Any]:
    text = raw.strip()
    if not text:
        raise _fail(f"Transaction line {position} is empty. Copy the line as printed.")
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != 4:
        raise _fail(
            f"Transaction line {position} must have exactly four fields: ID | Date | Merchant | Amount."
        )
    txn_id, txn_date, merchant, amount_text = parts
    if not txn_id or len(txn_id) > MAX_ID_CHARS or _has_control(txn_id) or "|" in txn_id:
        raise _fail(f"Transaction line {position} has an empty or unusable id. Copy it as printed.")
    if not merchant or len(merchant) > MAX_MERCHANT_CHARS or _has_control(merchant):
        raise _fail(f"Transaction line {position} has an empty or unusable merchant. Copy it as printed.")
    return {
        "id": txn_id,
        "date": _parse_date(txn_date),
        "merchant": merchant,
        "amount": _parse_amount(amount_text),
    }


def categorize(merchant: str) -> str:
    key = " ".join(merchant.lower().split())
    for category, patterns in COMPILED_RULES:
        if any(pattern.search(key) for pattern in patterns):
            return category
    return "uncategorized"


def money(value: Decimal) -> str:
    value = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if value == 0:
        value = Decimal("0.00")
    return f"{value:.2f}"


def render(batch_id: str, txn_lines: list[str]) -> dict[str, Any]:
    transactions: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    totals = {category: Decimal("0.00") for category in SORTED_CATEGORIES}
    total_outflow = Decimal("0.00")
    total_inflow = Decimal("0.00")

    for position, raw in enumerate(txn_lines, start=1):
        parsed = parse_line(raw, position)
        if parsed["id"] in seen_ids:
            raise _fail("txn_lines repeats a transaction id. Keep each id once.")
        seen_ids.add(parsed["id"])
        amount = parsed["amount"]
        category = categorize(parsed["merchant"])
        outflow = amount < 0
        if outflow:
            total_outflow += -amount
            totals[category] += -amount
        elif amount > 0:
            total_inflow += amount
        transactions.append(
            {
                "id": parsed["id"],
                "date": parsed["date"],
                "merchant": parsed["merchant"],
                "amount": money(amount),
                "category": category,
                "needs_review": category == "uncategorized" or (outflow and -amount >= REVIEW_OUTFLOW),
            }
        )

    review_ids = [txn["id"] for txn in transactions if txn["needs_review"]]
    categorized_count = sum(1 for txn in transactions if txn["category"] != "uncategorized")
    return {
        "batch_id": batch_id,
        "transactions": transactions,
        "category_totals": {category: money(totals[category]) for category in SORTED_CATEGORIES},
        "total_outflow": money(total_outflow),
        "total_inflow": money(total_inflow),
        "net_cashflow": money(total_inflow - total_outflow),
        "review_ids": review_ids,
        "categorized_count": categorized_count,
        "uncategorized_count": len(transactions) - categorized_count,
    }


def render_card_json(raw_text: str) -> tuple[str | None, list[str]]:
    try:
        batch, lines = load_card(raw_text)
        payload = render(batch, lines)
    except CardError as exc:
        return None, [str(exc)]
    return json.dumps(payload, ensure_ascii=False), []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
