---
name: tax-1099-extract
description: Extract payer, tax year, and IRS box dollar values from Form 1099-NEC and Form 1099-INT text into flat JSON for exact cent rendering.
---

# 1099-NEC / 1099-INT Extraction (Project 90, <= 3B Tier)

Extract structured values from one Form 1099-NEC or Form 1099-INT text into one raw JSON object starting with { and ending with }.
Use these exact 9 keys: form_type, tax_year, payer_name, box_1, box_2, box_3, box_4, box_5, box_8.
A deterministic renderer normalizes currency strings, sorts non-zero boxes ascending, and computes exact cent totals.

## Extraction Rules

1. form_type: set to "1099-NEC" or "1099-INT".
2. tax_year: set to the 4-digit integer tax year of the current form, keeping only the current statement year and omitting prior-year comparison notes, audit years, OMB numbers, and account/reference IDs.
3. payer_name: copy the exact printed payer organization name verbatim, preserving capitalization, accented characters, and trailing periods (such as Inc., Corp., or Co.), while omitting EIN/TIN, address, and recipient name.
4. Box strings: copy the printed dollar figure string (such as "4850.00" or "$1,240.55") for each box, or set "0.00" when a box is absent or zero. Boxes may appear in any order or inline separated by |, ->, or --.
5. Box mapping:
   - box_1: Nonemployee compensation (1099-NEC) or Interest income (1099-INT).
   - box_2: Early withdrawal penalty (1099-INT only). On 1099-NEC, Box 2 ("direct sales of $5,000 or more") is a checkbox, so keep box_2 as "0.00".
   - box_3: Excess golden parachute payments (1099-NEC) or Interest on U.S. Savings Bonds and Treasury obligations (1099-INT).
   - box_4: Federal income tax withheld (both 1099-NEC and 1099-INT).
   - box_5: State tax withheld (1099-NEC) or Investment expenses (1099-INT).
   - box_8: Tax-exempt interest (1099-INT only; keep "0.00" on 1099-NEC).
6. Overrides and corrections: when the message updates, revises, or corrects a draft figure later in the text (such as "from X to Y" or "updated Box 4 to Y"), replace the old figure and output only the final corrected amount.

## Examples

Example 1 Input:
Form 1099-NEC | Tax Year: 2025 | OMB No. 1545-0116
PAYER: Northbridge Logistics LLC (EIN 84-1920411)
RECIPIENT: Alex Rivera (TIN ***-**-3104)
Box 1 Nonemployee compensation: $4,850.00
Box 2 Payer made direct sales totaling $5,000 or more: [ ] No
Box 4 Federal income tax withheld: $1,164.00
Box 5 State tax withheld: $194.00

Example 1 Output:
{"form_type": "1099-NEC", "tax_year": 2025, "payer_name": "Northbridge Logistics LLC", "box_1": "$4,850.00", "box_2": "0.00", "box_3": "0.00", "box_4": "$1,164.00", "box_5": "$194.00", "box_8": "0.00"}

Example 2 Input:
Harborview Credit Union | 2025 Form 1099-INT | Acct ACCT-9910
Recipient: Priya Nair | Payer TIN: 71-3085192
Box 8 Tax-exempt interest -> $180.00 || Box 1 Interest income -> $1,240.55
Box 3 U.S. Savings Bonds and Treasury interest: $310.25 || Box 2 Early withdrawal penalty: $45.00
Box 4 Federal income tax withheld -- $297.73

Example 2 Output:
{"form_type": "1099-INT", "tax_year": 2025, "payer_name": "Harborview Credit Union", "box_1": "$1,240.55", "box_2": "$45.00", "box_3": "$310.25", "box_4": "$297.73", "box_5": "0.00", "box_8": "$180.00"}

Example 3 Input:
Slack note for Tax Year 2025 1099-NEC from Cedarbrook Creative Inc. (EIN 63-7741209)
Payee: Samira Patel | Prior 2024 comparison income was $2,100.00.
Draft Box 1 was $2,900.00 and Box 4 was $190.00.
Actually update Box 1 from $2,900.00 to $3,450.00 and federal withholding from $190.00 to $345.00.

Example 3 Output:
{"form_type": "1099-NEC", "tax_year": 2025, "payer_name": "Cedarbrook Creative Inc.", "box_1": "$3,450.00", "box_2": "0.00", "box_3": "0.00", "box_4": "$345.00", "box_5": "0.00", "box_8": "0.00"}
