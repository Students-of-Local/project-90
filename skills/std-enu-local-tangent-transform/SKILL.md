# Geodesy, dimensions and engineering calculations


Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.

| Top-level JSON key | task_id |
| --- | --- |
| `"enu_transform"` | `std-enu-local-tangent-transform` |
| `"gdt_pos"` | `std-gdt-true-position-bonus` |
| `"hx_lmtd"` | `std-heat-exchanger-lmtd-ntu` |
| `"manning_flow"` | `std-hydrology-manning-open-channel` |
| `"gum_uncert"` | `std-measurement-uncertainty-gum` |
| `"opamp_calc"` | `std-opamp-gain-noise-stability` |
| `"photometry"` | `std-photometry-lux-lumen-candela` |
| `"vincenty_geo"` | `std-geodesic-vincenty-dist-az` |

## Examples

Input
{"manning_flow":{"shape":"rectangular","width_m":3,"depth_m":1.2,"slope":0.002,"n":0.015}}

Output
{"task_id":"std-hydrology-manning-open-channel","input":{"manning_flow":{"shape":"rectangular","width_m":3,"depth_m":1.2,"slope":0.002,"n":0.015}}}

Input
{"gum_uncert":{"type_a_samples":[11,12,9,14]}}

Output
{"task_id":"std-measurement-uncertainty-gum","input":{"gum_uncert":{"type_a_samples":[11,12,9,14]}}}
