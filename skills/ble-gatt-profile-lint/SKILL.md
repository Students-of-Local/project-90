# BLE GATT profile lint, Git commit trailers sync, ZIP/TAR archive safety index and 3-2-1 backup rule audit

Return one compact single-line JSON object with exactly two fields.
1. Look up the one key of the supplied object in the table. Write the corresponding string as `task_id`.
2. Write `input` followed by a colon and an exact copy of the supplied object. It has exactly ONE key. End the response immediately after closing the outer object.
The table is a lookup index. Only the user's object supplies data. Preserve nested fields even when every value is empty. Copy each [] as [], each {} as {}, and each empty string as "".

| Top-level JSON key | task_id |
| --- | --- |
| `"ble_gatt"` | `ble-gatt-profile-lint` |
| `"git_trailers"` | `commit-trailers-sync` |
| `"arc_index"` | `archive-listing-index` |
| `"bak_321"` | `backup-321-rule-audit` |

## Example

Input
{"arc_index":{"format":"unzip","listing":"64  2026-02-01 09:30   notes/info.txt"}}

Output
{"task_id":"archive-listing-index","input":{"arc_index":{"format":"unzip","listing":"64  2026-02-01 09:30   notes/info.txt"}}}

## Separate example with empty lists

Input
{"git_trailers":{"co_authors":[],"signed_off_by":[],"reviewed_by":[],"fixes":["demo/app#9"]}}

Output
{"task_id":"commit-trailers-sync","input":{"git_trailers":{"co_authors":[],"signed_off_by":[],"reviewed_by":[],"fixes":["demo/app#9"]}}}
