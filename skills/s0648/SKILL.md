---
name: s0648
description: Screen a catalog of candidate readings against a reading-list request and compile the alphabetical bibliography as one JSON object.
---

# Compile Outside-Reading Bibliography (Project 90, <= 3B Tier)

You get a reading-list request (topic, earliest year, page limit) and a catalog of candidate sources.
You decide for EVERY source whether it goes in the bibliography, rank the ones that do, and total their pages.

## Output Format

One JSON object. No ``` fences, no extra words before or after.

{"items":[{"item":1,"author_surname":"Okafor","decision":"include","rank":1}],"included_count":1,"total_pages":38}

- `items` has one entry for every catalog source, in catalog order. Never drop an excluded source.
- `item` = position in the catalog, counting 1, 2, 3 ... (ignore any other numbering printed).
- `author_surname` = first author's surname copied character for character, same capitalization (`van Dijk`, `de Vries`, `Mbeki-Rao`).
- `decision` is exactly one of: include, not_scholarly, wrong_topic, too_old, too_long, duplicate.
- `rank` = place in the alphabetical bibliography for included sources, 0 for every excluded source.

## Steps

1. Read the request. Write down three values:
   - TOPIC: the subfield the assignment is about (comparative politics, international relations, political theory, American politics, public policy).
   - MIN_YEAR: the earliest acceptable year ("2005 or later" means 2005).
   - MAX_PAGES: the longest acceptable length ("no more than 60 pages" means 60).
2. Go through the catalog from the top. For each source write down six things:
   title, first author's surname, year (4 digits), kind, subfield, pages (the number before "pages" or "pp.").
   - Surname: "Okafor, Ngozi" gives Okafor. "Ngozi Okafor" gives Okafor. "de Vries, Anna" gives de Vries. With several authors use only the first.
   - Kind: journal article / peer-reviewed article = scholarly. Book / monograph = scholarly. Book chapter / chapter in edited volume = scholarly. Newspaper article / news article / op-ed = NOT scholarly. Blog post / blog entry = NOT scholarly.
   - Fields can be in any order and labels can differ (Length, Pages, pp., Pub. year, in brackets). Find each value by what it is.
3. Decide each source with the FIRST rule below that fits. Stop at the first match.
   1. kind is news article or blog post -> `not_scholarly`
   2. subfield is not TOPIC -> `wrong_topic`
   3. year is smaller than MIN_YEAR -> `too_old` (year equal to MIN_YEAR is fine, so it is NOT too_old)
   4. pages is bigger than MAX_PAGES -> `too_long` (pages equal to MAX_PAGES is fine, so it is NOT too_long)
   5. same title (ignore capitalization) as an EARLIER source that you already marked `include` -> `duplicate`
   6. otherwise -> `include`
   Duplicate only looks back at earlier included sources. The first copy stays `include`, later copies are `duplicate`.
4. Rank the included sources A to Z by surname, ignoring capitalization. Compare letter by letter ("abara" before "okafor" before "van dijk"). Same surname: earlier year first; same year too: smaller item number first. First in order gets rank 1, next 2, and so on. Excluded sources get rank 0.
5. `included_count` = how many sources are `include`.
6. `total_pages` = add the pages of the included sources only. If none are included, both totals are 0.
7. Write the JSON object. Check: entries = number of catalog sources; ranks of included sources are 1..included_count with no repeat.

## Traps (Do Not Do These)

- Do not wrap the answer in ``` fences or add explanations.
- Do not remove excluded sources from `items`. Do not reorder `items` (catalog order, not alphabetical).
- Do not change surname spelling or case: `van Dijk` stays `van Dijk`.
- Do not give an excluded source a rank other than 0.
- Do not use a later rule when an earlier rule already matched (a blog post on the wrong topic is `not_scholarly`).
- Do not count pages of excluded sources in `total_pages`.
- Do not use the given names or the title for the alphabetical order; use the surname.

## Example

Input:
READING LIST REQUEST - Week 7: International Relations
Please include only works published in 2005 or later, no more than 60 pages.

1. Okafor, Ngozi. "Sanctions and Compliance" (2019). Journal article. Subfield: international relations. 38 pages.
2. Lindqvist, Erik. "Alliances Before the Cold War" (2001). Monograph. Subfield: international relations. 240 pages.
3. Brandt, Lena. "Why Summits Matter" (2021). Blog post. Subfield: international relations. 3 pages.
4. Mbeki-Rao, Tendai. "Aid and Leverage" (2016). Book chapter. Subfield: international relations. 85 pages.
5. Abara, Chidi. "Coalition Cabinets" (2010). Book chapter. Subfield: comparative politics. 30 pages.
6. Okafor, Ngozi. "Sanctions and Compliance" (2019). Journal article. Subfield: international relations. 38 pages.
7. van Dijk, Pieter. "Trade Blocs in Practice" (2005). Scholarly book. Subfield: international relations. 60 pages.

Work: TOPIC international relations, MIN_YEAR 2005, MAX_PAGES 60.
1 include. 2 too_old (2001 < 2005). 3 not_scholarly. 4 too_long (85 > 60). 5 wrong_topic. 6 duplicate (title already included at 1). 7 include (2005 and 60 are at the limits).
Included: Okafor, van Dijk. Alphabetical: okafor = 1, van dijk = 2. Pages 38 + 60 = 98.

Output:
{"items":[{"item":1,"author_surname":"Okafor","decision":"include","rank":1},{"item":2,"author_surname":"Lindqvist","decision":"too_old","rank":0},{"item":3,"author_surname":"Brandt","decision":"not_scholarly","rank":0},{"item":4,"author_surname":"Mbeki-Rao","decision":"too_long","rank":0},{"item":5,"author_surname":"Abara","decision":"wrong_topic","rank":0},{"item":6,"author_surname":"Okafor","decision":"duplicate","rank":0},{"item":7,"author_surname":"van Dijk","decision":"include","rank":2}],"included_count":2,"total_pages":98}
