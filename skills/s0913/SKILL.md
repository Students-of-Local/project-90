---
name: s0913
description: Compile and balance end-of-day cash receipts from a register tape, cash count and card settlement, reporting variance and over/short status.
---

# Compile and balance cash receipts at the end of the day (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no other text, no markdown fences:

{"outlet": "...", "business_date": "YYYY-MM-DD", "cash_receipts": 0.00, "card_receipts": 0.00, "other_receipts": 0.00, "total_receipts": 0.00, "expected_cash": 0.00, "variance": 0.00, "status": "balanced"}

## Steps

1. Copy the outlet name exactly as printed, with its original capitalization. Example: `Harbor Grill` stays `Harbor Grill`.
2. Copy the business date exactly as written, in YYYY-MM-DD.
3. Read the register gross sales total. This is the total sales including tax.
4. Read the card settlement total. This is `card_receipts`.
5. Read the other tender total (gift cards, vouchers). This is `other_receipts`.
6. Compute `total_receipts` = sales total exactly as printed on the register tape.
7. Compute `expected_cash` = `total_receipts` - `card_receipts` - `other_receipts` + `cash_float`... no: `expected_cash` = `total_receipts` - `card_receipts` - `other_receipts` + `cash_float`. The float is cash already in the drawer.
8. Read the cash counted at close. This is `cash_receipts`, the cash counted minus the float: `cash_receipts` = `cash_counted` - `cash_float`.
9. Compute `variance` = `cash_receipts` - (`total_receipts` - `card_receipts` - `other_receipts`). A positive variance is over, a negative one is short.
10. Set `status`: `balanced` when the absolute variance is 0. `over` when variance is above 0. `short` when variance is below 0. When the absolute variance is within the tolerance but not zero, still use `over` or `short` by sign.
11. Write every number with two decimals. Remove thousands separators and keep every digit: `1,284.50` becomes `1284.50`. Each comma stands for three more digits.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the outlet name's capitalization or drop words from it.
- Do not treat `balanced` as meaning within tolerance; it means exactly zero variance.
- Do not use a percent or fraction for money.

## Examples

### Example 1
Input: outlet `Harbor Grill`, date 2026-03-14, sales 1,284.50, cash counted 812.25, card 402.75, other 40.00, float 200.00.
Output:
{"outlet": "Harbor Grill", "business_date": "2026-03-14", "cash_receipts": 612.25, "card_receipts": 402.75, "other_receipts": 40.00, "total_receipts": 1284.50, "expected_cash": 841.75, "variance": -229.50, "status": "short"}

### Example 2
Input: outlet `Quillon Kitchen`, date 2026-02-02, sales 500.00, cash counted 300.00, card 180.00, other 20.00, float 100.00.
Output:
{"outlet": "Quillon Kitchen", "business_date": "2026-02-02", "cash_receipts": 200.00, "card_receipts": 180.00, "other_receipts": 20.00, "total_receipts": 500.00, "expected_cash": 300.00, "variance": -100.00, "status": "short"}
