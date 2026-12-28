# Creative, Office & CAD Brief Griller (Verbatim-Grounded Clarification Gate)

Extract ONLY concrete facts explicitly supplied in the user prompt into the literal flat string fields below, leaving every unused or absent field as `""`. `scripts/render.py` projects ONLY the 3 fields required for `artifact_type` into `supplied_facts`, `missing_fields`, and `status`.

## Step 1: Pick `artifact_type` from the primary deliverable requested

- `poster`: poster, flyer, billboard
- `presentation`: presentation, slide deck, pitch deck, keynote
- `letter`: formal letter, notice letter, cover letter (even if for an engineering job)
- `document`: technical report, executive report, grant proposal, runbook, document
- `website`: website, landing page, web portal
- `spreadsheet`: Excel spreadsheet, workbook, budget sheet, ledger
- `cad`: 3D printable part, bracket, hook, enclosure, box, fan guard, Smoothstone CAD, STL

## Step 2: Fill ONLY the 3 literal fields for your `artifact_type` (copy exact verbatim text from the prompt, or `""` if absent; set all other 6 fields to `""`)

- **`poster`** needs:
  1. `quoted_or_proper_title`: explicit quoted or capitalized official event title (e.g. `Spring Organ Concert`). Lowercase generic descriptions (`my bakery`, `autumn harvest festival`, `summer community picnic`) are NOT official titles -> `""`.
  2. `date_or_time`: explicit calendar date/time (e.g. `2026-05-10 at 6:00 PM`). Vague phrases (`next week`, `later this season`) -> `""`.
  3. `venue_or_address`: explicit venue name or street address (e.g. `Grace Chapel, 120 Pine Street`). Event activities (`live folk music`, `cider tastings`) are NOT a venue -> `""`.
- **`presentation`** needs:
  1. `quoted_or_proper_title`: explicit quoted or capitalized official deck title.
  2. `date_or_time`: named presenter AND explicit calendar date (e.g. `Elena Torres dated 2026-09-30`).
  3. `concrete_details_or_metrics`: concrete numeric metrics, KPIs, or named slide points from the prompt.
- **`letter`** needs:
  1. `sender_and_recipient`: explicit named people/orgs (`from Marcus Vance to Director Helen Cho`). Generic roles (`our landlord`, `residents`) -> `""`.
  2. `date_or_time`: explicit calendar date (e.g. `2026-11-04`).
  3. `concrete_details_or_metrics`: concrete appointment date/time, measurements, or explicit action terms. Generic complaints (`leaky roof`, `parking complaint`) -> `""`.
- **`document`** needs:
  1. `quoted_or_proper_title`: explicit quoted or capitalized official report/proposal title (`server migration` is NOT a title -> `""`).
  2. `date_or_time`: named author AND explicit calendar date.
  3. `concrete_details_or_metrics`: concrete numbers, KPIs, and named report sections.
- **`website`** needs:
  1. `quoted_or_proper_title`: explicit quoted or capitalized official site/brand name.
  2. `domain_name`: explicit domain hostname (e.g. `example.org`).
  3. `concrete_details_or_metrics`: explicit CTA AND named sections.
- **`spreadsheet`** needs:
  1. `quoted_or_proper_title`: explicit quoted or capitalized official workbook title.
  2. `spreadsheet_columns`: explicit comma-separated column headers (e.g. `Category, Budget, Actual` — ALWAYS copy the column names listed after `columns` into `spreadsheet_columns`, never leave `""` when columns are given!).
  3. `concrete_details_or_metrics`: concrete numeric data rows from the prompt (at least 2 numbers).
- **`cad`** needs:
  1. `cad_dimensions_mm`: explicit millimeter dimensions (e.g. `90mm wide, 62mm deep, 36mm tall`).
  2. `cad_material`: explicit filament name (`PLA`, `PETG`, `ASA`, `ABS`, `TPU`, `Nylon`).
  3. `concrete_details_or_metrics`: explicit wall thickness, mounting spec, or load spec (e.g. `2.4mm wall thickness`).

## Step 3: Fill `questions`

- If all 3 required fields for your `artifact_type` are non-empty: set `questions: []`.
- If 1 required field is `""`: write `1` to `2` concise direct questions ending with `?`.
- If 2 or 3 required fields are `""`: write `2` to `4` concise direct questions ending with `?` (ALWAYS at least 2 questions when 2+ fields are missing!).
- Every question MUST end with `?`. NEVER offer placeholder, fake, dummy, or sample data.

## Examples

Incomplete spreadsheet (all 3 required fields absent -> 2 specific `?` questions):
```json
{"artifact_type": "spreadsheet", "quoted_or_proper_title": "", "sender_and_recipient": "", "date_or_time": "", "venue_or_address": "", "domain_name": "", "spreadsheet_columns": "", "cad_dimensions_mm": "", "cad_material": "", "concrete_details_or_metrics": "", "questions": ["What official workbook title and column headers should be used?", "What are the exact numeric data rows to include?"]}
```

Complete presentation request (all 3 required fields present -> `questions: []`):
```json
{"artifact_type": "presentation", "quoted_or_proper_title": "Q3 Grid Reliability", "sender_and_recipient": "", "date_or_time": "Elena Torres dated 2026-09-30", "venue_or_address": "", "domain_name": "", "spreadsheet_columns": "", "cad_dimensions_mm": "", "cad_material": "", "concrete_details_or_metrics": "99.97% uptime, 14 ms fault clear, $820K spend", "questions": []}
```

Complete spreadsheet request (copy the column headers into `spreadsheet_columns` and rows into `concrete_details_or_metrics` -> `questions: []`):
```json
{"artifact_type": "spreadsheet", "quoted_or_proper_title": "Q4 Clinic Budget", "sender_and_recipient": "", "date_or_time": "", "venue_or_address": "", "domain_name": "", "spreadsheet_columns": "Category, Budget, Actual", "cad_dimensions_mm": "", "cad_material": "", "concrete_details_or_metrics": "Supplies 18000 / 16900, Lab Fees 24500 / 26100, Utilities 9200 / 8850", "questions": []}
```

Complete CAD request (all 3 required fields present -> `questions: []`):
```json
{"artifact_type": "cad", "quoted_or_proper_title": "", "sender_and_recipient": "", "date_or_time": "", "venue_or_address": "", "domain_name": "", "spreadsheet_columns": "", "cad_dimensions_mm": "90mm wide, 62mm deep, 36mm tall", "cad_material": "PETG", "concrete_details_or_metrics": "2.4mm wall thickness", "questions": []}
```
