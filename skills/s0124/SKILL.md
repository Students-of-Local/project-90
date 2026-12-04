---
name: s0124
description: Examine a taxpayer's accounting method and ledger entries against a gross receipts limit and output a JSON compliance finding.
---

# Accounting Method Compliance Exam (Project 90, <= 3B Tier)

You get an examination packet. You output ONE JSON object. No ``` fences, no extra words.

## Output Format

    {"taxpayer": "<name>", "total_gross_receipts": <int>, "size_status": "at_or_under_limit" or "over_limit", "accrual_required": "yes" or "no", "method_finding": "compliant" or "not_compliant", "governing_method": "cash" or "accrual", "entries": [{"entry_id": "<id>", "finding": "correct_year" or "wrong_year"}], "total_misstated_amount": <int>}

Numbers have no commas, no $ sign. `233,000` becomes `233000` (keep every digit; each comma is 3 more digits). `31,000,000` becomes `31000000`.
Copy `taxpayer` and each `entry_id` character for character (same capitals, hyphens, suffix like Co or Inc).

## Steps

1. Find: taxpayer name, entity type, inventory held for sale (Yes/No), method used (Cash or Accrual), exam year, the gross receipts limit in the statute excerpt.
2. Gross receipts: use only years BEFORE the exam year. Take the 3 latest of those years (highest year numbers). Ignore older years. Add the 3 amounts = `total_gross_receipts`.
3. Compute 3 x limit. `size_status` = `at_or_under_limit` if total <= 3 x limit (EQUAL counts as at_or_under_limit, even though the word "under" suggests less). Otherwise `over_limit`.
4. `accrual_required` = `yes` only when BOTH are true: size_status is `over_limit` AND (entity is C corporation OR inventory held for sale is Yes). Otherwise `no`. S corporation, Partnership and Sole proprietorship are NOT C corporations.
5. `method_finding`: `compliant` if accrual_required is `no`, or if the method used is Accrual. Otherwise `not_compliant`.
6. `governing_method`: `accrual` if accrual_required is `yes`. Otherwise the method used (`cash` or `accrual`, lowercase).
7. For each ledger entry, in the order printed, find the proper year:
   - governing_method `accrual`: proper year = event year (year earned or incurred).
   - governing_method `cash`: proper year = cash year (year paid or received).
   - `correct_year` if the booked (recorded) year equals the proper year, else `wrong_year`.
8. `total_misstated_amount` = sum of the amounts of the `wrong_year` entries (0 if none).
9. Output every entry, none skipped, none reordered.

## Traps (Do Not Do These)

- Do not use the exam year's receipts or years older than the 3 latest prior years.
- Do not divide by 3; compare the total with 3 x limit.
- Do not treat the label "Partnership" or "S corporation" as C corporation.
- A small taxpayer using Cash method with a mismatch of years is still `compliant` for method; only the entries are judged against the cash year.
- A taxpayer that must use accrual but used Cash: method_finding `not_compliant`, and entries are judged by event year.
- Do not add fields. Do not write sentences.

## Example 1

Input:

    EXAMINATION PACKET - Harbor Supply Co
    Entity: C corporation. Inventory held for sale: No. Return method: Cash method. Exam year 2024.
    Statute excerpt: cash method allowed if average annual gross receipts for the 3 prior years do not exceed $31,000,000.
    Gross receipts: 2023 $12,400,000; 2022 $11,900,000; 2021 $10,200,000; 2020 $9,800,000
    Ledger sample (id | amount | earned | cash paid/received | booked):
    JE-1042 | $18,500 | 2023 | 2024 | 2024
    JE-1043 | $7,250 | 2023 | 2024 | 2023

Work: years 2023, 2022, 2021 -> 12400000+11900000+10200000 = 34500000. 3 x 31000000 = 93000000. 34500000 <= 93000000 so at_or_under_limit. Accrual not required. Cash is compliant. Governing = cash. JE-1042: cash year 2024, booked 2024 -> correct_year. JE-1043: cash year 2024, booked 2023 -> wrong_year. Misstated 7250.

Output:

    {"taxpayer": "Harbor Supply Co", "total_gross_receipts": 34500000, "size_status": "at_or_under_limit", "accrual_required": "no", "method_finding": "compliant", "governing_method": "cash", "entries": [{"entry_id": "JE-1042", "finding": "correct_year"}, {"entry_id": "JE-1043", "finding": "wrong_year"}], "total_misstated_amount": 7250}

## Example 2

Input:

    EXAMINATION PACKET - Tidewater Parts Inc
    Entity: C corporation. Inventory held for sale: Yes. Return method: Cash method. Exam year 2024.
    Statute limit: $31,000,000 average annual gross receipts.
    Gross receipts: 2021 $44,000,000; 2023 $48,000,000; 2022 $45,500,000
    AC-7 | $12,000 | earned 2023 | received 2024 | booked 2024
    AC-8 | $5,500 | earned 2024 | received 2024 | booked 2024

Work: total = 44000000+48000000+45500000 = 137500000 > 93000000 -> over_limit. C corporation and over limit -> accrual_required yes. Method used Cash -> not_compliant. Governing = accrual (event year). AC-7: event 2023, booked 2024 -> wrong_year. AC-8: event 2024, booked 2024 -> correct_year. Misstated 12000.

Output:

    {"taxpayer": "Tidewater Parts Inc", "total_gross_receipts": 137500000, "size_status": "over_limit", "accrual_required": "yes", "method_finding": "not_compliant", "governing_method": "accrual", "entries": [{"entry_id": "AC-7", "finding": "wrong_year"}, {"entry_id": "AC-8", "finding": "correct_year"}], "total_misstated_amount": 12000}
