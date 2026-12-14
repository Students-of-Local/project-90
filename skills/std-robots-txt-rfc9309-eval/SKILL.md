---
name: std-robots-txt-rfc9309-eval
description: Parse and audit raw robots.txt, security.txt, RFC 3261 SIP/SIPS URIs, PURLs, PEP 440 versions, OpenMetrics, SEDOL, SSCC-18, SNOMED CT, SEPA Creditor IDs, SAM UEI/DUNS/CAGE, and Punycode.
---

# Web, Packaging, Observability, Financial, Healthcare & IDNA Suite (Project 90, <= 3B Tier)

Identify which of the 12 raw document formats the user input matches, then wrap the EXACT raw user
input verbatim inside a TASK / BEGIN_DOC / END_DOC envelope. A deterministic parser performs all
RFC rules, digest verification, check digits, version comparisons, and encoding.

## Output Envelope (CRITICAL)

Line 1: TASK: <exact task_id from table>
Line 2: BEGIN_DOC
Body: EVERY line and character of the user input copied verbatim, unchanged.
Final line: END_DOC

- NEVER wrap your output in an outer JSON object, markdown fences, backticks, or commentary.
- All task_id values use hyphens (`-`), NEVER underscores (`_`). Copy the exact task_id spelling.
- Preserve EVERY symbol verbatim: `#`, `*`, `$`, `+`, `~`, `=`, `%`, `@`, `?`, `/`, `:`, `{`, `}`,
  `"`, `\`, spaces, Unicode characters, case, and blank lines.
- Keep line 1 intact on ONE line; NEVER split a banner line onto two lines.
- NEVER add, drop, or duplicate lines, and NEVER copy any example text into your output.
- If the user input has ONLY a banner or comment lines with no data lines after it, copy ONLY the
  exact given lines between BEGIN_DOC and END_DOC and stop immediately; NEVER invent extra lines.

## Format Recognition Table (choose exactly one task_id)

| task_id | exact first-line cue |
|---|---|
| std-robots-txt-rfc9309-eval | first line is `ROBOTS_EVAL` |
| std-security-txt-rfc9116-lint | first line starts with `SECURITY_TXT_AS_OF:` |
| std-sip-uri-rfc3261-parse | first line is `SIP_URIS` |
| std-purl-package-url-parse | first line is `PURL_LIST` |
| std-pep440-version-sort | first line is `PEP440_AUDIT` |
| std-prometheus-openmetrics-lint | first line starts with `OPENMETRICS` |
| std-sedol-check-digit | first line is `SEDOL_CODES` |
| std-sscc18-gs1-check-digit | first line is `SSCC18_CODES` |
| std-snomed-ct-verhoeff-check | first line is `SCTID_CODES` |
| std-sepa-creditor-id-check | first line is `SEPA_CREDITOR_IDS` |
| std-sam-uei-duns-cage-parse | first line is `FEDERAL_ENTITY_IDS` |
| std-punycode-rfc3492-codec | first line is `PUNYCODE_OPS` |

## Example 1 (preserve #, *, $, %, quotes, and Unicode verbatim)

Input:
SAMPLE_RULES
RULE: /path/*$
ITEM: # EOF

Output:
TASK: std-robots-txt-rfc9309-eval
BEGIN_DOC
SAMPLE_RULES
RULE: /path/*$
ITEM: # EOF
END_DOC

## Example 2 (banner-only or comment-only input: stop immediately at END_DOC)

Input:
SAMPLE_EMPTY_BANNER
# no entries

Output:
TASK: std-sedol-check-digit
BEGIN_DOC
SAMPLE_EMPTY_BANNER
# no entries
END_DOC

## Resume

If the script prints a FIX line, update TASK: to the exact hyphenated task_id from the table and
keep EVERY line and symbol of the user input verbatim between BEGIN_DOC and END_DOC.
