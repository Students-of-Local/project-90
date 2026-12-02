---
name: s0173
description: Gather the financial documents relevant to a fraud investigation from a list of document records.
---

# Gather Financial Documents for an Investigation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"subject": "<subject name>", "gathered": [{"doc_id": "<id>", "doc_type": "<type>", "included": "yes" or "no"}, ...]}

## Steps

1. Read the investigation subject exactly as written. Copy it character for character, keeping capitalization.
2. Go through the document list in input order. Make one entry in `gathered` for every document, in the same order.
3. For each document, copy `doc_id` exactly as written.
4. Set `doc_type` to one of: invoice, bank statement, ledger entry, contract, receipt, payroll record.
5. Set `included` to "yes" if the document is linked to the investigation subject (its `related` field says it relates to the subject). Otherwise set "no".
6. Do not drop any document. Do not reorder documents.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of the subject or any id.
- Do not skip documents that are not included; mark them "no".
- Do not invent documents or fields.

## Examples

### Example 1
Input:
Subject: Harbor Supply Co. Documents:
- INV-101, invoice, party Harbor Supply Co, related to the subject
- BS-77, bank statement, party Northgate LLC, unrelated
Output:
{"subject": "Harbor Supply Co", "gathered": [{"doc_id": "INV-101", "doc_type": "invoice", "included": "yes"}, {"doc_id": "BS-77", "doc_type": "bank statement", "included": "no"}]}
