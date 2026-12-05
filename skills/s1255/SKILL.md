---
name: s1255
description: Turn a batch of general office work items into a structured record of the required action and outcome.
---

# General Office Duties (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"items": [{"item_id": "...", "action": "...", "subject": "...", "date": "YYYY-MM-DD", "count": 0, "result": "completed"}]}

## Steps

1. Read each work item in input order. Do not drop or reorder items.
2. `item_id`: copy the reference exactly as written.
3. `action`: pick the one enum value whose cue appears in the item. Cues: transcribe ("transcribe", "dictation"); type ("type", "typing"); proofread ("proofread", "proofing"); distribute ("distribute", "distribution"); file ("file", "filing"); schedule ("schedule", "appointment").
4. `subject`: copy the subject exactly, with original capitalization and any suffix such as `Notice` or `Order`.
5. `date`: copy the date as written, already in YYYY-MM-DD form.
6. `count`: copy the stated number of copies, pages or recipients as an integer.
7. `result`: set `completed` for transcribe, type, proofread, distribute, file. Set `pending` for schedule, because an appointment is not yet held.

## Traps

- Do not wrap output in ``` fences.
- Copy strings with their original capitalization, such as `Harbor Supply Co Order`.
- Keep every item, even if two items look alike.

## Examples

Input item: OF-204 | file | Harbor Supply Co Order | 2026-03-02 | 3 copies
Output item: {"item_id": "OF-204", "action": "file", "subject": "Harbor Supply Co Order", "date": "2026-03-02", "count": 3, "result": "completed"}

Input item: OF-205 | schedule | Ridge Hearing | 2026-03-05 | 1 recipient
Output item: {"item_id": "OF-205", "action": "schedule", "subject": "Ridge Hearing", "date": "2026-03-05", "count": 1, "result": "pending"}
