---
name: calendar-ics
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Event text to valid RFC 5545 .ics calendar file | `calendar-ics` |
| Family contacts, doctors & policies to printable structured ICE JSON | `emergency-contact-card` |
| Messy filenames to collision-free rename manifest | `file-rename-plan` |
| File listing to deterministic folder-move plan | `folder-sort-rules` |
| Recipient list + spending caps to reconciled holiday/event budget JSON | `gift-budget-tracker` |
| Recipe ingredients to deduplicated aisle list | `grocery-list-merge` |
| Room-by-room item list to replacement-value insurance ledger JSON | `home-inventory-insure` |
| Public library checkout receipt text to return/renewal-reminder .ics | `library-due-date-ics` |
| Daily meal entries + nutrition table to exact calorie & macro totals | `meal-plan-macro-sum` |
| Room furniture & box counts to cubic-feet sum & truck-size match JSON | `moving-truck-volume-calc` |
| Aquaponics tank evaporation & fish-feed grams to top-off & ratio check | `ops-home-aquaponics-water-topoff` |
| Child allergies, schedules & emergency contacts to structured sitter JSON | `ops-home-babysitter-care-sheet` |
| Pet boarding nights + daily kibble cups & med doses to exact bag counts | `ops-home-dog-boarding-pack-list` |
| Daily prescription schedule JSON to 7-day AM/Noon/PM/Bed pillbox chart | `ops-home-eldercare-med-pillbox` |
| Family institution & policy list (zero secrets) to executor readiness QA | `ops-home-estate-contact-asset-map` |
| Stacked firewood pile LxHxW dimensions + wood species to cords & BTU | `ops-home-firewood-cord-volume` |
| Seed packet frost-offset weeks + local last-frost date to planting .ics | `ops-home-garden-seed-frost-plan` |
| Backup generator watts + home appliance running/surge watts to load plan | `ops-home-generator-load-plan` |
| Room LxWxH dims + 7ft barbell + rack specs to plate-loading clearance QA | `ops-home-home-gym-rack-clearance` |
| Room wall dimensions, openings & coats to exact paint gallons & cost | `ops-home-home-paint-gallon-calc` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: id,name,status
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.

Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input:
Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
