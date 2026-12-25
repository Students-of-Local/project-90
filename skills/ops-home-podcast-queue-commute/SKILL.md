---
name: ops-home-podcast-queue-commute
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Commute minutes + playback speed + episode queue to exact-fit playlist | `ops-home-podcast-queue-commute` |
| Pool gallons + FC/pH/TA/CYA water test JSON to exact chemical gram doses | `ops-home-pool-chemistry-dose` |
| Garden bed GPH emitters + target weekly inches to timer runtime table | `ops-home-rain-barrel-drip-timer` |
| Structured recipe JSON + target servings to scaled metric grams & mL | `ops-home-recipe-servings-scale` |
| Tow vehicle payload/GVWR/GCWR + trailer tongue & gear lbs to safety QA | `ops-home-rv-weight-payload-check` |
| Multiple school district schedules & family dates to conflict-free .ics | `ops-home-school-calendar-merge` |
| Yard/kitchen compost input lbs + C:N table to target 30:1 mix ratio | `ops-home-soil-compost-cn-ratio` |
| Water hardness GPG, daily gallons & resin capacity to salt-refill date | `ops-home-water-softener-salt-log` |
| Vet clinic invoice/records text to pet vaccine & heartworm .ics pack | `pet-vet-vaccine-ics` |
| Household chore rules & assignees to balanced rotating .ics schedule | `recurring-chores-ics` |
| State tax inputs (e.g. PA-40 classes) to verified state return JSON | `state-income-tax-prep` |
| Federal student loan list + AGI to Standard vs IDR 10/20-yr cost table | `student-loan-plan-compare` |
| Transaction list to recurring subscription summary | `subscription-audit` |
| Raw W-2/1099/1098-T text to sanity-checked tax intake JSON | `tax-form-intake-validate` |
| Brain-dump tasks to Eisenhower priority JSON | `todo-prioritize` |
| Flight & hotel confirmations to unified itinerary | `travel-itinerary-json` |
| Free-trial signup emails to 48-hour-prior cancel-reminder .ics pack | `trial-expiry-cancel-ics` |
| W-2/1099/1098-T facts to verified US Form 1040 & schedules JSON | `us-1040-tax-worksheet` |
| Official tax codes, corrections and instructions to a dated rule set for each authority | `us-tax-authority-rule-refresh` |
| Purchase receipt + terms to warranty record | `warranty-register` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
