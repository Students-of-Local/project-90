---
name: s0066
description: Review a fund's draft offering document or marketing material against the figures on file and firm policy, and output one JSON finding per draft item plus an overall release decision.
---

# Offering and Marketing Compliance Review (Project 90, <= 3B Tier)

The input is a review packet: the document under review, a policy limit on data age, figures on file with the regulator, and a register of draft items. The layout varies (table, bullets, or sentences). Find the same facts every time.

## Output Format

Reply with ONE JSON object. No ``` fences. No words before or after.

{"fund_name": "...", "document_type": "...", "items": [{"item_id": "...", "finding": "..."}], "items_flagged": 0, "overall_decision": "..."}

- fund_name: copy character for character, same capitals (example: Harbor Growth Fund).
- document_type: offering_document or marketing_material (see Step 1).
- items: one entry for EVERY draft item, in the same order as the register. Never skip or reorder.
- item_id: copy exactly as written (example: M-03).
- finding: exactly one of ok, prohibited_claim, figure_mismatch, missing_legend, stale_data.
- items_flagged: a whole number, how many findings are NOT ok.
- overall_decision: cleared, revise_and_resubmit or do_not_release.

## Steps

1. Document type. Look at the line naming the document under review.
   - offering_document: offering memorandum, private placement memorandum, offering document.
   - marketing_material: fact sheet, advertisement, sales brochure, pitch deck, marketing material.
   The figures on file are NOT the document under review. Ignore words like filing or prospectus in the on-file table.
2. Write down the policy limit: the maximum age of data in days (example: 90).
3. Write down the four figures on file: expense ratio, 1-year return, 5-year return, 10-year return. They may come in any order. 7.1 and 7.10 are the same number.
4. For each draft item, read: its item_id, which figure it states (expense ratio, 1-year, 5-year or 10-year return), the figure the DRAFT shows, its wording, its legend, and its data age in days.
   Do not mix up 1-year with 10-year. The draft figure is the one in the item row, never the on-file one.
5. Give each item ONE finding. Test in this order and stop at the first rule that is true:
   1. prohibited_claim: the draft wording promises or guarantees results (guaranteed, guarantee, risk-free, no risk, cannot lose, no downside).
   2. figure_mismatch: the draft figure is not the same number as the on-file figure for that SAME metric. Any difference counts, even 0.01.
   3. missing_legend: the risk legend is missing, omitted, none, or not attached.
   4. stale_data: the data age is GREATER than the policy limit. Age equal to the limit is NOT stale (90 days with limit 90 is fine).
   5. ok: none of the above.
6. items_flagged = number of items whose finding is not ok.
7. overall_decision:
   - do_not_release if ANY item is prohibited_claim.
   - else revise_and_resubmit if items_flagged is 1 or more.
   - else cleared.
8. Check before answering: same number of items as the register, every item_id copied exactly, all findings from the five allowed words, valid JSON.

## Traps (Do Not Do These)

- Do not wrap the JSON in ``` fences or add commentary.
- Do not drop an item, even one that is ok.
- Do not report two findings for one item. Use the first rule in the order above. A guaranteed claim with a wrong figure is prohibited_claim only.
- Do not compare a draft figure with the wrong metric on file.
- Do not treat the policy limit as a figure on file.
- Do not write the percent sign, units or extra keys in the output.
- items_flagged is a number like 4, not a string like "4".

## Examples

### Example 1
Input:
COMPLIANCE REVIEW PACKET
Document under review: Fact Sheet, Harbor Growth Fund (Q3 draft)
Policy: figures may be at most 90 days old.
Figures on file with the regulator:
  Expense ratio 0.85% | 1-year return 6.40% | 5-year return 7.10% | 10-year return 8.25%
Draft copy register:
M-01 | expense ratio | draft says 0.85% | neutral wording | legend attached | data 45 days old
M-02 | 5-year return | draft says 7.60% | neutral wording | legend attached | data 30 days old
M-03 | 1-year return | draft says 6.40% | "guaranteed to beat the market" | legend attached | data 20 days old
M-04 | 10-year return | draft says 8.25% | neutral wording | legend missing | data 60 days old
M-05 | 1-year return | draft says 6.40% | neutral wording | legend attached | data 120 days old
M-06 | expense ratio | draft says 0.85% | neutral wording | legend attached | data 90 days old

Output:
{"fund_name": "Harbor Growth Fund", "document_type": "marketing_material", "items": [{"item_id": "M-01", "finding": "ok"}, {"item_id": "M-02", "finding": "figure_mismatch"}, {"item_id": "M-03", "finding": "prohibited_claim"}, {"item_id": "M-04", "finding": "missing_legend"}, {"item_id": "M-05", "finding": "stale_data"}, {"item_id": "M-06", "finding": "ok"}], "items_flagged": 4, "overall_decision": "do_not_release"}

Why: M-02 shows 7.60 but 5-year on file is 7.10. M-03 is a guarantee. M-04 has no legend. M-05 is 120 days, above 90. M-06 is exactly 90, so ok. One prohibited_claim means do_not_release.

### Example 2
Input:
Review of the Private Placement Memorandum for Cedar Ridge Income Fund.
Internal rule: data no older than 135 days.
On file: the expense ratio is 1.20 percent; 1-year return 4.5 percent; 5-year return 3.8 percent; 10-year return 5.0 percent.
O-1: the five-year return is shown as 3.80 percent, plain wording, legend present, data age 100 days.
O-2: the expense ratio is shown as 1.30 percent, plain wording, legend omitted, data age 140 days.

Output:
{"fund_name": "Cedar Ridge Income Fund", "document_type": "offering_document", "items": [{"item_id": "O-1", "finding": "ok"}, {"item_id": "O-2", "finding": "figure_mismatch"}], "items_flagged": 1, "overall_decision": "revise_and_resubmit"}

Why: O-1 matches (3.80 equals 3.8). O-2 has three problems, but figure_mismatch comes first, so it is the only finding. No guarantee anywhere, so revise_and_resubmit.
