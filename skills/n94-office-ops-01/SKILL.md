---
name: n94-office-ops-01
description: Route backlink reclaim, A/B sample size, ad pacing, creative QA, fatigue, invoice tie, landing URL, MER, funnel, editorial cap, Liquid, DKIM, sunset, SEO landmark, img bloat, influencer payout, OG card, and PMax memos to 1 of 20 workflows.
---

# N94 Office Ops 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| External backlink target 404 URLs + live sitemap to 301 reclamation match CSV | `cx-404-backlink-reclaim-map` |
| Baseline CVR, relative MDE %, alpha & 80% power to exact arm N & runtime days | `cx-ab-mde-sample-size-calc` |
| Monthly channel ad budgets + MTD daily spend CSV to linear pacing & run-rate | `cx-ad-budget-pacing-delta` |
| Paid social image/video metadata JSON to 1:1/4:5/9:16 aspect & safe-zone QA | `cx-ad-creative-spec-safezone` |
| Weekly paid social ad-set frequency, CPM & CTR CSV to creative fatigue alerts | `cx-ad-fatigue-ctr-decay-flag` |
| Ad manager platform daily spend CSVs vs monthly platform billing invoices tie | `cx-ad-invoice-spend-tieout` |
| Active paid ads final-URL & tracking-template CSV to 200-status & UTM check | `cx-ad-landing-url-200-utm` |
| Backlink monitor export CSV to lost DR>=50 links & anchor-toxicity audit | `cx-backlink-lost-refdom-audit` |
| Daily total store revenue + all-channel ad spend CSV to MER & aMER scorecard | `cx-blended-mer-ratio-tieout` |
| Customer case-study draft + approved interview quotes to metric grounding QA | `cx-casestudy-metric-grounded` |
| Multi-step signup/checkout funnel event counts CSV to step drop-off Pareto | `cx-cro-funnel-step-drop-calc` |
| Monthly content calendar CSV + writer/editor capacities to bottleneck alert | `cx-editorial-cal-cap-audit` |
| Klaviyo/HubSpot/Braze email templates to unclosed Liquid tags & missing default | `cx-email-liquid-fallback-lint` |
| ESP sending domains & DNS config JSON to transactional vs marketing isolation | `cx-email-stream-dkim-split` |
| Subscriber engagement log (opens/clicks/orders) to 180-day sunset suppression | `cx-email-sunset-180d-filter` |
| HTML document templates to valid BCP-47 html[lang], main landmark & skip-link | `cx-html-lang-landmark-seo-qa` |
| Page image crawl CSV (alt, bytes, width, height, loading) to media bloat QA | `cx-img-seo-weight-alt-audit` |
| Creator promo-code order log + flat-fee/rev-share terms to campaign ROAS tie | `cx-influencer-code-payout-tie` |
| HTML head meta tags dump to OpenGraph 1200x630 image & Twitter summary_large QA | `cx-og-twitter-card-meta-lint` |
| Google Shopping/PMax SKU-level ad spend & conversion CSV to wasted-spend Pareto | `cx-pmax-zero-conv-spend-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that exact `workflow` slug (read to the final words of the title).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`, never drop duplicate items, and never change letter case). Example: `- tags: "x|y|y"` -> `{"tags":"x|y|y"}`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
