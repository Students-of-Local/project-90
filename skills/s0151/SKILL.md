---
name: s0151
description: Calculate revenue, sales, and expenses for an online merchant from a list of records.
---

# Revenue, Sales and Expenses

Your only job is to copy the record lines of the ACTUAL input you are given. scripts/render.py reads the type and amount of each line and does all the sorting and arithmetic.

## Output Format

Return ONLY a JSON object, no fences, no prose, with exactly one key:

{"lines": ["<record line 1>", "<record line 2>", ...]}

## Steps

1. Go through the real input from the first line to the last, in order.
2. For every line that has text, add one string to "lines": the line copied exactly (type word, amount, and anything after it).
3. Skip only completely blank lines. Remove leading/trailing spaces from the copy.
4. Copy EVERY non-blank line: sale, refund, expense and other. Do not skip refund lines or expense lines.
5. Copy ONLY lines that appear in the real input. Never add a line that is not in the input. The example below is only an illustration: none of its lines may appear in your answer unless they are in the real input.
6. Do not add, sum, round, reorder or change any amount. Do not compute anything.
7. The number of strings in "lines" must equal the number of non-blank lines of the real input. Count them before answering.
8. Output only the JSON object.

## Example (illustration only, NOT part of your input)

Example input:

  expense 3.10 tape

 sale 9.99 order-zeta
refund 1.25 order-zeta
  other 7
sale 40.00 order-yak

Example output:
{"lines": ["expense 3.10 tape", "sale 9.99 order-zeta", "refund 1.25 order-zeta", "other 7", "sale 40.00 order-yak"]}

(The example input has 5 non-blank lines, so the output has 5 strings. Your answer must have exactly as many strings as YOUR input has non-blank lines, with YOUR input's lines.)
