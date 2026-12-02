---
name: s0938
description: Maintain funeral-home financial records: reconcile vendor invoices against purchase orders and compute client account balances.
---

# Maintain Financial Records and Accounts (s0938)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"vendor_balances": [{"vendor": "...", "order_total": 0, "invoiced_total": 0, "balance_owed": 0}], "client_balance": {"client": "...", "charges": 0, "payments": 0, "outstanding": 0}}

## Steps

1. Read each vendor line. Copy the vendor name exactly, keeping its original capitalization.
2. Copy order_total and invoiced_total as numbers. Remove thousands separators but keep every digit: 233,000 becomes 233000.
3. balance_owed = invoiced_total - order_total. A negative value means the vendor was overpaid or under-invoiced; keep the sign.
4. Copy the client name exactly. charges and payments are numbers, with separators removed.
5. outstanding = charges - payments.
6. Keep the vendor order as it appears in the input.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not drop a digit when removing commas.
- Do not change the capitalization of names.
- Do not compute balance_owed as order minus invoice; it is invoice minus order.

## Examples

### Example 1
Input: Vendor Harbor Supply Co: order 1,200, invoiced 1,150. Client Reyes Family: charges 5,600, payments 4,000.
Output:
{"vendor_balances": [{"vendor": "Harbor Supply Co", "order_total": 1200, "invoiced_total": 1150, "balance_owed": -50}], "client_balance": {"client": "Reyes Family", "charges": 5600, "payments": 4000, "outstanding": 1600}}
