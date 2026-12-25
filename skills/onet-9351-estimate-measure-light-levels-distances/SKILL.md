---
name: onet-9351-estimate-measure-light-levels-distances
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Estimate or measure light levels, distances, and numbers of exposures needed, using measuring devices and formulas | `onet-9351-estimate-measure-light-levels-distances` |
| Determine project goals, locations | `onet-9355-project-goals-locations-equipment-needs` |
| Develop visual aids and charts for use in lectures or to present evidence in court | `onet-9366-develop-visual-aids-charts-use` |
| Multi-chapter docs text to sorted acronym -> first-definition glossary | `ops-docs-acronym-glossary-build` |
| Internal Markdown #heading-anchor links to broken GitHub-slug target QA | `ops-docs-anchor-fragment-verify` |
| Source error enum constants vs API reference docs to drift & gap table | `ops-docs-api-error-code-table` |
| AsciiDoc book chapters to missing include:: paths & broken xref anchors | `ops-docs-asciidoc-include-check` |
| Academic .bib file to malformed DOI, missing year & duplicate-key audit | `ops-docs-bibtex-doi-format-lint` |
| Static site Markdown + public/ tree to case-mismatch & missing file audit | `ops-docs-broken-relative-assets` |
| CHANGELOG.md release sections to SemVer order, ISO date & link check | `ops-docs-changelog-semver-order` |
| Unix manpage troff/mdoc source + CLI --help to missing-section & flag QA | `ops-docs-cli-manpage-roff-lint` |
| Markdown fenced code blocks to missing info-string & JSON/YAML syntax QA | `ops-docs-codeblock-lang-lint` |
| CSL JSON references + citation-style spec to sorted formatted bib list | `ops-docs-csl-bibliography-sort` |
| DocBook 5 XML manuscript to broken linkend IDs & duplicate xml:id audit | `ops-docs-docbook-xml-xref-check` |
| Docusaurus sidebars JSON + MDX frontmatter to broken-id & dup-slug QA | `ops-docs-docusaurus-sidebar-qa` |
| .env.example / config keys vs configuration docs to undocumented var audit | `ops-docs-envvar-reference-sync` |
| Unpacked EPUB3 XHTML + OPF + CSS to unreferenced file & spine-order QA | `ops-docs-epub-css-epubcheck-qa` |
| Technical glossary Markdown to circular-definition & undefined-ref audit | `ops-docs-glossary-circular-def` |
| Grant proposal sections + sponsor rules to word, char & page-limit QA | `ops-docs-grant-proposal-page-cap` |
| GraphQL .graphql SDL schema to missing description & deprecation audit | `ops-docs-graphql-sdl-doc-audit` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
