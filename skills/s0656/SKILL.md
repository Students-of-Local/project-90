---
name: s0656
description: Build an outside-reading bibliography from a reading-assignment memo and a catalog export; decide include/exclude per source, number the kept ones alphabetically, output one JSON object.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

The input has two parts:
1. A memo from the instructor: course name, focus topic, earliest year, page limit per item.
2. A catalog export: one row per candidate source with id, author surname, title, year, format, subject, pages.

You decide every row, then number the kept rows in bibliography order.

## Output Format

Only one JSON object. No ``` fences. No extra words.

{"course": "<course name>", "entries": [{"id": "<id>", "decision": "<value>", "position": <integer>}], "included_count": <integer>, "total_pages": <integer>}

- `course`: copy the course name character for character, same capital letters.
- `entries`: ONE object per catalog row, in the SAME order as the input. Copy each `id` exactly.
- `position` and the two counts are plain integers (no quotes).

## Steps

1. Read the memo. Write down: focus topic, earliest year, page limit.
2. For each row, in input order, test the rules below IN THIS ORDER. The first rule that fails gives the decision. If none fails, the decision is `include`.
   1. `off_topic`: the row's subject is NOT the memo's focus topic.
   2. `too_old`: year is smaller than the earliest year. (Year equal to it is fine.)
   3. `not_specialized`: format is textbook or website. (Journal article, monograph, conference paper are specialized.)
   4. `too_long`: pages is bigger than the page limit. (Pages equal to the limit is fine.)
   5. `duplicate`: an EARLIER row with decision `include` has the same title (ignore capital letters). The earlier row stays `include`; the later row is `duplicate`.
   6. otherwise `include`.
3. Take only the `include` rows. Sort them by author surname A to Z (ignore capitals). If surnames tie, earlier year first; if still tied, by id.
4. Give the sorted rows position 1, 2, 3, ... Every row that is not `include` gets position 0.
5. `included_count` = number of `include` rows.
6. `total_pages` = add the pages of the `include` rows only.
7. Write the JSON. Check: same number of entries as rows, same order as the input.

Subject and format words in the input may be phrased differently. Map them:
- subject: theory, research methods (methodology), case study (case studies), history (historical), policy.
- format: journal article, monograph (scholarly book), conference paper (proceedings), textbook (course text), website (web page).

## Traps (Do Not Do These)

- Do not reorder entries by surname. Only `position` shows bibliography order.
- Do not skip a rule order: a row that is both too old and a website is `too_old`.
- Do not drop excluded rows from `entries`.
- Do not change an id or the course name.
- Do not add comments, notes or citation text.
- Do not put quotes around numbers.

## Example

Input:
Memo: Course Urban Transit Planning 410. Outside reading focus: policy. Use sources from 2010 or later, at most 40 pages each.
Catalog export:
R1 | Okafor | Fare Policy and Ridership | 2015 | journal article | policy | 28 pp
R2 | Lindqvist | Transit Governance Today | 2008 | monograph | policy | 35 pp
R3 | Brandt | Intro to Urban Planning | 2018 | textbook | policy | 30 pp
R4 | Mwangi | Bus Lane Case Notes | 2019 | conference paper | case study | 12 pp
R5 | Abbott | Subsidy Design Review | 2012 | monograph | policy | 55 pp
R6 | Okafor | fare policy and ridership | 2015 | journal article | policy | 28 pp
R7 | Chen | Congestion Pricing Rules | 2021 | conference paper | policy | 14 pp
R8 | Abbott | Funding Formulas | 2016 | journal article | policy | 22 pp

Work:
- R1 policy, 2015, article, 28 pages: include.
- R2 2008 is before 2010: too_old.
- R3 textbook: not_specialized.
- R4 subject case study is not policy: off_topic.
- R5 55 is more than 40: too_long.
- R6 same title as R1 (R1 is include): duplicate.
- R7 include. R8 include.
- Included: Okafor R1, Chen R7, Abbott R8. Sorted: Abbott R8 = 1, Chen R7 = 2, Okafor R1 = 3.
- total_pages = 28 + 14 + 22 = 64.

Output:
{"course": "Urban Transit Planning 410", "entries": [{"id": "R1", "decision": "include", "position": 3}, {"id": "R2", "decision": "too_old", "position": 0}, {"id": "R3", "decision": "not_specialized", "position": 0}, {"id": "R4", "decision": "off_topic", "position": 0}, {"id": "R5", "decision": "too_long", "position": 0}, {"id": "R6", "decision": "duplicate", "position": 0}, {"id": "R7", "decision": "include", "position": 2}, {"id": "R8", "decision": "include", "position": 1}], "included_count": 3, "total_pages": 64}

## If the checker prints FIX lines

Read each FIX line, change only what it names, and print the whole JSON again.
