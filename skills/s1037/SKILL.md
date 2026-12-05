---
name: s1037
description: Update, merge, retrieve, sort and total record lists (master list + update memo + merge file + request) and answer as one JSON object.
---

# Sort, Compile, Update and Merge Records (Project 90, <= 3B Tier)

The input is an office packet with four parts:
1. A MASTER list of records: record number, name, department, amount.
2. An UPDATE memo: record numbers with a new amount.
3. A MERGE file: more records to fold into the master list.
4. A REQUEST: which department to pull, and how to sort it.

## Output Format

Reply with ONE JSON object. No ``` fences, no other words.

{"master_rows":[{"record_no":"R-000","name":"Name","change":"updated","final_amount":0.00,"included":"yes","rank":1}],
 "merge_rows":[{"record_no":"R-000","name":"Name","change":"added","final_amount":0.00,"included":"yes","rank":2}],
 "included_count":0,"included_total":0.00}

- master_rows: one row per MASTER record, same order as printed.
- merge_rows: one row per MERGE record, same order as printed.
- Copy record_no and name character for character (keep capital letters: `Harbor Supply Co`).
- Amounts are plain numbers: `$1,200.00` becomes `1200.00`. Keep every digit.
  `$12,345.50` becomes `12345.50`.

## Steps

1. Write down each MASTER row (record_no, name, department, amount).
2. UPDATE: for each master row, look for its record number in the memo.
   - Found: change = `updated`, final_amount = the memo's new amount
     (if the memo lists it twice, use the last one).
   - Not found: change = `unchanged`, final_amount = the printed amount.
   - Memo lines never change merge rows.
3. MERGE: go through the MERGE rows in order.
   - If its record_no is already in the MASTER list (or in an earlier merge row):
     change = `duplicate_skipped`, included = `no`, rank = 0,
     final_amount = the amount printed on that merge row.
   - Otherwise change = `added`, final_amount = the printed amount.
4. RETRIEVE: a row gets included = `yes` only if it is a master row, or an
   `added` merge row, AND its department is exactly the department in the REQUEST.
   Every other row: included = `no` and rank = 0.
5. SORT: put ALL included rows (master and merge together) in one list and order it:
   - `alphabetically by name`: A to Z by name (ignore capital letters). Same name: lower record_no first.
   - `largest amount first`: biggest final_amount first. Tie: lower record_no first.
   - `by record number`: smallest record_no first (R-199 before R-205).
   Then rank = 1 for the first row, 2 for the next, and so on. Ranks have no gaps.
6. included_count = number of rows with included `yes`.
   included_total = sum of final_amount of those rows (use final_amount after updates), 2 decimals.
7. Check: ranks of `yes` rows are exactly 1..included_count; every `no` row has rank 0.

## Traps (Do Not Do These)

- Do not reorder master_rows or merge_rows. Rank carries the sorted order.
- `duplicate_skipped` rows are never included, even if the department matches.
- Use the UPDATED amount in the total, not the printed one.
- A row from another department is `no` even when it was updated.
- Do not wrap the output in ``` fences. Do not add fields.

## Example

Input:
MASTER LIST
R-101 | Harbor Supply Co | Sales | $1,200.00
R-102 | Delta Print Works | Accounting | $450.50
R-103 | Birch Lane Cafe | Sales | $980.00
R-104 | Orion Freight | Sales | $2,100.00
UPDATE MEMO
R-103 corrected to $1,010.00
R-102 corrected to $500.00
MERGE FILE
R-104 | Orion Freight | Sales | $2,100.00
R-105 | Alder Tools | Sales | $300.00
R-106 | Quartz Dental | Operations | $760.00
REQUEST: Pull the Sales records and list them alphabetically by name.

Work: R-102 updated to 500 (Accounting, so no). R-103 updated to 1010. R-104 in merge
is already in master, so duplicate_skipped. R-105 added, Sales. R-106 added, Operations, so no.
Included: Harbor Supply Co, Birch Lane Cafe, Orion Freight, Alder Tools.
A to Z: Alder Tools 1, Birch Lane Cafe 2, Harbor Supply Co 3, Orion Freight 4.
Total = 1200 + 1010 + 2100 + 300 = 4610.

Output:
{"master_rows":[{"record_no":"R-101","name":"Harbor Supply Co","change":"unchanged","final_amount":1200.00,"included":"yes","rank":3},{"record_no":"R-102","name":"Delta Print Works","change":"updated","final_amount":500.00,"included":"no","rank":0},{"record_no":"R-103","name":"Birch Lane Cafe","change":"updated","final_amount":1010.00,"included":"yes","rank":2},{"record_no":"R-104","name":"Orion Freight","change":"unchanged","final_amount":2100.00,"included":"yes","rank":4}],"merge_rows":[{"record_no":"R-104","name":"Orion Freight","change":"duplicate_skipped","final_amount":2100.00,"included":"no","rank":0},{"record_no":"R-105","name":"Alder Tools","change":"added","final_amount":300.00,"included":"yes","rank":1},{"record_no":"R-106","name":"Quartz Dental","change":"added","final_amount":760.00,"included":"no","rank":0}],"included_count":4,"included_total":4610.00}
