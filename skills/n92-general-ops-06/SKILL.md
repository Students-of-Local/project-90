---
name: n92-general-ops-06
description: Route casework, transcripts, NACHA ACH, ISO 20022, OFX/QFX, HL7 v2, FHIR R4, SWIFT MT940, BibTeX/RIS/CSL, and ICS memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 General Ops 06

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Collect supplementary information needed to assist client | `onet-242-collect-supplementary-assist-client-employment` |
| Determine clients' eligibility for financial assistance | `onet-254-clients-eligibility-financial-assistance` |
| Identify environmental impediments to client or patient progress through interviews and review of patient records | `onet-264-identify-environmental-impediments-client-patient` |
| Monitor, evaluate, and record client progress according to measurable goals described in treatment and care plan | `onet-267-monitor-evaluate-record-client-progress` |
| Monitor, evaluate, and record client progress with respect to treatment goals | `onet-276-monitor-evaluate-record-client-progress` |
| Submit reports and review reports or problems with superior | `onet-3757-submit-reports-review-reports-problems` |
| Complete and maintain accurate records or reports regarding the patients' histories and progress | `onet-5584-complete-maintain-accurate-records-reports` |
| Develop, implement, or evaluate public education, prevention, or health promotion programs | `onet-5602-develop-implement-evaluate-public-education` |
| Review transcripts to ensure that students meet graduation or college entrance requirements | `onet-5631-review-transcripts-students-meet-graduation` |
| Maintain case files that include activities, progress notes, evaluations, and recommendations | `onet-9187-maintain-case-files-include-progress` |
| Monitor and record clients' progress to ensure that goals and objectives are met | `onet-9200-monitor-record-clients-progress-goals` |
| Prepare and maintain records and case files, including documentation | `onet-9202-prepare-maintain-records-case-files` |
| NACHA ACH payment file (94-char lines) to entry-hash & balanced-sum audit | `nacha-ach-file-audit` |
| ISO 20022 camt.053/pain.001 XML to cent-reconciled transaction CSV | `iso20022-camt053-parse` |
| Bank OFX/QFX/QIF download to deduplicated FITID-keyed CSV | `ofx-qfx-to-csv` |
| Raw HL7 v2 pipe-delimited message to structured MSH/PID/OBX JSON | `hl7v2-message-to-json` |
| FHIR R4 Bundle JSON to required-element & fullUrl reference-integrity audit | `fhir-r4-bundle-lint` |
| SWIFT MT940 bank statement text to reconciled multi-currency JSON | `swift-mt940-reconcile` |
| BibTeX / RIS / CSL-JSON bibliography lossless cross-format conversion | `csl-bibtex-ris-convert` |
| Broken .ics calendar file to strict RFC 5545 CRLF & 75-octet folded .ics | `ics-rfc5545-sanitize` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a|b"`) -> JSON string `"a|b"` with NO inner backslash quotes (never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
