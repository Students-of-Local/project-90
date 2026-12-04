---
name: s0678
description: Turn a reading-assignment memo plus a catalog export of candidate sources into a decision and an alphabetical bibliography position for every source, as one JSON object.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

Input: an instructor memo (topic, earliest year, page limit) and a list of candidate sources.
Task: decide for EVERY source whether it goes in the bibliography, then number the included ones alphabetically by author.

## Output Format

Reply with ONE JSON object. No ``` fences. No extra words.

{"entries": [{"title": "<title>", "decision": "<value>", "position": <integer>}], "included_count": <integer>}

- `entries` has one object per source, in the SAME ORDER as the input list. Never drop, merge or reorder rows.
- `title`: copy the title character for character, with its original capital letters and punctuation.
- `decision` is exactly one of: include, duplicate, wrong_topic, not_specialized, too_old, too_long.
- `position`: a whole number. 0 for every row that is not `include`. 1, 2, 3 ... for `include` rows (Step 3).
- `included_count`: how many rows have decision `include`.

## Steps

1. Read the memo. Write down three things:
   - TOPIC: the subject of the reading.
   - EARLIEST YEAR: the oldest allowed publication year ("published 2016 or later" means 2016).
   - MAX PAGES: the longest allowed length ("no more than 40 pages" means 40).
2. Take each source row, top to bottom. Ignore row numbers, call numbers, ISBNs, shelf status, notes.
   Find its title, author, year, type, subject, pages. Give it the FIRST decision below that fits:
   1. `duplicate`: an EARLIER row has the same title and the same author (ignore capital letters). The first copy is not a duplicate; judge it normally.
   2. `wrong_topic`: the row's subject is not the memo TOPIC (table below).
   3. `not_specialized`: the type is a magazine or a website (any wording like trade magazine, web page).
      Journal article, monograph (scholarly book) and government report (agency report) are specialized.
   4. `too_old`: year is LESS than EARLIEST YEAR. A year equal to it is fine.
   5. `too_long`: pages is MORE than MAX PAGES. Pages equal to MAX PAGES is fine.
   6. `include`: none of the above applied.
3. Number the `include` rows. Sort them by author A to Z:
   - Compare author names letter by letter, ignoring spaces, commas, periods, apostrophes and hyphens ("Harbor Textile Council" counts as harbortextilecouncil).
   - If two authors are equal, the earlier year goes first; if still equal, the earlier input row goes first.
   - The first in sorted order gets 1, the next 2, and so on. Each included row gets its own number.
4. Write the JSON. Check: same number of entries as source rows; positions of include rows are exactly 1..included_count; all other positions are 0.

## Topic wording (same topic = same line)

- nutrition science / nutrition
- textile science / textiles
- child development / early childhood
- family finance / household budgeting
- housing design / housing and interior design
- food safety / sanitation

A row is `wrong_topic` when its subject is on a different line than the memo topic.

## Layouts you will see

- A table with pipes `|`, a numbered list, or lines like `Author (Year). Title. Type, subject X, 30 pp.`
- Pages may be written `22`, `22 pp.` or `22 pages`. Years may be in parentheses.
- Extra columns (call number, status, ISBN) are noise. The memo may sit above or below the list.
- Author may be a group name; use it as written.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not skip excluded rows. Every source row gets an entry.
- Do not change the order of rows to match the alphabetical order. Only `position` shows alphabetical order.
- Do not give a position other than 0 to a row that is not `include`.
- Do not mark the first copy of a repeated source as duplicate.
- Do not use decisions out of the priority order (a wrong-topic old magazine is `wrong_topic`).
- Do not alter titles (no added or removed capitals, quotes or periods).

## Example 1

Input:
FCS 220 Textile Science - outside reading memo
Topic for this reading: Textile science. Use only sources published in 2016 or later. No single item may run longer than 40 pages.

Catalog export (Title | Author | Year | Type | Subject | Pages | Status)
1. Fiber Finishing and Wrinkle Resistance | Okafor, N. | 2019 | Journal article | Textile science | 22 | on shelf
2. Fashion Fabrics Now | Lindqvist, P. | 2021 | Magazine | Textiles | 8 | on shelf
3. Dye Uptake in Blended Fibers | Abara, T. | 2012 | Monograph | Textile science | 30 | on loan
4. Fiber Finishing and Wrinkle Resistance | Okafor, N. | 2019 | Journal article | Textile science | 22 | reserve copy
5. Child Sleep Habits | Moreno, R. | 2020 | Journal article | Child development | 15 | on shelf
6. Textile Recycling Standards | Harbor Textile Council | 2018 | Government report | Textile science | 64 | on shelf
7. Seam Strength Testing | Brandt, K. | 2017 | Monograph | Textile science | 38 | on shelf

Output:
{"entries": [{"title": "Fiber Finishing and Wrinkle Resistance", "decision": "include", "position": 2}, {"title": "Fashion Fabrics Now", "decision": "not_specialized", "position": 0}, {"title": "Dye Uptake in Blended Fibers", "decision": "too_old", "position": 0}, {"title": "Fiber Finishing and Wrinkle Resistance", "decision": "duplicate", "position": 0}, {"title": "Child Sleep Habits", "decision": "wrong_topic", "position": 0}, {"title": "Textile Recycling Standards", "decision": "too_long", "position": 0}, {"title": "Seam Strength Testing", "decision": "include", "position": 1}], "included_count": 2}

Why: included authors are Okafor and Brandt; brandt comes before okafor, so Seam Strength Testing is 1.

## Example 2

Input:
Week 4 reading: Food safety. Sources dated 2015 or later, 30 pages or fewer.
Candidate sources:
- Sato, Y. (2022). Kitchen Sanitation Audit Results. Agency report, subject sanitation, 12 pp.
- Delgado, M. (2015). Cold Chain Handling in Home Kitchens. Scholarly book, subject food safety, 30 pp.
- Pruitt, L. (2023). Quick Dinner Hacks. Web page, subject food safety, 3 pp.

Output:
{"entries": [{"title": "Kitchen Sanitation Audit Results", "decision": "include", "position": 2}, {"title": "Cold Chain Handling in Home Kitchens", "decision": "include", "position": 1}, {"title": "Quick Dinner Hacks", "decision": "not_specialized", "position": 0}], "included_count": 2}

Why: 2015 equals the earliest year and 30 equals the page limit, so Delgado stays in. delgado is before sato.
