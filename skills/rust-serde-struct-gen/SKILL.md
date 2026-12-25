---
name: rust-serde-struct-gen
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor
Read the incoming text memo and reply with ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| JSON samples to compiling Rust serde structs | `rust-serde-struct-gen` |
| SemVer constraints + version list to highest matching release | `semver-range-resolve` |
| Schema change spec to paired up/down SQLite DDL migration | `sql-migration-ddl` |
| Natural language to verified read-only SQLite query | `sql-query-gen` |
| SQL CREATE TABLE DDL to typed Python Pydantic/dataclass models | `sql-to-pydantic-models` |
| Source tree AST functions to cyclomatic & nesting-depth hotspot JSON | `sw-ast-complexity-hotspots` |
| Alpha-normalized function ASTs to structural code-clone cluster JSON | `sw-ast-duplicate-body-hash` |
| BUILD.bazel targets + source imports to unused & over-broad deps list | `sw-bazel-unused-deps-audit` |
| CMakePresets.json + CI matrix to missing generator & cacheVar audit | `sw-cmake-preset-toolchain-sync` |
| Source AST os.getenv/process.env/std::env calls to .env.example sync diff | `sw-code-env-read-inventory` |
| Legacy global CMakeLists.txt to modern target-scoped CMake directives | `sw-cpp-cmake-target-modernize` |
| C++ header declarations + Doxygen comments to @param/@return sync check | `sw-cpp-doxygen-param-sync` |
| Unscoped C++ C-style enums to strongly typed enum class refactor | `sw-cpp-enum-class-upgrade` |
| C/C++ .h/.hpp headers to #ifndef guard collision & extern C audit | `sw-cpp-header-guard-lint` |
| C++ compile_commands.json + #include tree to unused-header report | `sw-cpp-iwyu-header-audit` |
| Build install layout + .pc.in template to validated pkg-config .pc file | `sw-cpp-pkgconfig-pc-verify` |
| C++ local raw new/delete pairs to std::make_unique RAII refactor | `sw-cpp-raw-new-to-unique-ptr` |
| vcpkg.json / conanfile.txt + baseline JSON to unpinned triplet audit | `sw-cpp-vcpkg-conan-pin-audit` |
| Constant-true/false feature flags + source AST to pruned dead-branch diff | `sw-dead-feature-branch-prune` |
| Deprecated API map + repo AST to callsite rewrite & shim plan | `sw-deprecated-symbol-callsites` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, never kebab-case the title into a slug, and never use lead-in words.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`, `Reference parameters:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your reply unless that exact `- key:` line is in the incoming memo. NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside one bullet (e.g. `- note_text: Ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - A quoted bullet `- key: "text"` yields ONE JSON string equal to `text`, the characters BETWEEN the outer quote marks. Strip that outer quote pair exactly once: do NOT keep quote marks inside the string, do NOT add another pair of quotes or backslashes around it, do NOT trim spaces, and do NOT split `text` on commas, semicolons, or pipes into an array. Quoted `"24"`, `"07"`, `"true"`, `"false"`, `"null"` stay JSON strings.
   - Escapes inside quoted values are already valid JSON: copy `\n`, `\t`, `\\`, and `\"` exactly once as written (`\n` is the newline escape, `\t` the tab escape, `\\` one backslash, `\"` one inner quote). NEVER double-escape (`\\n` or `\\t` is wrong) and never add or drop a backslash.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x","c":true}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never unwrap `[1250]` to `"1250"`, drop a key, merge adjacent pairs, split an embedded object into loose fields, or parse a quoted string into an object/array.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop or rename any bullet key (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), and keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`, `;`, `|`) unchanged. Reply with minified JSON only, no prose or fences.

## Examples (purely synthetic; never copy these sample keys into real replies)
Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- vers: "01.0,1.2"
- flt: "a =;b >="
- rows_csv: "k,v\n1,a\tq\n2,b"
- fields: 3
Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","vers":"01.0,1.2","flt":"a =;b >=","rows_csv":"k,v\n1,a\tq\n2,b","fields":3}}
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
- note_text: Ref AB12. code X9.
Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Ref AB12. code X9."}}
