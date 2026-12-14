# SECDED, fixed point, real FFT, thermal resistance, units, dates and rates

Wrap the unmodified input payload in a single deterministic envelope so `scripts/render.py` computes the exact JSON report.

## Output format

Emit only these four parts and stop immediately after `END_DOC`:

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

1. Line 1 is ALWAYS `TASK: <exact task_id>`. Line 2 is ALWAYS `BEGIN_DOC` alone on its own line (followed by a newline).
2. Copy every character of the input verbatim starting on line 3.
3. Stop immediately after `END_DOC`.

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
{"rates":["25%","0.25","2500 bps"]}

Output:
TASK: std-percentage-ratio-normalize
BEGIN_DOC
{"rates":["25%","0.25","2500 bps"]}
END_DOC

Input:
{"geometry":"planar","t_in_c":10,"t_out_c":0,"layers":[[-0.5,0.4]]}

Output:
TASK: std-conduction-convection-rvalue
BEGIN_DOC
{"geometry":"planar","t_in_c":10,"t_out_c":0,"layers":[[-0.5,0.4]]}
END_DOC
