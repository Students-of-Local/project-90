---
name: s0173
description: Decide which financial documents to gather, which are already held, and which to exclude for a fraud investigation, from a case memo and document tracker.
---

# Gather Investigation Documents

Input: a case memo (subject, related parties, review period) and a tracker with one row per document:
`id | document type | holder <name> | dated <date> | status`.

Your job is ONLY to copy facts out of the memo into one JSON object. A script (render.py) then applies the gather / already_held / exclude rules. Do NOT decide actions or sources yourself and do NOT write `action`, `source` or `gather_count`.

Output ONE JSON object. No ``` fences, no extra words.

## Output Format

{"subject_name": "...", "related_parties": ["..."], "scope_start": "YYYY-MM-DD", "scope_end": "YYYY-MM-DD", "documents": [{"doc_id": "D-01", "doc_type": "bank_statement", "holder": "...", "doc_date": "YYYY-MM-DD", "status": "in_file"}]}

## Steps

1. `subject_name`: the name after `subject`, copied letter for letter with its original capitalization (for example `Harbor Supply Co`). A period that only ends the sentence (as in `subject Summit Dairy Co. Review period`) is NOT part of the name: write `Summit Dairy Co`, never `Summit Dairy Co.`. Do not change `Co` to `Inc` or `LLC`.
2. `related_parties`: every name listed after `Related parties:`, each copied exactly, as a list of strings. People and companies both go in. Do not add the subject. Leave out the final period of the sentence.
3. `scope_start` and `scope_end`: the two dates of the review period (YYYY-MM-DD).
4. `documents`: FIRST count the tracker rows (lines starting with `D-`). Output exactly that many entries, same order, never skip, stop early or add rows. Every row gets an entry, even rows with a stranger holder, and even rows that look unimportant:
   - `doc_id`: copy exactly (e.g. `D-01`).
   - `doc_type`: pick from the table below.
   - `holder`: the name after the word `holder`, copied exactly, including endings like `LLC`, `Inc`, `Co`. Keep capital letters. Do not include the word `holder`.
   - `doc_date`: the date after `dated` (YYYY-MM-DD).
   - `status`: `in_file` if the row says `RECEIVED` or `on file`; `not_in_file` if it says `OUTSTANDING` or `not yet obtained`.

## doc_type table (write the value on the right)

- bank statement -> `bank_statement`
- invoice -> `invoice`
- cancelled check, check image -> `cancelled_check`
- payroll register -> `payroll_register`
- tax return -> `tax_return`
- general ledger -> `general_ledger`
- expense report -> `expense_report`
- wire transfer record -> `wire_record`
- email correspondence -> `email`
- meeting notes -> `meeting_notes`

## Traps

- Copy names letter for letter. A similar name is a different name: `Harbor Supply Inc` is not `Harbor Supply Co`.
- Do not drop rows whose holder is a stranger; list every row. The script excludes them.
- Do not drop rows that are OUTSTANDING; those are the ones to gather.
- Do not reorder rows. Do not wrap in ``` fences.
- If the script replies with a line starting `FIX:`, correct your reply as it says and send the whole object again.

## Example

Input:
Investigation memo: subject Harbor Supply Co. Review period 2023-01-01 to 2023-12-31.
Related parties: Dale Quist, Quist Holdings LLC.
Document tracker:
D-01 | bank statement | holder Harbor Supply Co | dated 2023-03-31 | RECEIVED
D-02 | invoice | holder Quist Holdings LLC | dated 2023-06-15 | OUTSTANDING
D-03 | email correspondence | holder Harbor Supply Co | dated 2023-05-02 | RECEIVED
D-04 | tax return | holder Northgate Foods | dated 2023-04-15 | not yet obtained
D-05 | check image | holder Dale Quist | dated 2023-12-31 | not yet obtained

(5 rows, so 5 entries.) Output:
{"subject_name": "Harbor Supply Co", "related_parties": ["Dale Quist", "Quist Holdings LLC"], "scope_start": "2023-01-01", "scope_end": "2023-12-31", "documents": [{"doc_id": "D-01", "doc_type": "bank_statement", "holder": "Harbor Supply Co", "doc_date": "2023-03-31", "status": "in_file"}, {"doc_id": "D-02", "doc_type": "invoice", "holder": "Quist Holdings LLC", "doc_date": "2023-06-15", "status": "not_in_file"}, {"doc_id": "D-03", "doc_type": "email", "holder": "Harbor Supply Co", "doc_date": "2023-05-02", "status": "in_file"}, {"doc_id": "D-04", "doc_type": "tax_return", "holder": "Northgate Foods", "doc_date": "2023-04-15", "status": "not_in_file"}, {"doc_id": "D-05", "doc_type": "cancelled_check", "holder": "Dale Quist", "doc_date": "2023-12-31", "status": "not_in_file"}]}
