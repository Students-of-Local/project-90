---
name: s0913
description: Compile end-of-day cash receipts by tender from a register tape and balance the drawer against counted cash.
---

# Compile and Balance End-of-Day Cash Receipts (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order, and nothing else. No markdown fences, no prose.

{"store": "<store>", "business_date": "<YYYY-MM-DD>", "cash_sales_total": <number>, "card_sales_total": <number>, "total_receipts": <number>, "expected_cash": <number>, "counted_cash": <number>, "variance": <number>, "balance_status": "<balanced|over|short>"}

Numbers are JSON numbers, never strings. Use two decimals or fewer.

## Steps

1. Copy `store` exactly as printed, with its original capitalization and words. Example: `Harbor Lane Cafe` stays `Harbor Lane Cafe`.
2. Copy `business_date` as YYYY-MM-DD.
3. `cash_sales_total` = sum of all CASH tender lines.
4. `card_sales_total` = sum of all CARD tender lines.
5. `total_receipts` = cash + card + gift card lines, minus REFUND lines. Refund amounts are positive numbers on the tape; subtract them.
6. `expected_cash` = opening float + cash_sales_total - refund total. Do not include card or gift card amounts here.
7. `counted_cash` = the counted cash figure from the till count, as a number. Do not add the opening float to it.
8. `variance` = counted_cash - expected_cash, with the sign kept.
9. `balance_status`:
   - `balanced` only when the variance is exactly 0 (within 0.005). Note: a variance that is tiny but not zero is NOT balanced.
   - `over` when variance is greater than 0.
   - `short` when variance is less than 0.

## Traps (Do Not Do These)

- Do not put card sales into expected_cash. Expected cash uses cash lines only.
- Do not forget the opening float in expected_cash.
- Do not subtract refunds from cash_sales_total; refunds reduce total_receipts and expected_cash only.
- Do not swap the sign of variance. Counted minus expected.
- Do not write the deposit amount anywhere; it is not an output key.
- Remove thousands separators but keep every digit: `1,234.50` becomes `1234.50`, and `233,000` becomes `233000`.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input: store Harbor Lane Cafe, date 2026-03-14, opening float 200. Lines: CASH 812.50; CARD 1034.25; GIFT CARD 40; REFUND 15. Counted cash 1000.
Output:
{"store": "Harbor Lane Cafe", "business_date": "2026-03-14", "cash_sales_total": 812.5, "card_sales_total": 1034.25, "total_receipts": 1871.75, "expected_cash": 997.5, "counted_cash": 1000, "variance": 2.5, "balance_status": "over"}

### Example 2
Input: store Quillon Depot Kitchen, date 2026-05-02, opening float 150. Lines: CASH 1,204.00; CREDIT 310.00; REFUND 0. Counted cash 1354.
Output:
{"store": "Quillon Depot Kitchen", "business_date": "2026-05-02", "cash_sales_total": 1204, "card_sales_total": 310, "total_receipts": 1514, "expected_cash": 1354, "counted_cash": 1354, "variance": 0, "balance_status": "balanced"}
