---
name: n94-general-ops-01
description: Route ag/irrigation/grain/greenhouse/NRCS, cron worker sizing, DB pool, gRPC compat, idempotency, JWT, OpenAPI pagination, Postgres index, rate limit, and Redis TTL memos to 1 of 20 deterministic workflows.
---

# N94 General Ops 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Furrow inflow GPM, advance/recession clock & tailwater runoff to app eff % | `mfg-furrow-advance-cutback-eff` |
| Daily T_max/T_min weather CSV + planting dates to GDD & crop growth stage | `mfg-gdd-crop-phenology-tracker` |
| Cylindrical grain-bin dims, peak/cone angle & test weight to dry bushel stock | `mfg-grain-bin-cone-volume-shrink` |
| Elevator inbound scale tickets (gross/tare, H2O, FM%, damage) to net check | `mfg-grain-elevator-dockage-settle` |
| NRCS grassed waterway trapezoidal dims, slope & Q10 to velocity & stress QA | `mfg-grassed-waterway-tractive-qa` |
| Solar PAR sensor CSV + LED PPFD umol/m2/s to Daily Light Integral mol/m2/d | `mfg-greenhouse-dli-ppfd-hours` |
| Greenhouse air/leaf temp & RH % sensor CSV to VPD kPa & botrytis risk log | `mfg-greenhouse-vpd-kpa-bounds` |
| Drainage tile flow L/s & grab-sample NO3-N mg/L CSV to seasonal lbs N/acre | `mfg-tile-nitrate-leach-load-bal` |
| Micropropagation media recipe (MS salts, sucrose, PGR mg/L) to batch stock mL | `mfg-tissue-culture-media-molar` |
| NRCS EQIP shelterbelt rows, tree counts & survival survey to payment tie-out | `mfg-windbreak-nrcs-costshare-tie` |
| Combine harvest wet-weight & moisture % CSV to standard dry-bushel settlement | `mfg-yield-monitor-moisture-bu` |
| Job arrival rate + latency p95 to Little's Law worker-pool config | `cron-queue-worker-sizing` |
| Replica count + Postgres max_connections to safe pool-size table | `db-connection-pool-calc` |
| Old vs new .proto files to wire-breaking compatibility audit | `grpc-proto-compat-check` |
| Mutation endpoints list to idempotency-key header & TTL matrix | `idempotency-key-spec` |
| Decoded JWT header/payload (unsigned sample) to RFC 7519 security audit | `jwt-claims-audit` |
| OpenAPI spec to list-endpoint pagination & limit-cap audit | `openapi-pagination-lint` |
| SQL query set + table DDL to minimal composite B-tree index DDL | `postgres-index-advisor` |
| API tier limits prose to token-bucket / sliding-window config JSON | `rate-limit-policy-json` |
| Redis key-prefix sample stats to missing-TTL & memory-bloat report | `redis-keyspace-ttl-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
