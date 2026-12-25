---
name: ops-omni-podcast-edit-cut-cues
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Record, collect, or pay off bets, issuing receipts as necessary | `onet-7200-record-collect-pay-off-bets` |
| Review and approve all systems charts and programs prior to their implementation | `onet-972-review-approve-charts-programs-prior` |
| Evaluate the organization's technology use and needs and recommend improvements | `onet-973-evaluate-organization-technology-use-needs` |
| Evaluate data processing proposals to assess project feasibility and requirements | `onet-979-evaluate-data-processing-proposals-assess` |
| Prepare and review operational reports or project progress reports | `onet-980-prepare-review-operational-reports-project` |
| Maintain records and compile statistical reports concerning personnel-related data such as hires, transfers | `onet-993-maintain-records-compile-statistical-reports` |
| Analyze statistical data and reports | `onet-994-analyze-statistical-data-reports-identify` |
| Podcast raw ASR with retake cues ('scratch that') to EDL cut timestamps | `ops-omni-podcast-edit-cut-cues` |
| Sales discovery call transcript to quote-grounded qualification JSON | `ops-omni-sales-discovery-meddpicc` |
| Spoken 3D-print tuning memo to temp, layer mm & retraction log JSON | `ops-omni-spoken-3dprint-settings` |
| Spoken chapter reflection transcript to Markdown note with page/quote ref | `ops-omni-spoken-book-club-notes` |
| Screen-cast bug narration transcript to Steps/Expected/Actual Markdown | `ops-omni-spoken-bug-narration` |
| Panel/legal ASR transcript vs participant glossary to proper-noun fix | `ops-omni-spoken-depo-proper-noun` |
| Recorded host-read ad ASR vs sponsor copy sheet to required-CTA audit | `ops-omni-spoken-podcast-ad-read` |
| Spoken family recipe dictation to timed step sequence & metric JSON | `ops-omni-spoken-recipe-dictate` |
| Vendor phone call recap transcript to quote cents, deposit & due JSON | `ops-omni-spoken-vendor-quote` |
| Hands-free lab bench dictation to sample ID, uL volume & timer JSON | `ops-omni-spoken-wetlab-protocol` |
| Support call ASR transcript + taxonomy to wrap-up code & follow-up JSON | `ops-omni-support-call-wrapup` |
| Shared office voicemail ASR batch to department queue & E.164 callback | `ops-omni-voicemail-callback-router` |
| Voicemail WAV to caller, callback number & urgency JSON (LFM3-Omni-2B) | `voicemail-triage-json` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
