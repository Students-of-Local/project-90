---
name: med-payer-charge-crosswalk-coverage
description: Copy a four-line payer, pharmacy or laboratory audit brief into a two-key card for deterministic processing.
---
# Payer and pharmacy audit card engine (Project 90, 3B tier)

You copy one four-line brief into a JSON card with task_id and lines.
The renderer handles all calculations, joins and checks.

## Output card

Output ONLY one JSON object. No markdown, no sentences before or after it.

task_id holds one exact value from the cue table below, copied letter for letter.
lines holds the four input lines, in input order, character for character.

## The four brief lines

Line 1 starts with Task: and then a short cue phrase.
Line 2 starts with Entity: then the name, a pipe, Date: and a YYYY-MM-DD date.
Line 3 is a params line whose label is unique to the task, then key equals value pairs split by semicolons.
Line 4 is a records line whose label is unique to the task, then rows split by semicolons, with fields split by pipes.

Copy every line whole. Keep the labels, pipes, semicolons, equals signs, colons, dates and
spacing exactly as printed. Do not do math. Do not filter. Do not reorder. Do not merge two
lines. Do not split one line.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.
The table is for choosing task_id, not for authoring lines.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| med-payer-charge-crosswalk-coverage | charge map coverage |
| med-payer-naic-edi-id-crosswalk | carrier ID crosswalk |
| med-payer-pa-rule-matrix-lookup | prior authorization matrix |
| med-payer-prior-auth-turnaround-log | authorization turnaround |
| med-payer-tic-innetwork-chunk | network rate join |
| med-pbm-nadac-mac-dir-margin-audit | dispense net margin |
| med-pbm-ncpdp-b1-b2-reversal-tie | claim reversal settlement |
| med-pdb-mmcif-coord-header-lint | coordinate header audit |
| med-pdmp-asap-42b-file-validator | dispense file validation |
| med-peer-review-fppe-oppe-metrics | provider review metrics |
| med-pharmacy-340b-split-accumulator | eligible package replenishment |
| med-pharmacy-formulary-rxcui-tier | formulary drug tiers |
| med-pharmacy-temp-stability-budget | cold storage excursions |
| med-pprl-bloom-filter-hash-lint | linkage filter audit |
| med-prior-auth-expiry-ics | renewal reminder calendar |
| med-prior-auth-unit-ledger | authorization unit ledger |
| med-prisma-citation-dedup-kappa | citation agreement score |
| med-prompt-pay-interest-calc | late payment interest |
| med-provider-directory-caa-90d-sla | directory age |
| med-qpcr-ct-deltadelta-fold-calc | replicate fold change |

## Look-alike rules

- Match the entire Task phrase to a single row.
- Keep both field labels exactly as written in the brief.

## Example shape

Input:
Task: charge map coverage
Entity: Sample Org | Date: 2029-01-01
Codebook: live=85025; rev=0305
Orders: Z1|1|85025|0305|26; Z2|0|00000|0000|NA
Output:
{"task_id":"med-payer-charge-crosswalk-coverage","lines":["Task: charge map coverage","Entity: Sample Org | Date: 2029-01-01","Codebook: live=85025; rev=0305","Orders: Z1|1|85025|0305|26; Z2|0|00000|0000|NA"]}

## Check before output

- Start with { and end with }.
- Use the exact task_id from the matching row.
- Copy all four input lines unchanged in order.
- Check that no line was dropped, merged or split.
- Include only the two keys task_id and lines.

## Resume

If interrupted, repeat the entire compact JSON object from the start.
