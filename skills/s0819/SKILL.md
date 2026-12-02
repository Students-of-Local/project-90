---
name: s0819
description: Maintain a dental hygiene patient recall register: compute each patient's next recall date and the recall action, then count patients to contact.
---

# Maintain Patient Recall System (Project 90, <= 3B Tier)

Input: a recall register with a report date and one row per patient (chart number, name, last visit date, recall interval in months, status).
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"patients": [
{"chart_no": "10442", "next_due": "2025-06-14", "action": "send_reminder"},
{"chart_no": "20817", "next_due": "2025-04-30", "action": "call_patient"}
], "contact_count": 2}

- One entry per register row, same order as the register.
- chart_no: copy character for character (keep letters, dashes, capitals, leading zeros).
- next_due: YYYY-MM-DD.
- contact_count: whole number.

## Steps (do them in order for every row)

1. Write down the report date.
2. next_due = last visit date + interval months (see ADD MONTHS). Do this for EVERY row, whatever its status.
3. Pick the action by STATUS first:
   - status opted_out (declined recall, opted out) or transferred (transferred out, moved away): action = remove_from_recall
   - status appointment_booked (appointment booked, next visit scheduled): action = no_action
   - status active (active recall, no appointment on file, needs recall): go to step 4
4. For active rows: delta = report date minus next_due, in days (see DAY NUMBER). Negative means the due date is still ahead.
   - delta less than -30 (due more than 30 days after the report date): not_yet_due
   - delta from -30 up to 0 (due today or within the next 30 days): send_reminder
   - delta from 1 up to 90 (overdue 1 to 90 days): call_patient
   - delta more than 90: final_notice
   (Here send_reminder includes due today; call_patient means overdue, not just due.)
5. contact_count = number of rows whose action is send_reminder, call_patient or final_notice. Rows with remove_from_recall, no_action or not_yet_due are not counted.
6. Write the JSON.

## ADD MONTHS

month number M, year Y, day D, interval N.
- New month = M + N. If it is more than 12, subtract 12 and add 1 to the year (repeat if needed).
- Keep the day D. If that month is shorter, use its last day.
- Days in month: Jan 31, Feb 28 (29 in 2024, 2028, 2032), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31.
- Examples: 2025-01-31 + 3 months = 2025-04-30. 2024-02-29 + 12 = 2025-02-28. 2025-11-15 + 6 = 2026-05-15.
- Write month and day with two digits (2025-06-04).

## DAY NUMBER (to get delta)

Days before the month (normal year): Jan 0, Feb 31, Mar 59, Apr 90, May 120, Jun 151, Jul 181, Aug 212, Sep 243, Oct 273, Nov 304, Dec 334. In a leap year add 1 from March on.
- Day number = that value + day of month.
- If the two dates are in different years, add 365 (366 if the earlier year is a leap year) for each year the later date is ahead.
- delta = day number of report date minus day number of next_due.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not decide the action from the date alone; status opted_out, transferred and appointment_booked win.
- Do not skip next_due for removed or booked patients.
- Do not output patient names; output chart_no only.
- Do not change chart_no ("C-3381" stays "C-3381").
- Do not count not_yet_due, no_action or remove_from_recall in contact_count.

## Example

Input:
Harbor Dental Care - Hygiene Recall Register
Report date: 2025-06-10
Chart 10442 | Marta Reyes | last visit 2024-12-14 | recall 6 mo | active recall
Chart 20817 | Tom Okafor | last visit 2025-01-31 | recall 3 mo | needs recall
Chart 30555 | Lena Park | last visit 2024-02-29 | recall 12 mo | no appointment on file
Chart 40120 | Priya Nair | last visit 2025-03-03 | recall 6 mo | appointment booked
Chart 50233 | Sam Du Bois | last visit 2023-05-20 | recall 6 mo | declined recall
Chart 60718 | Ana Cruz | last visit 2025-05-02 | recall 4 mo | active recall

Work:
- 10442: due 2025-06-14; delta = -4 -> send_reminder
- 20817: due 2025-04-30; delta = 41 -> call_patient
- 30555: due 2025-02-28; delta = 102 -> final_notice
- 40120: due 2025-09-03; booked -> no_action
- 50233: due 2023-11-20; declined -> remove_from_recall
- 60718: due 2025-09-02; delta = -84 -> not_yet_due
- contact: 10442, 20817, 30555 = 3

Output:
{"patients": [
{"chart_no": "10442", "next_due": "2025-06-14", "action": "send_reminder"},
{"chart_no": "20817", "next_due": "2025-04-30", "action": "call_patient"},
{"chart_no": "30555", "next_due": "2025-02-28", "action": "final_notice"},
{"chart_no": "40120", "next_due": "2025-09-03", "action": "no_action"},
{"chart_no": "50233", "next_due": "2023-11-20", "action": "remove_from_recall"},
{"chart_no": "60718", "next_due": "2025-09-02", "action": "not_yet_due"}
], "contact_count": 3}
