---
name: n91-cx-crm-03
description: Route growth analytics, UTM/GA4 attribution, A/B guard, paid-media & e-commerce SEO memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 Cx Crm 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Running A/B tests metadata vs sample targets to premature-peeking stop block | `cx-ab-horizon-peeking-guard` |
| GA4 landing-page query log CSV to uppercase UTM drift & email-in-URL PII leak | `cx-utm-pii-casing-rogue-audit` |
| Marketing-to-checkout cross-domain journey log to broken _gl session stitch | `cx-crossdomain-linker-audit` |
| Referral invite funnel CSV (users, invites, signups) to K-factor & cycle math | `cx-viral-k-factor-cohort-calc` |
| App Store / Play Console weekly keyword rank & store-listing CVR CSV to diff | `cx-aso-rank-cvr-weekly-diff` |
| Pricing-page clickstream & checkout CSV to annual-toggle & plan-tier mix calc | `cx-pricing-page-annual-split` |
| Bitly/shortlink campaign manifest CSV to destination URL & UTM tag parity QA | `cx-social-shortlink-utm-audit` |
| Creator campaign tracker + post captions JSON to FTC #ad disclosure & live QA | `cx-influencer-ftc-deliverable` |
| Media sponsorship IO guaranteed impressions vs delivered ad logs to make-good | `cx-sponsor-makegood-impr-calc` |
| Google/Meta/LinkedIn/GTM user permissions vs HR active roster to orphan access | `cx-ad-acct-rbac-access-audit` |
| Channel marginal ROAS curves + monthly budget cap to constrained spend plan | `cx-channel-budget-roas-cap` |
| Meta/TikTok/YT video retention CSV (impr, 3s, 15s, thruplay) to hook/hold rate | `cx-video-hook-hold-rate-calc` |
| Freemium user paywall-impression & upgrade events CSV to trigger CVR & lag | `cx-paywall-trigger-conv-lag` |
| New-signup onboarding checklist telemetry CSV to step completion & D30 retain | `cx-activation-checklist-funnel` |
| Launch waitlist signup & verified-referral log to rank & invite wave batch | `cx-waitlist-referral-pos-math` |
| In-app growth banners, NPS surveys & modals config JSON to route-collision QA | `cx-inapp-modal-collision-lint` |
| Marketing landing-page A/B counts split by device/browser to segment SRM chi2 | `cx-ab-test-srm-segment-audit` |
| E-commerce filtered category URLs crawl CSV to canonical-to-root & param rule | `cx-ecom-facet-canonical-qa` |
| Out-of-stock / retired PDP URLs + stock ETA CSV to 200/301/410 policy audit | `cx-oos-product-http-policy` |
| Paginated category URLs (?page=2..N) crawl dump to self-canonical & title QA | `cx-category-page-canon-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
