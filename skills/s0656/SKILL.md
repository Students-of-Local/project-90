---
name: s0656
description: Screen a library-search export into an outside-reading bibliography: decide include/exclude for each source, mark required or recommended, and number kept sources alphabetically.
---

# Outside Reading Bibliography (Project 90, <= 3B Tier)

You get an instructor's request (course code, unit topic, earliest year) and a list of candidate sources.
Reply with ONE JSON object. No ``` fences. No extra words.

## Output Format

{"course": "<course code>", "entries": [
  {"title": "<title>", "decision": "<decision>", "assignment": "<assignment>", "position": <number>}
]}

- One entry per source, in the SAME order as the input list. Keep duplicate rows too.
- `course`: the course code only, copied exactly (letters, space, number), e.g. `EDU 540`. Not the course name.
- `title`: copied character for character, same capitalization, no quotes, no final period.

## Steps

For each source, in input order, find: surname, title, year, type, subject.
Then pick `decision` with the FIRST rule below that applies:

1. Type is a magazine article or blog post -> `exclude_type`.
2. Source subject is not the same as the unit topic -> `exclude_topic`.
3. Year is smaller than the earliest year -> `exclude_year`.
   (Equal year is fine: 2010 with earliest 2010 passes.)
4. Same surname + same title + same year as an EARLIER row that was `include` -> `exclude_duplicate`.
   (The first copy stays `include`; only later copies are duplicates.)
5. Otherwise -> `include`.

Then `assignment`:
- decision is not `include` -> `none`.
- `include` and type is journal article or book chapter -> `required`.
- `include` and type is book (a plain Book, NOT a Book chapter) or government report -> `recommended`.

Then `position` (the bibliography number):
- Not `include` -> 0.
- Take only the `include` sources. Sort them A to Z by surname (ignore capital letters;
  compare the surname as written, so `de la Cruz` sorts under d).
  Same surname: older year first. Still tied: title A to Z.
- Number the sorted list 1, 2, 3, ... Each included source gets its number.
  Numbers have no gaps and no repeats.

Write the entries in INPUT order (not sorted order); only `position` shows the sorted order.

## Traps (Do Not Do These)

- Do not reorder the entries. Input order only.
- Do not give excluded sources a position other than 0.
- Do not mark a duplicate's first copy as duplicate.
- Do not use any word outside these lists.
  decision: include, exclude_type, exclude_topic, exclude_year, exclude_duplicate.
  assignment: required, recommended, none.
- Position is a number (4), not text ("4").
- Do not add fields, notes, or reasons.

## Example

Input:
Course: EDU 540 Assessment in Higher Education
Unit 4 topic: assessment. Outside readings: scholarly only, published 2010 or later.
Search export:
1. Okafor, N. (2014). Rubrics That Work. Journal article. Subject: assessment.
2. Lindqvist, P. (2008). Grading Without Bias. Book. Subject: assessment.
3. Brightwell, A. (2019). Ten Quiz Tricks. Blog post. Subject: assessment.
4. Van Der Meer, K. (2016). Portfolio Review Methods. Book chapter. Subject: assessment.
5. Okafor, N. (2014). Rubrics That Work. Journal article. Subject: assessment.
6. Haddad, R. (2020). Flipped Lectures. Journal article. Subject: instructional technology.

Work:
1 include (first copy), journal article -> required.
2 year 2008 < 2010 -> exclude_year.
3 blog post -> exclude_type.
4 include, book chapter -> required.
5 same surname, title, year as row 1 -> exclude_duplicate.
6 subject differs -> exclude_topic.
Included sorted: Okafor (1), Van Der Meer (2).

Output:
{"course": "EDU 540", "entries": [
  {"title": "Rubrics That Work", "decision": "include", "assignment": "required", "position": 1},
  {"title": "Grading Without Bias", "decision": "exclude_year", "assignment": "none", "position": 0},
  {"title": "Ten Quiz Tricks", "decision": "exclude_type", "assignment": "none", "position": 0},
  {"title": "Portfolio Review Methods", "decision": "include", "assignment": "required", "position": 2},
  {"title": "Rubrics That Work", "decision": "exclude_duplicate", "assignment": "none", "position": 0},
  {"title": "Flipped Lectures", "decision": "exclude_topic", "assignment": "none", "position": 0}
]}

## Before answering

Count entries = count of sources. Check positions of included sources are 1..k with no gaps.
Run `python3 scripts/check.py runtime --case <case> --output <file>` if available and apply every FIX line.
