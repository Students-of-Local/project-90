---
name: s0635
description: Build an outside-reading bibliography for an earth, atmospheric, marine or space science course from a messy list of library records, as one JSON object.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

You get course notes (focus subject, earliest year, weekly page limit, semester weeks) and a list of candidate records (author, title, year, pages, type, subject). Decide each record, sort the kept ones, assign reading weeks.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"items":[{"author":"...","title":"...","decision":"...","rank":0,"week":0}],"included_count":0,"weeks_needed":0,"semester_fit":"fits"}

- `items`: one object per candidate record, in the SAME ORDER as the input. Never drop, add or reorder records.
- `author`: first author's family name (the part before the first comma, no initials). Copy character for character, same capitalization (`Van Der Berg`).
- `title`: copy exactly as written, same capitalization, no quotes, no final period.
- `decision`: one of `include`, `skip_not_specialized`, `skip_off_topic`, `skip_too_old`, `skip_duplicate`.
- `rank` and `week`: whole numbers. Skipped records get `0` and `0`.

## Steps

1. Read the course notes: focus subject, earliest year (`min_year`), weekly page limit, semester weeks.
2. For each record, in input order, find: year, pages, material type, subject. Map the type words:
   - journal article / peer-reviewed = journal_article (specialized)
   - monograph / scholarly book = monograph (specialized)
   - technical report / agency report = technical_report (specialized)
   - textbook / course text = textbook (NOT specialized)
   - magazine article / popular article = popular_article (NOT specialized)
   - web page / website = web_page (NOT specialized)
3. Give each record a `decision`. Test in THIS order and stop at the first rule that fits:
   1. type is not specialized -> `skip_not_specialized`
   2. subject differs from the course focus -> `skip_off_topic`
   3. year is smaller than `min_year` -> `skip_too_old` (year equal to `min_year` is fine)
   4. an EARLIER record with decision `include` has the same author and the same title when capitals are ignored -> `skip_duplicate`
   5. otherwise -> `include`
4. Collect the `include` records. Sort them: author in lowercase A to Z; same author: smaller year first; still tied: title in lowercase A to Z. Give them `rank` 1, 2, 3 ... in that sorted order.
5. Assign `week` walking the sorted list (rank 1 first). Keep a week number (start 1) and a running page total (start 0).
   - If total is more than 0 AND total + pages is MORE than the weekly limit: week number goes up by 1, total becomes 0.
   - Give the record the current week number, then add its pages to the total.
   - A total exactly equal to the limit still fits. A record longer than the limit gets a week of its own.
6. `included_count` = number of `include` records. `weeks_needed` = highest `week` given (0 if none included).
7. `semester_fit` = `fits` if `weeks_needed` is less than or equal to the semester weeks, else `too_long`.
8. Check: ranks of included records are 1..N with no gap; weeks never go down as rank goes up; every skipped record has rank 0 and week 0.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not sort `items`; sort only to decide `rank` and `week`.
- Do not change capitalization of authors or titles, even a lowercase title like `coastal upwelling dynamics`.
- A textbook on the right subject is still `skip_not_specialized` (rule 1 first).
- A duplicate of a SKIPPED record is not `skip_duplicate`; it gets its own rule result.
- Do not give skipped records a rank or week.
- Do not invent fields.

## Example

Input:
Course: Physical Oceanography 340. Focus: oceanography. Use works from 2005 or later. Weekly outside reading: at most 120 pages. Semester: 14 weeks.
Candidates:
1. Okafor, N. (2012). Coastal Upwelling Dynamics. Journal article, oceanography, 38 pp.
2. Lindqvist, E. (2001). Deep Water Formation. Monograph, oceanography, 210 pp.
3. Brandt, K. (2019). Introduction to the Oceans. Textbook, oceanography, 400 pp.
4. Delgado, M. (2016). Storm Track Shifts. Technical report, meteorology, 60 pp.
5. Van Der Berg, H. (2008). Sea Ice Thickness Trends. Technical report, oceanography, 95 pp.
6. Okafor, N. (2013). coastal upwelling dynamics. Journal article, oceanography, 38 pp.

Work:
- 1 include. 2 old (2001 < 2005). 3 textbook. 4 meteorology is not oceanography. 5 include. 6 same author and title as record 1 (which is included) -> duplicate.
- Sorted: okafor (rank 1), van der berg (rank 2).
- Weeks: Okafor 38 pages -> week 1, total 38. Van Der Berg: 38 + 95 = 133 > 120 -> week 2.
- weeks_needed 2, 2 <= 14 -> fits.

Output:
{"items":[{"author":"Okafor","title":"Coastal Upwelling Dynamics","decision":"include","rank":1,"week":1},{"author":"Lindqvist","title":"Deep Water Formation","decision":"skip_too_old","rank":0,"week":0},{"author":"Brandt","title":"Introduction to the Oceans","decision":"skip_not_specialized","rank":0,"week":0},{"author":"Delgado","title":"Storm Track Shifts","decision":"skip_off_topic","rank":0,"week":0},{"author":"Van Der Berg","title":"Sea Ice Thickness Trends","decision":"include","rank":2,"week":2},{"author":"Okafor","title":"coastal upwelling dynamics","decision":"skip_duplicate","rank":0,"week":0}],"included_count":2,"weeks_needed":2,"semester_fit":"fits"}
