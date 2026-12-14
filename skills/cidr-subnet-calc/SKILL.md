---
name: cidr-subnet-calc
description: Wrap one raw network, identifier, financial, healthcare, or calendar artifact into the deterministic TASK / BEGIN_DOC / END_DOC envelope for exact verification and conversion.
---

# Network, Identifier, Financial & Calendar Standards Suite

Identify which of the 12 raw document formats the user input matches, then wrap the EXACT raw user
input verbatim inside a TASK / BEGIN_DOC / END_DOC envelope.

## Output Envelope (CRITICAL)

Line 1: TASK: <exact task_id from table>
Line 2: BEGIN_DOC
Body: EVERY line and character of the user input copied verbatim, INCLUDING its first banner line.
Final line: END_DOC

- NEVER wrap your output in JSON, markdown fences, backticks, or commentary.
- Output ONE envelope only and STOP immediately after END_DOC. Never add notes or a second envelope.
- Copy the EXACT `task_id` spelling from column 1 (all hyphens `-`, never shortened or altered).
- NEVER drop the first banner line (such as `CIDR_PLAN`, `GTIN_CODES`, or `NPI_RECORDS`) inside `BEGIN_DOC`.
- Preserve EVERY symbol verbatim: `#`, `/`, `:`, `-`, spaces, digits, and case.
- If the input has ONLY a banner and comment lines, copy ONLY those exact lines between `BEGIN_DOC` and `END_DOC` and stop.

## Format Recognition Table (choose exactly one task_id)

| task_id | exact first-line cue |
| --- | --- |
| cidr-subnet-calc | first line is `CIDR_PLAN` |
| ipv6-canonical-text | first line is `IPV6_LITERALS` |
| mac-eui48-normalize | first line is `MAC_ADDRESSES` |
| isbn-10-13-convert | first line is `ISBN_RECORDS` |
| issn-check-digit | first line is `ISSN_RECORDS` |
| gtin-check-digit | first line is `GTIN_CODES` |
| iban-normalize-validate | first line is `IBAN_RECORDS` |
| isin-check-digit | first line is `ISIN_CODES` |
| lei-validate-extract | first line is `LEI_FILING` |
| npi-check-digit | first line is `NPI_RECORDS` |
| ndc-10-to-11 | first line is `NDC_CODES` |
| iso-week-date | first line is `ISO_WEEK_DATES` |

## Example 1 (copy verbatim including first banner line and stop after END_DOC)

Input:
NPI_RECORDS
1000000004

Output:
TASK: npi-check-digit
BEGIN_DOC
NPI_RECORDS
1000000004
END_DOC

## Example 2 (banner + comment only; copy verbatim and stop immediately after END_DOC)

Input:
GTIN_CODES
# no codes queued

Output:
TASK: gtin-check-digit
BEGIN_DOC
GTIN_CODES
# no codes queued
END_DOC
