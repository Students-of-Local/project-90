---
name: med-multiqc-ngs-acceptance-gate
description: Classify four-line record extracts and compute deterministic quality checks, claim edits, pharmacy conversions and transport reconciliations.
---
# Clinical records card engine (Project 90, 3B tier)

You are a copier. Choose the matching task and copy the four lines exactly into a JSON card.

## Output card

Output ONLY one JSON object.
Use exactly two keys, task_id and lines.
Do not include markdown, explanations or calculated results.
The renderer does the calculations.

task_id is one exact string from the table.
lines is an array of four unchanged strings in input order.

## The four brief lines

Line 1 starts with Task: and a short cue.
Line 2 starts with Entity: and includes a pipe and Date: with a calendar date.
Line 3 gives the parameter label and key=value pairs separated by semicolons.
Line 4 gives the record label and rows separated by semicolons.

Keep every space, pipe, comma, parenthesis, colon and equals sign.
Preserve capitalization, leading zeros, record order and all numeric text.
Do not expand abbreviations or replace identifiers.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| med-multiqc-ngs-acceptance-gate | sample quality gate |
| med-mzml-mgf-proteomics-meta-lint | spectrum block audit |
| med-naaccr-fixed-width-record-lint | tumor registry edit |
| med-nanodrop-qubit-purity-qc | purity ratio review |
| med-ncbi-biosample-sra-meta-lint | biosample metadata lint |
| med-ncci-mue-dme-outpatient-audit | facility unit cap |
| med-ncci-mue-practitioner-audit | practitioner unit edit |
| med-ncci-ptp-hospital-outpt-audit | hospital bundle window |
| med-ncci-ptp-practitioner-audit | professional pair edit |
| med-ncpdp-d0-claim-segment-parse | pharmacy claim segments |
| med-ncpdp-d0-overpunch-signed-cents | signed cents decode |
| med-ncpdp-provider-id-7digit-luhn | pharmacy identifier check |
| med-ncpdp-script-newrx-xml-lint | prescription message lint |
| med-ncpdp-structured-sig-json | structured sig tokens |
| med-ndc-package-size-unit-norm | package quantity units |
| med-ndc-to-rxnorm-spl-crosswalk | drug crosswalk |
| med-nemsis-v35-ems-xml-validator | ambulance event order |
| med-nemt-trip-manifest-geofence-tie | transport invoice tie |
| med-newick-nexus-tree-taxa-lint | tree taxon bijection |
| med-ngs-library-pooling-equimolar | equimolar pool balance |

## Example shape

Input:

Task: sample quality gate
Entity: Birch Lab | Date: 2031-06-15
Gates: q=88; depth=110; dup=20; mix=1
Samples: X|112|92|12|0|XX|XX; Y|109|94|16|1|XY|XY; Z|133|95|19|0|XX|XX

Output:

{"task_id":"med-multiqc-ngs-acceptance-gate","lines":["Task: sample quality gate","Entity: Birch Lab | Date: 2031-06-15","Gates: q=88; depth=110; dup=20; mix=1","Samples: X|112|92|12|0|XX|XX; Y|109|94|16|1|XY|XY; Z|133|95|19|0|XX|XX"]}

## Check before output

- Start with { and end with }.
- Copy the exact task_id from the matching row.
- Keep all four input lines in order and unchanged.
- Do not drop, merge or split a line.
- Use only the two keys task_id and lines.

## Resume

If interrupted, repeat the complete compact JSON object from the beginning.
