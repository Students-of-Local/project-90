---
name: aria-form-upgrade
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Raw HTML form snippet to accessible ARIA-labeled HTML | `aria-form-upgrade` |
| Rust workspace Cargo.toml files to version-drift & workspace-inherit diff | `cargo-workspace-dep-audit` |
| CLI command spec to stdlib Python argparse parser module | `cli-argparse-scaffold` |
| Lossless JSON/YAML/TOML/.env config conversion | `config-migrate` |
| Raw curl command to Python urllib/httpx or JS fetch snippet | `curl-to-http-client` |
| Source file AST to safe unused-import removal patch | `dead-imports-audit` |
| Project file tree + Dockerfile COPY lines to minimal .dockerignore | `dockerignore-from-tree` |
| Sync docstrings to function signatures | `docstring-sync` |
| Repo language & style inventory to clean .editorconfig INI file | `editorconfig-from-repo` |
| Enum definition + switch/match snippet to missing-variant audit | `enum-exhaustive-switch` |
| .env.example spec to typed config loader & validation schema | `env-var-schema-gen` |
| Extract API error codes to structured table | `error-code-catalog` |
| Multi-line Python/JS/Rust/Go stack trace to structured JSON frame list | `error-trace-normalize` |
| ESLint + Prettier configs to conflicting formatting-rule audit JSON | `eslint-prettier-conflict` |
| go.mod files across repos to local-replace, retract & Go-version audit | `go-mod-replace-audit` |
| Sample API JSON payloads to valid GraphQL SDL schema | `graphql-schema-from-json` |
| Div-soup table markup to semantic accessible HTML table | `html-table-to-semantic` |
| Domain error cases to RFC 9110 HTTP status & problem+json | `http-status-map` |
| Base & target locale JSON files to missing/extra key report | `i18n-locale-diff` |
| JSON input/output examples to verified jq filter | `jq-filter-synth` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Unquoted plain text stays ONE unchanged JSON string, even code-like text such as `call(2)` or `foo(x)`: copy it verbatim inside quotes (`"call(2)"`), never empty it and never change its type.
   - ALREADY-QUOTED bullet values: the source outer quotes are DELIMITERS, NOT part of the string. Write the contents as the JSON string value with ONE pair of JSON quotes total: `- cols: "id,name,status"` -> `"cols":"id,name,status"`; `- map_spec: "a=1|b=true|c=three"` -> `"map_spec":"a=1|b=true|c=three"`; `- lang_spec: "rb;space;4;100|cs;tab;4;80"` -> `"lang_spec":"rb;space;4;100|cs;tab;4;80"`; `- code: "24"` -> `"code":"24"`; `- rows_csv: "k,v\n1,a\n2,b"` -> `"rows_csv":"k,v\n1,a\n2,b"`. NEVER place the source quotation marks inside the value (never `"\"a=1|b=true\""`), NEVER add a second pair of quotes, NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"`, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input: Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
Output: {"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b"}}

Input: Ticket: Sample Config Sync
Recorded parameters from intake:
- map_spec: "a=1|b=true|c=three"
- lang_spec: "rb;space;4;100|cs;tab;4;80"
- code_line: call(2)
Output: {"workflow":"<exact-column-2-slug>","fields":{"map_spec":"a=1|b=true|c=three","lang_spec":"rb;space;4;100|cs;tab;4;80","code_line":"call(2)"}}

Input: Ticket: Sample Payload Audit
Incoming operational details below:
- payload_json: "{\"a\":1,\"b\":[{\"c\":true}]}"
- root_type: Sample
Output: {"workflow":"<exact-column-2-slug>","fields":{"payload_json":"{\"a\":1,\"b\":[{\"c\":true}]}","root_type":"Sample"}}

Input: Work Request: Sample A & B + Log/Check
Submitted values for verification:
(empty submission)
Output: {"workflow":"<exact-column-2-slug>","fields":{}}
