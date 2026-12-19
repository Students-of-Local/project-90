---
name: cx-crawl-param-trap-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Server crawl log URL query strings to infinite faceted-filter crawl trap audit | `cx-crawl-param-trap-audit` |
| Multi-step signup/checkout funnel event counts CSV to step drop-off Pareto | `cx-cro-funnel-step-drop-calc` |
| Marketing-to-checkout cross-domain journey log to broken _gl session stitch | `cx-crossdomain-linker-audit` |
| E-commerce filtered category URLs crawl CSV to canonical-to-root & param rule | `cx-ecom-facet-canonical-qa` |
| Storefront PDP/PLP HTML head tags to hero-LCP preload & font-display swap QA | `cx-ecom-lcp-preload-font-qa` |
| Klaviyo/HubSpot/Braze email templates to unclosed Liquid tags & missing default | `cx-email-liquid-fallback-lint` |
| ESP sending domains & DNS config JSON to transactional vs marketing isolation | `cx-email-stream-dkim-split` |
| Subscriber engagement log (opens/clicks/orders) to 180-day sunset suppression | `cx-email-sunset-180d-filter` |
| Hreflang XML sitemap annotations vs HTML head alternate links to conflict diff | `cx-hreflang-xml-vs-html-diff` |
| Crawled HTML page outlines to single-H1 & zero-skipped-level heading audit | `cx-html-heading-hierarchy-qa` |
| HTML document templates to valid BCP-47 html[lang], main landmark & skip-link | `cx-html-lang-landmark-seo-qa` |
| Page image crawl CSV (alt, bytes, width, height, loading) to media bloat QA | `cx-img-seo-weight-alt-audit` |
| In-app growth banners, NPS surveys & modals config JSON to route-collision QA | `cx-inapp-modal-collision-lint` |
| Creator promo-code order log + flat-fee/rev-share terms to campaign ROAS tie | `cx-influencer-code-payout-tie` |
| Creator campaign tracker + post captions JSON to FTC #ad disclosure & live QA | `cx-influencer-ftc-deliverable` |
| ESP SMTP bounce logs (550/421/554) to hard-suppress vs retryable-soft taxonomy | `cx-smtp-bounce-code-classify` |
| Organic social video/image batch + SRT captions to platform spec & timing QA | `cx-social-asset-spec-srt-qa` |
| New blog/landing launch URLs metadata dump to OG image bytes & canonical match | `cx-social-og-preview-cache-qa` |
| Bitly/shortlink campaign manifest CSV to destination URL & UTM tag parity QA | `cx-social-shortlink-utm-audit` |
| Media sponsorship IO guaranteed impressions vs delivered ad logs to make-good | `cx-sponsor-makegood-impr-calc` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title to the exact `workflow` slug above.
2. Extract every `- key: value` bullet into `"fields"` using exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including multiline CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact value.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop, rename, or compute fields. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Server crawl log URL query strings to infinite faceted-filter crawl trap audit
Reference parameters:
- total_hits: 40
- combo_hits: 4

Output:
{"workflow":"cx-crawl-param-trap-audit","fields":{"total_hits":40,"combo_hits":4}}

Input:
Example Intake: Media sponsorship IO guaranteed impressions vs delivered ad logs to make-good
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}]
- notes: "line1\nline2"

Output:
{"workflow":"cx-sponsor-makegood-impr-calc","fields":{"items":[{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}],"notes":"line1\nline2"}}

Input:
Example Intake: Server crawl log URL query strings to infinite faceted-filter crawl trap audit
Reference parameters:
(empty submission)

Output:
{"workflow":"cx-crawl-param-trap-audit","fields":{}}
