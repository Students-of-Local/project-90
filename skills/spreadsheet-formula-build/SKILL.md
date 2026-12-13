---
name: spreadsheet-formula-build
description: Turn a business data table into a bounded JSON workbook card (headers, rows, computed columns, summary rows) that renders into exact Excel A1 formulas with evaluated cached values.
---

# Spreadsheet Formula Build (Project 90, <= 3B Tier)

The input has `SHEET:` the tab name, `COLUMNS:` the data headers in order, `DATA:` one line
per record with cells split by ` | `, and `ASK:` the columns and totals to add. Output ONE
raw JSON object with EXACTLY these 6 keys:
sheet_name, columns, rows, formula_columns, summary_rows, number_formats

A deterministic renderer resolves the A1 references, writes each Excel formula and evaluates
it; you write a formula only when the ASK hands you one.

## Hard Output Rules

- Output ONLY the JSON object. No fences, no prose, no comments, no trailing commas.
- Copy names and numbers exactly; keep `$`, commas and parentheses. Use double quotes.

## Step 1: sheet_name
Copy the SHEET line exactly, character for character.

## Step 2: columns

Start with the COLUMNS names in order and spelling, then append every ASK column in ASK order.

Example: COLUMNS Month, Budget, Actual plus ASK "add Variance and Variance %" gives those
three then Variance, Variance %.

## Step 3: rows

One JSON array per DATA line, same order, one cell per entry in "columns".

- Data column: copy the raw cell text exactly as it appears.
- Computed column: write "" (an empty string).

## Step 4: formula_columns

One object per computed column: {"header": "<name>", "formula": "<recipe>", "columns": ["<base>", "<other>"]}

- header is spelled exactly as in Step 2.
- Pick the recipe from the header's meaning. A percent header (Variance %, YoY Growth %,
  Gross Margin %, Revenue Share %) always uses its percent recipe, never plain Variance.
- columns lists the two ORIGINAL data columns the recipe compares, base first. Never name a
  computed column (Variance, Variance %) there.
- Variance % expands the difference itself: with Budget in B and Actual in C it writes
  =(C2-B2)/B2, never a reference to the Variance cell. Self-describing headers may drop
  "columns" and the engine finds both sources.
- IF needs "column", "op", "value", "then", "else".
- If the ASK gives an exact formula (for example "use exactly =C2-B2"), use
  {"header": "...", "formula": "Exact", "expression": "=C2-B2"}. It is written for the
  first data row and fills down, so =C2-B2 becomes =C3-B3 on the next row.

Recipe names and what the engine writes:

- Sum, Average, Min, Max, Count: summary rows only.
- Variance: second source minus first (=C2-B2 for Budget then Actual).
- Variance %: that difference divided by the first source, formatted 0.00%.
- YoY Growth: "This Year minus Last Year, divided by Last Year".
- Gross Margin: "Revenue minus Cost, divided by Revenue".
- Percent of Total: the row value divided by the column total.
- SumIf, CountIf, Weighted Average: summary rows only.
- Exact: copy the expression the ASK gives.

## Step 5: summary_rows

One object per summary row: {"label": "<text for column A>", "formula": "Sum", "columns": ["Budget", "Actual"]}

- label goes in the first column of that row; columns names every column that gets the formula.
- Exact fills one cell only: name a single "column" (never "columns") and leave every other
  cell of that row empty. A Total row that sums only Budget gets no Actual total.
- SumIf: {"label": "...", "formula": "SumIf", "criteria_column": "Region", "criteria": "West", "sum_column": "Amount"}
- CountIf: {"label": "...", "formula": "CountIf", "criteria_column": "Region", "criteria": "West", "column": "Rep"}
- Weighted Average: {"label": "...", "formula": "Weighted Average", "columns": ["Revenue", "Units"]}
- Exact: {"label": "...", "formula": "Exact", "column": "Budget", "expression": "=SUM(B2:B6)"}
- When the ASK writes the formula inline (=MAX(C2:C5)), copy it into "expression"; no summary
  rows means [].

## Step 6: number_formats - optional: "0.00%" for percent columns, "#,##0.00" for money columns; {} is safe.

## Example 1

Input:
SHEET: Corner Store Plan
COLUMNS: Week, Plan, Sales
DATA:
W1 | $8,000.00 | $8,600.00
W2 | $9,000.00 | $8,400.00
ASK: add a Variance column (Sales minus Plan) and a Total row summing Plan and Sales.

Output:
{"sheet_name": "Corner Store Plan", "columns": ["Week", "Plan", "Sales", "Variance"], "rows": [["W1", "$8,000.00", "$8,600.00", ""], ["W2", "$9,000.00", "$8,400.00", ""]], "formula_columns": [{"header": "Variance", "formula": "Variance", "columns": ["Plan", "Sales"]}], "summary_rows": [{"label": "Total", "formula": "Sum", "columns": ["Plan", "Sales"]}], "number_formats": {}}

## Example 2

Input:
SHEET: Lab Hours
COLUMNS: Tech, Booked, Used
DATA:
Ana | 30 | 34
Ben | 25 | 22
ASK: add a Diff column that must use exactly =C2-B2.

Output:
{"sheet_name": "Lab Hours", "columns": ["Tech", "Booked", "Used", "Diff"], "rows": [["Ana", "30", "34", ""], ["Ben", "25", "22", ""]], "formula_columns": [{"header": "Diff", "formula": "Exact", "expression": "=C2-B2"}], "summary_rows": [], "number_formats": {}}

## Traps

- Do not skip a DATA row or a DATA cell.
- Do not put a number in a computed column; it holds "".
- Do not add a cell, formula, or total the ASK did not name.
- Do not reorder COLUMNS or rename a header.
- Do not wrap the JSON in fences or add a sentence before it.

## Resume

If the renderer or checker rejects the card, fix ONLY the field its message names, then output
the whole JSON object again unchanged elsewhere. P90_ tags name the rule: P90_SHEET,
P90_COLUMNS_*, P90_ROWS_*, P90_TOTAL_*, P90_INPUT_*, P90_FORMULA_*.
