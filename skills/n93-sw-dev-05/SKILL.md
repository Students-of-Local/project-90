---
name: n93-sw-dev-05
description: Route gRPC, AsyncAPI, JSON-RPC, CloudEvents, Postgres autovacuum/stats, circuit-breaker, healthz/readyz, feature-flag, 207, gateway, shard, replay, SLO, CORS, GraphQL & deadline memos to 1 of 20 deterministic workflows.
---

# N93 Sw Dev 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Proto3 RPCs with google.api.http options to REST route collision audit | `sw-api-grpc-http-transcode-lint` |
| gRPC method SLA & idempotency list to valid service_config JSON | `sw-api-grpc-service-config-gen` |
| WebSocket channel events spec to valid AsyncAPI 3.0 YAML contract | `sw-api-asyncapi-ws-contract` |
| JSON-RPC 2.0 request/response logs to spec & error-code audit | `sw-api-jsonrpc-batch-validator` |
| Event bus JSON samples to CloudEvents 1.0 schema & type-prefix lint | `sw-api-cloudevents-envelope-check` |
| Postgres pg_stat_user_tables CSV to per-table autovacuum threshold math | `sw-db-pg-autovacuum-bloat-calc` |
| pg_stat_statements CSV export to normalized query-digest Pareto JSON | `sw-db-pg-stat-statements-rollup` |
| Failure-rate window & half-open probe config to circuit-breaker tests | `sw-api-circuit-breaker-fsm` |
| Graph/REST sparse-fieldset ?fields= query + schema to projection validator | `sw-api-field-mask-whitelist` |
| Service dependency manifest to separated /healthz vs /readyz probes | `sw-api-healthz-readyz-contract` |
| Feature-flag rules JSON + user IDs to deterministic Murmur/SHA rollout map | `sw-api-feature-bucket-determinism` |
| Batch endpoint item results to RFC 9110 207 Multi-Status envelope | `sw-api-batch-207-multistatus` |
| Gateway route definitions + probe URIs to path-traversal & shadow audit | `sw-api-gateway-route-precedence` |
| Tenant row-count distribution CSV + shard hash to skew & hotspot JSON | `sw-db-shard-hot-partition-audit` |
| Domain event stream + snapshot records to state-projection parity proof | `sw-api-event-sourcing-replay-check` |
| Multi-region backend request & error CSV to weighted global SLI report | `sw-api-regional-slo-rollup` |
| Canonical request JSON + Idempotency-Key cases to 409/422 conflict suite | `sw-api-idempotency-payload-hash` |
| Browser Origin + request headers vs API gateway CORS matrix to verdict | `sw-api-cors-preflight-header-check` |
| GraphQL SDL list fields & pagination args to @cost/@listSize directives | `sw-api-graphql-cost-directive-gen` |
| Microservice RPC call-graph latencies to hop-by-hop deadline budgets | `sw-api-grpc-deadline-budget-tree` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys or copy table rows into `fields`. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); when zero bullets appear below the Subject, output exactly `{"workflow":"<slug>","fields":{}}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
