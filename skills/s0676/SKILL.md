---
name: s0676
description: Compile an outside-reading bibliography for a philosophy or religion unit from a catalog export, with a decision for every entry and alphabetical positions.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

The input is an instructor's reading request plus a catalog export of candidate readings.
You decide, for EVERY entry in the order given, whether it goes in the bibliography.

## Output Format

One JSON object only. No ``` fences, no extra words.

{"items":[{"title":"<title>","decision":"<decision>","position":<int>}, ...],"included_count":<int>,"total_pages":<int>}

- `items` has one object per catalog entry, in the SAME order as the input. Never drop, add or reorder.
- `title`: copy the title character for character, same capitalization, no quotation marks, no final period.
- `decision`: exactly one of the six words below.
- `position`: whole number. 0 for every entry that is not `include`.

## Step 1: Read the request

Find three things in the request text:
- UNIT SUBJECT (for example metaphysics, ethics, epistemology, philosophy of religion, comparative religion).
- PAGE LIMIT: total pages allowed (a number).
- EARLIEST YEAR: nothing published before this year is allowed.

## Step 2: Read each entry

For each entry note: author surname, title, year, pages, subject, format, availability.
The entries may be messy (different order of fields, extra notes, initials, call numbers). Ignore the extra notes.

## Step 3: Decide, in this order. Stop at the FIRST rule that fits.

Keep a number REMAINING. Start it at the PAGE LIMIT.
Go through the entries from first to last:

1. `wrong_topic`: the entry's subject is not the unit subject.
2. `general_source`: the format is a textbook, survey text, encyclopedia entry or reference entry. (These are not "specialized" materials, even if the subject matches.) Monograph, journal article and chapter in an edited volume are specialized.
3. `too_old`: the year is LESS than the earliest year. A year equal to the earliest year is fine.
4. `unavailable`: availability is out of print or not available. "Interlibrary loan" and "on the shelf" are both fine.
5. `over_budget`: the entry's pages are MORE than REMAINING. (Pages equal to REMAINING fit.) Skip it and keep going; a later smaller entry may still fit.
6. `include`: none of the above. Then subtract its pages from REMAINING.

Only entries that reach rule 6 reduce REMAINING.

## Step 4: Positions

Take only the `include` entries. Sort them alphabetically by author surname (ignore capitalization).
If two have the same surname: earlier year first, then title in alphabetical order.
The first in that sort gets position 1, next 2, and so on. Write each position on its entry in the input-order list.
All other entries get 0.

## Step 5: Totals

- `included_count`: how many entries are `include`.
- `total_pages`: add the pages of the `include` entries. Write the sum as plain digits (no commas).

## Traps (Do Not Do These)

- Do not sort the `items` list. Only the `position` numbers are alphabetical.
- Do not change a title's wording or case. Copy it exactly.
- `general_source` means textbook or encyclopedia-type reference only, not "general topic".
- Check the rules in order: a textbook on the wrong subject is `wrong_topic`, not `general_source`.
- Do not subtract pages of excluded entries.
- Do not invent fields.

## Example

Input:
Course: PHIL 340 Seminar. Unit 3 outside reading is on metaphysics.
Reading limit for the unit: 300 pages total. Do not assign anything published before 1980.
Catalog export:
1. Halvorsen, Ines. Time and Particulars. 2004. 210 pp. Subject: metaphysics. Monograph. On the shelf.
2. Brandt, Colm. Causation Revisited. 1998. 40 pp. Subject: metaphysics. Journal article. Interlibrary loan.
3. Ng, Dara. Introduction to Moral Thought. 2010. 120 pp. Subject: ethics. Textbook. On the shelf.
4. Pell, Una. Modal Worlds. 1975. 90 pp. Subject: metaphysics. Monograph. On the shelf.
5. Okoye, Tobias. Persons and Identity. 2011. 70 pp. Subject: metaphysics. Chapter in edited volume. On the shelf.
6. Vance, Lior. Substance and Form. 2001. 80 pp. Subject: metaphysics. Monograph. Out of print.
7. Dunmore, Rhea. Essence Without Gods. 2015. 45 pp. Subject: metaphysics. Journal article. On the shelf.

Work: REMAINING=300.
1 include (REMAINING 90). 2 include (50). 3 wrong_topic. 4 too_old (1975 < 1980). 5 over_budget (70 > 50). 6 unavailable. 7 include (45 <= 50, REMAINING 5).
Included authors: Halvorsen, Brandt, Dunmore -> alphabetical Brandt 1, Dunmore 2, Halvorsen 3.
Total pages 210+40+45 = 295.

Output:
{"items":[{"title":"Time and Particulars","decision":"include","position":3},{"title":"Causation Revisited","decision":"include","position":1},{"title":"Introduction to Moral Thought","decision":"wrong_topic","position":0},{"title":"Modal Worlds","decision":"too_old","position":0},{"title":"Persons and Identity","decision":"over_budget","position":0},{"title":"Substance and Form","decision":"unavailable","position":0},{"title":"Essence Without Gods","decision":"include","position":2}],"included_count":3,"total_pages":295}
