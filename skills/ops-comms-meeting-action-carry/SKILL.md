---
name: ops-comms-meeting-action-carry
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prior-week open action items vs current minutes to stale-carryover table | `ops-comms-meeting-action-carry` |
| Meeting pre-read memos + 200-WPM rate to agenda reading-block budget | `ops-comms-meeting-silent-read-time` |
| Co-marketing copy + partner brand rules JSON to trademark & banned-claim QA | `ops-comms-partner-co-brand-qa` |
| PR embargo UTC timestamp + journalist city list to local release matrix | `ops-comms-press-embargo-tz` |
| Draft press release quotes vs signed approval emails to verbatim check | `ops-comms-press-quote-verify` |
| Launch tier rules + product release list to required-channel comms table | `ops-comms-release-comms-matrix` |
| Slack app manifest & slash-command registry to collision & HTTPS audit | `ops-comms-slack-bot-slash-audit` |
| Workspace channel export JSON to inactive-archive & owner notice list | `ops-comms-slack-channel-stale` |
| Slack poll message reactions JSON to user-deduplicated vote tally table | `ops-comms-slack-emoji-react-tally` |
| Incident status updates JSON to SLA cadence-gap & missing-closeout audit | `ops-comms-status-page-cadence` |
| Helpdesk reply macro library to undefined placeholder & dead-link audit | `ops-comms-support-macro-var-lint` |
| Live event transcript + slide cue timestamps to chaptered recap Markdown | `ops-comms-townhall-caption-sync` |
| Bilingual product glossary + translated release docs to term-drift audit | `ops-comms-translation-glossary` |
| ChatOps alert log JSONL to flapping burst & duplicate-channel noise audit | `ops-comms-webhook-alert-noise` |
| WhatsApp notification templates JSON to Meta param-index & char-cap QA | `ops-comms-whatsapp-template-lint` |
| Auto-responder draft from dates & backup contact | `out-of-office-reply` |
| Guest bio, links & recording UTC time to timezone-verified prep card | `podcast-guest-prep-sheet` |
| Long chat thread to decision & owner digest | `slack-thread-digest` |
| Project role notes to valid RACI responsibility matrix JSON | `stakeholder-raci-map` |
| Git log & bullet notes to concise daily standup | `standup-rollup` |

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
