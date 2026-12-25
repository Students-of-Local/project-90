---
name: sw-ui-popover-anchor-a11y-check
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| HTML popovertarget & CSS anchor-position rules to trigger & Escape audit | `sw-ui-popover-anchor-a11y-check` |
| window.postMessage & message listener AST to wildcard & origin audit | `sw-ui-postmessage-origin-check` |
| Web app CSS to @media print chrome-hide, page-break & URL check | `sw-ui-print-stylesheet-audit` |
| JSX .map() render expressions to missing or array-index key prop audit | `sw-ui-react-list-key-lint` |
| React TSX components to missing useEffect listener/timer cleanup scan | `sw-ui-react-useeffect-cleanup` |
| robots.txt + sitemap.xml + page meta robots to crawl conflict JSON | `sw-ui-robots-sitemap-consistency` |
| Next.js App Router AST to 'use client' secret & server-module leak scan | `sw-ui-rsc-client-boundary-leak` |
| English + Arabic/Hebrew UI locale JSON to <bdi> isolation & mirror check | `sw-ui-rtl-punctuation-mirror-check` |
| Org security contact details to valid RFC 9116 /.well-known/security.txt | `sw-ui-security-txt-rfc9116` |
| Built JS chunks + .map artifacts to debugId & public-leak check | `sw-ui-sentry-sourcemap-parity` |
| Frontend router config AST to shadowed routes & missing 404 fallback | `sw-ui-spa-router-table-audit` |
| DOM ancestor style tree + position:sticky rules to broken-sticky audit | `sw-ui-sticky-overflow-breakage` |
| Storybook component inventory vs CSF story files to uncovered state audit | `sw-ui-storybook-a11y-addon-gate` |
| Inline <svg> elements in HTML/JSX to decorative vs labelled role audit | `sw-ui-svg-a11y-role-audit` |
| Raw exported SVG markup to coordinate-precision & byte-savings report | `sw-ui-svg-path-precision-budget` |
| Multiple inline SVG files on one page to duplicate <defs>/<clipPath> IDs | `sw-ui-svg-symbol-id-collision` |
| SVG icon directory to missing viewBox, hardcoded fill & pixel-dim audit | `sw-ui-svg-viewbox-aspect-audit` |
| dist/ built files + Service Worker precache manifest to hash parity | `sw-ui-sw-precache-manifest-check` |
| JSX/HTML Tailwind class lists + theme config to off-token arbitrary audit | `sw-ui-tailwind-arbitrary-drift` |
| TanStack Query useQuery/invalidateQueries AST to queryKey drift audit | `sw-ui-tanstack-query-key-audit` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
