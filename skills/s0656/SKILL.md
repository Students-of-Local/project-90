---
name: s0656
description: Compile a bibliography of specialized outside-reading materials from an instructor's brief and a library export, returning one JSON object.
---

# Reading-List Bibliography (Project 90, <= 3B Tier)

Input: an instructor brief (unit title, minimum year, page budget, online rule, week/keyword table) plus a library export of candidate records. Output: ONE JSON object. No ``` fences, no prose before or after.

## Output Format

{"unit_title":"...","entries":[{"author":"...","title":"...","venue":"...","year":2018,"pages":22,"decision":"supplementary","week":1,"rank":1}],"included_count":0,"core_count":0,"total_pages":0}

`entries` has ONE entry per record, in the SAME order as the export. Never drop, merge or reorder records.

## Steps

1. Read the brief: unit title, min year, page budget, online-only yes/no, keyword table (week + keyword).
2. For each record, in export order, copy author, title, venue EXACTLY (same capitals, punctuation, initials). year and pages are plain integers.
3. Decide each record. Take the FIRST rule that fits:
   1. `exclude_duplicate`: another record has the same title (ignore capitals) and a later year; or the same year and appears earlier in the export. The newest copy stays; the older copy is the duplicate.
   2. `exclude_not_scholarly`: type is web page / blog post / website.
   3. `exclude_too_old`: year is smaller than min year (year equal to min year is fine).
   4. `exclude_unavailable`: access is "not held" / "no local copy"; OR access is "print only" and the brief says online only.
   5. `exclude_off_topic`: none of the record's subject headings equals a keyword in the brief table (ignore capitals; the whole heading must equal the keyword; a partial overlap does not count).
   6. Otherwise the record is a candidate. Go to step 4.
4. Page budget: keep a running total, starting at 0. Go through candidates in export order. If running total + pages is MORE than the budget, decision is `exclude_over_budget` (skip it, keep trying later ones). Equal to the budget is allowed. Otherwise add pages to the running total and keep it:
   - `core` if TWO OR MORE of its headings match keywords (count each different heading once);
   - `supplementary` if exactly one heading matches.
5. week: for kept records, the SMALLEST week among the keywords its headings match. Excluded records: week 0.
6. rank: sort the kept records by week, then by author (alphabetical, surname first), then year, then title. Number them 1, 2, 3 ... Excluded records: rank 0.
7. included_count = number of kept records. core_count = number of `core`. total_pages = sum of pages of kept records only.
8. Run the checker if available and fix every FIX: line.

## Traps (Do Not Do These)

- "exclude_over_budget" only applies to records that passed rules 1-5.
- Excluded records for duplicate, type, year, access or topic do NOT add pages to the running total.
- "supplementary" and "core" are both KEPT. Only they get week and rank.
- Do not change capitals: `Harbor Press` stays `Harbor Press`.
- Do not write citations as one long string; use the fields above.
- Keep the unit title exactly as in the brief.

## Example

Input:
Brief: Unit "Urban Heat and Public Health". Use sources from 2010 or later, at most 60 pages in total, print or online is fine. Week 1: heat island. Week 2: mortality; cooling policy.
Records:
1. Alvarez, M. T. | Mapping Heat Islands in Mid-Size Cities | Journal of Urban Climate | 2018 | 22 pp | journal article | full text online | Subjects: Heat island; Remote sensing
2. Brandt, K. | Heat Waves and Mortality: A Review | Harbor Press | 2015 | 30 pp | book chapter | print only | Subjects: Mortality; Heat island; Elderly
3. Cheng, L. | Cooling Policy Playbook | Metro Blog | 2021 | 8 pp | blog post | full text online | Subjects: Cooling policy
4. Alvarez, M. T. | Mapping Heat Islands in Mid-Size Cities | Journal of Urban Climate | 2016 | 20 pp | journal article | full text online | Subjects: Heat island
5. Dube, S. | Municipal Cooling Policy Outcomes | Civic Studies Quarterly | 2020 | 15 pp | journal article | full text online | Subjects: Cooling policy
6. Evans, R. | Tree Canopy Economics | Forestry Letters | 2019 | 12 pp | journal article | full text online | Subjects: Urban forestry

Work:
1 same title as 4 but newer, not older: not duplicate; 1 heading matches (Heat island): candidate, 22 pages, running 22, supplementary, week 1.
2 headings Mortality and Heat island both match: candidate, 22+30=52 is within 60, running 52, core, week 1 (smallest of 2 and 1).
3 blog post: exclude_not_scholarly.
4 same title as 1, year 2016 is older than 2018: exclude_duplicate.
5 candidate, 52+15=67 is over 60: exclude_over_budget.
6 no heading matches: exclude_off_topic.
Rank: both kept are week 1, so by author: Alvarez 1, Brandt 2. Totals: 2 kept, 1 core, 52 pages.

Output:
{"unit_title":"Urban Heat and Public Health","entries":[
{"author":"Alvarez, M. T.","title":"Mapping Heat Islands in Mid-Size Cities","venue":"Journal of Urban Climate","year":2018,"pages":22,"decision":"supplementary","week":1,"rank":1},
{"author":"Brandt, K.","title":"Heat Waves and Mortality: A Review","venue":"Harbor Press","year":2015,"pages":30,"decision":"core","week":1,"rank":2},
{"author":"Cheng, L.","title":"Cooling Policy Playbook","venue":"Metro Blog","year":2021,"pages":8,"decision":"exclude_not_scholarly","week":0,"rank":0},
{"author":"Alvarez, M. T.","title":"Mapping Heat Islands in Mid-Size Cities","venue":"Journal of Urban Climate","year":2016,"pages":20,"decision":"exclude_duplicate","week":0,"rank":0},
{"author":"Dube, S.","title":"Municipal Cooling Policy Outcomes","venue":"Civic Studies Quarterly","year":2020,"pages":15,"decision":"exclude_over_budget","week":0,"rank":0},
{"author":"Evans, R.","title":"Tree Canopy Economics","venue":"Forestry Letters","year":2019,"pages":12,"decision":"exclude_off_topic","week":0,"rank":0}
],"included_count":2,"core_count":1,"total_pages":52}
