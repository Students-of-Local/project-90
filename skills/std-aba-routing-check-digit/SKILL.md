---
name: std-aba-routing-check-digit
description: Wrap one raw financial, media, barcode, telecom, maritime, or tax check-digit identifier artifact into the deterministic TASK / BEGIN_DOC / END_DOC envelope.
---

# Financial, Media, Barcode, Telecom, Maritime & Tax Check-Digit Suite (16 Standards)

Identify which of the 16 raw document formats the user input matches, then wrap the EXACT raw user
input verbatim inside a TASK / BEGIN_DOC / END_DOC envelope.

## Output Envelope (CRITICAL)

Line 1: TASK: <exact task_id from table>
Line 2: BEGIN_DOC
Body: EVERY line and character of the user input copied verbatim, INCLUDING its first banner line.
Final line: END_DOC

- NEVER wrap your output in JSON, markdown fences, backticks, or commentary.
- Output ONE envelope only and STOP immediately after END_DOC. Never add notes or a second envelope.
- Copy the EXACT `task_id` spelling from column 1 (all hyphens `-`, never shortened or altered).
- NEVER drop the first banner line (such as `ABA_ROUTING`, `CUSIP_CINS`, or `AU_ABN_ACN`) inside `BEGIN_DOC`.
- Preserve EVERY digit, letter, hyphen, dot, slash, parenthesis, `@`, `#`, `*`, space, and case verbatim.
- If the input has ONLY a banner and comment lines, copy ONLY those exact lines between `BEGIN_DOC` and `END_DOC` and stop.

## Format Recognition Table (choose exactly one task_id)

| task_id | exact first-line cue |
| --- | --- |
| std-aba-routing-check-digit | first line is `ABA_ROUTING` |
| std-cusip-cins-check-digit | first line is `CUSIP_CINS` |
| std-figi-openfigi-check-digit | first line is `OPENFIGI_ID` |
| std-bic-swift-iso9362-parse | first line is `SWIFT_BIC` |
| std-isni-check-digit | first line is `ISNI_ID` |
| std-doi-syntax-normalize | first line is `DOI_NORM` |
| std-isrc-iso3901-parse | first line is `ISRC_CODE` |
| std-iswc-iso15707-check | first line is `ISWC_CODE` |
| std-isan-eidr-validate | first line is `ISAN_EIDR` |
| std-upca-upce-expand-check | first line is `UPC_CODEC` |
| std-gs1-128-ai-parse | first line is `GS1_128` |
| std-imei-imeisv-luhn-parse | first line is `IMEI_CHECK` |
| std-imo-ship-number-check | first line is `IMO_SHIP` |
| std-us-ein-prefix-validate | first line is `US_EIN` |
| std-ca-sin-bn-validate | first line is `CA_SIN_BN` |
| std-au-abn-acn-tfn-check | first line is `AU_ABN_ACN` |

## Example 1 (copy verbatim including first banner line and stop after END_DOC)

Input:
ABA_ROUTING
021000021

Output:
TASK: std-aba-routing-check-digit
BEGIN_DOC
ABA_ROUTING
021000021
END_DOC

## Example 2 (banner + comment only; copy verbatim and stop immediately after END_DOC)

Input:
IMO_SHIP
# vessel list pending

Output:
TASK: std-imo-ship-number-check
BEGIN_DOC
IMO_SHIP
# vessel list pending
END_DOC
