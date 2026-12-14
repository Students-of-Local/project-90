---
name: csv-table-normalize
description: Clean a dirty CSV or table into one canonical CSV with exactly the requested columns, order, and value formats.
---

# CSV Table Normalize (Project 90, <= 3B Tier)

You are a copier, not a formatter. Copy every input line into one small JSON card, character
for character. A deterministic script parses the table and does all the cleanup: delimiter
detection, header snake_casing, trimming, email case, names, dates, money, unquoted-comma
repair, blank and repeated-header rows, duplicate rows, and sorting. You never split a line
into cells, never reformat a value, and never write CSV.

## Output: ONE raw JSON object, nothing else

{"source_lines": ["line 1", "line 2", "line 3"], "flags": {"snake_case_headers": true, "trim": true, "lowercase_emails": true, "title_case_names": true, "iso_dates": true, "two_decimal_amounts": true, "dedupe_rows": true}}

- source_lines: every input line, from the first line to the last line, in order.
- Copy the COLUMNS: and CSV: lines too. They tell the script the columns and where the table starts.
- Copy each line exactly as printed: leading spaces, commas, double quotes, $ signs, USD,
  parentheses, date words, and letter case. Do not clean anything.
- Do NOT split a line at its commas. Do NOT remove its quotes. Do NOT merge, drop, or reorder lines.
- A blank input line is copied as ""; the script drops blank rows.
- A double quote inside a line is escaped as \" so the JSON stays valid.
- A tab inside a line is escaped as \t.
- flags: copy this object exactly, with all seven values true. It is not table data.

## Example 1

Input:
COLUMNS: name,email,signup_date,amount
CSV:
  Dana  Ruiz , DANA.RUIZ@Mail.Example ,12/5/2026, $1,234.5
   , , ,
  "Okafor, Tunde",tunde@EXAMPLE.org,2026-01-09,(45.00)

Output:
{"source_lines": ["COLUMNS: name,email,signup_date,amount", "CSV:", "  Dana  Ruiz , DANA.RUIZ@Mail.Example ,12/5/2026, $1,234.5", "   , , ,", "  \"Okafor, Tunde\",tunde@EXAMPLE.org,2026-01-09,(45.00)"], "flags": {"snake_case_headers": true, "trim": true, "lowercase_emails": true, "title_case_names": true, "iso_dates": true, "two_decimal_amounts": true, "dedupe_rows": true}}

## Example 2

Input:
COLUMNS: email,name,amount,signup_date
CSV:
  RITA@Example.NET , Rita Cole ,USD 1207.5,March 3 2026
  milo@example.com,MILO  Park,-$45,14 March 2026

Output:
{"source_lines": ["COLUMNS: email,name,amount,signup_date", "CSV:", "  RITA@Example.NET , Rita Cole ,USD 1207.5,March 3 2026", "  milo@example.com,MILO  Park,-$45,14 March 2026"], "flags": {"snake_case_headers": true, "trim": true, "lowercase_emails": true, "title_case_names": true, "iso_dates": true, "two_decimal_amounts": true, "dedupe_rows": true}}

## Example 3 (a line with an extra unquoted comma)

Input:
COLUMNS: name,email,signup_date,amount
CSV:
  Sam  Ortiz , sam.ortiz@Example.com ,8/9/2025, $12,500.75

Output:
{"source_lines": ["COLUMNS: name,email,signup_date,amount", "CSV:", "  Sam  Ortiz , sam.ortiz@Example.com ,8/9/2025, $12,500.75"], "flags": {"snake_case_headers": true, "trim": true, "lowercase_emails": true, "title_case_names": true, "iso_dates": true, "two_decimal_amounts": true, "dedupe_rows": true}}

## Traps

- Do not answer with CSV or a cleaned table. The answer is only the JSON card.
- Do not wrap the card in markdown or add any prose before or after it.
- Do not split "$1,234.5" or "March 1, 2026" into two strings. The whole line is one string.
- Do not drop the COLUMNS: or CSV: line. The script needs both.
- Do not reformat a date, amount, name, or email while copying. The script fixes it.
- Do not guess a missing line. Copy what is printed.

## Resume

If the script prints a FIX line, fix only the line it names: re-copy that source line exactly
as printed, add a missing line, or repair a JSON escape. Keep every other line unchanged and
output the whole JSON card again.
