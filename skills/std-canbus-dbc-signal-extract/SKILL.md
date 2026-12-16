# Offline signal data, playlists and feed dates

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.
Keep the outer top-level key inside `input` even when its value is empty (for example, `{"key":{}}` becomes `"input":{"key":{}}`, never `"input":{}`).
Keep nested empty-string objects intact (for example, `{"key":{"field":""}}` becomes `"input":{"key":{"field":""}}`, never `"input":{"key":""}`). Never put `task_id` inside `input`.

| Top-level JSON key | task_id |
| --- | --- |
| `"can_dbc"` | `std-canbus-dbc-signal-extract` |
| `"modbus_reg"` | `std-modbus-register-map-extract` |
| `"xspf_lint"` | `std-xspf-playlist-xml-validate` |
| `"rss2_fix"` | `std-rss2-rfc822-date-fix` |

## Example

Input
{"xspf_lint":{"xml_text":"<playlist version='1' xmlns='http://xspf.org/ns/0/'><trackList><track><location>song.flac</location></track></trackList></playlist>"}}

Output
{"task_id":"std-xspf-playlist-xml-validate","input":{"xspf_lint":{"xml_text":"<playlist version='1' xmlns='http://xspf.org/ns/0/'><trackList><track><location>song.flac</location></track></trackList></playlist>"}}}
