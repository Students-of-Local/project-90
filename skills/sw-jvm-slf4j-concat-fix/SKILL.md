---
name: sw-jvm-slf4j-concat-fix
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Java/Kotlin logger string-concatenation calls to parameterized {} fix | `sw-jvm-slf4j-concat-fix` |
| Kotlin source tree to !! non-null assertion & platform-type audit | `sw-kotlin-bangbang-audit` |
| Kotlin data class definitions to mutable var & exposed array-field lint | `sw-kt-data-class-copy-audit` |
| GNU Makefile targets & recipes to missing .DELETE_ON_ERROR & race audit | `sw-makefile-implicit-rule-audit` |
| flake.nix inputs + flake.lock JSON to pinned rev & follows audit | `sw-nix-flake-input-freshness` |
| npm/Cargo/uv dependency metadata to unknown & copyleft license gate | `sw-oss-lockfile-license-allowlist` |
| Pure-abstract Python ABC classes to structural typing.Protocol defs | `sw-py-abc-to-protocol-refactor` |
| Python async def AST to synchronous blocking-call offender report | `sw-py-async-blocking-io-scan` |
| Python AST try/except blocks to bare-except & swallowed-error audit | `sw-py-bare-except-audit` |
| Python type-only import cycle report to TYPE_CHECKING + annotations fix | `sw-py-circular-typecheck-guard` |
| Manual open()/lock.acquire() + try/finally blocks to Python with stmt | `sw-py-context-manager-refactor` |
| Python @dataclass definitions to slots=True & frozen=True eligibility | `sw-py-dataclasses-slots-audit` |
| Python repo call-graph AST to unreferenced private helper report | `sw-py-dead-private-fn-scan` |
| Old vs new Python function signatures to @deprecated shim module | `sw-py-deprecation-wrapper-gen` |
| Python module public AST symbols to exact sorted __all__ list | `sw-py-dunder-all-sync` |
| Python package import AST graph to minimal edge-cut cycle breaker | `sw-py-import-cycle-finder` |
| Python logger.info(f'...') AST calls to lazy %s + extra={} formatting | `sw-py-logging-fstring-to-lazy` |
| Python module AST to mutable-default-arg detection & None-guard fix | `sw-py-mutable-default-fix` |
| Legacy os.path / open() Python AST to idiomatic pathlib.Path patch | `sw-py-pathlib-ospath-migrate` |
| Legacy typing.Optional/List Python AST to PEP 585/604 syntax | `sw-py-pep585-pep604-upgrade` |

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
