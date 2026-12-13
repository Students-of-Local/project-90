---
name: formula-advisor
description: Choose the right Excel formula for a stated intent, or copy a user-supplied formula, and report the value it returns on a small grid.
---

# Formula advisor (Project 90, <= 3B tier)

Input is ONE JSON object:

    {"intent":"sum revenue for the West region",
     "grid":{"headers":["region","revenue"],"rows":[["West",100],["East",50],["West",25]]},
     "range":"B2:B4","user_formula":null}

- `intent`: what the user wants in plain words.
- `grid`: `headers` name the columns; `rows` are the data, top row first.
- `range`: the data range, for reference.
- `cell`: sometimes present; the cell the formula is entered in.
- `user_formula`: a formula string, or `null`.

Output ONE raw JSON object and nothing else:

    {"formula":"=SUM(B2:B4)","result":175,"explanation":"Adds all revenue values in the grid."}

## Read the grid first

1. Column A is `headers[0]`, column B is `headers[1]`, column C is `headers[2]`, and so on.
2. Data starts at row 2. `last` = 1 + the number of rows. A 3-row grid ends at row 4.
3. A range is written like `A2:A4`, never a whole column like `A:A`.
4. The condition column is the one the intent names (region, quarter, rep). The value
   column is the one holding revenue, sales, amount, units, or cost.

## If `user_formula` is not null

Copy it into `formula` exactly, character for character. Do not rewrite, simplify, or
"fix" it. Then report the value it returns on the grid.

## Otherwise pick one template

`{last}` means the last data row number. `R` is the condition column letter, `V` the value
column letter, `Q` a second condition column letter.

1. Sum one condition: `=SUMIF(R2:R{last},"West",V2:V{last})`
2. Sum two conditions (region and quarter, etc.):
   `=SUMIFS(V2:V{last},R2:R{last},"West",Q2:Q{last},"Q1")`
3. Count matching rows: `=COUNTIF(R2:R{last},"West")`
4. Look up a value: `=VLOOKUP("West",A2:B{last},2,FALSE)`
   The table starts at the grid's first column. The index is the value column counted
   from that first column: column B is 2, column C is 3, column D is 4.
5. Look up with INDEX and MATCH: `=INDEX(V2:V{last},MATCH("West",R2:R{last},0))`
6. Look up with a default when missing:
   `=IFERROR(VLOOKUP("South",A2:B{last},2,FALSE),0)`
7. Percent of total: `=SUMIF(R2:R{last},"West",V2:V{last})/SUM(V2:V{last})`
   The result is a decimal fraction: 0.75 means 75 percent.
8. Running total down to the `cell` row: `=SUM($V$2:V{row})`
   Keep `$` on the first cell, no `$` on the last, and use the row number of `cell`.
   In cell C4 over revenue in B it is `=SUM($B$2:B4)`.
9. Rank by value (1 = highest) for the row in `cell`:
   `=COUNTIF($V$2:$V${last},">"&V2)+1`
10. Flag a row: `=IF(V2>=100,"Yes","No")`
    Use the threshold and the two words from the intent; row 2 is the first data row.

Word cues in the intent:

- "sum" and one condition -> 1; "sum" and a second condition (quarter, month, status) -> 2
- "count", "how many" -> 3
- "look up", "lookup", "find the revenue for" -> 4
- "INDEX and MATCH", "index-match" -> 5
- "default", "if missing", "0 if not found" -> 6
- "percent", "percentage", "share of total" -> 7
- "running total" -> 8
- "rank" -> 9
- "flag", "mark" -> 10

## Result and explanation

- `result` is the value the formula returns on THIS grid, not the formula text.
  Small grids: read the matching cells one at a time, then add, count, or pick.
- A sum or count is a number. A lookup is the cell value. A flag is `"Yes"` or `"No"`.
  A percent of total is a decimal fraction.
- `explanation` is one short sentence saying what the formula does. No placeholders,
  no braces, no "TODO", no ellipsis. Keep it under 20 words.

## Hard rules

- `formula` starts with `=` as its first character. No spaces before it.
- Text conditions and text results are inside double quotes: `"West"`, `"Yes"`. Inside
  the JSON string, escape each quote with a backslash: `\"West\"`.
- Use `FALSE` as the fourth VLOOKUP argument, not 0.
- Use only these functions: SUM, SUMIF, SUMIFS, COUNT, COUNTIF, COUNTIFS, AVERAGE, MIN,
  MAX, IF, IFERROR, ROUND, ABS, TEXTJOIN, CONCAT, LEFT, RIGHT, MID, LEN, VLOOKUP,
  INDEX, MATCH, AND, OR, NOT.
- Numbers have no currency symbol and no thousands comma.
- One formula only. No extra keys in the JSON object.

## Resume

If the checker rejects the output, change only the field its FIX line names. Keep the
formula if the FIX is about `result` or `explanation`. If the FIX says the result is not
the formula's value, set `result` to the value the formula returns on the grid. If the
FIX names an unknown function or a bad reference, rewrite the formula with a template
above. Then output the corrected JSON object only.
