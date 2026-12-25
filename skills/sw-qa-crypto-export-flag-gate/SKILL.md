---
name: sw-qa-crypto-export-flag-gate
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Output ONLY one compact JSON object with exactly `workflow` and `fields`: `{"workflow":"<workflow_slug>","fields":{...}}`.
Do NOT solve or calculate anything. An audited deterministic script computes the answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Dependency crypto inventory + release manifest to export-compliance gate | `sw-qa-crypto-export-flag-gate` |
| OSV/npm-audit JSON + source import graph to reachable-CVE priority queue | `sw-qa-cve-reachability-triage` |
| Baseline vs PR SQLite/Postgres query EXPLAIN costs to plan-flip alert | `sw-qa-db-query-plan-regression-gate` |
| SQL up/down migration directory to clean up->down->up idempotency check | `sw-qa-db-rollback-roundtrip-test` |
| vN and vN-1 wire payload schemas to rolling-deploy skew test fixtures | `sw-qa-deser-nminus1-compat-suite` |
| README/docs fenced code blocks (py/rs/ts/json/sh) to syntax-check report | `sw-qa-docs-code-snippet-compile` |
| Date/scheduler utility spec to DST, leap-day & epoch boundary vectors | `sw-qa-dst-leapday-date-vectors` |
| Multi-phase DB migration PRs to expand/backfill/switch/contract order check | `sw-qa-expand-contract-migration-qa` |
| Active feature flags + mutex/dep constraints to valid combo test matrix | `sw-qa-feature-flag-combo-matrix` |
| Numeric math/pricing function spec to NaN, Inf, -0.0 & rounding vectors | `sw-qa-float-ulp-boundary-vectors` |
| State machine JSON spec (states/events/guards) to full edge-cover suite | `sw-qa-fsm-transition-coverage` |
| tests/fixtures tree + test AST file refs to unreferenced fixture list | `sw-qa-orphan-test-fixture-prune` |
| File-path / archive-extractor parser spec to traversal & symlink vectors | `sw-qa-path-traversal-fuzz-vectors` |
| Base vs PR folded CPU/alloc profile stacks to top regression frames | `sw-qa-perf-flame-diff-hotspot` |
| Pass vs fail Playwright trace network & console JSONL to first diverged call | `sw-qa-playwright-trace-flaky-diff` |
| Release dist/ artifacts + SHA256SUMS + .asc verify log to publish gate | `sw-qa-release-checksum-gpg-verify` |
| Release-blocker issue list vs release branch git log to unmerged gap JSON | `sw-qa-release-cherrypick-parity` |
| SemVer major bump PRs + draft release notes to undocumented breaking diff | `sw-qa-release-notes-breaking-audit` |
| Release ticket + deployment artifacts to rollback readiness gate JSON | `sw-qa-rollback-runbook-verify` |
| JSON Schema / Proto descriptor to parser crash-resistance fuzz corpus | `sw-qa-schema-fuzz-corrupt-corpus` |

Routing cues: `rollback readiness gate` -> `sw-qa-rollback-runbook-verify`; `SHA256SUMS` and `.asc` -> `sw-qa-release-checksum-gpg-verify`; `Release-blocker issue` or `cherrypick` -> `sw-qa-release-cherrypick-parity`; `SemVer major` -> `sw-qa-release-notes-breaking-audit`.

## Extraction Rules

1. Read the ENTIRE first line after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:`. Match ALL its words to ONE exact row in column 1 above and copy the exact column 2 slug. Shared words like `Release`, `DB`, `JSON`, or `gate` are not enough: require the full title, never a single word, and never kebab-case the title.
2. Ignore lead-in prose lines (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`, `Reference parameters:`).
3. Copy ONLY explicit `- key: value` bullets from the memo into `fields`, in the same order. NEVER add or copy example keys. If the memo has 1 bullet, `fields` has exactly 1 key.
4. Unquoted integers are JSON numbers (`8` -> `8`, `-5` -> `-5`); unquoted `true`/`false`/`null` become JSON booleans/null.
5. Quoted bullet values: `- chain: "aa;bb"` becomes `"chain":"aa;bb"` : drop the delimiting quotes, keep the inner text as ONE JSON string value, and never add quote characters of your own. Copy backslash-n and backslash-t escapes inside as-is.
6. Any quoted value stays ONE single JSON string, even if long or containing `;`, `|`, `:`, `,`, `=`, `/`, `.`, or spaces (like `- k: "aa|bb|cc; dd|ee|ff"`). NEVER split it into an array/list of pieces, NEVER drop semicolons/pipes, and never trim spaces.
7. Values starting with `[` or `{` are valid JSON: copy every key/value/array element verbatim (keep objects inside arrays intact, keep `[1250]` as an array). Never unquote quoted strings like `"24"`, `"true"`, or `"null"`.
8. Preserve every key name and character exactly (`btch_sz`, `fields`, `__flag__`, `'`, `^`, `~`, `=`, `?`, `,`, punctuation).
9. Special bodies: `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
10. Output minified JSON only: start with `{`, end with `}`, no prose, thinking, or markdown fences.

## Synthetic Format Examples (never copy these keys)

Input:
Subject: Sample Intake
Please review:
- alpha: 8
- beta: "a;b|c d:e"
- gamma: [{"x":1,"y":"z"}]
- delta: "24"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"alpha":8,"beta":"a;b|c d:e","gamma":[{"x":1,"y":"z"}],"delta":"24"}}

Input:
Ticket: Sample Delimited Values
Incoming operational details below:
- chain: "aa|bb|cc; dd|ee|ff; gg|hh"
- spec: "k=1|v=true; k2=2|v=false"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"chain":"aa|bb|cc; dd|ee|ff; gg|hh","spec":"k=1|v=true; k2=2|v=false"}}
