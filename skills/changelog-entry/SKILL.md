---
name: changelog-entry
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Keep-a-Changelog release notes from commits | `changelog-entry` |
| Backport commit set to ordered cherry-pick plan | `cherry-pick-checklist` |
| CODEOWNERS rules from directory ownership spec | `codeowners-map` |
| PR metadata to RFC-style git commit trailers | `commit-trailers-sync` |
| Ecosystem list to valid .github/dependabot.yml config | `dependabot-group-config` |
| Good/bad test command & exit-code spec to safe git-bisect run script | `git-bisect-script-gen` |
| Git shortlog & path stats to subsystem ownership JSON | `git-blame-owners` |
| PR commit range metadata to missing Signed-off-by DCO audit JSON | `git-dco-signoff-audit` |
| git rev-list --objects size dump to large-binary & LFS candidate report | `git-large-blob-audit` |
| Repo file extensions to clean .gitattributes rules | `gitattributes-gen` |
| Minimal .gitignore from project tree | `gitignore-scaffold` |
| Intake requirements to valid GitHub Issue Form YAML | `issue-template-yaml` |
| GitHub issue triage, labels & severity | `issue-triage` |
| Structured summary of git merge conflict markers | `merge-conflict-summary` |
| Changed file list + workspace graph to affected packages | `monorepo-affected-map` |
| Structured PR description from diff & commits | `pr-description` |
| Changed file paths (SQL/auth/UI/infra) to targeted PR review checklist | `pr-review-checklist-gen` |
| PR title & branch slug to policy-compliant PR title | `pr-title-lint` |
| Repo language inventory to pinned .pre-commit-config.yaml | `precommit-config-gen` |
| GitHub Release body from tag diff | `release-tag-notes` |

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
