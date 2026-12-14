# Physics, aerospace, geodesy, chemistry, RF, reliability, forecasting and similarity routing

Return one JSON object with exactly two keys.
Choose `task_id` from the table using the original top-level key, even for empty or null values.
Set `input` to the complete original JSON object. Preserve all nested keys, strings, numbers, out-of-range coordinates, and array elements verbatim.

| Top-level JSON key | task_id |
| --- | --- |
| `"codata_calc"` | `std-codata-2022-constants-calc` |
| `"baro_altitude"` | `std-elevation-pressure-baro-calc` |
| `"geohash_op"` | `std-geohash-encode-decode-bbox` |
| `"weather_thermal"` | `std-heat-index-wind-chill-calc` |
| `"orbital_kepler"` | `std-orbital-kepler-vis-viva-calc` |
| `"pcb_impedance"` | `std-pcb-microstrip-impedance-calc` |
| `"buffer_ph"` | `std-ph-henderson-hasselbalch-calc` |
| `"decay_activity"` | `std-radioactive-decay-activity-calc` |
| `"reliability_calc"` | `std-reliability-mtbf-weibull-calc` |
| `"rocket_stages"` | `std-rocket-tsiolkovsky-isp-calc` |
| `"ucum_dim"` | `std-si-ucum-dimensional-check` |
| `"survey_traverse"` | `std-surveying-traverse-compass-rule` |
| `"crs_audit"` | `std-crs-epsg-axis-order-audit` |
| `"corridor_check"` | `std-geofence-buffer-corridor-check` |
| `"holt_smooth"` | `std-exponential-smoothing-holt` |
| `"entity_similarity"` | `std-entity-jaro-winkler-match` |

## Examples

Input
{"codata_calc":{"mode":"photon","wavelength_m":5e-7}}

Output
{"task_id":"std-codata-2022-constants-calc","input":{"codata_calc":{"mode":"photon","wavelength_m":5e-7}}}

Input
{"ucum_dim":{"lhs":"N","rhs":"kg.m/s2"}}

Output
{"task_id":"std-si-ucum-dimensional-check","input":{"ucum_dim":{"lhs":"N","rhs":"kg.m/s2"}}}

Input
{"corridor_check":{"mode":"geodesic","buffer_m":10,"corridor":[[10,210],[10,20]],"waypoints":[{"ts":"w0","pt":[10,20]}]}}

Output
{"task_id":"std-geofence-buffer-corridor-check","input":{"corridor_check":{"mode":"geodesic","buffer_m":10,"corridor":[[10,210],[10,20]],"waypoints":[{"ts":"w0","pt":[10,20]}]}}}
