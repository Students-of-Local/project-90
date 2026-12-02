---
name: s0865
description: Write a short care report, update a research information record, or perform a clerical total from a laboratory animal facility log.
---

# Veterinary Assistant Report and Clerical Task (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no other text:

{"facility": "<string>", "record_type": "<care_report|research_update|clerical_total>", "animal_count": <integer>, "total_entries": <integer>, "completion_status": "<complete|incomplete>", "sign_off_date": "<YYYY-MM-DD>"}

## Steps

1. Copy the facility name exactly, keeping its original capitalization. Example: `Harbor Research Vivarium`.
2. Identify the record type from the request: care report, research record update, or clerical total.
3. Copy animal_count exactly as stated.
4. total_entries is entries recorded plus entries missing. Remove thousands separators and keep every digit.
5. completion_status is `complete` only when entries missing is zero. Otherwise it is `incomplete`.
6. Copy the sign-off date as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys or prose.
- Do not treat missing entries as zero when they are stated.
- Keep every digit when removing commas: `1,240` becomes `1240`.

## Examples

### Example 1
Input: Facility Harbor Research Vivarium. Care report. 48 animals housed. 132 entries recorded, 6 missing. Signed off 2026-03-14.
Output: {"facility": "Harbor Research Vivarium", "record_type": "care_report", "animal_count": 48, "total_entries": 138, "completion_status": "incomplete", "sign_off_date": "2026-03-14"}

### Example 2
Input: Facility Cedar Animal Unit. Clerical total. 12 animals. 1,020 entries recorded, 0 missing. Signed off 2026-01-09.
Output: {"facility": "Cedar Animal Unit", "record_type": "clerical_total", "animal_count": 12, "total_entries": 1020, "completion_status": "complete", "sign_off_date": "2026-01-09"}
