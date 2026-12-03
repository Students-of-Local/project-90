---
name: s0648
description: Turn a course memo plus a library catalog export into a screened, sorted outside-reading bibliography as one JSON object.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

Input: a memo (course code, unit topic, earliest year, page cap) and a catalog export of candidate sources.
Task: decide for every record whether it goes in the bibliography, file it in a section, and number the kept ones in alphabetical order.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"course_code": "POLS 340", "unit_topic": "federalism", "items": [{"title": "...", "decision": "include", "section": "books", "position": 1}], "included_count": 1, "total_pages": 288}

Key order: course_code, unit_topic, items, included_count, total_pages.
Item key order: title, decision, section, position.

## Steps

1. Read the memo. Write down: course code, unit topic, earliest year (min year), page cap.
   - course_code: copy character for character, same capitals (for example `POLS 340`).
   - unit_topic is one of: federalism, electoral_systems, civil_society, international_security. Use underscores, lowercase.
2. Make ONE item per catalog record, in the SAME order as the catalog. Never skip, merge, or reorder records.
   - title: copy exactly as printed, same capitals and punctuation, without surrounding quotation marks.
3. Give each record a decision. Test the rules IN THIS ORDER; the first rule that fits wins:
   1. `off_topic`: the record's subject is not the unit topic.
   2. `too_old`: year is LESS than min year. A year equal to min year is fine.
   3. `wrong_type`: type is textbook, newspaper/news article, or blog post.
   4. `not_refereed`: type is journal article AND it says refereed: no. (Books and reports ignore the refereed flag.)
   5. `too_long`: pages is MORE than the page cap. Pages equal to the cap is fine.
   6. `duplicate`: an EARLIER record that was decided `include` has the same title (ignore capitals) and the same author surname.
   7. `include`: none of the above.
4. Section (only for `include`; otherwise `none`):
   - monograph / scholarly book -> `books`
   - journal article -> `articles`
   - working paper / government (agency) report -> `reports`
5. Position: take only the `include` records. Sort them by author surname A to Z (ignore capitals); if the surname ties, smaller year first; if still tied, title A to Z. Number them 1, 2, 3, ... Every record that is not `include` gets position 0.
6. included_count = how many records are `include`.
7. total_pages = sum of pages of the `include` records. Pages is a plain integer: `1,200 pp` becomes 1200 (keep every digit).
8. Check: item count equals record count; positions of included items are 1..included_count with no repeats; every excluded item has section `none` and position 0.

## Decision values (exact meaning)

- include: kept in the bibliography.
- off_topic: subject differs from unit topic.
- too_old: year < min year (equal is NOT too old).
- wrong_type: textbook, news article or blog post.
- not_refereed: journal article with refereed: no.
- too_long: pages > page cap (equal is NOT too long).
- duplicate: repeats an earlier kept record (same title ignoring capitals, same surname).

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not drop excluded records; they stay in the list with position 0.
- Do not change the capitals of a title or course code.
- Do not mark a record `duplicate` if the first copy was itself excluded.
- Do not apply the refereed rule to books, working papers or reports.
- A record that fails two rules gets the EARLIER rule in the list (an off-topic textbook is `off_topic`).
- Do not number by catalog order; number by surname.

## Example

Input:
MEMO: POLS 340 Comparative Politics, Unit 4 outside reading
Topic for this unit: federalism. Use items published in 2005 or later. No item longer than 400 pages.
Catalog export:
1. Okafor | Dividing Power: Federal Bargains in Africa | 2012 | monograph | 288 pp | subject: federalism | refereed: no
2. Lindqvist | Fiscal Federalism Revisited | 2019 | journal article | 34 pp | subject: federalism | refereed: yes
3. Brandt | Voting Rules and Party Systems | 2015 | journal article | 28 pp | subject: electoral systems | refereed: yes
4. Okafor | Dividing Power: Federal Bargains in Africa | 2012 | scholarly book | 288 pp | subject: federalism | refereed: no
5. Hale | Governing Together | 1998 | monograph | 310 pp | subject: federalism | refereed: no
6. Tran | Federal Politics Today | 2021 | textbook | 520 pp | subject: federalism | refereed: no
7. Mireles | State Capacity and Transfers | 2020 | working paper | 41 pp | subject: federalism | refereed: no

Reasoning: 1 include (books). 2 include (articles). 3 off_topic. 4 duplicate of 1. 5 too_old (1998 < 2005). 6 wrong_type (textbook is checked before pages). 7 include (reports).
Kept, sorted by surname: Lindqvist=1, Mireles=2, Okafor=3. Pages 288+34+41=363.

Output:
{"course_code": "POLS 340", "unit_topic": "federalism", "items": [{"title": "Dividing Power: Federal Bargains in Africa", "decision": "include", "section": "books", "position": 3}, {"title": "Fiscal Federalism Revisited", "decision": "include", "section": "articles", "position": 1}, {"title": "Voting Rules and Party Systems", "decision": "off_topic", "section": "none", "position": 0}, {"title": "Dividing Power: Federal Bargains in Africa", "decision": "duplicate", "section": "none", "position": 0}, {"title": "Governing Together", "decision": "too_old", "section": "none", "position": 0}, {"title": "Federal Politics Today", "decision": "wrong_type", "section": "none", "position": 0}, {"title": "State Capacity and Transfers", "decision": "include", "section": "reports", "position": 2}], "included_count": 3, "total_pages": 363}
