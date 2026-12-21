---
name: ble-gatt-profile-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| BLE service & characteristic spec to valid 16/128-bit UUID GATT JSON | `ble-gatt-profile-lint` |
| CAN-bus DBC message/signal definitions to bit-overlap & bounds audit | `can-dbc-bitpack-audit` |
| Board I2C sensor list + ADDR straps to collision-free 7-bit address map | `i2c-bus-address-audit` |
| Sleep uA, active mA, duty cycle & battery mAh to exact field-life days | `iot-battery-life-budget` |
| arm-none-eabi-size / .map summary + MCU limits to Flash/RAM headroom JSON | `linker-flash-ram-budget` |
| STM32/ESP32/RP2040 peripheral spec to zero-collision GPIO pinmux JSON | `mcu-pinmux-conflict-check` |
| Modbus RTU/TCP holding-register CSV to address-overlap & CRC-16 check | `modbus-register-map-lint` |
| Trace amps, copper oz (1/2 oz) & temp rise C to IPC-2221 trace width | `pcb-trace-width-ipc2221` |
| MCU clock Hz + target PWM freq/resolution to exact PSC & ARR registers | `pwm-timer-prescaler-calc` |
| Motor step angle, microstepping, pulley teeth/leadscrew to steps/mm JSON | `stepper-steps-per-mm` |
| Sensor bandwidth Hz, ADC sample rate & impedance to RC filter & DMA math | `sw-fw-adc-antialias-rc-calc` |
| Cellular/BLE AT-command grammar to URC interleave & overflow test suite | `sw-fw-at-modem-parser-vectors` |
| Building-automation BACnet/DNP3 point-list CSV to object-ID & scale QA | `sw-fw-bacnet-dnp3-point-lint` |
| BLE advertising interval ms, TX dBm & payload bytes to uA & scan lag | `sw-fw-ble-adv-interval-power-calc` |
| Li-Ion/LiFePO4 cell specs + series count + shunt mOhm to BMS LUT JSON | `sw-fw-bms-cell-cutoff-lut` |
| KiCad/Altium raw BOM CSV + build qty to consolidated MPN order sheet | `sw-fw-bom-consolidation-attrition` |
| Firmware binary image + header spec to corrupted-OTA test vector pack | `sw-fw-boot-fault-injection-vecs` |
| MCU BOR threshold option bytes + Flash V_prog_min to brownout proof | `sw-fw-brownout-flash-voltage-qa` |
| Buck V_in, V_out, I_load, f_sw & L_uH to ripple current & Isat margin | `sw-fw-buck-inductor-ripple-calc` |
| Embedded C struct bitfields (int a:3;) to endianness & ABI hazard audit | `sw-fw-c-bitfield-portability-lint` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields — if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
