---
name: n90-sw-dev-07
description: Route CSS, DOM, ARIA, and frontend-performance audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# Software Dev 07

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Physical left/right CSS rules to RTL-safe logical property patch | `sw-ui-css-logical-rtl-migrate` |
| CSS @keyframes & transitions to layout-thrashing property audit | `sw-ui-css-compositor-anim-lint` |
| CSS custom property & @keyframes definitions vs usages to orphan report | `sw-ui-css-dead-vars-keyframes` |
| CSS 100vh layout declarations to mobile browser-chrome overflow 100dvh fix | `sw-ui-css-dvh-mobile-vh-audit` |
| Canvas/WebGL setup code to devicePixelRatio & ResizeObserver check | `sw-ui-canvas-hidpi-dpr-audit` |
| Frontend JS/TS/Vue/Svelte AST to raw HTML XSS sink & sanitizer audit | `sw-ui-dom-xss-sink-inventory` |
| Vite/esbuild metafile.json + route budgets to chunk & dup-dep audit | `sw-ui-bundle-metafile-budget` |
| .browserslistrc targets + CSS/JS feature inventory to compat gate | `sw-ui-browserslist-feature-gate` |
| Cookie banner DOM + styles to accept/reject visual & click parity check | `sw-ui-cookie-consent-parity-audit` |
| Custom dropdown/autocomplete DOM to ARIA 1.2 combobox contract check | `sw-ui-aria-combobox-pattern-lint` |
| Tab widget HTML markup to tablist, aria-selected & tabpanel bijection | `sw-ui-aria-tabs-tabpanel-bijection` |
| Stylesheet @layer declarations across entrypoints to cascade order audit | `sw-ui-css-layer-cascade-order` |
| CSS @container rules to missing container-type & named-container check | `sw-ui-css-container-query-fallback` |
| Static CDN deploy manifest + HTTP headers to HTML vs hashed-asset audit | `sw-ui-cache-fingerprint-headers` |
| Built HTML critical CSS/font links to HTTP 103 Early Hints Link header | `sw-ui-early-hints-link-sync` |
| React/Next route tree to missing ErrorBoundary & Suspense fallback audit | `sw-ui-error-boundary-route-coverage` |
| Component CSS to Windows High Contrast forced-colors & transparent border | `sw-ui-css-prefers-contrast-audit` |
| React component className strings to colliding Tailwind utility audit | `sw-ui-clsx-tailwind-merge-lint` |
| Sortable data-grid HTML/JSX to aria-sort, th[scope] & caption audit | `sw-ui-aria-table-sort-headers` |
| Failing UI theme JSON tokens to minimal OKLCH lightness WCAG AA patch | `sw-ui-design-token-contrast-repair` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
