---
name: s0635
description: Compile a reading-list bibliography from an assignment memo and a messy catalog export; screen, classify, and order every candidate and output one JSON object.
---

# Compile a Bibliography for Outside Reading (Project 90, <= 3B Tier)

Input: a memo with 4 rules (topic, student level, earliest year, page limit) plus a catalog export of candidate readings.
Output: ONE JSON object. No ``` fences. No extra words.

## Output Format

{"entries":[
{"authors":"...","year":2016,"title":"...","venue":"...","decision":"include","reason":"none","section":"reviews_and_texts","order":2},
...one entry per catalog line, SAME order as the catalog...
],"included_count":3,"total_pages":83}

- authors, title, venue: copy character for character (keep capitals, initials, periods). No year in authors. No quotes or final period in title.
- year: a number (2016), not text.
- decision: include or exclude.
- reason: none, duplicate, off_topic, too_old, too_advanced, too_long, not_accessible.
- section: primary_literature, reviews_and_texts, agency_reports, none.

## Steps

1. From the memo write down: TOPIC, LEVEL CAP, EARLIEST YEAR, MAX PAGES.
2. Go through the catalog lines one by one. Do not skip, merge, or reorder any line. Repeated records still get their own entry.
3. For each line find: identifier (DOI or report number), type, subfield, level, pages (number only), access.
4. Pick the reason with this checklist. Stop at the FIRST rule that fits:
   1. duplicate: the identifier matches an EARLIER line's identifier, ignoring upper/lower case. (Even if that earlier line was excluded.)
   2. off_topic: the line's subfield is not the memo's TOPIC subfield. Subfields: atmospheric/meteorology = atmospheric_science; oceanography/marine = oceanography; geology/solid earth = solid_earth; planetary/space physics = planetary_science; climate = climate_science. Climate is NOT atmospheric.
   3. too_old: year is smaller than EARLIEST YEAR. (Year equal to it is fine.)
   4. too_advanced: item level is HIGHER than LEVEL CAP. Order: introductory < intermediate < advanced. Lower or equal is fine. 100-level/first-year = introductory; 200-level/300-level = intermediate; 400-level/graduate-level = advanced.
   5. too_long: pages is bigger than MAX PAGES. (Exactly equal is fine.)
   6. not_accessible: access is paywalled or out of print / not held. (open access and library license / campus subscription are fine.)
   7. none: no rule fits.
5. reason none means decision include. Any other reason means decision exclude.
6. section (included lines only; excluded lines get none):
   - journal article -> primary_literature
   - review article OR textbook chapter -> reviews_and_texts
   - agency/technical report -> agency_reports
7. order: excluded lines get 0. For included lines, sort them: section first (primary_literature, then reviews_and_texts, then agency_reports); inside a section by the text of the first author's surname (letters before the first comma, A to Z, ignore case); if tied, the smaller year first; if still tied, title A to Z. Number them 1, 2, 3, ... with no gaps.
8. included_count = number of included lines. total_pages = sum of pages of included lines.
9. Re-check: each included entry has reason none, a real section, order >= 1; each excluded entry has order 0 and section none.

## Traps (Do Not Do These)

- Do not sort the entries array. It stays in catalog order; only the order numbers show the bibliography order.
- Do not drop excluded lines. Every catalog line appears.
- Do not change names or titles (not `Hallberg K` for `Hallberg, K.`).
- Do not use a second reason; use the first one that fits.
- Do not mark "too_long" when pages equals the limit.

## Example

Input:
GEOS 3410 Physical Oceanography - Outside Reading, Week 6
Topic: oceanography. Students are 200-level majors. Use readings published 2010 or later. No single reading over 40 pages.
CATALOG EXPORT
1) Hallberg, K.; Osei, M. (2016). Eddy Heat Transport in the Southern Ocean. Deep Sea Review. ID 10.5555/dsr.2016.014. Review article | oceanography | intermediate | 32 pp | open access
2) Brandt, L. (2008). Thermohaline Circulation Basics. Marine Notes. ID 10.5555/mn.2008.003. Journal article | oceanography | introductory | 18 pp | campus subscription
3) Voss, T. (2019). Storm Track Variability. Atmospheric Letters. ID 10.5555/al.2019.221. Journal article | meteorology | intermediate | 15 pp | open access
4) Cheung, J. (2014). Mixed Layer Dynamics. Ocean Process Papers. ID 10.5555/opp.2014.090. Journal article | oceanography | intermediate | 27 pp | campus subscription
5) Hallberg, K.; Osei, M. (2016). Eddy Heat Transport in the Southern Ocean. Deep Sea Review. ID 10.5555/DSR.2016.014. Review article | oceanography | intermediate | 32 pp | open access
6) Adeyemi, R. (2021). Coastal Upwelling Observations. Pacific Marine Survey. ID PMS-TR-0457. Technical report | marine | introductory | 24 pp | open access
7) Lindqvist, P. (2018). Nonlinear Wave Closure Theory. Journal of Wave Physics. ID 10.5555/jwp.2018.310. Journal article | oceanography | graduate-level | 52 pp | paywalled

Why: 2 is too_old (2008 < 2010). 3 is off_topic (meteorology). 5 has the same ID as 1 -> duplicate. 7 is too_advanced (graduate-level > 200-level) before the page or access rules. Included: 4 (primary_literature, order 1), 1 (reviews_and_texts, order 2), 6 (agency_reports, order 3). Pages 27+32+24 = 83.

Output:
{"entries":[
{"authors":"Hallberg, K.; Osei, M.","year":2016,"title":"Eddy Heat Transport in the Southern Ocean","venue":"Deep Sea Review","decision":"include","reason":"none","section":"reviews_and_texts","order":2},
{"authors":"Brandt, L.","year":2008,"title":"Thermohaline Circulation Basics","venue":"Marine Notes","decision":"exclude","reason":"too_old","section":"none","order":0},
{"authors":"Voss, T.","year":2019,"title":"Storm Track Variability","venue":"Atmospheric Letters","decision":"exclude","reason":"off_topic","section":"none","order":0},
{"authors":"Cheung, J.","year":2014,"title":"Mixed Layer Dynamics","venue":"Ocean Process Papers","decision":"include","reason":"none","section":"primary_literature","order":1},
{"authors":"Hallberg, K.; Osei, M.","year":2016,"title":"Eddy Heat Transport in the Southern Ocean","venue":"Deep Sea Review","decision":"exclude","reason":"duplicate","section":"none","order":0},
{"authors":"Adeyemi, R.","year":2021,"title":"Coastal Upwelling Observations","venue":"Pacific Marine Survey","decision":"include","reason":"none","section":"agency_reports","order":3},
{"authors":"Lindqvist, P.","year":2018,"title":"Nonlinear Wave Closure Theory","venue":"Journal of Wave Physics","decision":"exclude","reason":"too_advanced","section":"none","order":0}
],"included_count":3,"total_pages":83}
