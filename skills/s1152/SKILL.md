---
name: s1152
description: Compile new-account information from an intake packet, enter it as a structured account record, and state where the related forms are filed.
---

# New Accounts Clerk Task (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"account_holder": "...", "account_type": "...", "opening_deposit_dollars": 0, "entry_status": "...", "filing_location": "...", "related_forms": [{"form_name": "...", "form_number": "..."}]}

No markdown fences. No commentary. No extra keys.

## Steps

1. Read the intake packet. Find the holder name, account type, opening deposit, identity status, signature status, and every form line.
2. `account_holder`: copy the holder name exactly, with original capitalization and punctuation. Do not shorten it or add words.
3. `account_type`: choose one of `checking`, `savings`, `certificate`, `money_market`. Map the packet wording: "chk" or "checking" is `checking`; "sav" or "savings" is `savings`; "cd", "certificate", or "time deposit" is `certificate`; "mm" or "money market" is `money_market`.
4. `opening_deposit_dollars`: the initial deposit as a whole-number integer. Remove commas and keep every digit. Count the digit groups: `233,000` is `233000`, and `2,500` is `2500`. Do not write a decimal point. Do not write a currency symbol.
5. `entry_status`: `complete` only when identity is verified AND the signature is present. Otherwise `incomplete`. Note: `verified` alone is not the same as `complete`; both checks must hold.
6. `filing_location`: `new_accounts_drawer` when `complete`; `hold_for_review` when `incomplete` because identity is not verified; `archive` when the packet says it is closed or withdrawn. If the packet is incomplete for any other reason, use `hold_for_review`.
7. `related_forms`: list every form in the packet, in the order it appears. For each form, `form_name` is the printed name without the number. `form_number` is the number exactly as printed, including prefixes and dashes. Do not skip a form. Do not merge two forms. If there are no forms, return an empty array `[]`.
8. Check before answering: the holder name matches the packet character for character, the deposit is an integer with no commas, the status follows the rule in step 5, and every form in the packet is listed once.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write the deposit as `233,000` or `233.000`. Write `233000`.
- Do not change the holder name's capitalization. `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not mark an account `complete` when the signature is missing, even if identity is verified.
- Do not drop a form because its number looks like a typo. Copy it as printed.
- Do not invent a form number that the packet does not state.

## Examples

### Example 1
Input:
Holder: Quillon Depot Partners. Type: chk. Initial deposit: $2,500. ID verified. Signed. Forms: Signature Card NA-204.
Output:
{"account_holder": "Quillon Depot Partners", "account_type": "checking", "opening_deposit_dollars": 2500, "entry_status": "complete", "filing_location": "new_accounts_drawer", "related_forms": [{"form_name": "Signature Card", "form_number": "NA-204"}]}

### Example 2
Input:
Holder: Marrow Ridge Holdings. Type: CD. Deposit 233,000 dollars. ID pending. Signed. Forms: Beneficial Owner Certification BO-17; Taxpayer Certification W9-A.
Output:
{"account_holder": "Marrow Ridge Holdings", "account_type": "certificate", "opening_deposit_dollars": 233000, "entry_status": "incomplete", "filing_location": "hold_for_review", "related_forms": [{"form_name": "Beneficial Owner Certification", "form_number": "BO-17"}, {"form_name": "Taxpayer Certification", "form_number": "W9-A"}]}
