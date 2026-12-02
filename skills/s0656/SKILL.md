---
name: s0656
description: Compile a bibliography of specialized outside-reading materials from a catalog export, as one JSON object with include/exclude decisions and alphabetical positions.
---

# Bibliography for Outside Reading (Project 90, <= 3B Tier)

Input: a course note (topic, earliest year) plus a catalog export listing candidate records.
Output: ONE JSON object. No markdown fences, no extra words.

## Output Format

{"entries":[{"record_id":"R-1","decision":"include","position":1},{"record_id":"R-2","decision":"exclude","position":0}]}

- One entry per catalog record, SAME ORDER as the catalog.
- record_id: copied exactly from the catalog.
- decision: only "include" or "exclude".
- position: whole number. 0 for excluded records. 1,2,3... for included ones.

## Steps

1. Find the course topic and the earliest year ("published in YEAR or later").
2. For each record, in catalog order, include it ONLY if ALL four are true:
   a. subject equals the course topic;
   b. year is the earliest year or later (equal year counts);
   c. format is a journal article (peer-reviewed), a monograph, or a conference paper / proceedings;
   d. status is available (not withdrawn / discontinued).
   Otherwise exclude. Textbooks, newspaper/news articles and blogs are always excluded.
3. List the included records and sort them by author surname A to Z (ignore capitals).
   Same surname: older year first. Still tied: smaller record id first.
4. Number the sorted list 1,2,3... Give those numbers as position. Excluded records get 0.
5. Write the entries in the ORIGINAL catalog order (not sorted order).
6. If a FIX: line comes back, correct exactly what it says and answer again.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not sort the entries array; only the position numbers follow alphabetical order.
- Do not skip records; every catalog record gets an entry.
- Do not give excluded records a position other than 0.
- Year equal to the earliest year is allowed.
- Do not exclude by title or topic guess; use the subject field.

## Example 1

Input:
Course note: outside reading for the labor economics seminar. Only items published in 2012 or later; specialized scholarly sources only (no course textbook, no news).
Catalog export:
R-101 | Alvarez | Wage Floors and Hiring | 2015 | labor economics | journal article | available
R-102 | Brandt | Principles of Labor Markets | 2018 | labor economics | textbook | available
R-103 | Chen | Union Density Trends | 2009 | labor economics | monograph | available
R-104 | Okafor | Gig Work and Pay | 2020 | labor economics | conference paper | available
R-105 | Dumont | Medieval Guilds | 2016 | medieval history | monograph | available
R-106 | Abbott | Remote Work Wages | 2021 | labor economics | journal article | withdrawn
R-107 | Alvarez | Minimum Pay Revisited | 2013 | labor economics | monograph | available

Reasoning: R-101 ok. R-102 textbook, no. R-103 year 2009, no. R-104 ok. R-105 wrong subject. R-106 withdrawn. R-107 ok.
Sorted: Alvarez 2013 (R-107)=1, Alvarez 2015 (R-101)=2, Okafor (R-104)=3.

Output:
{"entries":[{"record_id":"R-101","decision":"include","position":2},{"record_id":"R-102","decision":"exclude","position":0},{"record_id":"R-103","decision":"exclude","position":0},{"record_id":"R-104","decision":"include","position":3},{"record_id":"R-105","decision":"exclude","position":0},{"record_id":"R-106","decision":"exclude","position":0},{"record_id":"R-107","decision":"include","position":1}]}
