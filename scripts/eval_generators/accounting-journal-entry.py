#!/usr/bin/env python3
"""Deterministic eval generator for the accounting-journal-entry Project 90 skill.

Each held-out case is built from a small structured record (a pattern, a date, exact
cent amounts, the parties).  The generator renders the realistic transaction narrative
from that record and computes `expected` straight from the same record with integer cent
math, so the answer is never produced by running the skill, its renderer, or its checker.

Usage:
  python3 scripts/eval_generators/accounting-journal-entry.py --split heldout
"""

from __future__ import annotations

import argparse
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS = ROOT / "skills" / "accounting-journal-entry" / "evals"

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
MONTH_NUMBER = {name: idx + 1 for idx, name in enumerate(MONTHS)}


def money(cents: int) -> str:
    return f"${Decimal(cents) / 100:,.2f}"


def amount(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"


def iso(date_text: str) -> str:
    """Turn `Month D, YYYY` into YYYY-MM-DD."""
    match = re.fullmatch(r"([A-Za-z]+) (\d{1,2}), (\d{4})", date_text.strip())
    if not match or match.group(1) not in MONTH_NUMBER:
        raise ValueError(f"unsupported date {date_text!r}")
    return f"{int(match.group(3)):04d}-{MONTH_NUMBER[match.group(1)]:02d}-{int(match.group(2)):02d}"


def line(account: str, side: str, cents: int) -> dict[str, str]:
    return {"account": account, "side": side, "amount": amount(cents)}


def build(
    *,
    case_id: str,
    date_text: str,
    memo: str,
    narrative: str,
    lines: list[tuple[str, str, int]],
) -> dict[str, Any]:
    rows = [line(account, side, cents) for account, side, cents in lines]
    debits = sum(cents for _a, side, cents in lines if side == "debit")
    credits = sum(cents for _a, side, cents in lines if side == "credit")
    if debits != credits:
        raise AssertionError(f"{case_id} does not balance: {debits} vs {credits}")
    rows.sort(key=lambda row: (0 if row["side"] == "debit" else 1, row["account"]))
    stated = {
        int(Decimal(token.replace(",", "")) * 100)
        for token in re.findall(r"\d[\d,]*(?:\.\d+)?", narrative)
    }
    for _a, _side, cents in lines:
        if cents not in stated:
            raise AssertionError(
                f"{case_id}: amount {amount(cents)} is not written in the narrative"
            )
    return {
        "id": case_id,
        "input": narrative,
        "expected": {
            "entry_date": iso(date_text),
            "memo": memo,
            "lines": rows,
            "total_debits": amount(debits),
            "total_credits": amount(credits),
            "balanced": True,
        },
    }


def cash_sale(
    date_text: str,
    case_id: str,
    price: int,
    tax: int,
    cost: int | None,
    store: str,
) -> dict[str, Any]:
    total = price + tax
    lines = [
        ("1000 Cash", "debit", total),
        ("4000 Sales Revenue", "credit", price),
        ("2100 Sales Tax Payable", "credit", tax),
    ]
    cost_text = ""
    if cost is not None:
        lines += [
            ("5000 Cost of Goods Sold", "debit", cost),
            ("1100 Inventory", "credit", cost),
        ]
        cost_text = (
            f"\nThe merchandise sold in this batch cost the store {money(cost)}, so record that cost\n"
            "and take it out of inventory."
        )
    narrative = (
        f"DAILY SALES SUMMARY\n"
        f"Date: {date_text}\n"
        f"Store: {store}, register 3. Merchandise sold for {money(price)} with sales tax of\n"
        f"{money(tax)} added, so the customer paid {money(total)} at the counter.{cost_text}\n"
        f"Source: Register 3 daily tape, keyed by the staff accountant."
    )
    title = (
        "cash sale with cost of goods sold"
        if cost is not None
        else "cash sale with sales tax"
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=title,
        narrative=narrative,
        lines=lines,
    )


def service_invoice(
    date_text: str, case_id: str, client: str, services: int, tax: int, wording: str
) -> dict[str, Any]:
    total = services + tax
    lines = [
        ("1010 Accounts Receivable", "debit", total),
        ("2100 Sales Tax Payable", "credit", tax),
        ("4100 Service Revenue", "credit", services),
    ]
    if wording == "issued":
        body = (
            f"Invoice 5512 issued to {client} for consulting services of {money(services)} plus sales\n"
            f"tax of {money(tax)}, total invoice {money(total)}, due in 30 days. Nothing has been paid."
        )
    else:
        body = (
            f"Billed {client} for advisory work on account, net 30. The engagement fee is\n"
            f"{money(services)} and sales tax of {money(tax)} was added, for a total receivable of\n"
            f"{money(total)}. The client has not paid yet."
        )
    narrative = (
        f"SALES INVOICE REQUEST\n"
        f"Date: {date_text}\n"
        f"{body}\n"
        f"Source: Accounts receivable batch, reviewed by the billing supervisor."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"Invoice for {client} recorded on account",
        narrative=narrative,
        lines=lines,
    )


def goods_invoice(
    date_text: str, case_id: str, customer: str, goods: int, tax: int
) -> dict[str, Any]:
    total = goods + tax
    narrative = (
        f"WHOLESALE INVOICE\n"
        f"Date: {date_text}\n"
        f"Invoice 6088 issued to {customer} for goods of {money(goods)} plus sales tax of\n"
        f"{money(tax)}, total invoice {money(total)}, unpaid and due in 30 days.\n"
        f"Source: Order desk, wholesale invoice register."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"Wholesale goods invoice to {customer}",
        narrative=narrative,
        lines=[
            ("1010 Accounts Receivable", "debit", total),
            ("2100 Sales Tax Payable", "credit", tax),
            ("4000 Sales Revenue", "credit", goods),
        ],
    )


def payment(date_text: str, case_id: str, customer: str, cents: int) -> dict[str, Any]:
    narrative = (
        f"DEPOSIT NOTICE\n"
        f"Date: {date_text}\n"
        f"{customer} paid its open invoice in full. The {money(cents)} arrived by wire and was\n"
        f"deposited into the operating bank account this morning.\n"
        f"Source: Treasury deposit notice, cash applications."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{customer} payment received in full",
        narrative=narrative,
        lines=[
            ("1000 Cash", "debit", cents),
            ("1010 Accounts Receivable", "credit", cents),
        ],
    )


def vendor_bill(
    date_text: str,
    case_id: str,
    vendor: str,
    invoice: str,
    cents: int,
    item: str,
    expense: str,
) -> dict[str, Any]:
    narrative = (
        f"ACCOUNTS PAYABLE ENTRY\n"
        f"Date: {date_text}\n"
        f"Received invoice {invoice} from {vendor} for {money(cents)} of {item} delivered this\n"
        f"week. Terms net 30; the bill is unpaid at month end.\n"
        f"Source: Vendor invoice, entered by the accounts payable clerk."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{vendor} bill for {item}",
        narrative=narrative,
        lines=[(expense, "debit", cents), ("2000 Accounts Payable", "credit", cents)],
    )


def rent_paid(
    date_text: str, case_id: str, landlord: str, cents: int, month: str
) -> dict[str, Any]:
    narrative = (
        f"CHECK DISBURSEMENT\n"
        f"Date: {date_text}\n"
        f"Paid {month} office rent of {money(cents)} to {landlord} by check from the operating\n"
        f"account.\n"
        f"Source: Check 3188, lease invoice."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{month} office rent paid by check",
        narrative=narrative,
        lines=[("5100 Rent Expense", "debit", cents), ("1000 Cash", "credit", cents)],
    )


def utility_accrual(
    date_text: str, case_id: str, vendor: str, cents: int, month: str, utility: str
) -> dict[str, Any]:
    narrative = (
        f"MONTH-END ACCRUAL\n"
        f"Date: {date_text}\n"
        f"The {month} {utility} bill from {vendor} arrived on the last day of the month. The charge\n"
        f"is {money(cents)} and will be paid next month, so accrue the unpaid amount.\n"
        f"Source: Utility statement, month-end accrual checklist."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{month} {utility} bill accrued unpaid",
        narrative=narrative,
        lines=[
            ("5200 Utilities Expense", "debit", cents),
            ("2000 Accounts Payable", "credit", cents),
        ],
    )


def payroll(
    date_text: str, case_id: str, gross: int, withheld: int, period: str
) -> dict[str, Any]:
    net = gross - withheld
    narrative = (
        f"PAYROLL ACCRUAL\n"
        f"Date: {date_text}\n"
        f"Month-end payroll accrual for period {period}. Gross wages are {money(gross)}. Employee\n"
        f"taxes and benefits withheld total {money(withheld)}, so the net pay owed to employees is\n"
        f"{money(net)}. Employees are paid on the third of next month.\n"
        f"Source: Payroll register, reviewed by the controller."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"Payroll accrued for period {period}",
        narrative=narrative,
        lines=[
            ("5400 Salaries Expense", "debit", gross),
            ("2200 Accrued Payroll", "credit", net),
            ("2210 Payroll Taxes Payable", "credit", withheld),
        ],
    )


def prepaid_insurance(
    date_text: str, case_id: str, carrier: str, premium: int, start: str, end: str
) -> dict[str, Any]:
    narrative = (
        f"INSURANCE PREMIUM PAID\n"
        f"Date: {date_text}\n"
        f"Paid {money(premium)} to {carrier} for a 12-month commercial property policy covering\n"
        f"{start} through {end}. The whole premium was paid from the operating account in advance.\n"
        f"Source: Policy binder, insurance file."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo="Annual property policy premium paid in advance",
        narrative=narrative,
        lines=[
            ("1200 Prepaid Insurance", "debit", premium),
            ("1000 Cash", "credit", premium),
        ],
    )


def insurance_used(
    date_text: str, case_id: str, monthly: int, month: str
) -> dict[str, Any]:
    narrative = (
        f"AMORTIZATION ENTRY\n"
        f"Date: {date_text}\n"
        f"Record one month of insurance expense for the property policy: the amount used up in\n"
        f"{month} is {money(monthly)} of the prepaid premium.\n"
        f"Source: Insurance amortization schedule, month-end close."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{month} prepaid insurance used up",
        narrative=narrative,
        lines=[
            ("5700 Insurance Expense", "debit", monthly),
            ("1200 Prepaid Insurance", "credit", monthly),
        ],
    )


def deferred_collected(
    date_text: str, case_id: str, customer: str, cents: int, months: int
) -> dict[str, Any]:
    narrative = (
        f"CUSTOMER PREPAYMENT\n"
        f"Date: {date_text}\n"
        f"{customer} prepaid {money(cents)} for a {months}-month support contract that begins today.\n"
        f"The full amount reached the operating bank account. No services have been performed yet.\n"
        f"Source: Wire confirmation, signed service agreement."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{customer} prepaid support contract",
        narrative=narrative,
        lines=[
            ("1000 Cash", "debit", cents),
            ("2300 Deferred Revenue", "credit", cents),
        ],
    )


def revenue_recognized(
    date_text: str,
    case_id: str,
    customer: str,
    monthly: int,
    total: int,
    months: int,
    month: str,
) -> dict[str, Any]:
    narrative = (
        f"REVENUE RECOGNITION\n"
        f"Date: {date_text}\n"
        f"Recognize one month of the {customer} support contract. The contract is {money(total)} for\n"
        f"{months} months, so {money(monthly)} is now earned for {month}.\n"
        f"Source: Revenue recognition schedule, month-end close."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{month} deferred support revenue earned",
        narrative=narrative,
        lines=[
            ("2300 Deferred Revenue", "debit", monthly),
            ("4100 Service Revenue", "credit", monthly),
        ],
    )


def depreciation(
    date_text: str, case_id: str, cents: int, asset: str, month: str
) -> dict[str, Any]:
    narrative = (
        f"DEPRECIATION ENTRY\n"
        f"Date: {date_text}\n"
        f"Monthly straight-line depreciation on the {asset} is {money(cents)} for {month}.\n"
        f"Source: Fixed asset register, depreciation schedule."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{month} depreciation on the {asset}",
        narrative=narrative,
        lines=[
            ("5500 Depreciation Expense", "debit", cents),
            ("1450 Accumulated Depreciation - Equipment", "credit", cents),
        ],
    )


def loan_payment(
    date_text: str, case_id: str, principal: int, interest: int, note: str
) -> dict[str, Any]:
    total = principal + interest
    narrative = (
        f"DEBT SERVICE\n"
        f"Date: {date_text}\n"
        f"Paid the monthly installment on {note}. The payment was {money(total)} in total, of which\n"
        f"{money(principal)} reduces principal and {money(interest)} is interest. It was drawn from the\n"
        f"operating account.\n"
        f"Source: Loan statement, treasury payment file."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo="Loan installment split between principal and interest",
        narrative=narrative,
        lines=[
            ("2400 Notes Payable", "debit", principal),
            ("5600 Interest Expense", "debit", interest),
            ("1000 Cash", "credit", total),
        ],
    )


def refund(date_text: str, case_id: str, price: int, tax: int) -> dict[str, Any]:
    total = price + tax
    narrative = (
        f"RETURN AND REFUND\n"
        f"Date: {date_text}\n"
        f"Refunded a customer {money(total)} for returned merchandise: sales price {money(price)} plus\n"
        f"sales tax {money(tax)}, paid out of the cash drawer. The goods are restocked and their cost\n"
        f"is handled in a separate entry.\n"
        f"Source: Return authorization, cash office."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo="Customer refund for returned merchandise",
        narrative=narrative,
        lines=[
            ("2100 Sales Tax Payable", "debit", tax),
            ("4900 Sales Returns and Allowances", "debit", price),
            ("1000 Cash", "credit", total),
        ],
    )


def equipment(date_text: str, case_id: str, cents: int, item: str) -> dict[str, Any]:
    narrative = (
        f"CAPITAL PURCHASE\n"
        f"Date: {date_text}\n"
        f"Bought {item} for {money(cents)} and paid the seller in full from the operating bank\n"
        f"account the same day.\n"
        f"Source: Bill of sale, equipment log."
    )
    return build(
        case_id=case_id,
        date_text=date_text,
        memo=f"{item.capitalize()} bought and paid in full",
        narrative=narrative,
        lines=[("1400 Equipment", "debit", cents), ("1000 Cash", "credit", cents)],
    )


def build_all() -> list[dict[str, Any]]:
    return [
        cash_sale(
            "January 22, 2025",
            "heldout-cash-sale-plain",
            186_400,
            11_184,
            None,
            "Ridgeline Outfitters",
        ),
        cash_sale(
            "February 8, 2025",
            "heldout-cash-sale-cost",
            97_250,
            5_835,
            58_300,
            "Bramble Hardware",
        ),
        service_invoice(
            "March 4, 2025",
            "heldout-service-invoice-issued",
            "Halcyon Design Group",
            940_000,
            47_000,
            "issued",
        ),
        goods_invoice(
            "March 19, 2025",
            "heldout-goods-invoice",
            "Tamworth Builders",
            412_500,
            20_625,
        ),
        payment(
            "April 2, 2025", "heldout-customer-payment", "Halcyon Design Group", 987_000
        ),
        vendor_bill(
            "April 11, 2025",
            "heldout-supplies-bill",
            "Castellan Office Supply",
            "4471",
            268_475,
            "office supplies",
            "5300 Supplies Expense",
        ),
        rent_paid(
            "May 1, 2025", "heldout-may-rent", "Juniper Property Trust", 512_500, "May"
        ),
        utility_accrual(
            "May 31, 2025",
            "heldout-utility-accrual",
            "Lakeshore Power",
            93_417,
            "May",
            "electric",
        ),
        payroll(
            "May 31, 2025",
            "heldout-payroll-accrual",
            6_380_000,
            1_276_000,
            "05C",
        ),
        prepaid_insurance(
            "June 2, 2025",
            "heldout-insurance-paid",
            "Granite Mutual",
            894_000,
            "June 2025",
            "May 2026",
        ),
        insurance_used("June 30, 2025", "heldout-insurance-used", 74_500, "June"),
        deferred_collected(
            "July 1, 2025",
            "heldout-deferred-collected",
            "Sable Ridge Media",
            2_640_000,
            12,
        ),
        revenue_recognized(
            "July 31, 2025",
            "heldout-revenue-recognized",
            "Sable Ridge Media",
            220_000,
            2_640_000,
            12,
            "July",
        ),
        depreciation(
            "July 31, 2025", "heldout-depreciation", 68_750, "delivery truck", "July"
        ),
        loan_payment(
            "August 6, 2025",
            "heldout-loan-installment",
            221_000,
            47_300,
            "the equipment note",
        ),
        refund("August 21, 2025", "heldout-refund-tax", 74_900, 4_494),
        equipment(
            "September 9, 2025",
            "heldout-equipment-purchase",
            1_845_000,
            "a hydraulic press",
        ),
        service_invoice(
            "September 26, 2025",
            "heldout-service-invoice-on-account",
            "Wexford Analytics",
            1_265_000,
            63_250,
            "billed",
        ),
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="heldout", choices=["heldout"])
    args = ap.parse_args()
    cases = build_all()
    EVALS.mkdir(parents=True, exist_ok=True)
    out = EVALS / "heldout.jsonl"
    with out.open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case, ensure_ascii=False) + "\n")
    print(f"wrote {len(cases)} {args.split} cases to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
