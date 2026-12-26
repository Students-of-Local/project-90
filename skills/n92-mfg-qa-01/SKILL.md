---
name: n92-mfg-qa-01
description: Route freight brokerage, Carmack/COGSA, CDL, IRS 2290, 3PL, BOM, lot-trace, DHR, ITAR, KiCad ERC, stencil & MSL memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Mfg QA 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Freight broker AR customer bills vs AP carrier pay to net margin & quick-pay tie | `mfg-brokerage-load-margin-tie` |
| Damaged cargo claim CSV to Carmack, Warsaw/Montreal 22-SDR & COGSA $500 cap | `mfg-carmack-sdr-claim-cap-calc` |
| Driver Qualification File CSV to DOT med-card, MVR & Clearinghouse expiry log | `mfg-cdl-dqf-medical-expiry` |
| Heavy truck VIN & taxable gross weight CSV to IRS Form 2290 prorated tax | `mfg-irs-2290-hvut-weight-tax` |
| Carrier onboarding MC/DOT + COI + CSA BASIC CSV to dispatch-approved gate | `mfg-carrier-coi-csa-vetting` |
| 3PL WMS receipt/ship/label logs vs VAS invoice to tick-count variance JSON | `mfg-3pl-vas-handling-tieout` |
| Outbound serial/IMEI/UDI scan CSV vs shipment manifest to dup/checkdigit QA | `mfg-serial-imei-udi-scan-qa` |
| SKU bin allocations + VLM/ASRS tray weight/height limits to safe slotting map | `mfg-asrs-vlm-tray-balance` |
| Blanket PO releases & receipts CSV to volume-rebate tier & open balance tie | `mfg-blanket-po-rebate-tieout` |
| Indented multi-level BOM CSV to flattened leaf-part extended quantity list | `mfg-multilevel-bom-flatten-qty` |
| Raw heat/lot receipts + assembly scan logs to forward/backward recall graph | `mfg-lot-genealogy-trace-graph` |
| Configurable product feature matrix + option rules to invalid BOM trap | `mfg-variant-bom-option-rules` |
| Timeclock actuals vs standard routing hours to rate & efficiency variance | `mfg-labor-rate-efficiency-var` |
| Open work orders + stock + inbound PO dates to kitting shortage pegging CSV | `mfg-wo-kit-shortage-pegging` |
| Press/CNC cycle logs + tool regrind limits to preventive tool-change plan | `mfg-tool-life-shot-counter` |
| Medical-device assembly batch records to FDA 21 CFR 820 DHR completeness QA | `mfg-medical-dhr-udi-completeness` |
| Defense CAD/BOM metadata dump to ITAR/CUI technical-data marking audit | `mfg-itar-tdp-marking-audit` |
| KiCad/EDIF netlist dump to single-pin net, power-flag & pin-conflict lint | `mfg-kicad-netlist-erc-lint` |
| SMT pad aperture WxL & stencil thickness to IPC-7525 area-ratio audit | `mfg-stencil-area-ratio-dfm` |
| Reel dry-pack unseal logs + MSL 2..5a levels to exposure & bake-out clock | `mfg-msl-floorlife-bake-clock` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
