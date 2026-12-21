---
name: sw-git-monorepo-pkg-changelog
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Monorepo commit paths + package dirs to per-package changelog diff | `sw-git-monorepo-pkg-changelog` |
| Multi-package monorepo tag list to per-package latest SemVer table | `sw-git-monorepo-tag-prefix` |
| Lockfile dependency licenses + copyright strings to clean NOTICE file | `sw-git-notice-attribution-gen` |
| git log --numstat history dump to file churn & coupling hotspot JSON | `sw-git-numstat-hotspot-matrix` |
| git rev-list --parents history to octopus & root-commit topology JSON | `sw-git-octopus-merge-audit` |
| Patch file + target source lines to hunk offset & fuzz-match table | `sw-git-patch-apply-offset-audit` |
| Public git patch series to internal email/hostname scrubbing check | `sw-git-patch-pii-redact` |
| PR check statuses, reviews & conflict flags to auto-merge verdict JSON | `sw-git-pr-auto-merge-gate` |
| PR numstat diff to hand-authored code vs lockfile/binary churn breakdown | `sw-git-pr-binary-lockfile-split` |
| Backport labels on merged PRs vs release branches to pending backport list | `sw-git-pr-cherrypick-label-sync` |
| Merged PR commit list + target feature to safe reverse-order revert plan | `sw-git-pr-revert-chain` |
| PR inline review threads JSON to unresolved blocker vs nit checklist | `sw-git-pr-review-comment-triage` |
| Changed files + CODEOWNERS + OOO calendar to balanced reviewer pick | `sw-git-pr-reviewer-assign` |
| PR diff stat & touched paths to automated review-tier routing JSON | `sw-git-pr-risk-router` |
| PR body Markdown + required template headings to completion audit JSON | `sw-git-pr-template-check` |
| Pre-push hook stdin ref updates + protected rules to block/allow JSON | `sw-git-prepush-branch-guard` |
| Two git branch patch series to matched commit range-diff JSON | `sw-git-range-diff-map` |
| Old base SHA, new base SHA & feature commits to rebase --onto script | `sw-git-rebase-onto-range-calc` |
| git reflog dump + lost file/message clues to candidate recovery SHA list | `sw-git-reflog-recover-pick` |
| Release branch vs main commit lists to unmerged hotfix forward-port list | `sw-git-release-branch-diverged-check` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields — if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
