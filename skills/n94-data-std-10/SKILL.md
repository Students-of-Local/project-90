---
name: n94-data-std-10
description: Route dotenv, editorconfig, Frictionless, GeoJSON seq, gitignore, GraphQL diff, gRPC, HAR, microdata, and HTTP RFC (Accept, Age, Content-Type, CORS, CSP, Digest, ETag, Forwarded, Set-Cookie, SFV, Vary) memos to 1 of 20 workflows.
---

# N94 Data Std 10

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| .env dotenv parser handling quotes, escapes, exports & dup keys | `std-dotenv-rfc-escape-lint` |
| .editorconfig hierarchical glob resolver for target file properties | `std-editorconfig-ini-resolve` |
| Frictionless datapackage.json & Table Schema constraint validator | `std-frictionless-datapackage-lint` |
| RFC 8142 GeoJSON Text Sequences (RS \x1e delimited) codec | `std-geojson-seq-rfc8142` |
| .gitignore rule engine (!negation, **, anchored /) path evaluator | `std-gitignore-glob-eval` |
| GraphQL SDL schema comparator classifying breaking vs safe deltas | `std-graphql-sdl-schema-diff` |
| gRPC status code (0..16) <-> HTTP status mapper & metadata lint | `std-grpc-status-http-map` |
| HTTP Archive (HAR 1.2) JSON parser & timing-phase sum validator | `std-har-v12-waterfall-audit` |
| HTML5 Microdata itemscope/itemprop & RDFa Lite to JSON-LD triples | `std-html-microdata-rdfa-extract` |
| RFC 9110 Accept / Accept-Language q-value content negotiator | `std-http-accept-qvalue-negotiate` |
| RFC 9111 HTTP response Age, Date, Expires & Cache-Control TTL calc | `std-http-age-freshness-rfc9111` |
| RFC 9110 Content-Type media type, +suffix & parameter parser | `std-http-content-type-parse` |
| W3C Fetch CORS preflight & credentialed-origin rule evaluator | `std-http-cors-preflight-eval` |
| W3C Content-Security-Policy parser & unsafe-directive security lint | `std-http-csp-policy-lint` |
| RFC 9530 Content-Digest / Repr-Digest header verify & generator | `std-http-digest-rfc9530` |
| RFC 9110 ETag (strong vs W/ weak) & conditional match evaluator | `std-http-etag-if-none-match` |
| RFC 7239 Forwarded vs X-Forwarded-* client IP & hop extractor | `std-http-forwarded-rfc7239` |
| RFC 6265bis Set-Cookie parser & __Host-/__Secure- prefix audit | `std-http-set-cookie-rfc6265` |
| RFC 9651 HTTP Structured Field Values parser & serializer | `std-http-structured-fields-rfc9651` |
| RFC 9111 Vary header normalizer & deterministic cache-key tuple | `std-http-vary-cache-key` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`, never add `\"` quotes, never drop duplicates, and never change case). Example: `- tags: "x|y|y"` -> `{"tags":"x|y|y"}`, `- p: "a/b"` -> `{"p":"a/b"}`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
