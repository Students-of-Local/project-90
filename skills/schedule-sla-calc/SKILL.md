---
name: schedule-sla-calc
description: Read a contract renewal clause, SLA ticket, lease, subscription notice, or project notice and emit one bounded JSON scheduling card (anchor_date, operation, amount, holidays, count, label) that a deterministic script turns into the exact deadline date, for <=3B local models.
---

# Schedule and SLA Deadline Card (Project 90, <= 3B Tier)

Read the notice and output ONE raw JSON object with these EXACT 6 keys:
anchor_date, operation, amount, holidays, count, label

A deterministic script owns ALL calendar math: day offsets, business days, month-end clamping,
and repeated milestone dates. You NEVER compute, guess, or type a result date.

## Output Rules

- Output only one raw JSON object: opening brace, the 6 keys, closing brace.
- No markdown fences, no backticks, no comments, no prose before or after.
- amount and count are plain whole numbers with no quotes and no units.
- holidays is always a JSON list of ISO dates. Use [] when the notice lists no closures.

## Step 1: anchor_date

Copy the ONE calendar date the window is measured FROM, as ISO YYYY-MM-DD.
- "ends on March 31, 2027" or "Renewal Date: 2027-03-31" -> anchor_date 2027-03-31
- SLA and support tickets: the opened, created, or received date.
- "this notice is dated 2026-11-25" or "date of this notice" -> that dated date.
- Lease, billing, and subscription notices: the commencement, kickoff, billing, renewal, or
  term-end date that the clause measures from.
- Never use today's date. Never use the deadline you are looking for. Never use a holiday.
- Keep the year, month, and day exactly as printed. Do not shift anything.

## Step 2: operation

Pick exactly one value. The trigger words decide it, not the topic of the notice.

- add_days: within N days, in N days, N days after, N days from, N days later, cure period of N
  days, response period of N days, you have N days from.
- sub_days: N days before, N days prior to, N days ahead of, at least N days before, no later
  than N days before.
- add_business_days: the add wording above when it says business day, business days, working day, or working days (singular or plural, e.g. "within 1 business day").
- sub_business_days: the before wording above when it says business day, business days, working day, or working days (singular or plural, e.g. "1 business day before").
- add_months: month, months, monthly, quarterly, annual, "one (1) month later", "6 months from",
  "on the same day of the month".
- recurring_dates: every N days, every 2 weeks, a cadence of N days, plus a stated number of
  reports, payments, occurrences, or checkpoints.

The word every, each, or per is the recurring signal. A count such as "eight (8) reports",
"five (5) checkpoints", or "twelve (12) payments remain" is never the signal by itself and is
never the interval. From, after, and later always add. Before, prior to, and ahead of always
subtract. A cure or response period that runs from a date adds unless the text says before.

Business-day operations ignore weekends and every date in holidays. Counting always starts AFTER
the anchor date (or BEFORE it, when subtracting); the anchor date itself is never counted.

## Step 3: amount

Copy the N the notice gives. Use the digit form when both appear ("sixty (60)" -> 60).
- one week -> 7, two weeks -> 14, one month of days -> 30, quarterly -> 3 (months), annual -> 12.
- recurring_dates: amount is ONLY the interval after every, each, or per ("every 14 days" -> 14,
  "every 2 weeks" -> 14). Never the number of reports, payments, or checkpoints.
- A 30-day cadence stays 30. Do not turn "every 30 days" into 1 month, and do not turn
  "12 payments" into 12 months.
- add_months: amount is whole months ("one (1) month" -> 1, "6-month term" -> 6).
- Every other operation: the N in the phrase, whatever its unit.

## Step 4: holidays

ONLY for add_business_days and sub_business_days. Copy every office closure or holiday date the
notice lists, one ISO date per entry, including dates that land on a weekend. No ranges, no names.
- Use [] for add_days, sub_days, add_months, and recurring_dates.
- Use [] for business days when the notice names no closures.

## Step 5: count

- recurring_dates: the number of occurrences, milestones, payments, reports, or checkpoints the
  notice names, in digits ("eight (8)" -> 8, "five (5)" -> 5, "twelve (12)" -> 12).
  Occurrence 1 is anchor + amount; the last occurrence is anchor + amount times count.
- Every other operation: 0.

## Step 6: label

The short reference code printed in the notice, copied exactly with no words around it: SLA-4471, CTR-2027-014, A-2291, PRJ-ASTOR.

## Examples

Example 1 (SLA ticket): Ticket SLA-4471 opened 2026-12-24 15:10 UTC. P2 first response due within 3 business days.
Office closures: 2026-12-24, 2026-12-25, 2026-12-31, 2027-01-01.
Card: {"anchor_date": "2026-12-24", "operation": "add_business_days", "amount": 3, "holidays": ["2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01"], "count": 0, "label": "SLA-4471"}

Example 2 (renewal opt-out window): Contract CTR-2027-014 ends on March 31, 2027. Written notice to stop auto-renewal must be received at least 60 days before the term end date.
Card: {"anchor_date": "2027-03-31", "operation": "sub_days", "amount": 60, "holidays": [], "count": 0, "label": "CTR-2027-014"}

Example 3 (lease month-end): Amendment A-2291 commences on 2028-01-31. The first renewal term begins one (1) month later, on the same day of the month.
Card: {"anchor_date": "2028-01-31", "operation": "add_months", "amount": 1, "holidays": [], "count": 0, "label": "A-2291"}

Example 4 (milestone cadence and count): Project Marlow (PRJ-MARLOW) kickoff 2027-03-02. Progress reports every 14 days after kickoff; eight (8) reports booked.
Card: {"anchor_date": "2027-03-02", "operation": "recurring_dates", "amount": 14, "holidays": [], "count": 8, "label": "PRJ-MARLOW"}

Example 5 (30-day cadence with a payment count): Account ACCT-77120 renews on 2027-03-15. Payments are drafted every 30 days after the renewal date, and twelve (12) payments remain.
Card: {"anchor_date": "2027-03-15", "operation": "recurring_dates", "amount": 30, "holidays": [], "count": 12, "label": "ACCT-77120"}

Example 6 (cure period running from a dated notice): Legal notice for invoice INV-88421 is dated 2026-11-25. You have a cure period of 10 days from the date of this notice.
Card: {"anchor_date": "2026-11-25", "operation": "add_days", "amount": 10, "holidays": [], "count": 0, "label": "INV-88421"}

## Traps (Do Not Do These)

- Do not compute or include any result date. The card has no result key.
- Do not use a business-day operation when the notice says calendar days, and the reverse.
- Do not drop weekends or holidays yourself; the script does that from holidays.
- Do not use the SLA deadline, the due date, or today as anchor_date.
- Do not put a range like 2026-12-24 to 2026-12-26 in holidays; list each date.
- Do not add keys. Do not rename keys. Do not wrap values in sentences.
- Do not put a report, payment, or checkpoint count in amount; it belongs in count.
- Do not choose add_months just because a period sounds yearly; check for every or per first.
- Do not set count for a non-recurring operation, and do not leave count at 0 for recurring_dates.

## Resume

If a retry is requested, read the FIX lines and change ONLY the field each FIX names. Keep every
other key exactly as it was and resend the same single JSON object.
