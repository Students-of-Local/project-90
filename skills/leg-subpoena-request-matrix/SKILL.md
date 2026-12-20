---
name: leg-subpoena-request-matrix
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Subpoena Duces Tecum numbered requests + production log to response map | `leg-subpoena-request-matrix` |
| Limitation of liability text to general cap, super-cap & carve-outs JSON | `leg-supercap-carveout-extract` |
| TAR/CAL null-set validation sample counts to exact binomial elusion bound | `leg-tar-elusion-binomial-calc` |
| International SaaS tax clause text to gross-up, W-8BEN & VAT rules JSON | `leg-tax-withholding-grossup` |
| Transfer Impact Assessment draft text to Schrems II 6-step audit JSON | `leg-tia-country-risk-checklist` |
| Trademark consent & coexistence agreement text to boundary matrix JSON | `leg-trademark-coexistence-map` |
| Repo files to SPDX license audit JSON | `license-header-check` |
| Standard NDA text to key-terms summary JSON | `nda-key-terms` |
| Evaluate information from documents | `onet-13003-evaluate-documents-claim-applications-birth` |
| Prepare affidavits or other documents | `onet-18491-prepare-affidavits-documents-legal-correspondence` |
| Draft or proofread judicial opinions, decisions, or citations | `onet-19047-draft-proofread-judicial-opinions-decisions` |
| Prepare briefs, legal memoranda, or statements of issues involved in cases | `onet-19050-prepare-briefs-legal-memoranda-statements` |
| Research laws, court decisions, documents, opinions, briefs, or other information related to cases before the court | `onet-19051-research-laws-court-decisions-documents` |
| Verify that all files, complaints, or other papers are available and in the proper order | `onet-19054-verify-files-complaints-papers-available` |
| Enter information into computerized court calendar, filing, or case management systems | `onet-19057-enter-computerized-court-calendar-filing` |
| Maintain judges' law libraries by assembling or updating appropriate documents | `onet-19058-maintain-judges-law-libraries-assembling` |
| Prepare periodic reports on court proceedings, as required | `onet-19060-prepare-periodic-reports-court-proceedings` |
| Conduct hearings to obtain information or evidence relative to disposition of claims | `onet-20239-conduct-hearings-obtain-evidence-relative` |
| Prepare, draft, and review legal documents | `onet-20877-prepare-draft-review-legal-documents` |
| Prepare, edit, or review legal documents | `onet-23994-prepare-edit-review-legal-documents` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Draft or proofread judicial opinions, decisions, or citations
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-19047-draft-proofread-judicial-opinions-decisions","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare, edit, or review legal documents
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-23994-prepare-edit-review-legal-documents","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Subpoena Duces Tecum numbered requests + production log to response map
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"leg-subpoena-request-matrix","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
