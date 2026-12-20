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

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Manual open()/lock.acquire() + try/finally blocks to Python with stmt
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"sw-py-context-manager-refactor","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Legacy typing.Optional/List Python AST to PEP 585/604 syntax
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"sw-py-pep585-pep604-upgrade","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Java/Kotlin logger string-concatenation calls to parameterized {} fix
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"sw-jvm-slf4j-concat-fix","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
