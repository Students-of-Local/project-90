# UTC readings, CSV lookups, missing values and JUnit

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.
Keep the outer top-level key inside `input` even when its value is empty (for example, `{"key":{}}` becomes `"input":{"key":{}}`, never `"input":{}`).
Keep nested empty-string objects intact (for example, `{"key":{"field":""}}` becomes `"input":{"key":{"field":""}}`, never `"input":{"key":""}`). Never put `task_id` inside `input`.

| Top-level JSON key | task_id |
| --- | --- |
| `"ts_resample"` | `std-time-series-resampling-agg` |
| `"csv_3nf"` | `std-csv-lookup-normalization-3nf` |
| `"missingness_audit"` | `std-data-missingness-mcar-matrix` |
| `"junit_xml"` | `std-junit-xml-test-summary` |

## Example

Input
{"missingness_audit":{"csv_text":"city,zone\nAustin,NULL\nMesa,AZ\n"}}

Output
{"task_id":"std-data-missingness-mcar-matrix","input":{"missingness_audit":{"csv_text":"city,zone\nAustin,NULL\nMesa,AZ\n"}}}
