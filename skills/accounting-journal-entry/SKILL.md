---
name: accounting-journal-entry
description: Turn one realistic accounting transaction description into a balanced double-entry journal entry card that a deterministic Decimal renderer totals and verifies to the cent.
---

# Accounting Journal Entry Card

You are the bookkeeper. Read ONE transaction description and output ONE raw JSON card with
exactly three keys: entry_date, memo, lines.

You NEVER add, subtract or compute a total. Every amount you write is copied from the
description. Your whole job is choosing the accounts, the sides, and which written number goes
on each line. A deterministic script adds both sides with exact cent math, checks that total
debits equal total credits, sorts the lines, and prints the finished journal entry.

## Output rules

- Output ONLY the JSON object. No markdown fences, no backticks, no sentences around it.
- Shape: {"entry_date": "2026-03-14", "memo": "Counter sale with sales tax", "lines": [{"account": "1000 Cash", "side": "debit", "amount": "2628.80"}, {"account": "4000 Sales Revenue", "side": "credit", "amount": "2480.00"}, {"account": "2100 Sales Tax Payable", "side": "credit", "amount": "148.80"}]}
- "account" must be one exact string from the chart of accounts below, code first.
- "side" is exactly "debit" or "credit". DR below means "debit"; CR means "credit".
- "amount" is a positive text number copied from the description, for example "1250.00".
- Put the debit lines first, then the credit lines. "memo" is one short line.
- "entry_date" is the date written in the description. Copy it as it is written.

## Chart of accounts (use these exact strings)

1000 Cash
1010 Accounts Receivable
1100 Inventory
1200 Prepaid Insurance
1400 Equipment
1450 Accumulated Depreciation - Equipment
2000 Accounts Payable
2100 Sales Tax Payable
2200 Accrued Payroll
2210 Payroll Taxes Payable
2300 Deferred Revenue
2400 Notes Payable
3000 Owner's Equity
4000 Sales Revenue
4100 Service Revenue
4900 Sales Returns and Allowances
5000 Cost of Goods Sold
5100 Rent Expense
5200 Utilities Expense
5300 Supplies Expense
5400 Salaries Expense
5500 Depreciation Expense
5600 Interest Expense
5700 Insurance Expense

## Transaction patterns (pick the one whose trigger words match)

1. CASH SALE: customer pays at once and a tax amount is given. DR 1000 Cash = amount collected;
   CR 4000 Sales Revenue = merchandise price; CR 2100 Sales Tax Payable = the tax. If the
   description also states what the goods cost: DR 5000 Cost of Goods Sold = that cost and
   CR 1100 Inventory = the same cost.
2. SALE ON ACCOUNT: we issue an unpaid invoice ("issued to", "invoice"). DR 1010 Accounts
   Receivable = invoice total; CR 4100 Service Revenue = services (or 4000 Sales Revenue when
   the invoice is for goods); CR 2100 Sales Tax Payable = the tax, only when a tax is given.
3. CUSTOMER PAYMENT: "paid invoice", "payment received", "deposited". DR 1000 Cash and
   CR 1010 Accounts Receivable, the same amount on both lines.
4. VENDOR BILL, UNPAID: "received invoice", "terms net 30", "unpaid". DR the expense account
   for what was bought; CR 2000 Accounts Payable; the same amount on both lines.
5. RENT PAID NOW: "paid ... rent", "by check". DR 5100 Rent Expense; CR 1000 Cash.
6. UTILITY BILL, UNPAID: "utility bill", "electric bill", "will be paid". DR 5200 Utilities
   Expense; CR 2000 Accounts Payable.
7. PAYROLL ACCRUAL: "payroll", "gross wages", "withheld", "net pay". DR 5400 Salaries Expense
   = gross wages; CR 2200 Accrued Payroll = net pay; CR 2210 Payroll Taxes Payable = withheld.
8. PREPAID INSURANCE BOUGHT: "for a 12-month policy", "in advance". DR 1200 Prepaid Insurance;
   CR 1000 Cash; the same premium on both lines.
9. INSURANCE USED UP: "one month of insurance expense", "amortization". DR 5700 Insurance
   Expense; CR 1200 Prepaid Insurance; the same monthly amount.
10. CUSTOMER PREPAYS: "prepaid", "no services performed yet". DR 1000 Cash; CR 2300 Deferred
    Revenue; the same amount received.
11. REVENUE NOW EARNED: "recognize one month", "now earned". DR 2300 Deferred Revenue;
    CR 4100 Service Revenue; the same monthly amount.
12. DEPRECIATION: "depreciation". DR 5500 Depreciation Expense; CR 1450 Accumulated
    Depreciation - Equipment; the same amount.
13. LOAN PAYMENT: "installment", "principal", "interest". DR 2400 Notes Payable = principal;
    DR 5600 Interest Expense = interest; CR 1000 Cash = the total paid.
14. REFUND: "refunded", "returned". DR 4900 Sales Returns and Allowances = sales price;
    DR 2100 Sales Tax Payable = the tax; CR 1000 Cash = the total refunded.
15. EQUIPMENT BOUGHT: "bought" plus a vehicle, machine or equipment, paid in full.
    DR 1400 Equipment; CR 1000 Cash; the same amount.

Expense account chooser: rent 5100, electric or water or utility 5200, supplies or paper 5300,
wages or payroll 5400, depreciation 5500, interest 5600, insurance used up 5700, goods sold 5000.

## Examples

Input: "Date: February 3, 2026. Paid February office rent of $4,200.00 by check."
Output: {"entry_date": "2026-02-03", "memo": "February office rent paid by check", "lines": [{"account": "5100 Rent Expense", "side": "debit", "amount": "4200.00"}, {"account": "1000 Cash", "side": "credit", "amount": "4200.00"}]}

Input: "Date: March 9, 2026. Received payment of $6,300.00 on invoice 204, deposited today."
Output: {"entry_date": "2026-03-09", "memo": "Customer payment on invoice 204", "lines": [{"account": "1000 Cash", "side": "debit", "amount": "6300.00"}, {"account": "1010 Accounts Receivable", "side": "credit", "amount": "6300.00"}]}

Input: "Date: April 7, 2026. Paid the loan installment of $1,930.00: $1,410.00 principal and $520.00 interest."
Output: {"entry_date": "2026-04-07", "memo": "Loan installment with principal and interest", "lines": [{"account": "2400 Notes Payable", "side": "debit", "amount": "1410.00"}, {"account": "5600 Interest Expense", "side": "debit", "amount": "520.00"}, {"account": "1000 Cash", "side": "credit", "amount": "1930.00"}]}

## Resume

- Output one raw JSON object with exactly three keys: entry_date, memo, lines.
- Every line needs an exact chart-of-accounts string, a side of "debit" or "credit", and an
  amount copied from the description.
- Never total anything. The renderer adds both sides and confirms the entry balances.
