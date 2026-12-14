---
name: txn-rule-categorize
description: Copy a batch id and every transaction line into a two-key JSON card; a script categorizes each merchant and totals the cashflow.
---

# Transaction Rule Categorize (Project 90, <= 3B Tier)

You are a copier, not an accountant. Do not categorize, total, parse an amount, or judge a
merchant. Copy the batch id and every transaction line into one small JSON card. A
deterministic script (render.py) parses the lines, matches the merchant rules in priority
order, and prints the final JSON.

## Input

The user message has one header and one block:

- BATCH: one line. The text after the colon is the batch id.
- TRANSACTIONS: a line by itself. Every later non-blank line is one transaction.

Each transaction line has four fields in this order, separated by vertical bars:

ID | Date | Merchant | Amount

The amount is a signed decimal. A negative amount is an outflow (a charge). A positive amount
is a refund or credit (an inflow). A batch always carries at least one transaction line.

## Output: ONE raw JSON card, nothing else

{"batch_id": "<batch id>", "txn_lines": ["<line 1>", "<line 2>"]}

Exactly two keys:

1. batch_id: the text after BATCH:, copied exactly, without the surrounding spaces.
2. txn_lines: every non-blank line after TRANSACTIONS:, in order, one string per line, copied
   exactly as printed. Keep the spaces around each bar, the minus sign, the dollar sign and
   the commas.

## Copy rules

- Copy a line character for character. Never trim, split, merge, reorder or drop a line.
- Never edit a merchant name to help the script. Unknown names stay as printed.
- A double quote inside a line becomes \" and a backslash becomes \\. A tab becomes \t.
- Do not copy the BATCH: or TRANSACTIONS: lines into txn_lines.

## Example (PLACEHOLDER ONLY: copy the current input, never this text)

Input:
BATCH: BATCH-0000
TRANSACTIONS:
TX-0001 | 2026-01-01 | Example Merchant | -10.00
TX-0002 | 2026-01-02 | Example Vendor | 5.00

Card:
{"batch_id": "BATCH-0000", "txn_lines": ["TX-0001 | 2026-01-01 | Example Merchant | -10.00", "TX-0002 | 2026-01-02 | Example Vendor | 5.00"]}

## What render.py does (never do it yourself)

- Parses each line into id, date, merchant and amount. The date must be YYYY-MM-DD.
- Categorizes each merchant into one closed category: payroll, cloud_infra, saas_software,
  travel_lodging, meals_dining, shipping_logistics, office_supplies, utilities_telecom,
  professional_services, marketing_ads, bank_fees or uncategorized.
- Specific merchant rules run before general ones, so Google Ads is marketing_ads and Google
  Cloud is cloud_infra. Uber Eats is meals_dining and a plain Uber trip is travel_lodging.
- Flags needs_review for an uncategorized merchant or a single outflow of 5000.00 or more.
- Computes total_outflow (charges), total_inflow (refunds and credits), net_cashflow,
  category_totals (outflows per category), review_ids, categorized_count and
  uncategorized_count.

## Traps

- The answer is the card, never the rendered report and never a category list.
- Never wrap the card in markdown fences and never add prose before or after it.
- Never compute a total, never write a category, never reorder the lines.
- Never guess a missing line or invent a line the input does not contain.

## Resume

If render.py prints a FIX line, fix only what it names: a key, the batch id, or one bad
transaction line. Keep every other line unchanged and output the whole card again.
