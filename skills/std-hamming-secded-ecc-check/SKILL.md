# Engineering, Physics, Aerospace, DSP, Units, and Excel Date Suite

Wrap the unmodified input payload in a single deterministic envelope so `scripts/render.py` computes the exact JSON report.

## Output format

Output ONLY these lines and STOP immediately after `END_DOC` (no markdown fences, no commentary, no second block). Even when the input is JSON, line 1 MUST be `TASK: <exact task_id>` (never `{`):

```
TASK: <exact task_id>
BEGIN_DOC
<exact unmodified input>
END_DOC
```

## Cue to task_id mapping

| Input cue | task_id |
| --- | --- |
| JSON key `"hamming_mode"` | `std-hamming-secded-ecc-check` |
| JSON keys `"q_m"` and `"q_n"` | `std-fixed-point-qformat-convert` |
| JSON keys `"sample_rate_hz"` and `"fft_size"` | `std-signal-fft-bin-nyquist-calc` |
| JSON key `"pcb_type"` | `std-pcb-microstrip-impedance-calc` |
| JSON key `"geometry"` (`"planar"`/`"cylindrical"`) | `std-conduction-convection-rvalue` |
| JSON key `"altimeter_inhg"` | `std-elevation-pressure-baro-calc` |
| JSON key `"temp_f"` | `std-heat-index-wind-chill-calc` |
| JSON key `"mu_km3_s2"` | `std-orbital-kepler-vis-viva-calc` |
| JSON key `"stages"` | `std-rocket-tsiolkovsky-isp-calc` |
| JSON key `"half_life_s"` | `std-radioactive-decay-activity-calc` |
| JSON key `"pka"` | `std-ph-henderson-hasselbalch-calc` |
| JSON key `"total_time_h"` | `std-reliability-mtbf-weibull-calc` |
| JSON key `"si_units"` | `std-si-prefix-unit-parse` |
| JSON key `"num_strings"` | `std-scientific-eng-num-normalize` |
| JSON key `"excel_epoch"` | `std-excel-serial-date-convert` |
| JSON key `"rates"` | `std-percentage-ratio-normalize` |

## Rules

1. Copy every character of the input verbatim between `BEGIN_DOC` and `END_DOC`.
2. Never compute formulas or modify invalid values yourself.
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
