# Engineering, geodesy, physics, acoustics, optics and pharmacokinetics routing

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.

| Top-level JSON key | task_id |
| --- | --- |
| `"enu_transform"` | `std-enu-local-tangent-transform` |
| `"gdt_pos"` | `std-gdt-true-position-bonus` |
| `"hwe_test"` | `std-hardy-weinberg-chi-square` |
| `"hx_lmtd"` | `std-heat-exchanger-lmtd-ntu` |
| `"hvac_duct"` | `std-hvac-duct-friction-ashrae` |
| `"manning_flow"` | `std-hydrology-manning-open-channel` |
| `"iir_biquad"` | `std-iir-biquad-bilinear-coeffs` |
| `"gum_uncert"` | `std-measurement-uncertainty-gum` |
| `"spc_xbar_r"` | `std-spc-xbar-r-cpk-process-cap` |
| `"opamp_calc"` | `std-opamp-gain-noise-stability` |
| `"optics_calc"` | `std-optics-snell-fresnel-thinlens` |
| `"pk_auc"` | `std-pharmacokinetic-auc-half-life` |
| `"photometry"` | `std-photometry-lux-lumen-candela` |
| `"fda_iu"` | `std-fda-dietary-supplement-iu-mcg` |
| `"vincenty_geo"` | `std-geodesic-vincenty-dist-az` |
| `"geojson_bbox"` | `std-geojson-spatial-index-bbox` |

## Examples

Input
{"photometry":{"lumens":1000,"beam_angle_deg":60,"distance_m":2.0,"reflectance":0.8}}

Output
{"task_id":"std-photometry-lux-lumen-candela","input":{"photometry":{"lumens":1000,"beam_angle_deg":60,"distance_m":2.0,"reflectance":0.8}}}

Input
{"fda_iu":{"nutrient":"vitamin_d","op":"iu_to_metric","value":2000}}

Output
{"task_id":"std-fda-dietary-supplement-iu-mcg","input":{"fda_iu":{"nutrient":"vitamin_d","op":"iu_to_metric","value":2000}}}

Input
{"manning_flow":"raw"}

Output
{"task_id":"std-hydrology-manning-open-channel","input":{"manning_flow":"raw"}}
