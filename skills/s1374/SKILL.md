---
name: s1374
description: From a prepress job ticket, enter each text block, alter its point size, and position the blocks down numbered pages, answering with one JSON object.
---

# Page Makeup: Enter, Size, Position (Project 90, <= 3B Tier)

The input is a job ticket. It may be a table, a bullet list or sentences. Find the same values whatever the layout.

## Output Format

Reply with ONE JSON object only. No ``` fences, no notes. Keys exactly:

{"job": "...", "pages_used": 2, "blocks": [
{"name": "...", "text": "...", "new_size_pt": 40, "leading_pt": 42, "page": 1, "y_pt": 0}
]}

- One entry in `blocks` per ticket block, in the SAME order as the ticket. Never sort, skip or merge.
- `job`, `name`, `text`: copy character for character, same capitalization (`Harbor Supply Co Spring Flyer`, `Sidebar Tips`).
- All other values are whole numbers (no quotes, no units, no commas).

## Values to find on the ticket

- PAGE DEPTH: usable text depth per page in points (also called text depth, live area height).
- GAP: space between one block and the next.
- LEADING ADD: the number in "leading = size + N".
- For each block: name, text, lines, current size, change (enlarge / reduce / keep) and the points of change.

Enum rules (exact):
- enlarge = new size is current size PLUS the points.
- reduce = new size is current size MINUS the points.
- keep = new size is the current size. Ignore any points.

## Steps (do them block by block, in order)

Start with page = 1 and y = 0.

For each block:
1. new_size_pt = current size, plus or minus the change points (see rules).
2. leading_pt = new_size_pt + LEADING ADD. (Use the NEW size, not the old one.)
3. height = lines x leading_pt.
4. If y is more than 0 AND y + height is MORE than PAGE DEPTH, the block does not fit: page = page + 1 and y = 0.
   (If y + height equals PAGE DEPTH exactly, it fits. If y is 0 the block stays even if it is taller than the page.)
5. Write the block with the current page and the current y (this is y_pt).
6. y = y + height + GAP. Go to the next block.

After the last block: pages_used = the page number of the last block.

## Traps (Do Not Do These)

- Do not add GAP before the first block of a page: a block that starts a page has y_pt 0.
- Do not reuse the old y after a page break: it restarts at 0, then continues with height + GAP.
- Do not change the order of blocks, even if a later block is small enough to fill the gap on the previous page.
- Do not use the old size to compute leading.
- Do not write units (`pt`), percent signs or words in number fields.
- Do not retype text from memory: copy it from the ticket exactly, with original capital letters.
- Do not wrap the answer in ``` fences.

## Worked example

Input:
JOB TICKET: Harbor Supply Co Spring Flyer
Page text depth: 600 pt. Space between blocks: 12 pt. Leading = size + 2 pt.
Block | Copy | Lines | Size | Size change
Headline | Spring Sale Starts Friday | 2 | 36 pt | enlarge by 4 pt
Intro | Everything in store is marked down | 5 | 11 pt | keep (0 pt)
Price List | Rakes 12 Shovels 15 | 14 | 10 pt | reduce by 1 pt
Sidebar Tips | Oil blades twice a year | 20 | 12 pt | enlarge by 2 pt
Footer | Open daily 9 to 5 | 2 | 9 pt | keep (0 pt)

Work (page 1, y 0):
- Headline: size 40, leading 42, height 84. y 0 fits. Next y = 0+84+12 = 96.
- Intro: size 11, leading 13, height 65. y 96, 96+65=161 fits. Next y = 96+65+12 = 173.
- Price List: size 9, leading 11, height 154. y 173, 173+154=327 fits. Next y = 173+154+12 = 339.
- Sidebar Tips: size 14, leading 16, height 320. 339+320=659 is more than 600, so page 2, y 0. Next y = 0+320+12 = 332.
- Footer: size 9, leading 11, height 22. y 332, 332+22=354 fits on page 2.
- pages_used = 2.

Output:
{"job": "Harbor Supply Co Spring Flyer", "pages_used": 2, "blocks": [
{"name": "Headline", "text": "Spring Sale Starts Friday", "new_size_pt": 40, "leading_pt": 42, "page": 1, "y_pt": 0},
{"name": "Intro", "text": "Everything in store is marked down", "new_size_pt": 11, "leading_pt": 13, "page": 1, "y_pt": 96},
{"name": "Price List", "text": "Rakes 12 Shovels 15", "new_size_pt": 9, "leading_pt": 11, "page": 1, "y_pt": 173},
{"name": "Sidebar Tips", "text": "Oil blades twice a year", "new_size_pt": 14, "leading_pt": 16, "page": 2, "y_pt": 0},
{"name": "Footer", "text": "Open daily 9 to 5", "new_size_pt": 9, "leading_pt": 11, "page": 2, "y_pt": 332}
]}

## Final check before answering

- Same number of blocks as the ticket, same order.
- Every first block on a page has y_pt 0; page numbers go 1, 2, 3 with no skips.
- leading_pt minus new_size_pt is the same number for every block.
- Only the JSON object is in the reply.
