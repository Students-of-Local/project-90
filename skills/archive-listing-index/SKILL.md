---
name: archive-listing-index
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| ZIP/TAR listing dump to categorized manifest & safe extract check | `archive-listing-index` |
| Browser bookmarks HTML/JSON to clean deduplicated tree | `bookmark-dedupe-sort` |
| Open browser tab dump to deduplicated topic session groups | `browser-tabs-group` |
| Exported Slack/Discord JSONL archive to topic & resource index | `chat-archive-topic-index` |
| Drive/Dropbox file inventory to orphan, giant & stale-file report | `cloud-drive-stale-audit` |
| du/ncdu directory size tree to safe cache vs user-data triage | `disk-bloat-triage` |
| Downloads folder sweep into safe typed buckets | `downloads-inbox-sweep` |
| Duplicate file hash clusters to canonical keeper plan | `duplicate-file-resolve` |
| Unorganized EPUB/PDF library to Author/Series/Title folder plan | `ebook-calibre-organize` |
| Local directory tree to reversible file-move plan | `file-organize-plan` |
| GitHub starred repos JSON to categorized awesome-list tree | `github-stars-taxonomy` |
| OPML feed export to deduplicated topic-grouped OPML XML | `opml-podcast-sort` |
| Redacted vault metadata (zero secrets) to stale & duplicate domain audit | `password-meta-audit` |
| Raw movie/TV filenames to Plex/Jellyfin SxxExx rename manifest | `plex-media-rename` |
| Exported Anki TSV note dump cleaned for tags, HTML & dup fronts | `std-anki-apkg-deck-tag-normalize` |
| Webhook delivery log JSONL deduped by idempotency_key & sequence | `std-api-webhook-delivery-dedupe` |
| Before/after SHA-256 file snapshots diffed with rename detection | `std-archive-checksum-tree-diff` |
| Project media/CAD asset tree audited against naming & version regex | `std-asset-naming-regex-enforce` |
| RFC 8493 BagIt archival package validator (bagit.txt, oxum & hashes) | `std-bagit-rfc8493-manifest-lint` |
| Netscape Bookmark HTML export to URL-deduped folder hierarchy JSON | `std-bookmark-html-netscape-clean` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
