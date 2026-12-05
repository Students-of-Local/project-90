---
name: s0635
description: Compile a reading-assignment bibliography of specialized earth, atmospheric, marine or space science materials from a raw library export, as one JSON object.
---

# Reading-Assignment Bibliography (Project 90, <= 3B Tier)

Input: an instructor request (course, two unit subjects, earliest year, page limit for required readings) and a library export of candidate sources. Output: ONE JSON object. No ``` fences, no other text.

## Output Format

{"entries":[{"author":"...","title":"...","year":2016,"decision":"...","unit":"...","position":1}],"included_count":3,"required_pages":28}

- One entry per source, in the SAME ORDER as the export. Never drop or reorder a source.
- author and title: copy character for character (keep capitals, initials, periods). Example author: `Okafor, L. M.`
- year, position, included_count, required_pages: plain whole numbers, no quotes.

## Steps

1. From the request, note: unit 1 subject (the first topic named), unit 2 subject (the second), the earliest year, the page limit.
2. For each source, in export order, give a decision. Use the FIRST rule that fits:
   1. `exclude_duplicate`: its title, ignoring capitals and punctuation, equals the title of any EARLIER source in the export.
   2. `exclude_not_specialized`: the kind is a news article / magazine feature, a web page / blog post, or an introductory/general textbook. (Specialized kinds are: journal article, monograph/scholarly book, technical/agency report, dataset/data release.)
   3. `exclude_off_topic`: its subject is neither unit 1 subject nor unit 2 subject.
   4. `exclude_too_old`: year is LESS than the earliest year. (A source from exactly the earliest year is fine.)
   5. `exclude_unavailable`: access says "not held" or "out of print". ("open access", "free full text", "library license" and "subscription via library" are all fine.)
   6. `include_required`: none of the above AND the kind is journal article or technical/agency report AND pages <= the page limit. (Exactly the limit still counts as within it.)
   7. `include_supplementary`: none of rules 1-5 AND not rule 6 (a monograph, a dataset, or too many pages).
3. unit: for an included source, `unit_1` if its subject is the unit 1 subject, else `unit_2`. Every excluded source gets `"none"`.
4. position: excluded sources get 0. Included sources are numbered 1, 2, 3 ... in this order: all unit_1 sources first, then unit_2; inside one unit sort by author A to Z (compare surnames letter by letter, ignoring capitals); same author: older year first; still tied: earlier in the export first.
5. included_count = how many sources are included (required + supplementary).
6. required_pages = add the page counts of the `include_required` sources only. Keep every digit (`1,250` is 1250).
7. Re-check: positions of included sources are exactly 1..included_count with no repeats; excluded entries have unit none and position 0.

## Traps (Do Not Do These)

- Do not drop excluded sources; they stay in the list with an exclude decision.
- A duplicate is excluded even if it is a different kind of source; the FIRST listing of a title is judged by rules 2-7 on its own.
- "Required" depends on kind AND pages. A monograph is never required.
- Do not change the author or title text, and do not add years or quotes to it.
- Do not wrap the output in ``` fences.

## Example

Input:
```
Request from Dr. Imani Brandt, GEOS 340 Climate and Ocean Systems.
Outside reading packet 3. Unit A: atmospheric science. Unit B: physical oceanography.
Use materials published 2010 or later. Required readings: 40 pages or fewer.

Library export (8 records)
1. Okafor, L. M. (2016). Jet Stream Variability Under Warming. Journal of Climate Dynamics. Journal article, 28 pp. Subject: atmospheric science. Open access.
2. Lindqvist, P. (2012). Deep Water Formation in the Nordic Seas. Marine Press. Scholarly book, 312 pp. Subject: physical oceanography. Library license.
3. Brandvold, S. (2018). Jet stream variability under warming. Climate Digest. Magazine feature, 4 pp. Subject: atmospheric science. Open access.
4. Teague, R. (2008). Mixed Layer Heat Budgets. Ocean Agency. Technical report, 55 pp. Subject: physical oceanography. Open access.
5. Haddad, N. (2019). Storm Tracks Explained. Weather Notebook. Blog post, 3 pp. Subject: atmospheric science. Open access.
6. Mwangi, T. (2020). Monsoon Onset Records. Basin Data Center. Data release, 6 pp. Subject: hydrology. Open access.
7. Vance, K. (2014). Tropical Cyclone Intensity Trends. National Weather Agency. Agency report, 44 pp. Subject: atmospheric science. Open access.
8. Ibarra, C. (2015). Eddy Heat Transport in the Southern Ocean. Journal of Ocean Fluids. Journal article, 22 pp. Subject: physical oceanography. Not held.
```

Reasoning: 1 journal, 28<=40 -> include_required, unit_1. 2 book -> include_supplementary, unit_2. 3 same title as 1 -> exclude_duplicate. 4 year 2008<2010 -> exclude_too_old. 5 blog -> exclude_not_specialized. 6 hydrology is neither unit -> exclude_off_topic. 7 report but 44>40 -> include_supplementary, unit_1. 8 not held -> exclude_unavailable. Unit_1 A-Z: Okafor 1, Vance 2. Unit_2: Lindqvist 3. required_pages = 28.

Output:
{"entries":[
{"author":"Okafor, L. M.","title":"Jet Stream Variability Under Warming","year":2016,"decision":"include_required","unit":"unit_1","position":1},
{"author":"Lindqvist, P.","title":"Deep Water Formation in the Nordic Seas","year":2012,"decision":"include_supplementary","unit":"unit_2","position":3},
{"author":"Brandvold, S.","title":"Jet stream variability under warming","year":2018,"decision":"exclude_duplicate","unit":"none","position":0},
{"author":"Teague, R.","title":"Mixed Layer Heat Budgets","year":2008,"decision":"exclude_too_old","unit":"none","position":0},
{"author":"Haddad, N.","title":"Storm Tracks Explained","year":2019,"decision":"exclude_not_specialized","unit":"none","position":0},
{"author":"Mwangi, T.","title":"Monsoon Onset Records","year":2020,"decision":"exclude_off_topic","unit":"none","position":0},
{"author":"Vance, K.","title":"Tropical Cyclone Intensity Trends","year":2014,"decision":"include_supplementary","unit":"unit_1","position":2},
{"author":"Ibarra, C.","title":"Eddy Heat Transport in the Southern Ocean","year":2015,"decision":"exclude_unavailable","unit":"none","position":0}
],"included_count":3,"required_pages":28}
