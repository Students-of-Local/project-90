---
name: sw-ui-fetch-abort-signal-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Frontend async fetch/effect code to missing AbortController teardown | `sw-ui-fetch-abort-signal-audit` |
| Stylesheet focus rules to outline:none without :focus-visible scan | `sw-ui-focus-outline-suppression` |
| CSS @font-face rules + glyph stats to unicode-range & WOFF2 split audit | `sw-ui-font-subset-unicode-range` |
| Form validation error state markup to aria-invalid & focus-link check | `sw-ui-form-error-summary-a11y` |
| Checkout/signup HTML form to fieldset grouping & WHATWG autocomplete fix | `sw-ui-form-fieldset-autocomplete` |
| Frontend Zod form schema vs JSX <input> props to constraint drift diff | `sw-ui-form-zod-html-attr-sync` |
| HTML <head> asset tags to render-blocking script & CSS waterfall audit | `sw-ui-head-render-blocking-audit` |
| HTML document <title>, meta description & H1 tags to SERP length audit | `sw-ui-heading-text-seo-audit` |
| Multi-locale HTML head tags map to bidirectional hreflang & canonical check | `sw-ui-hreflang-canonical-audit` |
| HTML page DOM to ARIA landmark uniqueness & skip-link verification | `sw-ui-html-landmark-audit` |
| HTML <time> tags to valid machine-readable datetime attribute check | `sw-ui-html-time-datetime-lint` |
| Frontend UI components AST to hardcoded currency/date format audit | `sw-ui-i18n-intl-hardcode-scan` |
| Embedded <iframe> HTML snippets to sandbox, title & lazy-loading lint | `sw-ui-iframe-sandbox-audit` |
| HTML <script type=importmap> + integrity map to SRI hash & conflict QA | `sw-ui-importmap-sri-verify` |
| HTML files with inline <script>/onclick to strict CSP SHA-256 & move plan | `sw-ui-inline-script-csp-extract` |
| Web app hotkey registry JSON to OS/browser collision & chord audit | `sw-ui-keyboard-shortcut-conflicts` |
| Toast/status/alert markup to aria-live politeness & role=status audit | `sw-ui-live-region-a11y-audit` |
| Lottie animation JSON to missing asset, expression & frame-rate lint | `sw-ui-lottie-web-compat-lint` |
| Module Federation / micro-frontend remotes JSON to singleton drift audit | `sw-ui-microfrontend-shared-deps` |
| <picture> elements to AVIF->WebP->JPEG source ordering & alt check | `sw-ui-picture-source-mime-order` |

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
