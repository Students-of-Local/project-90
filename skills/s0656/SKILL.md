---
name: s0656
description: Turn a catalog worksheet of candidate sources into a screened, alphabetized outside-reading bibliography as strict JSON.
---

# Outside Reading Bibliography (Project 90, <= 3B Tier)

Input: a course worksheet or library catalog export. It states the course code, the earliest acceptable publication year, the maximum number of readings, and a list of candidate sources. Each source has an author, title, year, format, level and availability.
Output: ONE JSON object. No markdown fences. No extra words.

## Output Format

{"course": "<course code>", "entries": [{"author": "<author>", "title": "<title>", "decision": "<decision>", "position": <integer>}]}

- Give one entry for EVERY candidate source, in the SAME order as the input. Never drop or reorder.
- author, title and course: copy character for character, with the original capitalization and punctuation (for example `Okafor, N.` and `SOC 410`).
- position is a whole number (not a string).

## Steps

1. Read the course code, the earliest year (min_year) and the maximum readings (max_entries).
2. For each source, in input order, pick the FIRST rule that matches:
   1. level is introductory (cues: introductory, beginner, general overview) -> `exclude_level`
   2. format is website -> `exclude_format`
   3. year is smaller than min_year -> `exclude_year` (a year equal to min_year is fine)
   4. availability is not held (cues: not held, not owned, no copy) -> `exclude_unavailable`
   5. otherwise the source is ELIGIBLE (decide in step 3).
   Level "specialized" cues: specialized, advanced, research-level.
   Format book, journal article and report are all fine. Available online counts as available.
3. List the ELIGIBLE sources and sort them A to Z by the author text (ignore capital letters). If two authors are the same, the older year goes first; if still tied, the one earlier in the input goes first.
   - The first max_entries of that sorted list get decision `include` and position 1, 2, 3 in sorted order.
   - Every later eligible source gets `exclude_limit` and position 0.
4. Every `exclude_...` entry has position 0.
5. Write the JSON. Check: one entry per source, input order, positions of included entries are 1..k with no gaps, and k is not more than max_entries.

## Decision values (exact meaning)

- include: eligible and inside the limit.
- exclude_level: introductory material (not specialized).
- exclude_format: the source is a website.
- exclude_year: published before min_year.
- exclude_unavailable: the library does not hold it.
- exclude_limit: passed every screen but ranked after the max_entries cut. This differs from the others: nothing is wrong with the source itself.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not sort the entries; only the position numbers show the alphabetical order.
- Do not change the spelling of titles or authors, and do not shorten them.
- Do not give an excluded source a position other than 0.
- Do not apply the limit before the screens: only eligible sources compete for the limit.

## Example

Input:
Course SOC 410 - outside reading list. Use sources published 2012 or later. Maximum 2 readings.
1. Okafor, N. | Housing Debt in Mid-Sized Cities | 2019 | book | specialized | in library
2. Baptiste, R. | Eviction Courts and Tenants | 2016 | journal article | specialized | in library
3. Lindqvist, A. | Sociology Basics | 2021 | book | introductory | in library
4. Haddad, S. | Rent Stress Panel Study | 2009 | report | advanced | in library
5. Mensah, T. | Neighborhood Wealth Gaps | 2018 | journal article | research-level | in library
6. Cole, J. | Rental Blog Roundup | 2022 | website | specialized | available online
7. Ibarra, P. | Tenant Union Records | 2015 | report | specialized | not held

Reasoning: 1, 2 and 5 are eligible. Sorted: Baptiste, Mensah, Okafor. Limit 2, so Okafor is cut.

Output:
{"course": "SOC 410", "entries": [{"author": "Okafor, N.", "title": "Housing Debt in Mid-Sized Cities", "decision": "exclude_limit", "position": 0}, {"author": "Baptiste, R.", "title": "Eviction Courts and Tenants", "decision": "include", "position": 1}, {"author": "Lindqvist, A.", "title": "Sociology Basics", "decision": "exclude_level", "position": 0}, {"author": "Haddad, S.", "title": "Rent Stress Panel Study", "decision": "exclude_year", "position": 0}, {"author": "Mensah, T.", "title": "Neighborhood Wealth Gaps", "decision": "include", "position": 2}, {"author": "Cole, J.", "title": "Rental Blog Roundup", "decision": "exclude_format", "position": 0}, {"author": "Ibarra, P.", "title": "Tenant Union Records", "decision": "exclude_unavailable", "position": 0}]}
