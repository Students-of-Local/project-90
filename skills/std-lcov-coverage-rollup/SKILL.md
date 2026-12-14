---
name: std-lcov-coverage-rollup
description: Parse and audit raw LCOV, logfmt, LOINC, LCC, LCCN, SPDX headers, logrotate archives, LaTeX/BibTeX, US statutory citations, and SWIFT MT700 documents.
---

# Data Standards Raw Document Suite (Project 90, <= 3B Tier)

Identify which of the 10 document formats the user input matches, then wrap the EXACT raw user
input verbatim inside a TASK / BEGIN_DOC / END_DOC envelope. A deterministic parser performs all
domain validation, check-digit math, sorting, extraction, and reporting.

## Output Envelope (CRITICAL)

Line 1: TASK: <exact task_id from table>
Line 2: BEGIN_DOC
Body: EVERY line and character of the user input copied verbatim, unchanged.
Final line: END_DOC

- NEVER output JSON, markdown fences, backticks, or commentary.
- NEVER alter spaces, punctuation, quotes, backslashes, tabs, case, or line breaks in the body.
- NEVER add or duplicate lines, and NEVER copy any example text into your output.
- If a section or marker has nothing after it (an empty or incomplete section), copy only the
  given lines and stop immediately at END_DOC; NEVER invent or complete missing entries.

## Format Recognition Table (choose exactly one task_id)

| task_id | raw document cue |
|---|---|
| std-lcov-coverage-rollup | starts with TN: or SF: or contains end_of_record |
| std-logfmt-kv-parse | key=value log lines (no header banner) |
| std-loinc-mod10-check-digit | first line is LOINC_CODES |
| std-lcc-callnumber-shelf-sort | first line is LCC_CALL_NUMBERS |
| std-lccn-permalinks-normalize | first line is LCCN_IDS |
| std-license-header-copyright-audit | first line starts with ALLOWED_SPDX: |
| std-log-rotation-archive-manifest | first line starts with AS_OF: |
| std-latex-aux-bbl-cite-extract | first line is % TEX or % BIB |
| std-legislation-statute-cite-extract | first line is MEMO |
| std-letter-of-credit-mt700-extract | lines start with SWIFT tags :20: :31D: :32B: |

## Example 1

Input:
SAMPLE_BANNER
alpha=1 msg="hello \"world\"" flag

Output:
TASK: std-logfmt-kv-parse
BEGIN_DOC
SAMPLE_BANNER
alpha=1 msg="hello \"world\"" flag
END_DOC

## Example 2 (incomplete or empty section: do NOT invent missing lines)

Input:
% PART_A
alpha
% PART_B

Output:
TASK: std-latex-aux-bbl-cite-extract
BEGIN_DOC
% PART_A
alpha
% PART_B
END_DOC

## Resume

If the script prints a FIX line naming another task_id, update TASK: to that exact task_id and
keep the exact raw user input unchanged between BEGIN_DOC and END_DOC.
