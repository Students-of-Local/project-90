---
name: sw-api-openapi-server-env-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| OpenAPI servers[] URLs & securitySchemes to mixed-scheme & dev-host lint | `sw-api-openapi-server-env-lint` |
| Client GraphQL .graphql operation files to SHA-256 APQ allowlist JSON | `sw-api-persisted-graphql-hashes` |
| Backend exception classes to RFC 9457 problem+json type registry | `sw-api-problem-json-catalog` |
| Proto3 messages with string dates/durations to Well-Known Types patch | `sw-api-protobuf-wellknown-lint` |
| Multi-key Redis MGET/MSET/Lua key templates to 16384 hash-slot audit | `sw-api-redis-cluster-hashslot` |
| Redis EVAL/EVALSHA Lua scripts to dynamic-key & non-determinism audit | `sw-api-redis-lua-atomicity-lint` |
| API route table + handlers to HTTP verb safety & semantics lint | `sw-api-rest-method-idempotency` |
| Client retry count, concurrency & jitter spec to peak surge factor | `sw-api-retry-thundering-herd-sim` |
| Cursor/Link-header API spec to SDK paginator termination unit tests | `sw-api-sdk-pagination-test-gen` |
| HTTP/gRPC status & transport errors to SDK retryability policy table | `sw-api-sdk-retry-error-matrix` |
| Raw user search strings to safe SQLite FTS5 MATCH expression builder | `sw-api-sqlite-fts5-query-sanitize` |
| Streaming event spec to SSE text/event-stream framing & resume check | `sw-api-sse-stream-contract` |
| Raw API usage events JSONL to deduplicated tenant billing rollup | `sw-api-usage-metering-dedupe` |
| WebAuthn/Passkey server config JSON to RP-ID, origin & challenge QA | `sw-api-webauthn-rp-policy` |
| Published webhook egress IP list JSON to minimal aggregated CIDR blocks | `sw-api-webhook-delivery-ip-cidr` |
| Dual-secret webhook verifier code + rotation policy to overlap audit | `sw-api-webhook-secret-rotation` |
| API key prefix, payload length & CRC32 rule to parser & test vectors | `sw-auth-api-key-checksum-spec` |
| SPIFFE/mTLS client SAN URIs + service routes to zero-trust ACL JSON | `sw-auth-mtls-san-acl-map` |
| OAuth 2.1 client config JSON to PKCE S256 & redirect_uri security audit | `sw-auth-oauth21-pkce-audit` |
| OIDC discovery + JWKS public JSON to kid, alg & key-use lint JSON | `sw-auth-oidc-jwks-lint` |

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
