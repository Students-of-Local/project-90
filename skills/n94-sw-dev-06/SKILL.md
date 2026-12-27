---
name: n94-sw-dev-06
description: Route SDF font QA, frame pacing, Steam Input VDF, sequence diagrams, web tests, tech docs, OpenGraph, PWA manifest, srcset, Storybook, SVG sprite, aria-hidden trap, button-vs-link, clipboard fallback, CWV p75, CSP, CSS breakpoints, clamp(), and color-mix memos to 1 of 20 deterministic workflows.
---

# N94 Sw Dev 06

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| MSDF/SDF font atlas metrics JSON + target UI px sizes to spread QA | `sw-game-font-sdf-spread-atlas-qa` |
| Frame-time telemetry CSV (ms/frame + target 60/120fps) to 1%-low & hitch | `sw-game-frame-pacing-stutter-csv` |
| Game input actions + localized action-set CSV to Steam Input .vdf | `sw-game-steam-input-action-vdf` |
| Develop system interaction or sequence diagrams | `onet-14730-develop-interaction-sequence-diagrams` |
| Perform Web site tests according to planned schedules, or after any Web site or product revision | `onet-21706-perform-web-site-tests-according` |
| Research, document, rate, or select alternatives for Web architecture or technologies | `onet-21710-research-document-rate-select-alternatives` |
| Write and edit technical documentation for digital interface products and designs | `onet-21713-write-edit-technical-documentation-digital` |
| HTML head to complete OpenGraph & Twitter Card lint JSON | `opengraph-meta-audit` |
| App metadata & icon files to valid W3C manifest.webmanifest | `pwa-manifest-gen` |
| Image width variants + layout breakpoints to valid srcset & sizes | `srcset-responsive-img` |
| TypeScript component Props interface to Storybook CSF3 stories | `storybook-args-from-props` |
| Directory of SVG files to clean <symbol> SVG sprite sheet | `svg-sprite-pack-plan` |
| HTML/DOM tree to focusable controls trapped inside aria-hidden='true' | `sw-ui-aria-hidden-focusable-trap` |
| JSX/HTML templates to <a href> vs <button> semantic misuse audit | `sw-ui-button-vs-link-audit` |
| Frontend copy-button handlers to navigator.clipboard HTTPS & feedback lint | `sw-ui-clipboard-copy-fallback-lint` |
| RUM Core Web Vitals telemetry CSV to p75 LCP/INP/CLS device scorecard | `sw-ui-crux-rum-p75-cohort-rollup` |
| Content-Security-Policy header string to unsafe-inline & bypass audit | `sw-ui-csp-policy-hardening` |
| Stylesheet @media queries to breakpoint gap, overlap & unit-mix audit | `sw-ui-css-breakpoint-consistency` |
| Min/max font px & viewport breakpoints to exact CSS clamp() expression | `sw-ui-css-clamp-fluid-math` |
| Modern CSS oklch/color-mix styles to @supports fallback check | `sw-ui-css-color-mix-fallback` |

## Extraction Rules

1. Match the ENTIRE memo title (every word, not just the prefix) after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
