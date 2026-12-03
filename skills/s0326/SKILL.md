---
name: s0326
description: Extract counts from a clinical data management monitoring report; render.py computes on-time rate and SOP compliance.
---

# Clinical Data Management Productivity and Quality Monitoring

The student only copies facts. render.py does all arithmetic and the compliance comparison, and prints the final answer.

## Output Format

Return one JSON object, no fences, no prose, exactly these keys:

{"study": ..., "items_total": ..., "items_completed": ..., "items_on_time": ..., "on_time_target_pct": ..., "queries_open": ..., "quality_status": ..., "on_time_rate_pct": 0, "productivity_status": "non_compliant"}

## Steps

1. study: copy the study/protocol name from the header character for character, with original capitalization (e.g. `Harbor Trial HX-14`, `Northgate Protocol NG-45`). Do not include a trailing period.
2. items_total: the number after "Work items listed".
3. items_completed: the number after "Items with status completed".
4. items_on_time: the number after "Completed on or before due date". Do NOT divide anything.
5. on_time_target_pct: the SOP on-time completion target as a plain number (`95.0 percent` or `95.0%` becomes `95.0`).
6. queries_open: the number after "Data queries still open". Ignore the "maximum open queries allowed" line.
7. quality_status, from the quality line only:
   - `compliant` if it says "quality review passed" or "review: pass"
   - `non_compliant` if it says "quality review failed" or "review: fail"
8. on_time_rate_pct and productivity_status are placeholders: always write `0` and `"non_compliant"`. render.py replaces them with the computed values.

## Traps

- Remove thousands separators but keep every digit: `1,200` becomes `1200`.
- Use integers for counts and a number for the target; no quotes around numbers.
- Do not wrap output in ``` fences. Do not add other fields.
- If the reply is rejected, a `FIX:` line says what to change; fix and answer again.

## Example

Input: Study Harbor Trial HX-14. Work items listed: 40; Items with status completed: 36; Completed on or before due date: 30; SOP on-time completion target: 85.0%; Data queries still open: 7; SOP maximum open queries allowed: 10; Quality line: quality review passed.

Reply:
{"study": "Harbor Trial HX-14", "items_total": 40, "items_completed": 36, "items_on_time": 30, "on_time_target_pct": 85.0, "queries_open": 7, "quality_status": "compliant", "on_time_rate_pct": 0, "productivity_status": "non_compliant"}

render.py then prints on_time_rate_pct 83.3 (30/36) and productivity_status non_compliant (83.3 < 85.0).
