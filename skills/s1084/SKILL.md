---
name: s1084
description: Compose, type, and mail a customer statement letter about a discrepancy and outstanding unpaid items, returning structured correspondence data.
---

# Customer Statement and Discrepancy Correspondence (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose outside the object. Keys: addressee, subject, body_paragraphs, discrepancy_summary, unpaid_items, requested_action, enclosures, mailing.

## Steps

1. Read the case file. Find the customer name, street, and city_state_zip exactly as written.
2. Find the account last four digits, the statement balance, and the ledger balance. Copy the digits as a string.
3. Compute difference = statement balance minus ledger balance. Set direction to customer_owes_bank if difference is positive, bank_owes_customer if negative, none if zero.
4. List each unpaid item: item_date as YYYY-MM-DD, description copied exactly, amount as a positive number, status from its cue words.
5. Copy the subject and each body paragraph exactly as the teller drafted them. Do not rewrite them.
6. Choose requested_action from the case: call_branch, deposit_funds, sign_affidavit, visit_branch, or no_action.
7. Copy each enclosure name exactly.
8. Set mailing.send_by to the mailing deadline (YYYY-MM-DD) and mail_class from the case.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Keep capitalization of names and descriptions exactly as written, including the first word of a sentence.
- Do not drop unit or suffix words such as `Co`, `Depot`, or `Unit 4`.
- Keep every digit when reading amounts: 1,842.50 becomes 1842.5.
- Do not invent an unpaid item that is not listed.
- Status `returned` means the cue was returned or NSF; do not map it to outstanding.

## Examples

### Example 1
Input: Customer Harbor Supply Co, 418 Ledger Row, Ferrum Bay, OH 44310. Account ending 7203. Statement balance 1842.50, ledger balance 1697.50. Unpaid: 2026-02-03 Returned item - NSF 145.00.
Output:
{"addressee": {"name": "Harbor Supply Co", "street": "418 Ledger Row", "city_state_zip": "Ferrum Bay, OH 44310"}, "subject": "Account 7203 balance discrepancy", "body_paragraphs": ["We found a difference between your statement and our ledger."], "discrepancy_summary": {"account_last4": "7203", "statement_balance": 1842.5, "ledger_balance": 1697.5, "difference": 145.0, "direction": "customer_owes_bank"}, "unpaid_items": [{"item_date": "2026-02-03", "description": "Returned item - NSF", "amount": 145.0, "status": "returned"}], "requested_action": "deposit_funds", "enclosures": ["Copy of statement dated 2026-02-28"], "mailing": {"mail_class": "first_class", "send_by": "2026-03-10"}}
