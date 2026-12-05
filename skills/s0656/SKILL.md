---
name: s0656
description: Compile a bibliography of specialized outside-reading sources from a course memo and a catalog listing, as one JSON object.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

The input is a reading packet: a memo (course code, reading topic, earliest year) and a
catalog listing of candidate sources. Layout varies: table rows, numbered lines, labeled
fields (`Subject:`, `Subj.`, `Heading:`, `Format:`, `Type:`), any field order, extra notes.
You decide, for EVERY source, include or exclude, then number the included ones A to Z by author.

## Output Format

One JSON object only. No ``` fences, no text before or after.

{"course_code": "BIO 342", "included_count": 2, "entries": [{"title": "...", "author": "...", "decision": "include", "position": 1}]}

- `entries` has ONE object per source, in the SAME order as the input. Never drop or reorder.
- Keys of each entry, in this order: title, author, decision, position.
- `decision` is `include` or `exclude` (lowercase).
- `position` is a whole number. Excluded sources get 0.

## Steps

1. From the memo copy: course code (keep capitals and the space, e.g. `BIO 342`),
   the reading topic, and the earliest year (a number).
2. For each source in listed order, write down: title, author family name, year, subject, type.
   - Copy title and author character for character, same capitals, same punctuation.
   - Author: only the FIRST author's family name. `Okafor, N. and Lund, P.` gives `Okafor`.
     `N. Okafor` gives `Okafor`.
   - Year: the four digits (`c. 2014` gives 2014).
3. Decide `include` ONLY if ALL THREE are true. Otherwise `exclude`.
   - A. Subject is the same text as the reading topic (same words, same spelling, ignoring case).
     A similar but different heading (`Wetland Law` vs `Coastal Wetland Ecology`) is NOT a match.
   - B. Year is the earliest year OR LATER. Year equal to the earliest year passes.
   - C. Type is specialized. Specialized types are ONLY: monograph, journal article, technical report.
     Everything else is not specialized: textbook, magazine article, encyclopedia entry
     (also "course text", "trade magazine", "reference entry"). Here "specialized" means
     only these three types, however advanced a textbook sounds.
4. Set included_count = number of `include` entries.
5. Numbering: list the included sources' author names and sort A to Z, ignoring case.
   If two authors are the same, the older year goes first; if still tied, sort by title A to Z.
   Give them position 1, 2, 3 ... with no gaps and no repeats. Excluded sources get 0.
6. Write the JSON. Check: every input source has an entry; positions of included go 1..included_count.

## Traps (Do Not Do These)

- Do not leave excluded sources out of `entries`. They stay, with `exclude` and 0.
- Do not put entries in alphabetical order. Entries stay in input order; only `position` is alphabetical.
- Do not exclude a source whose year equals the earliest year.
- Do not include a textbook, magazine article or encyclopedia entry, even on the right topic.
- Do not include a source on a different subject, even if the type and year are fine.
- Do not use first names, initials or full names as `author`.
- Do not change a title's capitalization or add quotes to it.
- Do not write position as text (`"1"`); write the number 1.

## Example

Input:
Course: BIO 342 - Wetland Systems. Week 6 outside reading. Topic: Coastal Wetland Ecology.
Use sources published 2010 or later.
Catalog:
1. Okafor, N. - Marsh Carbon Budgets (2016). Subject: Coastal Wetland Ecology. Type: journal article
2. Lindqvist, A. - Introduction to Ecology (2019). Subject: Coastal Wetland Ecology. Type: textbook
3. Abara, T. - Tidal Creek Sediment Transport (2008). Subject: Coastal Wetland Ecology. Type: technical report
4. Brandt, K. - Mangrove Nursery Function (2012). Subject: Coastal Wetland Ecology. Type: monograph
5. Castillo, R. - Desert Dune Stabilization (2018). Subject: Arid Land Ecology. Type: monograph

Reasoning: 1 passes A,B,C include. 2 textbook exclude. 3 year 2008 < 2010 exclude.
4 include. 5 other subject exclude. Included authors A to Z: Brandt, Okafor.

Output:
{"course_code": "BIO 342", "included_count": 2, "entries": [{"title": "Marsh Carbon Budgets", "author": "Okafor", "decision": "include", "position": 2}, {"title": "Introduction to Ecology", "author": "Lindqvist", "decision": "exclude", "position": 0}, {"title": "Tidal Creek Sediment Transport", "author": "Abara", "decision": "exclude", "position": 0}, {"title": "Mangrove Nursery Function", "author": "Brandt", "decision": "include", "position": 1}, {"title": "Desert Dune Stabilization", "author": "Castillo", "decision": "exclude", "position": 0}]}

## Second example (table layout, tie on author)

Input:
HIS 218 | Reading topic: Maritime Trade Networks | Accept year >= 2000
| Title | Author | Yr | Subject | Format |
| Ports and Peddlers | Mercer, J. | 2000 | Maritime Trade Networks | Scholarly monograph |
| Sea Lanes Quarterly Notes | Mercer, J. | 2004 | Maritime Trade Networks | Trade magazine |
| Harbor Ledgers of the Delta | Alvarado, P. | 2011 | Maritime Trade Networks | Agency report |

Output:
{"course_code": "HIS 218", "included_count": 2, "entries": [{"title": "Ports and Peddlers", "author": "Mercer", "decision": "include", "position": 2}, {"title": "Sea Lanes Quarterly Notes", "author": "Mercer", "decision": "exclude", "position": 0}, {"title": "Harbor Ledgers of the Delta", "author": "Alvarado", "decision": "include", "position": 1}]}
