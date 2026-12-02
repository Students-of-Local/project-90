---
name: s1037
description: Merge an incoming batch of account rows into a master list, sort the result, total amounts per department and retrieve the rows a request asks for, as one JSON object.
---

# Merge, Sort, Compile and Retrieve Records (Project 90, <= 3B Tier)

Input: a packet with a request line (a department and a minimum amount), a MASTER LIST of rows and an INCOMING BATCH of rows. Each row has: record id, name, department, amount.
The departments are only: Accounts, Billing, Facilities, Records.

## Output Format

One JSON object. No ``` fences. No extra words. Exactly these keys, in this order:

{"records":[ one object per input row, in input order ],
 "department_totals":[ four objects: Accounts, Billing, Facilities, Records, in that order ],
 "merged_count":N,"grand_total":N,"retrieved_count":N,"retrieved_total":N}

Each records object has exactly:
{"record_id":"..","name":"..","disposition":"..","current_department":"..","current_amount":N,"sort_rank":N,"retrieved":"yes"}
Each department_totals object: {"department":"Billing","count":N,"total":N}

## Steps

1. Read the request: the department and the minimum amount.
2. Make one records object for EVERY row of MASTER LIST, then every row of INCOMING BATCH, in the order printed. Copy record_id and name character for character (keep capitals, `&`, dashes). The same id appears twice when the batch changes a master row: that is two objects.
3. disposition (rule by exact id match):
   - master row, same id also in INCOMING BATCH: `superseded` (the old row is dropped)
   - master row, id not in INCOMING BATCH: `kept`
   - incoming row, same id in MASTER LIST: `updated` (it replaces the master row, its department and amount win)
   - incoming row, id not in MASTER LIST: `added`
4. current_department and current_amount:
   - `superseded` row: "none" and 0.
   - every other row: its own department and its own amount.
   Amounts are whole numbers: remove commas and keep every digit (`4,200` becomes `4200`, `233,000` becomes `233000`). No `$`.
5. sort_rank. Take only rows that are not `superseded` (the merged list). Order them: department in the order Accounts, Billing, Facilities, Records; inside a department by name A to Z, ignoring capital letters; same name: lower id first. Number them 1, 2, 3 ... across the whole list (do not restart at each department). `superseded` rows get 0.
6. retrieved: `yes` only if the row is not `superseded`, its current_department equals the request department, and current_amount is equal to or above the minimum (equal counts as yes). Otherwise `no`.
7. department_totals: for each of the four departments, count = number of merged-list rows in it, total = sum of their current_amount. A department with no rows: count 0, total 0.
8. merged_count = number of rows that are not `superseded`. grand_total = sum of the four totals. retrieved_count = number of `yes` rows. retrieved_total = sum of current_amount of `yes` rows.
9. Check: ranks are 1..merged_count with no gap and no repeat; counts add up to merged_count; then print the JSON.

## Traps (Do Not Do These)

- Do not drop, merge or reorder the records objects: superseded rows stay in the list.
- Do not change an id or name (`Harbor Supply Co` stays `Harbor Supply Co`, a lowercase first letter stays lowercase).
- Do not use the old master amount for an `updated` row.
- Do not give a superseded row a rank other than 0.
- Do not skip a department in department_totals even if it is empty.
- Do not wrap the answer in ``` fences.

## Example

Input:
REQUEST: pull Billing accounts of 3,000 or more.
MASTER LIST
V-101 | Harbor Supply Co | Billing | 4,200
V-102 | Birch & Lane | Records | 900
V-103 | Kestrel Print | Accounts | 1,500
V-104 | Delta Freight | Billing | 2,750
INCOMING BATCH
V-104 | Delta Freight | Billing | 3,300
V-105 | Cobalt Office Supply | Accounts | 800
V-102 | Birch & Lane | Billing | 5,100

Work: V-102 and V-104 are in both lists, so their master rows are superseded and their incoming rows are updated. V-105 is added. V-101, V-103 are kept.
Merged list sorted: Accounts: Cobalt (1), Kestrel (2). Billing: Birch (3), Delta (4), Harbor (5).
Retrieved (Billing, 3000 or more): Birch 5100, Delta 3300, Harbor 4200.

Output:
{"records":[
{"record_id":"V-101","name":"Harbor Supply Co","disposition":"kept","current_department":"Billing","current_amount":4200,"sort_rank":5,"retrieved":"yes"},
{"record_id":"V-102","name":"Birch & Lane","disposition":"superseded","current_department":"none","current_amount":0,"sort_rank":0,"retrieved":"no"},
{"record_id":"V-103","name":"Kestrel Print","disposition":"kept","current_department":"Accounts","current_amount":1500,"sort_rank":2,"retrieved":"no"},
{"record_id":"V-104","name":"Delta Freight","disposition":"superseded","current_department":"none","current_amount":0,"sort_rank":0,"retrieved":"no"},
{"record_id":"V-104","name":"Delta Freight","disposition":"updated","current_department":"Billing","current_amount":3300,"sort_rank":4,"retrieved":"yes"},
{"record_id":"V-105","name":"Cobalt Office Supply","disposition":"added","current_department":"Accounts","current_amount":800,"sort_rank":1,"retrieved":"no"},
{"record_id":"V-102","name":"Birch & Lane","disposition":"updated","current_department":"Billing","current_amount":5100,"sort_rank":3,"retrieved":"yes"}],
"department_totals":[{"department":"Accounts","count":2,"total":2300},{"department":"Billing","count":3,"total":12600},{"department":"Facilities","count":0,"total":0},{"department":"Records","count":0,"total":0}],
"merged_count":5,"grand_total":14900,"retrieved_count":3,"retrieved_total":12600}
