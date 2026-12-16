# Mainframe fixed-width to CSV, WKT/GeoJSON conversion, Git rebase autosquash plan and .mailmap deduplication

Return one compact single-line JSON object with exactly two fields.
1. Look up the one key of the supplied object in the table. Write the corresponding string as `task_id`.
2. Write `input` followed by a colon and an exact copy of the supplied object. It has exactly ONE key. End the response immediately after closing the outer object.
The table is a lookup index. Only the user's object supplies data. Preserve nested fields even when every value is empty. Copy each [] as [], each {} as {}, and each empty string as "".

| Top-level JSON key | task_id |
| --- | --- |
| `"fw_csv"` | `fixed-width-to-csv` |
| `"wkt_geo"` | `wkt-geojson-convert` |
| `"rebase_plan"` | `sw-git-rebase-todo-squash` |
| `"mailmap_gen"` | `sw-git-mailmap-dedupe` |

## Example

Input
{"mailmap_gen":{"identities":[{"aliases":[],"canonical_email":"a@b.io","canonical_name":"A"}]}}

Output
{"task_id":"sw-git-mailmap-dedupe","input":{"mailmap_gen":{"identities":[{"aliases":[],"canonical_email":"a@b.io","canonical_name":"A"}]}}}
