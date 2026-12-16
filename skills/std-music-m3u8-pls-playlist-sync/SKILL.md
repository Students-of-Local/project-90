# Local media, vocabularies and records

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.
Keep the outer top-level key inside `input` even when its value is empty (for example, `{"key":{}}` becomes `"input":{"key":{}}`, never `"input":{}`).

| Top-level JSON key | task_id |
| --- | --- |
| `"playlist_sync"` | `std-music-m3u8-pls-playlist-sync` |
| `"cbz_lint"` | `std-comic-cbz-cbr-archive-lint` |
| `"skos_lint"` | `std-controlled-vocab-skos-lint` |
| `"retention_eval"` | `std-archival-retention-schedule` |

## Example

Input
{"cbz_lint":{"entries":["art/001.jpg","art/002.jpg"]}}

Output
{"task_id":"std-comic-cbz-cbr-archive-lint","input":{"cbz_lint":{"entries":["art/001.jpg","art/002.jpg"]}}}
