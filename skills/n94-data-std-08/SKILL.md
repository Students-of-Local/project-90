---
name: n94-data-std-08
description: N94 Data Std 08
---

# N94 Data Std 08

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Unicode domain names to IDNA2008 / RFC 5891 Punycode ACE labels | `idna-to-ascii` | `domain` |
| Heterogeneous date formats to strict extended ISO 8601 YYYY-MM-DD | `iso8601-date-normalize` | `date_str` |
| ISO 8601 PnYnMnDTnHnMnS duration parser & arithmetic normalizer | `iso8601-duration` | `hours, mins, secs` |
| Mixed duration strings to RFC 3339 / ISO 8601 P...T... & exact seconds | `iso8601-duration-conv` | `total_secs` |
| RFC 7396 JSON Merge Patch apply & minimal null-deletion diff | `json-merge-patch` | `base, patch` |
| Apply and verify RFC 6902 JSON Patch ops (test/move/copy/replace) | `json-patch-diff` | `ops` |
| Before & after JSON documents to minimal verified RFC 6902 JSON Patch | `json-patch-rfc6902-gen` | `before, after` |
| JSON instance vs Draft 2020-12 Schema validator & pointer report | `json-schema-validate-report` | `req_keys, got_keys` |
| JSON-RPC 2.0 / AsyncAPI 3.0 message specs to strict protocol lint JSON | `jsonrpc-asyncapi-lint` | `ver, has_method, has_id` |
| RFC 7519 JWT compact base64url decoder to header & claim timestamps | `jwt-decode-claims` | `iat, exp, now` |
| MARC21/MODS library metadata dump to normalized Dublin Core JSON | `marc21-dublincore-map` | `tag, value` |
| Markdown document to AsciiDoc or reStructuredText preserving structure | `markdown-to-adoc-rst` | `heading, target` |
| OIDC .well-known/openid-configuration JSON to RFC 8414 compliance audit | `oidc-discovery-lint` | `issuer, jwks_uri` |
| REST route template & params to strict OpenAPI 3.1 Path Item spec | `openapi-path-item` | `method, path` |
| Payment card PAN Luhn Mod-10 check, IIN brand & PCI-DSS last-4 mask | `pan-luhn-validate-mask` | `pan` |
| Dirty international phone/country/currency CSV to E.164 & ISO 3166/4217 | `phone-country-iso-norm` | `cc, num` |
| Timestamp strings to strict RFC 3339 validator & offset repair | `rfc3339-validate-repair` | `ts` |
| RSS 2.0 / Atom 1.0 / JSON Feed 1.1 lossless feed format conversion | `rss-atom-jsonfeed-conv` | `src_fmt, items_n` |
| SAML 2.0 IdP/SP metadata XML to cert-expiry, ACS URL & binding audit | `saml-metadata-xml-audit` | `acs_url, days_left` |
| AMQP 0-9-1 topic exchange routing key (* and #) binding matcher | `std-amqp-routing-key-match` | `pattern, key` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
