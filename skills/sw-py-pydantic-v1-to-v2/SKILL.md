---
name: sw-py-pydantic-v1-to-v2
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Pydantic v1 BaseModel AST to v2 ConfigDict & field_validator patch | `sw-py-pydantic-v1-to-v2` |
| conftest.py & test files AST to unused & scope-mismatch fixture audit | `sw-py-pytest-fixture-scope-audit` |
| requirements.txt + uv.lock / poetry.lock to unpinned & hashless audit | `sw-py-req-vs-lock-hash-audit` |
| Inline multiline SQL strings in Python functions to typed .sql loader | `sw-py-sql-string-to-query-const` |
| from mod import * Python AST + target module exports to explicit imports | `sw-py-star-import-expand` |
| pyproject.toml requires-python vs tox.ini / noxfile.py to version drift | `sw-py-tox-pyproject-matrix-sync` |
| Source repo regex literals to nested-quantifier ReDoS vulnerability scan | `sw-regex-redos-safety-scan` |
| .tool-versions, mise.toml, .nvmrc & .python-version to drift audit | `sw-runtime-pin-files-sync` |
| Rust build.rs file reads & env lookups to missing cargo:rerun-if-changed | `sw-rust-buildrs-rerun-check` |
| Cargo.lock package graph to multi-version duplicate crate bloat report | `sw-rust-cargo-lock-dup-audit` |
| Rust crate public items + doc comments to broken intra-doc link report | `sw-rust-doc-intralink-audit` |
| Rust 2018/2021 module AST to let-else & RPITIT 2024 idiom suggestions | `sw-rust-edition-2024-idioms` |
| Workspace Cargo.toml feature declarations to no_std & additive lint | `sw-rust-feature-flag-unify` |
| Rust library crate AST (excluding tests) to panic/unwrap hotspot list | `sw-rust-lib-unwrap-audit` |
| Cargo.toml rust-version vs rust-toolchain.toml & CI YAML to MSRV drift | `sw-rust-msrv-toolchain-sync` |
| Rust public library signatures to missing #[must_use] & #[non_exhaustive] | `sw-rust-public-api-must-use` |
| Rust #[derive(Serialize, Deserialize)] structs to casing & flatten lint | `sw-rust-serde-default-rename-audit` |
| Rust unsafe blocks & impls to missing // SAFETY: invariant audit JSON | `sw-rust-unsafe-safety-comment` |
| Package lockfile + CycloneDX SBOM JSON to missing-component & PURL check | `sw-sbom-cyclonedx-lock-parity` |
| Project SPDX license + dependency license list to linking compat table | `sw-spdx-license-compat-matrix` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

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
