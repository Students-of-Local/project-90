---
name: n93-sw-dev-04
description: Route Maven/Gradle, SwiftPM DAG, Go internal boundaries, TS JSDoc, OpenAPI discriminator, ETag, and GraphQL federation memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 SW Dev 04 (Maven, Gradle, SwiftPM DAG, Go, TS, OpenAPI & GraphQL)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Multi-module Maven pom.xml tree to version-conflict & BOM sync JSON | `sw-java-pom-dep-conflict` |
| Groovy build.gradle script to idiomatic Kotlin DSL build.gradle.kts | `sw-gradle-groovy-to-kts` |
| Package.swift manifest to target dependency DAG & platform floor check | `sw-swift-pm-target-dag-audit` |
| Swift concurrency AST to non-Sendable capture & DispatchQueue report | `sw-swift-sendable-closure-audit` |
| Justfile / Taskfile.yml recipes to cyclic-dep & undefined-var audit | `sw-justfile-taskfile-dag-check` |
| Fat interface/Trait definition + caller usage matrix to cohesive split | `sw-interface-segregation-split` |
| Exported symbols AST + docstrings to undocumented-API coverage CSV | `sw-public-api-doc-coverage` |
| Go module packages + import graph to public-vs-internal leak report | `sw-go-internal-boundary-audit` |
| Java package imports + module-info.java to split-package & export audit | `sw-java-jpms-module-info-audit` |
| JS file with JSDoc @param/@returns/@typedef to typed TypeScript AST | `sw-ts-jsdoc-to-ts-signatures` |
| Library ESM module ASTs to package.json sideEffects array verification | `sw-js-treeshake-sideeffects-audit` |
| Repetitive Go TestFoo1/TestFoo2 functions to subtest table-driven test | `sw-go-table-driven-test-refactor` |
| Unchecked JS/TS module + tsc strictNullChecks errors to fix plan | `sw-ts-strict-null-check-migration` |
| OpenAPI oneOf/anyOf schema components to discriminator mapping audit | `sw-api-openapi-discriminator-lint` |
| Read/write endpoint spec to ETag & If-Match concurrency contract | `sw-api-etag-conditional-check` |
| Upload endpoint MIME & size spec to multipart validation contract | `sw-api-multipart-upload-policy` |
| Quota window & remaining counts to IETF RateLimit-* response headers | `sw-api-ietf-ratelimit-headers` |
| GraphQL SDL + field resolvers to missing DataLoader N+1 batch map | `sw-api-graphql-dataloader-audit` |
| Old vs new GraphQL SDL schemas to breaking field & nullability diff | `sw-api-graphql-breaking-diff` |
| Apollo Federation subgraph SDLs to @key & entity ownership audit | `sw-api-graphql-federation-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
