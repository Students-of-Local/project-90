---
name: csv-table-normalize
description: Clean a dirty CSV or table into one canonical CSV with exactly the requested columns, order, and value formats.
---

# CSV Table Normalize (Project 90, <= 3B Tier)

You are a careful transcriber. Copy the dirty table into a small JSON card, cell by cell.
A deterministic script does all formatting; you never format values yourself.

## Output Format

Output ONE raw JSON object and nothing else:

{"columns": ["col1", "col2", "..."], "rows": [["cell", "cell", "..."], ["cell", "cell", "..."]]}

- "columns": the names from the COLUMNS line, copied exactly, in the same order.
- "rows": one inner array per kept data row, in the SAME order as the input.
- Every inner array has exactly one string per column. Never merge, split, or reorder columns.
- Copy each value as it is written in the input, including $ signs, commas inside numbers, date
  formats, and letter case. Do not clean, lowercase, reformat, or translate anything.

## Rules

1. Read the COLUMNS line first. It lists the columns in order. Use it verbatim.
2. Read every line under "CSV:". Each line is one data row, top to bottom.
3. Drop fully blank lines (empty, or every cell empty).
4. Drop a line that only repeats the column names.
5. A value containing a comma is ONE cell, not two. If the input forgot its quotes, put the whole
   value in one cell: "$1,234.5" is one amount; "March 14, 2026" is one date; Smith, Alice is one name.
   When the pieces are split by commas, join them back with commas into that one cell.
6. Put exactly one string per column in each row. If a row would have too many strings, you split a
   cell that holds a comma; join it back. If it would have too few, a value is missing; still keep one
   string per column, using the value you have.
7. Stop when every kept row is in the card. Do not add, invent, or reorder rows.

## What the script does (do not do it yourself)

- trims spaces; lowercases emails; title-cases names
- writes dates as YYYY-MM-DD (it accepts 3/14/2026, 2026-03-14, March 14 2026, 14 March 2026)
- writes amounts as plain decimals with two places (it accepts $1,234.5, USD 99, -$45, (45.00))
- quotes a cell that contains a comma when it writes the final CSV

## Traps

- Do not answer with CSV. The answer is the JSON card; the script prints the CSV.
- Do not wrap the JSON in markdown.
- Do not put two cells into one string with a comma unless that comma was inside the value.
- Do not skip a real data row or keep a blank one.
- Do not reformat a date or amount while copying. Copy first, the script fixes it.

## Examples

### Example 1
Input:
COLUMNS: name,email,signup_date,amount
CSV:
  Dana  Ruiz , DANA.RUIZ@Mail.Example ,12/5/2026, $1,234.5
   , , ,
  "Okafor, Tunde",tunde@EXAMPLE.org,2026-01-09,(45.00)

Output:
{"columns": ["name", "email", "signup_date", "amount"], "rows": [["Dana  Ruiz ", " DANA.RUIZ@Mail.Example ", "12/5/2026", " $1,234.5"], ["Okafor, Tunde", "tunde@EXAMPLE.org", "2026-01-09", "(45.00)"]]}

### Example 2
Input:
COLUMNS: email,name,signup_date,amount
CSV:
  RITA@Example.NET , Rita Cole ,March 3 2026, 1207.5
  milo@example.com,MILO  Park,2026-02-01,$0

Output:
{"columns": ["email", "name", "signup_date", "amount"], "rows": [["RITA@Example.NET ", " Rita Cole ", "March 3 2026", " 1207.5"], ["milo@example.com", "MILO  Park", "2026-02-01", "$0"]]}

## Resume

If a checker rejects the card, fix only the named row: recount its strings so it has exactly one per
column, rejoin any value that a comma split, drop a blank row, or remove a repeated header. Keep every
other row exactly as it was and output the whole JSON card again.
