---
name: n91-cx-crm-01
description: Route commerce, SaaS-ARR & technical-SEO memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 CX CRM 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Customer store-credit wallet + cart items to policy-valid redemption & expiry JSON | `cx-store-credit-cart-apply` |
| Daily SKU zero-stock log + baseline velocity CSV to estimated lost revenue JSON | `cx-stockout-lost-sales-calc` |
| Multi-parcel order fulfillment JSON to line-quantity conservation & tracking check | `cx-split-shipment-line-tieout` |
| Store-grade A/B/C fixture capacities + assortment SKU list to allocation cap audit | `cx-store-assortment-cap-check` |
| Store-level SKU stock & sales-velocity CSV to surplus-to-stockout transfer plan | `cx-store-to-store-rebalance` |
| Customer & vendor SaaS contracts CSV to auto-renew opt-out deadline .ics pack | `cx-renewal-notice-cutoff-ics` |
| Customer expansion orders CSV to Seat-Upsell vs Cross-Sell vs Price-Uplift ARR | `cx-expansion-type-arr-bridge` |
| Consumption/metered monthly revenue CSV to committed base vs trailing run-rate | `cx-usage-arr-runrate-calc` |
| Quarterly Net-New ARR + prior-quarter S&M GAAP expense CSV to SaaS Magic Num | `cx-saas-magic-number-calc` |
| Free/trial workspace daily telemetry CSV to PQL threshold & AE routing JSON | `cx-pql-usage-trigger-eval` |
| Raw UTM query parameters CSV + channel taxonomy rules to CRM Lead Source | `cx-utm-to-lead-source-map` |
| Weekly 6sense/Bombora/G2 account intent signals CSV to deduplicated surge feed | `cx-abm-intent-surge-rollup` |
| AE travel & client-dinner expense CSV vs CRM opps to per-deal T&E cap audit | `cx-sales-te-policy-audit` |
| Site crawl inlinks & HTTP status CSV to 4xx broken-link & orphan-page report | `cx-crawl-4xx-broken-link-map` |
| Server crawl log URL query strings to infinite faceted-filter crawl trap audit | `cx-crawl-param-trap-audit` |
| Site migration 301 redirect CSV + test URLs to pattern match & UTM pass-thru QA | `cx-redirect-map-query-check` |
| Access log bot UA + reverse-DNS/IP verification to real Googlebot crawl budget | `cx-crawl-log-bot-budget-calc` |
| Staging/dev subdomain URL probe JSON to robots block, auth gate & noindex QA | `cx-staging-noindex-leak-audit` |
| Raw SSR HTML vs headless-rendered DOM snapshot to missing SEO element diff | `cx-ssr-vs-js-dom-seo-diff` |
| Crawled HTML page outlines to single-H1 & zero-skipped-level heading audit | `cx-html-heading-hierarchy-qa` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
