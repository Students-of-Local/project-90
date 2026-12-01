---
name: cms1500-claim
description: Turn encounter and coverage facts into one CMS-1500 claim record (JSON) with line charges, total charge and patient copayment.
---

# CMS-1500 Medical Insurance Claim (Project 90, <= 3B Tier)

## Output Format

Reply with ONLY one JSON object, no markdown fences, no prose:

{"patient": "<name>", "payer": "<payer>", "date_of_service": "YYYY-MM-DD", "lines": [{"cpt": "<code>", "charge": "<d.dd>"}], "total_charge": "<d.dd>", "patient_copay": "<d.dd>"}

## Steps

1. Copy the patient name, payer and date of service exactly from the input. Convert the date to YYYY-MM-DD.
2. For each procedure in the input, make one entry in "lines": cpt = the procedure code as written, charge = its billed amount with two decimals.
3. total_charge = the sum of all line charges, two decimals.
4. patient_copay = total_charge multiplied by the copay rate, rounded half-up to two decimals. If the input gives a flat copay instead of a rate, use that amount.
5. Do not add fields. Do not invent codes, amounts or payers.
6. Check: the sum of lines equals total_charge; patient_copay is not larger than total_charge.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not write currency symbols or thousands separators in amounts.
- Do not compute the copay from the first line only; it applies to the total.
- Do not drop a procedure line even if its charge is zero.

## Examples

### Example 1
Input: Patient Ana Reyes; payer Northwind Health; date of service March 4 2024; procedures 99213 charge 120.00 and 36415 charge 15.50; copay rate 20%.
Output:
{"patient": "Ana Reyes", "payer": "Northwind Health", "date_of_service": "2024-03-04", "lines": [{"cpt": "99213", "charge": "120.00"}, {"cpt": "36415", "charge": "15.50"}], "total_charge": "135.50", "patient_copay": "27.10"}

### Example 2
Input: Patient Li Chen; payer Bluebird Plan; date of service 2023-11-20; procedure 93000 charge 45.00; flat copay 10.00.
Output:
{"patient": "Li Chen", "payer": "Bluebird Plan", "date_of_service": "2023-11-20", "lines": [{"cpt": "93000", "charge": "45.00"}], "total_charge": "45.00", "patient_copay": "10.00"}
