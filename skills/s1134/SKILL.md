---
name: s1134
description: Report review state, revision count, and latest feedback from a desktop publishing job log as one JSON object.
---

# Monitor Work-in-Progress Feedback (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"job_name": "...", "review_state": "...", "revision_count": 0, "latest_instruction": "...", "latest_date": "YYYY-MM-DD"}

No markdown fences. No extra prose.

## Steps

1. Find the job name on the ticket. Copy it exactly, with its original capitalization. Do not include the job number prefix.
2. Find the status. Set review_state by these rules:
   - "approved" if the log says approved, sign-off received, or cleared for print.
   - "revisions_requested" if the log says revisions requested, changes requested, or returned for edits, and no later approval appears.
   - "awaiting_review" if the log says sent for review, awaiting review, or pending review, and no later revision or approval appears.
   Use the latest status entry in the log. A later entry overrides an earlier one.
3. Count revision_count: count each log entry that records a revision request. Do not count sends for review or approvals.
4. Find the most recent feedback instruction. Copy its text exactly, without the leading date.
5. Find the date of the most recent log entry. Write it as YYYY-MM-DD.
6. Write the JSON object. Use integers for revision_count. Keep every string exactly as written in the log.

## Traps (Do Not Do These)

- Do not change the capitalization of the job name or client.
- Do not turn a status word into a different status. "Approved" is approved, not awaiting_review.
- Do not count an approval as a revision request.
- Do not wrap the output in ``` fences.

## Examples

### Example 1
Input:
Job 4471: Spring Catalog Layout
Client: Harbor Supply Co
2026-03-02 sent for review
2026-03-06 revisions requested: Tighten the margins on page 3.
2026-03-10 revisions requested: Enlarge the product callouts on page 7.
2026-03-14 revisions requested: Enlarge the product callouts on page 7.
Output:
{"job_name": "Spring Catalog Layout", "review_state": "revisions_requested", "revision_count": 3, "latest_instruction": "Enlarge the product callouts on page 7.", "latest_date": "2026-03-14"}

### Example 2
Input:
Job 5102: Annual Report Cover
Client: Quillon Partners
2026-01-08 sent for review
2026-01-12 approved
Output:
{"job_name": "Annual Report Cover", "review_state": "approved", "revision_count": 0, "latest_instruction": "", "latest_date": "2026-01-12"}
