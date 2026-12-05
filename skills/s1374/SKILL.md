---
name: s1374
description: Prepress page make-up. From a job ticket and copy-fit sheet, enter each text block, alter its point size to fit, position it, and arrange blocks across pages. Output one JSON layout.
---

# Prepress Page Make-up (Project 90, <= 3B Tier)

You get a job ticket (page size, margins, type rules) and a copy-fit sheet
(text blocks). You output the finished layout as ONE JSON object.
No ``` fences. No extra words. Only the JSON.

## Output Format

{"job_name":"<job title>","page_count":<int>,"text_width_pt":<int>,"blocks":[
{"text":"<copy>","size_pt":<int>,"lines":<int>,"page":<int>,"x_pt":<int>,"y_pt":<int>,"fit":"<value>"}]}

One entry in blocks for EVERY sheet row, in the same order as the sheet.
Copy job_name and each text character for character (keep capital letters,
punctuation and spaces; never retype or fix them). Numbers are plain digits.

## fit values (exact rules)

- as_requested: final size equals the requested size.
- reduced: final size is smaller than requested, and is still at least the minimum size.
- set_to_minimum: the size had to be raised up to the minimum size (text did not fit
  even at the minimum, so it wraps). Everyday meaning of "minimum" does not matter, use this rule.

## Steps

1. text_width = page width - left margin - right margin.
   bottom_limit = page height - bottom margin.
   Start with page = 1, y = top margin, blocks_on_page = 0.
2. For each block in order:
   a. fit_size = whole number part of (text_width * 100) / (chars * char_width_pct). Drop the decimals, never round up.
   b. raw = the smaller of requested size and fit_size.
   c. If raw >= minimum size: size = raw. fit is as_requested if raw equals requested, else reduced.
      If raw < minimum size: size = minimum size, fit = set_to_minimum.
   d. lines = (chars * size * char_width_pct) / (100 * text_width), rounded UP to a whole number, at least 1.
   e. height = lines * (size + leading_add).
   f. Page break: if blocks_on_page is more than 0 AND (the sheet says NEW PAGE for this block
      OR y + height is more than bottom_limit): page = page + 1, y = top margin, blocks_on_page = 0.
      (y + height equal to bottom_limit still fits.)
   g. x = left margin + indent. Record page, x, y.
   h. Then y = y + height + gap, and blocks_on_page = blocks_on_page + 1.
3. page_count = the page number of the last block.
4. Write the JSON. Check: block count equals sheet rows, pages never go down.

## Traps (Do Not Do These)

- Do not round fit_size up. 33.6 becomes 33.
- Do not skip the gap when you move y down.
- The first block on a page never triggers a page break (blocks_on_page is 0).
- After a page break y restarts at the top margin, not at 0.
- Do not change text. Do not drop or reorder blocks.
- Do not use the requested size when fit_size is smaller.

## Example

Input:
JOB TICKET - Harbor Supply Co Spring Flyer
Page 612 x 792 pt. Margins (pt): top 54, bottom 54, left 54, right 54.
Avg character width 50% of point size. Leading = size + 4 pt. Gap between blocks 10 pt. Minimum size 16 pt.
COPY-FIT SHEET (text | chars | requested pt | indent pt | placement)
1 | Spring Clearance Sale | 21 | 48 | 0 | FLOW
2 | Dock lines, cleats and bumpers | 30 | 24 | 0 | FLOW
3 | Sale ends Sunday at all Harbor Supply Co stores | 47 | 36 | 18 | FLOW
4 | Free delivery on orders over 200 dollars within the harbor district | 67 | 18 | 0 | FLOW
5 | Open daily 8 to 6 | 17 | 30 | 0 | NEW PAGE

Work:
text_width = 612-54-54 = 504. bottom_limit = 792-54 = 738. y starts 54.
1: fit = 50400/(21*50)=48. raw 48 = requested, size 48, as_requested. lines 1. height 52. page 1, x 54, y 54. y becomes 54+52+10 = 116.
2: fit = 50400/1500 = 33.6 -> 33. raw 24, as_requested. height 28. y 116. y becomes 154.
3: fit = 50400/2350 = 21.4 -> 21. raw 21 < 36, reduced. height 25. x = 54+18 = 72, y 154. y becomes 189.
4: fit = 50400/3350 = 15.04 -> 15. raw 15 < 16, so size 16, set_to_minimum.
   lines = 67*16*50/50400 = 53600/50400 = 1.06 -> 2. height 2*20 = 40. 189+40 = 229 fits. y 189. y becomes 239.
5: fit 59, raw 30, as_requested, height 34. NEW PAGE -> page 2, y 54, x 54.

Output:
{"job_name":"Harbor Supply Co Spring Flyer","page_count":2,"text_width_pt":504,"blocks":[{"text":"Spring Clearance Sale","size_pt":48,"lines":1,"page":1,"x_pt":54,"y_pt":54,"fit":"as_requested"},{"text":"Dock lines, cleats and bumpers","size_pt":24,"lines":1,"page":1,"x_pt":54,"y_pt":116,"fit":"as_requested"},{"text":"Sale ends Sunday at all Harbor Supply Co stores","size_pt":21,"lines":1,"page":1,"x_pt":72,"y_pt":154,"fit":"reduced"},{"text":"Free delivery on orders over 200 dollars within the harbor district","size_pt":16,"lines":2,"page":1,"x_pt":54,"y_pt":189,"fit":"set_to_minimum"},{"text":"Open daily 8 to 6","size_pt":30,"lines":1,"page":2,"x_pt":54,"y_pt":54,"fit":"as_requested"}]}
