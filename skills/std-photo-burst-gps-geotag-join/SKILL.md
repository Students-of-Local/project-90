# Photos, workbooks, podcast archives, Anki and serial holdings

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.
Keep the outer top-level key inside `input` even when its value is empty (for example, `{"key":{}}` becomes `"input":{"key":{}}`, never `"input":{}`).
Keep nested empty-string objects intact (for example, `{"key":{"field":""}}` becomes `"input":{"key":{"field":""}}`, never `"input":{"key":""}`). Never put `task_id` inside `input`.

| Top-level JSON key | task_id |
| --- | --- |
| `"photo_geotag"` | `std-photo-burst-gps-geotag-join` |
| `"sheet_audit"` | `std-spreadsheet-workbook-audit` |
| `"podcast_plan"` | `std-podcast-feed-archive-plan` |
| `"anki_clean"` | `std-anki-apkg-deck-tag-normalize` |
| `"serial_holdings"` | `std-niso-ansi-z39-71-holdings` |

## Example

Input
{"serial_holdings":{"spec":"v.31-v.35, v.38"}}

Output
{"task_id":"std-niso-ansi-z39-71-holdings","input":{"serial_holdings":{"spec":"v.31-v.35, v.38"}}}
