---
name: loan-amortization-calc
description: Read a borrower loan brief and emit one bounded JSON loan card (loan_id, principal, annual_rate_pct, term_value, term_unit, extra_monthly, start_month) that a deterministic script turns into the exact monthly payment, amortization totals, payoff month, and prepayment savings, for <=3B local models.
---

# Loan Amortization Card (Project 90, <= 3B Tier)

Read the borrower brief and output ONE raw JSON object with these EXACT 7 keys: loan_id,
principal, annual_rate_pct, term_value, term_unit, extra_monthly, start_month. A
deterministic script owns ALL math: the monthly payment, every month's interest and
principal, both payoff schedules, total interest, interest saved, months saved, the payoff
month, and the final payment. You NEVER compute, round, convert, or type a result amount.

## Output Rules

- Output only one raw JSON object: opening brace, the 7 keys, closing brace.
- No markdown fences, no backticks, no comments, no prose before or after.
- principal, annual_rate_pct, term_value, and extra_monthly are plain JSON numbers with no
  quotes, no dollar sign, no percent sign, and no thousands separators.
- term_unit and start_month are JSON strings. loan_id is a JSON string.
- Never add keys. Never rename keys. Never write a payment, interest, or date result yourself.

## The Card Shape (placeholders only, never copy these tokens)

{"loan_id": "<loan reference code>", "principal": <financed amount>, "annual_rate_pct": <percent number>, "term_value": <term count>, "term_unit": "<months or years>", "extra_monthly": <extra principal per month>, "start_month": "<first payment month>"}

## Step 1: loan_id

Copy the reference code printed on the brief, character for character: after "Loan ID:",
"Loan No:", "Contract:", "Note:", "Account:", or "Reference:". Keep letters, digits, and
hyphens. Drop the label and any surrounding punctuation. Never use a borrower name, a
property address, or a VIN.

## Step 2: principal

The ONE amount being financed. It appears after "Principal:", "Original principal:",
"Amount financed:", "Loan amount:", or "Amount borrowed:". Strip the dollar sign and the
thousands commas: a printed $1,250.00 is 1250.00.
- Never use the monthly payment, the down payment, a closing cost, a fee, or an escrow
  figure.
- If the brief prints both an original amount and a current balance, use the original
  principal the loan was written for.

## Step 3: annual_rate_pct

The annual interest rate as a percent NUMBER, exactly as printed without the % sign.
- 6.25% -> 6.25. 7.125% -> 7.125. 11.5% -> 11.5. 0% APR -> 0.
- NEVER divide by 100 and NEVER divide by 12: 6.25 stays 6.25, never 0.0625.
- "no interest", "zero-percent", "0% financing", "no interest if paid in full" -> 0.
- The rate is annual even when the brief says "monthly payment"; never use a monthly rate.

## Step 4: term_value and term_unit (NEVER convert)

Copy the term count into term_value and the unit word into term_unit.
- "30 years" -> term_value 30, term_unit "years"
- "15 years" -> term_value 15, term_unit "years"
- "60 months" -> term_value 60, term_unit "months"
- "120 months" -> term_value 120, term_unit "months"
- NEVER multiply years by 12. NEVER divide months by 12. The script does the conversion.
- term_unit is exactly "months" or "years", lower case, in quotes.
- Use the number printed on the Term line. A note like "payable over 5 years in 60 monthly
  installments" still uses the Term line: 5 years.

## Step 5: extra_monthly

The extra principal the borrower pays each month ON TOP of the required payment.
- "$250.00" -> 250. "$50" -> 50. "55.55" -> 55.55.
- "none", "no extra", "$0", or no mention of extra principal -> 0.
- Never put the required monthly payment here, never put an escrow amount, and never put a
  one-time extra amount here: only the recurring monthly extra.

## Step 6: start_month

The FIRST payment month, copied as YYYY-MM inside quotes.
- "First payment month: 2026-03" -> "2026-03". "Scheduled first payment: 2027-01" -> "2027-01".
- A month name becomes two digits: January 01, February 02, March 03, April 04, May 05,
  June 06, July 07, August 08, September 09, October 10, November 11, December 12, so
  March 2026 -> "2026-03" and Dec 2027 -> "2027-12".
- Use the payment month, never the closing date, the purchase date, or today's date.

## Worked Shape (neutral placeholders, no real values)

Brief fragment (placeholders): Loan ID: <code> | Principal: <amount> | Annual rate:
<percent> | Term: <count> <unit> | Extra principal per month: <amount or none> | First
payment month: <YYYY-MM>
Card: {"loan_id": "<code>", "principal": <amount>, "annual_rate_pct": <percent>, "term_value": <count>, "term_unit": "<unit>", "extra_monthly": <amount or 0>, "start_month": "<YYYY-MM>"}

Every angle-bracket token above is a placeholder. Never copy a placeholder, a label, or a
number from this page into the card. Copy only values printed in the brief.

## Traps (Do Not Do These)

- Do not compute the monthly payment, the interest, the payoff month, or any total. The card
  has no result key.
- Do not convert a term between years and months; the script converts from term_unit.
- Do not turn 6.25 into 0.0625 or into 0.520833.
- Do not copy "$248,500.00" with the dollar sign or the comma; write 248500.00.
- Do not use the down payment, the current balance, an escrow amount, or a fee as principal.
- Do not put the required payment into extra_monthly, and do not leave extra_monthly out:
  write 0 when the brief says none.
- Do not use a closing date or today's date as start_month.
- Do not add keys, rename keys, wrap values in sentences, or emit markdown.

## Resume

If a retry is requested, read the FIX lines and change ONLY the field each FIX names; resend
the same single JSON object.
