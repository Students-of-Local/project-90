---
name: onet-13029-read-scripts-consult-production-staff
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Read scripts and consult directors and other production staff to develop design concepts and plan productions | `onet-13029-read-scripts-consult-production-staff` |
| Monitor and log transmitter readings | `onet-18653-monitor-log-transmitter-readings` |
| Identify stations, and introduce or close shows, ad-libbing or using memorized or read scripts | `onet-20887-identify-stations-introduce-close-shows` |
| Proofread transcripts for correct spelling of words | `onet-21183-proofread-transcripts-correct-spelling-words` |
| Compile scripts, program notes, and other material related to productions | `onet-22528-compile-scripts-program-notes-material` |
| Write commentaries, columns, or scripts, using computers | `onet-22623-write-commentaries-columns-scripts-computers` |
| Report news stories for publication or broadcast, describing the background and details of events | `onet-22634-report-news-stories-publication-broadcast` |
| Write to customers in their terms and on their level so that the script, story | `onet-22672-write-customers-terms-level-script` |
| Monitor broadcasts to ensure that programs conform to station or network policies and regulations | `onet-3896-monitor-broadcasts-programs-conform-station` |
| Prepare and deliver news, sports, or weather reports | `onet-3924-prepare-deliver-news-sports-weather` |
| Develop manuals, texts, workbooks | `onet-4005-develop-manuals-texts-workbooks-use` |
| Maintain programming logs as required by station management and the Federal Communications Commission | `onet-4007-maintain-programming-logs-required-station` |
| Schedule programming or read television programming logs to determine which programs are to be recorded or aired | `onet-4021-schedule-programming-read-television-programming` |
| Design and modify equipment to employer specifications | `onet-4026-design-modify-equipment-employer-specifications` |
| Prepare reports outlining past and future programs, including content | `onet-4027-prepare-reports-outlining-past-future` |
| Verify key numbers and time codes on materials | `onet-4056-verify-key-numbers-time-codes` |
| Organize and string together raw footage into a continuous whole according | `onet-4057-organize-string-together-raw-footage` |
| Program computerized graphic effects | `onet-4059-program-computerized-graphic-effects` |
| Script, plan, and create animated narrative sequences under tight deadlines | `onet-6887-script-plan-create-animated-narrative` |
| Report equipment problems and ensure that required repairs are made | `onet-7724-report-equipment-problems-required-repairs` |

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
