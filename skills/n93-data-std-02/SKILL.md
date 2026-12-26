---
name: n93-data-std-02
description: Route SemVer, SPDX, RFC3339, URI, UUID, Unicode, Punycode, Base64 & MIME encoding memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Data Std 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| SemVer 2.0.0 tag comparator, prerelease sort & build-meta strip | `semver-precedence-sort` |
| SPDX License Expression parser (AND/OR/WITH) & canonical ID casing | `spdx-expression-normalize` |
| Naive wall-clock timestamps + IANA tzdb zone to RFC 3339 UTC Z | `tz-to-rfc3339-utc` |
| RFC 3986 URI normalizer (case, dot-segments, ports & percent-encoding) | `url-normalize` |
| RFC 3986 Section 5.2 relative URI reference resolver against base | `url-reference-resolve` |
| RFC 9562 / 4122 UUID inspector (version v1-v8, variant & timestamp) | `uuid-inspect` |
| UTF-8/16/32 BOM detector, decoder & invalid byte-sequence audit | `std-utf8-bom-strip-repair` |
| Unicode UAX #15 NFC/NFD/NFKC/NFKD normalizer & CCC order check | `std-unicode-nfc-nfd-normalize` |
| UTS #39 Unicode confusable homoglyph detector & skeleton mapper | `std-unicode-confusable-skeleton` |
| UTF-16 code-unit arrays to scalar codepoints & surrogate validation | `std-utf16-surrogate-pair-decode` |
| RFC 3492 Punycode bootstring encoder & decoder for Unicode labels | `std-punycode-rfc3492-codec` |
| RFC 4648 Base64, base64url, Base32, Base32hex & Base16 codec | `std-base64-rfc4648-variants` |
| RFC 2045 Quoted-Printable 76-col soft-wrap encoder & hex decoder | `std-quoted-printable-rfc2045` |
| MIME RFC 2047 =?charset?B|Q?text?= header decoder & encoder | `std-rfc2047-encoded-word` |
| Windows-1252 / Latin-1 double-encoded UTF-8 mojibake byte repair | `std-charset-mojibake-repair` |
| Mixed CR/LF/CRLF line-ending normalizer with EOF newline policy | `std-newline-crlf-lf-normalize` |
| Trojan Source Unicode bidi control & invisible char line-ref audit | `std-unicode-bidi-control-audit` |
| UAX #29 extended grapheme cluster & terminal display-width calc | `std-grapheme-cluster-segment` |
| Unicode CaseFolding full-mode canonicalization & collision audit | `std-unicode-casefold-id` |
| RFC 8259 JSON strict parser, \uXXXX surrogate unescaper & lint | `std-json-rfc8259-unicode-escape` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
