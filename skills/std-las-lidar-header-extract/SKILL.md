# LAS, MIDI, SVG and Gerber summaries

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.
Keep the outer top-level key inside `input` even when its value is empty (for example, `{"key":{}}` becomes `"input":{"key":{}}`, never `"input":{}`).
Keep nested empty-string objects intact (for example, `{"key":{"field":""}}` becomes `"input":{"key":{"field":""}}`, never `"input":{"key":""}`). Never put `task_id` inside `input`.

| Top-level JSON key | task_id |
| --- | --- |
| `"las_header"` | `std-las-lidar-header-extract` |
| `"midi_smf"` | `std-midi-smf-track-event-extract` |
| `"svg_audit"` | `std-svg-path-viewbox-extract` |
| `"gerber_drill"` | `std-gerber-rs274x-drill-extract` |

## Example

Input
{"svg_audit":{"xml_text":"<svg viewBox='0 0 16 16'><rect width='8' height='8'/></svg>"}}

Output
{"task_id":"std-svg-path-viewbox-extract","input":{"svg_audit":{"xml_text":"<svg viewBox='0 0 16 16'><rect width='8' height='8'/></svg>"}}}
