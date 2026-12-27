---
name: n94-mixed-04
description: Route CSS grid/selector/z-index, modal/DOM/dup-ID/media/OG/blurhash/LCP, recall RSS, patent claims, pricing, release matrix, robots.txt, RSS digest, SEC table, sitemap, and UTM clean memos to 1 of 19 deterministic workflows.
---

# N94 Mixed 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CSS grid-template-areas strings to rectangular row-col matrix check | `sw-ui-css-grid-areas-lint` |
| CSS rules + HTML/JSX class/tag usage set to safe dead-selector report | `sw-ui-css-unused-selector-prune` |
| CSS z-index declarations across modules to stacking & magic-value audit | `sw-ui-css-zindex-scale-audit` |
| Modal/drawer HTML+ARIA markup to dialog role, labelling & trap audit | `sw-ui-dialog-modal-a11y-check` |
| Rendered HTML DOM snapshot to node count, max depth & bloat warning | `sw-ui-dom-node-count-budget` |
| Rendered HTML/JSX DOM snapshot to duplicate ID & dangling aria-labelledby | `sw-ui-duplicate-id-idref-audit` |
| HTML <video>/<audio> + CSS animations to captions & reduced-motion audit | `sw-ui-media-captions-motion` |
| Route metadata JSON + image manifest to complete OG/Twitter head tags | `sw-ui-open-graph-social-preview` |
| Image manifest dims + aspect ratios to zero-CLS placeholder CSS box | `sw-ui-progressive-image-blurhash` |
| Page DOM image inventory to fetchpriority='high' vs lazy-load LCP audit | `sw-ui-web-vitals-image-priority` |
| CPSC/FDA/NHTSA recall feed XML + household inventory to match alert JSON | `ops-web-recall-notice-rss-filter` |
| Patent claims text to independent-vs-dependent claim tree JSON | `patent-claim-outline` |
| Cleaned SaaS pricing HTML/text to normalized competitor pricing JSON | `pricing-page-extract` |
| Tool/model release notes to normalized feature comparison CSV | `release-matrix-compare` |
| robots.txt + URL test list to exact allow/disallow verdict table | `robots-txt-rule-test` |
| RSS/Atom items to categorized topic digest JSON | `rss-feed-digest` |
| 10-K/10-Q financial table text to cent/million-reconciled JSON | `sec-filing-table-extract` |
| sitemap.xml to duplicate, non-HTTPS, & stale-lastmod audit JSON | `sitemap-url-audit` |
| Raw URL list to canonical tracking-stripped URLs | `url-utm-clean` |

## Extraction Rules

1. Match the ENTIRE memo title (every word, not just the prefix) after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug. (`duplicate ID` -> `sw-ui-duplicate-id-idref-audit`, NOT `sw-ui-dom-node-count-budget`.)
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
