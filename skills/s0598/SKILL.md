---
name: s0598
description: Prepare a title commitment and title insurance policy summary from title search findings.
---

# Title Commitment and Policy

## Output Format

Return one JSON object with exactly these keys: commitment_no, parcel_id, vested_owner, policy_amount, exceptions, requirements, status. No markdown fences, no extra prose. A script checks and cleans the reply; if it prints a FIX line, correct that and resend.

## Steps

1. Copy commitment_no, parcel_id and vested_owner character for character, with original capitalization. The input may list them in any order or inside sentences; take only the value (e.g. `TC-2024-0417`, `APN 123-45-678`), not words like "Commitment" or "parcel" before it unless they are part of the id (`APN` is part of the parcel id).
2. The period that ends a sentence is NOT part of the name. "Record owner is Harbor Supply Co." gives vested_owner `Harbor Supply Co` (no trailing period). Same for `Delta Yard Inc.` -> `Delta Yard Inc`.
3. policy_amount is the purchase price as a plain JSON integer (no quotes): drop `$` and commas, keep every digit. `233,000` becomes `233000` (3 digits after the comma stay); `$215250` becomes `215250`; `1,250,000` becomes `1250000`. Use the purchase price, not any other number.
4. exceptions: list each recorded exception as written, one string each, without a sentence-ending period. If none, `[]`.
5. requirements: list each OPEN requirement as written, one string each, without a sentence-ending period. Requirements that are satisfied/closed are not listed. If the input says no open requirements / all satisfied, use `[]`.
6. status is exactly one of two words. `open_items` if at least one requirement is listed as open, pending or outstanding (requirements is not empty). `clear` when there are no open requirements (requirements is `[]`).

## Traps

- Do not wrap output in ``` fences.
- Do not keep the sentence-ending period on the owner name.
- Keep every digit when removing commas.
- policy_amount is a number, not a string.
- Do not invent exceptions or requirements not in the input.
- status must agree with requirements: empty list -> `clear`, non-empty -> `open_items`.

## Example 1

Input: Commitment TC-2024-0417, parcel APN 123-45-678, vested in Harbor Supply Co, purchase price 233,000. Exception: Easement for utilities recorded in Book 12 Page 40. Requirement: Payoff letter from First Ridge Bank, still outstanding.

Output:
{"commitment_no": "TC-2024-0417", "parcel_id": "APN 123-45-678", "vested_owner": "Harbor Supply Co", "policy_amount": 233000, "exceptions": ["Easement for utilities recorded in Book 12 Page 40"], "requirements": ["Payoff letter from First Ridge Bank"], "status": "open_items"}

## Example 2

Input: "Commitment TC-2025-3578 covers parcel APN 730-44-926. Record owner is Delta Yard Inc. Agreed purchase price is 304,250 for this transaction. Exception: Lis pendens filed in Case 22-CV-0456. No open requirements; all requirements satisfied."

Output:
{"commitment_no": "TC-2025-3578", "parcel_id": "APN 730-44-926", "vested_owner": "Delta Yard Inc", "policy_amount": 304250, "exceptions": ["Lis pendens filed in Case 22-CV-0456"], "requirements": [], "status": "clear"}
