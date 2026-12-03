---
name: s0678
description: Compile an outside-reading bibliography from a catalog packet by screening each source and ranking the kept ones alphabetically, output as strict JSON.
---

# Outside Reading Bibliography (Project 90, <= 3B Tier)

Input: an assignment memo (topic, earliest year, page limit) plus a list of candidate sources from a library catalog or publisher list. Output: one JSON object that screens every source and ranks the kept ones into a bibliography.

## Output Format

Output ONLY this JSON object. No ``` fences, no extra words.

{"entries": [{"author": "<copied>", "title": "<copied>", "decision": "<value>", "rank": <integer>}], "included_count": <integer>}

- `entries` has ONE object per source, in the SAME ORDER as the input. Never drop, merge or reorder.
- `author` and `title`: copy character for character, with the original capitalization, punctuation and spelling (for example `Harbor Valley Extension Service`, `Brandt, K.`). Do not shorten or fix them.
- `rank` and `included_count` are plain integers (no quotes).

## Decision values (exact rules)

Apply the rules in this order and stop at the first one that is true:

1. `skip_wrong_topic`: the source's subject is not the assignment topic.
2. `skip_course_textbook`: the source's type is a course textbook (the required class text is not outside reading).
3. `skip_too_old`: the source's year is LESS than the earliest year. A year equal to the earliest year is kept.
4. `skip_too_long`: the source's pages are MORE than the page limit. Pages equal to the limit are kept.
5. `include`: none of the above is true.

The type words are journal article, monograph (a book), agency report and course textbook. Only the course textbook type is skipped for its type.

## Steps

1. Read the memo. Write down: topic T, earliest year Y, page limit P.
2. Go through the sources top to bottom. For each, find author, title, year, type, subject, pages.
3. Pick the decision with the ordered rules above.
4. Rank: take only the `include` sources. Sort them by author A to Z (ignore capitals). If two authors are the same, the older year goes first, then title A to Z. Number them 1, 2, 3 ... Every skipped source gets rank 0.
5. `included_count` = how many sources are `include`.
6. Write the JSON. Check: the entry count equals the source count; ranks of included sources are 1..k with no repeats; skipped sources have rank 0.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not change the order of entries; only `rank` shows the bibliography order.
- Do not skip a source that is off-topic; it still gets an entry with `skip_wrong_topic`.
- Do not use a later rule when an earlier one already applies (an old textbook on the wrong topic is `skip_wrong_topic`).
- Do not rank by year or title unless authors are the same.
- Do not put `rank` or `included_count` in quotes.

## Example

Input:
FCS 214 Outside Reading Packet - catalog export
Assignment topic: nutrition. Use sources published 2012 or later. Max 40 pages per reading.
1) Okafor, N. | Whole Grains and Satiety | 2018 | Journal article | nutrition | 22 pp
2) Brandt, L. | Dyeing with Plant Fibers | 2016 | Monograph | textiles | 120 pp
3) Lindqvist, A. | Foundations of Nutrition | 2019 | Course textbook | nutrition | 480 pp
4) Adeyemi, R. | School Meal Trends | 2009 | Agency report | nutrition | 30 pp
5) Harbor Valley Extension Service | Feeding Toddlers | 2021 | Agency report | nutrition | 64 pp
6) Brandt, K. | Plant Proteins in Diets | 2020 | Monograph | nutrition | 38 pp

Thinking: T = nutrition, Y = 2012, P = 40.
1 include. 2 wrong topic. 3 textbook. 4 2009 < 2012 too old. 5 64 > 40 too long. 6 include.
Included: Okafor, N. and Brandt, K. Sorted A to Z: Brandt, K. = 1, Okafor, N. = 2.

Output:
{"entries": [{"author": "Okafor, N.", "title": "Whole Grains and Satiety", "decision": "include", "rank": 2}, {"author": "Brandt, L.", "title": "Dyeing with Plant Fibers", "decision": "skip_wrong_topic", "rank": 0}, {"author": "Lindqvist, A.", "title": "Foundations of Nutrition", "decision": "skip_course_textbook", "rank": 0}, {"author": "Adeyemi, R.", "title": "School Meal Trends", "decision": "skip_too_old", "rank": 0}, {"author": "Harbor Valley Extension Service", "title": "Feeding Toddlers", "decision": "skip_too_long", "rank": 0}, {"author": "Brandt, K.", "title": "Plant Proteins in Diets", "decision": "include", "rank": 1}], "included_count": 2}
