---
name: n94-data-std-09
description: Route MAC OUI, Arrow IPC, ASN.1 DER, AsyncAPI, Avro, Cargo SemVer, CBOR, CEF/LEEF, CFI, CIDR, CloudEvents, CycloneDX, data URI, and DNS CAA/TLSA/DKIM/DMARC/MX/zonefile memos to 1 of 20 deterministic workflows.
---

# N94 Data Std 09

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| IEEE EUI-48/EUI-64 OUI prefix, multicast & LAA/UAA bit decoder | `std-arp-ndp-mac-oui-lookup` |
| Apache Arrow IPC Schema JSON validator for types, tz & decimals | `std-arrow-ipc-schema-map` |
| ASN.1 DER/BER hex TLV tree parser (OID, INTEGER, UTCTime, length) | `std-asn1-der-tlv-inspect` |
| AsyncAPI 3.0 YAML/JSON linter for channels, operations & $ref links | `std-asyncapi-channel-validate` |
| Apache Avro Parsing Canonical Form & Rabin-64/SHA-256 fingerprint | `std-avro-schema-canonical-fp` |
| Apache Avro reader/writer schema BACKWARD & FORWARD compat audit | `std-avro-schema-compat-check` |
| Rust Cargo SemVer requirement evaluator (0.x, 0.0.x & ~ bounds) | `std-cargo-semver-caret-eval` |
| RFC 8949 CBOR binary hex payload to diagnostic notation & CDE check | `std-cbor-rfc8949-diag` |
| ArcSight CEF & IBM QRadar LEEF SIEM log parser to JSONL | `std-cef-leef-siem-parse` |
| ISO 10962 6-letter CFI financial instrument classifier decoder | `std-cfi-iso10962-decode` |
| IPv4 & IPv6 CIDR prefix summarizer collapsing adjacent subnets | `std-cidr-aggregate-merge` |
| CNCF CloudEvents v1.0 structured JSON event & attribute validator | `std-cloudevents-v1-validate` |
| CycloneDX 1.5 JSON BOM validator (urn:uuid serial, purl & deps) | `std-cyclonedx-bom-v15-lint` |
| RFC 2397 data:[mediatype][;base64],data URI decoder & serializer | `std-data-uri-rfc2397-parse` |
| RFC 8659 DNS CAA record parser (flags, issue/issuewild/iodef) | `std-dns-caa-rfc8659-parse` |
| RFC 6698 / 7671 DANE TLSA DNS record validator & hex cert digest | `std-dns-dane-tlsa-rfc6698` |
| RFC 6376 DKIM public-key TXT tag-value parser & key-type audit | `std-dns-dkim-txt-parse` |
| RFC 7489 DMARC _dmarc TXT policy tag parser & rua/ruf URI audit | `std-dns-dmarc-txt-parse` |
| DNS MX & RFC 2782 SRV target selector sorted by priority/weight | `std-dns-mx-srv-priority-sort` |
| RFC 1035 BIND DNS zone file parser ($ORIGIN/$TTL/SOA/MX/TXT/CAA) | `std-dns-zonefile-rfc1035-parse` |

## Extraction Rules

1. Match the ENTIRE memo title (every word, not just the prefix) after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
