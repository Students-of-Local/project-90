---
name: n91-mfg-qa-01
description: Route freight, trade compliance, EDI X12, GS1 & hazmat memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 Mfg Qa 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| IATA Air Waybill dump to Mod-7 serial check-digit and volumetric weight QA | `mfg-awb-mod7-checkdigit-audit` |
| Commercial Invoice and Packing List CSV pair to SKU and net-gross tie-out | `mfg-packing-list-invoice-tie` |
| US export shipment lines to Schedule B $2,500 AES/EEI filing trigger JSON | `mfg-aes-eei-schedule-b-check` |
| ATA Carnet general list vs re-export scan log to serial and deadline tie-out | `mfg-ata-carnet-serial-reconcile` |
| Foreign Trade Zone admission and withdrawal CSV to FIFO duty-balance ledger | `mfg-ftz-bonded-fifo-ledger` |
| Shipment parties CSV vs SDN/BIS denied-entity list to deterministic match log | `mfg-ofac-sdn-party-screen` |
| EDI X12 810 invoice vs 850 PO and 856 ASN to cent-verified 3-way match | `mfg-edi-810-three-way-match` |
| EDI X12 204 Motor Carrier Load Tender to stop sequence and L11 ref JSON | `mfg-edi-204-load-tender-parse` |
| EDI X12 214 carrier status stream to chronological milestone and detention log | `mfg-edi-214-shipment-status` |
| EDI X12 210 Motor Carrier Freight Invoice to L1 accessorial and rate audit | `mfg-edi-210-freight-bill-audit` |
| EDI X12 820 Remittance Advice to RMR invoice & ADX chargeback cent tie-out | `mfg-edi-820-remittance-deduct` |
| Product master GTIN-8/12/13/14 and SSCC-18 CSV to Mod-10 check-digit QA | `mfg-gs1-gtin-sscc-checkdigit` |
| Chemical SKU list to 49 CFR 172.101 UN-number, class & packing-group audit | `mfg-49cfr-hazmat-table-check` |
| LTL truck manifest hazmat lines to 49 CFR 172.504 placarding trigger JSON | `mfg-49cfr-placard-1001lb-calc` |
| European ADR road route & DG loads to tunnel-code (B/C/D/E) restriction audit | `mfg-adr-tunnel-lq-road-check` |
| Pre-ship battery QC telemetry CSV to <=30% State-of-Charge UN3480 release | `mfg-lithium-soc30-air-gate` |
| Air freight ULD actual kg & build-up list to pivot-weight & over-pivot billing | `mfg-air-uld-pivot-weight-calc` |
| Tractor-trailer axle spacings & axle weights to Federal Bridge Formula B check | `mfg-bridge-formula-b-axle-calc` |
| Boxcar load diagram weights to AAR lateral/longitudinal balance & doorway check | `mfg-aar-rail-boxcar-load-audit` |
| Ocean container BAF, ECA & PSS surcharges to SKU-level pro-rata cost split | `mfg-baf-pss-prorata-alloc` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
