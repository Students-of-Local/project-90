---
name: n94-data-std-12
description: Route Protobuf wire, PURL, SIP URI, Sitemap, SPDX, SRI, SSH keys, TAP, TOML, URI Template, URL query, URN, vCard, SDP, XBRL, XPath, XSD, XSLT, YAML anchors, and WebAuthn memos to 1 of 20 deterministic workflows.
---

# N94 Data Std 12

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Protocol Buffers binary wire-format (varint/zigzag/LD) decoder | `std-protobuf-wire-decode` |
| Package URL (pkg:type/namespace/name@version) canonical parser | `std-purl-package-url-parse` |
| RFC 3261 SIP/SIPS URI parser (userinfo, hostport, params & headers) | `std-sip-uri-rfc3261-parse` |
| Sitemaps 0.9 XML validator (<loc> limits, W3C dates & priority) | `std-sitemap-xml-validate` |
| SPDX 2.3 JSON SBOM validator (SPDXID refs, checksums & relationships) | `std-spdx-sbom-v23-validate` |
| W3C Subresource Integrity sha256/384/512 generator & verifier | `std-sri-hash-rfc-compute` |
| OpenSSH authorized_keys syntax linter & weak-key/option auditor | `std-ssh-authorized-keys-lint` |
| TAP v13/v14 Test Anything Protocol parser (1..N plan, SKIP/TODO) | `std-tap-v14-stream-parse` |
| TOML v1.0.0 strict linter (datetimes, dotted keys & table reuse) | `std-toml-v1-datetime-lint` |
| RFC 6570 URI Template Level 1-4 variable expander & verifier | `std-uri-template-rfc6570` |
| URL query string x-www-form-urlencoded vs RFC 3986 sorter & codec | `std-url-query-percent-codec` |
| RFC 8141 Uniform Resource Name (NID, NSS, r/q/f-components) parser | `std-urn-rfc8141-parse` |
| RFC 6350 vCard 4.0 parser, 75-octet unfolder & property normalizer | `std-vcard-rfc6350-normalize` |
| RFC 8866 SDP session description parser & RTP payload codec table | `std-webrtc-sdp-rfc8866-parse` |
| XBRL / iXBRL JSON facts validator for contexts, units & rollups | `std-xbrl-facts-unit-reconcile` |
| Namespaced XML + XPath query extractor with strict prefix map | `std-xml-xpath-ns-extract` |
| W3C XML Schema Part 2 datatype validator (xs:dateTime/decimal/NMTOKEN) | `std-xml-xsd-datatype-check` |
| XML record stream + deterministic XPath-to-CSV column spec verifier | `std-xslt-csv-transform-verify` |
| YAML 1.2 anchor/alias & merge-key (<<) flattener with cycle guard | `std-yaml-anchor-merge-resolve` |
| Passkey/WebAuthn creation/request options JSON to W3C spec validator | `webauthn-rp-config-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
