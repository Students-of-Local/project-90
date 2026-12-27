---
name: n94-data-std-11
description: Route WWW-Auth, VTIMEZONE, INI, IPv4, IRI, JCS, JSONL Schema, JSON Pointer, JSON-LD, JWK, JWT, SemVer, NTP, PKCE, OPDS, OTel, Parquet, PEM, PEP 440, and Prometheus memos to 1 of 20 workflows.
---

# N94 Data Std 11

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| RFC 9110 WWW-Authenticate challenge & auth-param parser | `std-http-www-auth-challenge` |
| RFC 5545 VTIMEZONE STANDARD/DAYLIGHT offset & RRULE TZID resolver | `std-ical-vtimezone-rfc5545` |
| INI config dialect comparator (Win32 vs systemd vs Python ConfigParser) | `std-ini-windows-systemd-diff` |
| Legacy octal/hex/32-bit integer IPv4 literals to strict dotted-quad | `std-ipv4-dotted-quad-validate` |
| RFC 3987 Internationalized Resource Identifier (IRI) to ASCII URI | `std-iri-rfc3987-to-uri` |
| RFC 8785 JSON Canonicalization Scheme (JCS) UTF-16 sorter | `std-jcs-rfc8785-canonicalize` |
| JSONL records to Draft 2020-12 JSON Schema inference & validation | `std-json-lines-schema-infer` |
| RFC 6901 JSON Pointer (~0/~1 escaping) evaluator & path enumerator | `std-json-pointer-rfc6901` |
| JSON-LD Schema.org embedded script extractor & @type field lint | `std-jsonld-schemaorg-lint` |
| RFC 7517 JWK / JWKS validator & RFC 7638 SHA-256 thumbprint calc | `std-jwk-rfc7517-validate` |
| RFC 7519 JWT claims evaluator for exp, nbf, iat, skew & aud/iss | `std-jwt-claims-temporal-check` |
| npm SemVer range (^, ~, hyphen, x-range, ||) max-version resolver | `std-npm-semver-range-resolve` |
| RFC 5905 64-bit NTP timestamps <-> Unix epoch & RFC 3339 UTC | `std-ntp-era-timestamp-conv` |
| RFC 7636 PKCE S256 verifier-challenge proof & OAuth2 scope check | `std-oauth2-scope-pkce-check` |
| OPDS 1.2 Atom XML catalog validator for acquisition & rel links | `std-opds-atom-feed-validate` |
| OpenTelemetry OTLP trace JSON validator (IDs, DAG & ns spans) | `std-otel-trace-span-tree` |
| Parquet footer metadata JSON audit (row groups, codecs & min/max) | `std-parquet-thrift-meta-read` |
| RFC 7468 PEM bundle splitter, label validator & base64 check | `std-pem-x509-headers-audit` |
| Python PEP 440 version parser, comparator & ~= specifier evaluator | `std-pep440-version-sort` |
| Prometheus / OpenMetrics text exposition parser & label syntax check | `std-prometheus-openmetrics-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
