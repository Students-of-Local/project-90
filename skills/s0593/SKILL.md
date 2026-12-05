---
name: s0593
description: Read a claim file or compromise-settlement file and output one JSON recommendation (accept or reject) using fixed ordered tests.
---

# Recommend Accept or Reject for a Claim or Compromise Settlement (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words. Keys in this exact order:

{"claim_number": "...", "item_type": "...", "filed_on_time": "...", "coverage": "...", "documentation": "...", "settlement_in_precedent_range": "...", "recommendation": "...", "basis": "...", "recommended_amount": 0}

Every value comes from the CURRENT file only. Never reuse a name, number or date from an example.

## Steps (do them in this order)

1. claim_number: copy the number from the line labeled Claim No., Case No., File No. or Claim #. Copy it character for character: prefix, dashes, capitals. Do not add the label.
2. item_type (exact rule):
   - "compromise_settlement" if the Request type line says compromise / settlement / offer in compromise, or a settlement amount above $0 is proposed.
   - "claim" otherwise (settlement line says none or $0).
3. filed_on_time: find the date filed (labels: Filed, Date received, Received) and the filing deadline (labels: Deadline, Must be filed by, Last day to file). Dates look like YYYY-MM-DD. Compare year first, then month, then day.
   - "yes" if date filed is the same day as the deadline or earlier.
   - "no" only if date filed is after the deadline.
4. coverage: read the coverage / schedule review line.
   - "excluded" if it says excluded, not covered, or outside the schedule.
   - "covered" otherwise (covered benefit, within the schedule).
5. documentation: read the documents line.
   - "incomplete" if it says incomplete, missing, or not received.
   - "complete" otherwise (all required documents received).
6. settlement_in_precedent_range:
   - If item_type is "claim": write "not_applicable". Always.
   - If item_type is "compromise_settlement": find the precedent low and high (labels: Precedent awards, range, from $X to $Y). Write "yes" if low <= settlement amount <= high (equal to low or to high counts as yes). Write "no" if below low or above high. Use the proposed settlement amount, not the amount claimed.
7. basis: take the FIRST test that fails, in this order:
   1. filed_on_time is "no" -> "untimely"
   2. coverage is "excluded" -> "not_covered"
   3. documentation is "incomplete" -> "unsupported"
   4. settlement_in_precedent_range is "no" -> "outside_precedent_range"
   5. nothing failed -> "meets_requirements"
8. recommendation: "accept" only when basis is "meets_requirements". Any other basis -> "reject".
9. recommended_amount (whole dollars, a bare number):
   - reject -> 0
   - accept and claim -> the SMALLER of the amount claimed and the maximum payable (cap)
   - accept and compromise_settlement -> the proposed settlement amount (ignore the cap)

## Reading numbers

- Remove $ and commas but keep every digit. Each comma stands for three more digits: $18,400 -> 18400, $233,000 -> 233000, $1,250,000 -> 1250000.
- Cents like $5,000.00 -> 5000.
- Files may be field lines, a table, or sentences. Labels vary (Maximum benefit, Cap, Statutory limit all mean the cap; Demand means the amount claimed). If a figure has a label, use the label, not the position.
- Ignore other dates (incident date, notice mailed) and other names. Only the filed date and the filing deadline matter.

## Traps (Do Not Do These)

- Do not wrap the JSON in ``` fences or add comments.
- Do not write numbers as strings. recommended_amount is 15000, not "15,000".
- Do not mark a filing late when it was filed ON the deadline day.
- Do not use the precedent range for a claim. Do not use the cap for a settlement.
- Do not accept when any test failed, even if the amount looks fine.
- Do not change capitalization of the claim number.

## Examples

### EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
HARBOR VALLEY BENEFITS BOARD - CLAIM FILE
Claim No.: HV-2031-00872
Request type: Claim
Date received: 2031-05-09
Filing deadline: 2031-06-30
Schedule review: damage category is a covered benefit
Documents: all required documents received
Amount claimed: $18,400
Maximum payable under Reg. 7.3: $15,000
Settlement proposed: none ($0)
Precedent awards for this category: $6,000 to $14,000

Output:
{"claim_number": "HV-2031-00872", "item_type": "claim", "filed_on_time": "yes", "coverage": "covered", "documentation": "complete", "settlement_in_precedent_range": "not_applicable", "recommendation": "accept", "basis": "meets_requirements", "recommended_amount": 15000}

(Claim: smaller of 18400 and 15000 is 15000. The precedent range is not used.)

### EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
Ridgeline Compensation Office - Compromise Settlement Review
| Case No. | RC-77-3150 |
| Request type | Compromise settlement |
| Filed | 2030-11-30 |
| Must be filed by | 2030-11-30 |
| Coverage | within the covered schedule |
| Documents | all required documents received |
| Demand | $22,000 |
| Cap | $20,000 |
| Proposed settlement | $4,200 |
| Precedent decisions | awards ranged from $6,000 to $14,000 |

Output:
{"claim_number": "RC-77-3150", "item_type": "compromise_settlement", "filed_on_time": "yes", "coverage": "covered", "documentation": "complete", "settlement_in_precedent_range": "no", "recommendation": "reject", "basis": "outside_precedent_range", "recommended_amount": 0}

(Filed on the deadline day is on time. 4200 is below the low of 6000, so range is no.)

### EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
Claim No.: WB-2029-1204. Request type: Claim. Received 2029-09-15; deadline 2029-08-31. Coverage: excluded. Documents: required documents missing. Claimed $9,800, cap $12,000. Settlement: none ($0).

Output:
{"claim_number": "WB-2029-1204", "item_type": "claim", "filed_on_time": "no", "coverage": "excluded", "documentation": "incomplete", "settlement_in_precedent_range": "not_applicable", "recommendation": "reject", "basis": "untimely", "recommended_amount": 0}

(Three tests failed; basis is the FIRST one, untimely.)
