---
name: class-schedule-credit-check
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Selected course sections (days/times/credits) to zero-overlap schedule .ics | `class-schedule-credit-check` |
| Reporting unit carrying value vs DCF/market fair value to ASC 350 test | `fin-gl-goodwill-impair-asc350` |
| Foreign non-monetary TB balances + CPI index series to IAS 29 restatement | `fin-gl-ias29-hyperinflation-adj` |
| NACHA ACH flat file (1/5/6/7/8/9 records) to entry-hash & batch-sum proof | `fin-gl-nacha-control-hash-audit` |
| Correspondent Nostro statement vs internal Vostro ledger to break aging | `fin-gl-nostro-vostro-break-log` |
| ISO 20022 pain.001 SEPA credit-transfer XML to NbOfTxs, CtrlSum & IBAN | `fin-gl-sepa-pain001-xml-check` |
| IRS Form 1098-T Box 1/5 + student ledger payments to AOTC/LLC eligible cents | `gov-edu-1098t-box1-box5-aotc` |
| 529 1099-Q distributions + bursar/textbook/housing receipts to qualified tie-out | `gov-edu-529-qualified-expense-tie` |
| Engineering/pre-med transcript vs ABET/AAMC rules to lab-hour & credit audit | `gov-edu-abet-premed-prereq-audit` |
| End-of-term student GPA & attempted credits CSV to Dean's List/Probation status | `gov-edu-academic-standing-eval` |
| External port bus voltages + TVS diode specs to VRWM & Vclamp margin | `sw-fw-esd-tvs-standoff-check` |
| ESP-IDF sdkconfig production profile to Secure Boot, Flash Enc & JTAG QA | `sw-fw-espidf-sdkconfig-security` |
| Ethernet MAC/PHY init config + OUI MAC table to RMII & unicast lint | `sw-fw-eth-phy-mdio-mac-audit` |
| PoE PD class (802.3af/at/bt), cable ohm & DC-DC eff % to PSE budget | `sw-fw-ethernet-poe-class-budget` |
| Board rails, test points & bus sensors to ordered factory test-jig JSON | `sw-fw-factory-ict-jig-sequence` |
| Zephyr prj.conf + Kconfig dependency tree to unmet-symbol & drift audit | `sw-fw-zephyr-kconfig-dep-audit` |
| Deployed 2.4GHz Wi-Fi AP channels + Zigbee/Thread PANs to clean channel | `sw-fw-zigbee-channel-coex-map` |
| Peripheral clock Hz + baud rate to divisor & exact % timing error | `uart-baud-error-check` |
| V_in, target V_out & current budget to standard E24/E96 R1/R2 pair | `voltage-divider-e96-pick` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
