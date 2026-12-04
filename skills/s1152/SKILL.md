---
name: s1152
description: Compile new-account information from an intake packet, enter it as a structured account record, and state where the related forms are filed.
---

# New Accounts Clerk Task

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"account_holder": "...", "account_type": "...", "opening_deposit_dollars": 0, "entry_status": "...", "filing_location": "...", "related_forms": [{"form_name": "...", "form_number": "..."}]}

No commentary. No extra keys. The reply is checked by a script; if it prints a line starting with `FIX:`, change the reply as it says and answer again.

## Steps

1. Read the intake packet. Find the holder name, product, opening deposit, the Status line (identity and signature), and every form.
2. `account_holder`: copy the holder name character for character, with original capitalization and punctuation (for example `Harbor Supply Co`). Do not shorten it or add words.
3. `account_type`: one of `checking`, `savings`, `certificate`, `money_market`. "chk"/"checking" is `checking`; "sav"/"savings" is `savings`; "cd"/"certificate"/"time deposit" is `certificate`; "mm"/"money market" is `money_market`.
4. `opening_deposit_dollars`: whole-number integer. Remove the `$` and the commas and keep every digit. Each comma stands for three more digits: `233,000` is `233000`, `2,500` is `2500`, `105,662` is `105662`. No decimal point.
5. Decide two yes/no facts from the Status line:
   - identity is YES only for "ID verified" / "identity verified". "ID pending", "not verified", "unverified" are NO. Careful: "not verified" contains the word "verified" but is NO.
   - signature is YES only for "signed" / "signature present". "unsigned", "no signature", "signature missing" are NO. Careful: "unsigned" is NO.
6. `entry_status`: `complete` only when identity is YES AND signature is YES. In every other case it is `incomplete`.
7. `filing_location` follows `entry_status` and nothing else:
   - `complete` -> `new_accounts_drawer`
   - `incomplete` -> `hold_for_review`
   Never write `archive`; it is not used for these packets.
8. `related_forms`: every form in the packet, in order. Packets list forms like `Name (NUMBER); Name (NUMBER)`. `form_name` is the printed name without the number; `form_number` is the number exactly as printed, with prefix and dashes. Do not skip or merge forms. No forms -> `[]`.
9. Check before answering: name matches the packet exactly, deposit is an integer with no commas, and the pair is (complete, new_accounts_drawer) or (incomplete, hold_for_review).

## Traps

- "not verified" is NOT verified: the account is incomplete.
- Do not put `new_accounts_drawer` on an incomplete account.
- Do not write the deposit as `233,000`; write `233000`.
- Do not change the holder name's capitalization.
- Do not mark `complete` when the signature is missing or ID is pending.
- Copy form numbers as printed; do not invent any.

## Examples

### Example 1 (complete)
Input:
NEW ACCOUNT INTAKE  ref 9-1
Applicant: Quillon Depot Partners  |  Product: chk  |  Opening deposit: $2,500
Status: ID verified; signed
Forms on file: Signature Card (NA-204)
Output:
{"account_holder": "Quillon Depot Partners", "account_type": "checking", "opening_deposit_dollars": 2500, "entry_status": "complete", "filing_location": "new_accounts_drawer", "related_forms": [{"form_name": "Signature Card", "form_number": "NA-204"}]}

### Example 2 (incomplete -> hold_for_review)
Input:
NEW ACCOUNT INTAKE  ref 9-2
Applicant: Cobalt Lane Traders  |  Product: CD  |  Opening deposit: $233,000
Status: ID pending; signed
Forms on file: Beneficial Owner Certification (BO-17); Taxpayer Certification (W9-A)
Output:
{"account_holder": "Cobalt Lane Traders", "account_type": "certificate", "opening_deposit_dollars": 233000, "entry_status": "incomplete", "filing_location": "hold_for_review", "related_forms": [{"form_name": "Beneficial Owner Certification", "form_number": "BO-17"}, {"form_name": "Taxpayer Certification", "form_number": "W9-A"}]}

### Example 3 (not verified -> incomplete)
Input:
NEW ACCOUNT INTAKE  ref 9-3
Applicant: Harbor Supply Co  |  Product: mm  |  Opening deposit: $105,662
Status: not verified; signed
Forms on file: none
Output:
{"account_holder": "Harbor Supply Co", "account_type": "money_market", "opening_deposit_dollars": 105662, "entry_status": "incomplete", "filing_location": "hold_for_review", "related_forms": []}
