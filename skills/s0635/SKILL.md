---
name: s0635
description: Screen candidate catalog records for an earth/atmospheric/marine/space science outside reading assignment and output the ordered reading list as JSON.
---

# Reading-List Bibliography (Project 90, <= 3B Tier)

The input is an assignment brief plus a list of candidate records (a table, field blocks like `AU:`/`TI:`, or citation lines). Output ONE JSON object. No ``` fences, no extra words.

## Output Format

{"included_count": N, "entries": [
 {"author": "...", "title": "...", "year": 2015, "decision": "include", "reading_order": 2}
]}

- `entries` has ONE entry per candidate record, in the SAME order as the input. Never drop, merge or reorder records.
- Keys in each entry, in this order: author, title, year, decision, reading_order.
- `author` and `title`: copy character for character (capitals, commas, initials, hyphens, colons). Title without the quotation marks. Examples: `Harbor Weather Service`, `Okafor, N.`
- `year`: plain 4-digit number (no quotes).
- `decision` is one of exactly: include, exclude_topic, exclude_format, exclude_old, exclude_length.

## Step 1: read the brief (3 numbers/words)

- ASSIGNMENT TOPIC: which subject the reading covers.
- EARLIEST YEAR: oldest allowed year ("published 2008 or later", "no older than 2008"). Year equal to it is OK.
- MAX PAGES: longest allowed reading ("no more than 60 pages"). Pages equal to it is OK.

## Step 2: topic names (same words are used for the brief and the records)

- seismology = "seismology", "earthquake"
- oceanography = "oceanography", "ocean circulation"
- meteorology = "meteorology", "weather forecasting"
- glaciology = "glaciology", "ice sheets"
- planetary science = "planetary science", "planetary geology"

Two phrases in the same line are the same topic. A title word does NOT decide the topic: use the record's topic/subject field only.

## Step 3: format names

Allowed formats: journal article (peer-reviewed paper), book chapter (chapter in edited volume), textbook (course text), agency report (technical report).
NOT allowed: website (web page), conference abstract (meeting abstract).

## Step 4: decide each record (first rule that fails wins; check in this order)

1. Record topic is not the assignment topic -> `exclude_topic`
2. Format is website or conference abstract -> `exclude_format`
3. year < EARLIEST YEAR -> `exclude_old`
4. pages > MAX PAGES -> `exclude_length`
5. none failed -> `include`

Note: "exclude_format" is only for website / conference abstract. A textbook that is too long is `exclude_length`, not `exclude_format`.
Pages: use the page count number of the record ("38 pp." -> 38). Do not confuse it with the year or a volume number.

## Step 5: reading order

- Take only the `include` records. Sort by year, OLDEST first. Two with the same year: the one earlier in the input goes first.
- Number them 1, 2, 3 ... in that sorted order. Put that number in `reading_order`.
- Every excluded record gets `reading_order` 0.
- `included_count` = how many records are `include`.

## Traps (Do Not Do These)

- Do not output entries only for kept records; list every record.
- Do not put the entries in reading order; keep input order, the number goes in `reading_order`.
- Do not change the spelling or case of a title or author.
- Do not exclude a record for being exactly on the year or page limit.
- Do not give two included records the same number.
- Do not write years or numbers as strings.

## Example

Input:
READING LIST REQUEST - Earth Systems 340
Students read on ocean circulation. Use items published 2008 or later, no more than 60 pages each.
CATALOG EXPORT
AU: Okafor, N. | TI: Thermohaline Circulation in a Warming Atlantic | PY: 2015 | 38 pp. | SUBJ: oceanography | TYPE: journal article
AU: Lindqvist, P. | TI: Deep Currents of the Southern Ocean | PY: 2009 | 210 pp. | SUBJ: oceanography | TYPE: textbook
AU: Brandt Weather Service | TI: Storm Track Notes | PY: 2019 | 12 pp. | SUBJ: weather forecasting | TYPE: web page
AU: Tanaka, R. | TI: Tracer Studies of Gyre Transport | PY: 2003 | 25 pp. | SUBJ: oceanography | TYPE: journal article
AU: Valdez, M. | TI: Ocean Circulation Slides | PY: 2012 | 30 pp. | SUBJ: ocean circulation | TYPE: conference abstract
AU: Ruiz, A. | TI: Overturning Cells and Heat Budgets | PY: 2011 | 45 pp. | SUBJ: oceanography | TYPE: chapter in edited volume

Work: topic = oceanography, earliest 2008, max 60.
Okafor: topic ok, format ok, 2015>=2008, 38<=60 -> include.
Lindqvist: 210>60 -> exclude_length. Brandt: meteorology -> exclude_topic.
Tanaka: 2003<2008 -> exclude_old. Valdez: abstract -> exclude_format.
Ruiz: include. Included: Ruiz 2011 first (1), Okafor 2015 second (2).

Output:
{"included_count": 2, "entries": [
{"author": "Okafor, N.", "title": "Thermohaline Circulation in a Warming Atlantic", "year": 2015, "decision": "include", "reading_order": 2},
{"author": "Lindqvist, P.", "title": "Deep Currents of the Southern Ocean", "year": 2009, "decision": "exclude_length", "reading_order": 0},
{"author": "Brandt Weather Service", "title": "Storm Track Notes", "year": 2019, "decision": "exclude_topic", "reading_order": 0},
{"author": "Tanaka, R.", "title": "Tracer Studies of Gyre Transport", "year": 2003, "decision": "exclude_old", "reading_order": 0},
{"author": "Valdez, M.", "title": "Ocean Circulation Slides", "year": 2012, "decision": "exclude_format", "reading_order": 0},
{"author": "Ruiz, A.", "title": "Overturning Cells and Heat Budgets", "year": 2011, "decision": "include", "reading_order": 1}
]}

## Other layouts (same rules)

Citation line: `Okafor, N. (2015). Thermohaline Circulation in a Warming Atlantic. Journal article, 38 pp. [oceanography]` -> author Okafor, N.; year 2015; pages 38; type journal article; topic oceanography.
Table row: `| Okafor, N. | 2015 | Thermohaline ... | journal article | oceanography | 38 |` -> read the column headings to find which cell is year, pages, type, subject.

Before answering, check: one entry per record; input order kept; reading_order numbers of included records are 1..N with no gaps; included_count = N.
