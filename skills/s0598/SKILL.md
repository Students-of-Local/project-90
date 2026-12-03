---
name: s0598
description: Prepare a title commitment and title insurance policy summary from title search findings.
---

# Title Commitment and Policy (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys: commitment_no, parcel_id, vested_owner, policy_amount, exceptions, requirements, status. No markdown fences, no extra prose.

## Steps

1. Copy commitment_no, parcel_id and vested_owner exactly as written, with original capitalization.
2. policy_amount is the purchase price as a plain integer. Remove commas: `233,000` becomes `233000`.
3. exceptions: list each recorded exception as written.
4. requirements: list each open requirement as written.
5. status is `open_items` if any requirement is open, pending or outstanding; otherwise `clear`.

## Traps

- Do not wrap output in ``` fences.
- Keep every digit when removing commas.
- Do not invent exceptions or requirements not in the input.

## Example

Input: Commitment TC-2024-0417, parcel APN 123-45-678, vested in Harbor Supply Co, purchase price 233,000. Exception: Easement for utilities recorded in Book 12 Page 40. Requirement: Payoff letter from First Ridge Bank, still outstanding.

Output:
{"commitment_no": "TC-2024-0417", "parcel_id": "APN 123-45-678", "vested_owner": "Harbor Supply Co", "policy_amount": 233000, "exceptions": ["Easement for utilities recorded in Book 12 Page 40"], "requirements": ["Payoff letter from First Ridge Bank"], "status": "open_items"}
