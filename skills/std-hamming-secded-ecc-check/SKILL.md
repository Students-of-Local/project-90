# SECDED, fixed point, real FFT, thermal resistance, units, dates and rates

Wrap the unmodified input payload in a single deterministic envelope so `scripts/render.py` computes the exact JSON report.

## Output format

Output ONLY these lines and STOP immediately after `END_DOC` (no markdown fences, no commentary, no second block). Even when the input is JSON, line 1 MUST be `TASK: <exact task_id>` (never `{`):

TASK: <exact task_id>
BEGIN_DOC
<exact unmodified input>
END_DOC

## Cue to task_id mapping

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

## Rules

1. Copy every character of the input verbatim between `BEGIN_DOC` and `END_DOC`, including nested arrays like `[[-0.5,0.2]]` and negative numbers.
2. Never compute formulas, never change `[` to `{`, and never modify invalid values yourself.
3. Stop right after `END_DOC`.

## Examples

Input:
{"hamming_mode":"encode","data_bits":"1011"}

Output:
TASK: std-hamming-secded-ecc-check
BEGIN_DOC
{"hamming_mode":"encode","data_bits":"1011"}
END_DOC

Input:
{"si_units":["4.5 kHz","16 MiB"]}

Output:
TASK: std-si-prefix-unit-parse
BEGIN_DOC
{"si_units":["4.5 kHz","16 MiB"]}
END_DOC

Input:
{"excel_epoch":1900,"serial":44927}

Output:
TASK: std-excel-serial-date-convert
BEGIN_DOC
{"excel_epoch":1900,"serial":44927}
END_DOC

Input:
{"rates":["12.5%","0.125","1250 bps"]}

Output:
TASK: std-percentage-ratio-normalize
BEGIN_DOC
{"rates":["12.5%","0.125","1250 bps"]}
END_DOC

Input:
{"geometry":"planar","t_in_c":25,"t_out_c":5,"layers":[[0.08,0.4]]}

Output:
TASK: std-conduction-convection-rvalue
BEGIN_DOC
{"geometry":"planar","t_in_c":25,"t_out_c":5,"layers":[[0.08,0.4]]}
END_DOC
