# Polyline, tile and engineering calculations


Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty or null values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or adding any nested key, string, number, or array element.

| Top-level JSON key | task_id |
| --- | --- |
| `"polyline_dist"` | `std-polyline-frechet-hausdorff` |
| `"polyline_codec"` | `std-polyline5-polyline6-codec` |
| `"tile_mercator"` | `std-slippy-xyz-tms-mercator` |
| `"pump_npsh"` | `std-pump-affinity-laws-npsh` |
| `"xfmr_fault"` | `std-transformer-kva-short-circuit` |
| `"rtd_pt100"` | `std-wheatstone-rtd-pt100-table` |
| `"water_lsi"` | `std-water-hardness-langelier-lsi` |

## Examples

Input
{"tile_mercator":{"scheme":"tms","z":7,"x":51,"y":93}}

Output
{"task_id":"std-slippy-xyz-tms-mercator","input":{"tile_mercator":{"scheme":"tms","z":7,"x":51,"y":93}}}

Input
{"rtd_pt100":{"op":"temp_to_ohm","r0_ohm":1000,"temp_c":37.25}}

Output
{"task_id":"std-wheatstone-rtd-pt100-table","input":{"rtd_pt100":{"op":"temp_to_ohm","r0_ohm":1000,"temp_c":37.25}}}
