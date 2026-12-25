---
name: sw-mob-ios-bg-modes-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| iOS Info.plist UIBackgroundModes + code API calls to App Review risk check | `sw-mob-ios-bg-modes-audit` |
| iOS CarPlay/HealthKit/SiriKit usage code vs entitlements to audit JSON | `sw-mob-ios-carplay-siri-entitlement` |
| Xcode target + Podfile + Package.swift to iOS min-version drift audit | `sw-mob-ios-deployment-target-floor` |
| dwarfdump --uuid outputs vs .ipa binary slice UUIDs to symbolication check | `sw-mob-ios-dsym-uuid-match` |
| App + third-party SDK PrivacyInfo.xcprivacy files to merged app manifest | `sw-mob-ios-sdk-xcprivacy-merge` |
| iOS Info.plist SKAdNetworkItems array to duplicate & 50-char ID lint | `sw-mob-ios-skadnetwork-ids-lint` |
| AASA JSON + HTTP headers + CDN redirects to Apple CDN fetch readiness QA | `sw-mob-ios-universal-link-cache-qa` |
| iOS Info.plist CFBundleURLTypes & LSApplicationQueriesSchemes to audit | `sw-mob-ios-url-schemes-audit` |
| Google Play Billing product export JSON vs backend catalog to offer parity | `sw-mob-play-billing-sku-parity` |
| Podfile.lock + Package.resolved to duplicate native SDK & version drift | `sw-mob-podfile-spm-dup-audit` |
| Backend push loc-key/loc-args map vs iOS/Android string tables to audit | `sw-mob-push-loc-key-parity` |
| APNs/FCM delivery feedback logs JSONL to Unregistered token prune list | `sw-mob-push-token-staleness-prune` |
| iOS Keychain vs UserDefaults auth state spec to post-reinstall wipe plan | `sw-mob-reinstall-keychain-reset` |
| Biweekly mobile train spec + store review buffers to cutover schedule | `sw-mob-release-train-calendar` |
| Firebase/Statsig mobile remote-config defaults vs schema to null-crash lint | `sw-mob-remote-config-default-lint` |
| iOS App Privacy JSON + SDK data inventory to Apple nutrition-label audit | `sw-mob-store-privacy-nutrition-label` |
| App Store / Play subscription webhook events to entitlement FSM tests | `sw-mob-sub-grace-billing-fsm` |
| SwiftUI #Preview blocks to network/singleton dependency & crash audit | `sw-mob-swiftui-preview-build-audit` |
| Mobile layout specs across 320dp..1200dp widths to size-class & fold QA | `sw-mob-tablet-foldable-breakpoint` |
| Mobile Podfile/Gradle SDK versions + vendor EOL table to upgrade queue | `sw-mob-thirdparty-sdk-sunset-plan` |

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
