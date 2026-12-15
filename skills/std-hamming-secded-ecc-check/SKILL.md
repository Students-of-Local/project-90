# Numeric, signal, thermal, unit, date and rate routing

Return one JSON object with exactly two keys.
Choose `task_id` from the table using the original top-level keys, even for empty or null values.
Set `input` to the complete original JSON object. Preserve all nested fields, strings, numbers, and array order verbatim.

| Input cue | task_id |
| --- | --- |
| JSON key `"hamming_mode"` | `std-hamming-secded-ecc-check` |
| JSON keys `"q_m"` and `"q_n"` | `std-fixed-point-qformat-convert` |
| JSON keys `"sample_rate_hz"` and `"fft_size"` | `std-signal-fft-bin-nyquist-calc` |
| JSON key `"geometry"` (`"planar"`/`"cylindrical"`) | `std-conduction-convection-rvalue` |
| JSON key `"si_units"` | `std-si-prefix-unit-parse` |
| JSON key `"num_strings"` | `std-scientific-eng-num-normalize` |
| JSON key `"excel_epoch"` | `std-excel-serial-date-convert` |
| JSON key `"rates"` | `std-percentage-ratio-normalize` |

## Examples

Input
{"hamming_mode":"encode","data_bits":"1011"}

Output
{"task_id":"std-hamming-secded-ecc-check","input":{"hamming_mode":"encode","data_bits":"1011"}}

Input
{"rates":["25%","0.25","2500 bps"]}

Output
{"task_id":"std-percentage-ratio-normalize","input":{"rates":["25%","0.25","2500 bps"]}}

Input
{"geometry":"planar","t_in_c":10,"t_out_c":0,"layers":[[-0.5,0.4]]}

Output
{"task_id":"std-conduction-convection-rvalue","input":{"geometry":"planar","t_in_c":10,"t_out_c":0,"layers":[[-0.5,0.4]]}}
