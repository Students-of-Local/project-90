---
name: sw-fw-c-header-abi-size-asserts
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Wire/EEPROM C struct definitions to _Static_assert sizeof & offset checks | `sw-fw-c-header-abi-size-asserts` |
| CAN clock MHz + nominal/data kbps + target 80% sample-point to BTR | `sw-fw-canfd-bit-timing-solve` |
| CANopen EDS/DCF node PDO/SDO mapping to COB-ID collision & 8B audit | `sw-fw-canopen-cobid-audit` |
| HSE MHz + MCU PLL M/N/P/Q/R dividers + datasheet bounds to clock proof | `sw-fw-clock-tree-pll-bounds` |
| CMSIS-SVD XML peripheral registers to bit-overlap & mask header gen | `sw-fw-cmsis-svd-bitfield-audit` |
| DAC bits (8/12/16), LUT length & DMA timer Hz to THD & tone freq math | `sw-fw-dac-wavetable-harmonic` |
| MCU/FPGA datasheet power-pin list vs schematic cap table to gap report | `sw-fw-decoupling-cap-pin-audit` |
| Zephyr/Linux .dts devicetree overlay to reg, IRQ & phandle check | `sw-fw-devicetree-dts-conflict` |
| Cortex-M7/A53 DMA buffer structs & linker attrs to 32-byte align audit | `sw-fw-dma-cacheline-align-check` |
| Concurrent MCU DMA stream channels, bursts & rates to AHB starvation QA | `sw-fw-dma-prio-arbiter-audit` |
| Non-volatile config field schema + EEPROM page bytes to versioned layout | `sw-fw-eeprom-endian-crc-layout` |
| arm-none-eabi-nm -S ELF symbol dump to non-const SRAM array bloat audit | `sw-fw-elf-ram-bloat-audit` |
| Board clock/PWM/DC-DC frequencies MHz to odd-harmonic FCC band hits | `sw-fw-emc-clock-harmonics-table` |
| Quadrature encoder PPR, max RPM & 16/32-bit timer Hz to overflow math | `sw-fw-encoder-rpm-timer-calc` |
| N hardware revisions + 1% resistor ladder + ADC bits to band LUT | `sw-fw-hwrev-adc-strap-ladder` |
| I2C bus capacitance pF, Vdd & speed (100/400/1000kHz) to Rp min/max | `sw-fw-i2c-rise-time-pullup-calc` |
| Intel HEX (.hex) / Motorola S-Record (.srec) dump to checksum & gap JSON | `sw-fw-ihex-srec-verify-convert` |
| KiCad schematic/netlist XML/S-expr to single-pin net & power-rail audit | `sw-fw-kicad-netlist-erc-audit` |
| GNU ld linker script MEMORY blocks to region overlap & align proof | `sw-fw-ld-linker-overlap-audit` |
| LDO V_in_min, V_out, I_max, dropout mV & PSRR to stability & dissipation | `sw-fw-ldo-dropout-ripple-audit` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
