---
name: n92-general-ops-08
description: Route sales, marketing, MRR bridge, UTM, ROAS, SEO redirect/hreflang, and email deliverability memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 General Ops 08 (Sales, MRR, UTM, ROAS, SEO & Deliverability)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Inbound lead batch + rep territories/caps to deterministic routing CSV | `territory-round-robin-map` |
| Monthly customer MRR CSV to New/Expansion/Contraction/Churn bridge | `mrr-waterfall-bridge` |
| CRM accounts CSV to normalized-domain & fuzzy-name merge plan | `crm-account-dedupe-plan` |
| Rep closed-won CSV + quarterly quotas to attainment & leaderboard JSON | `quota-attainment-rollup` |
| Signup email list to freemail/edu/gov/corporate & role-address CSV | `lead-email-domain-classify` |
| Expiring contracts CSV to 90-day renewal pipeline & uplift schedule | `renewal-expansion-forecast` |
| Affiliate/partner referral CSV to net-of-refund commission statement | `partner-referral-payout` |
| Calendar booking & CRM attendance CSV to show-rate by source table | `demo-no-show-metrics` |
| Campaign brief table to normalized lowercase UTM URL manifest CSV | `utm-campaign-builder` |
| Multi-channel ad CSV (Google/Meta/LinkedIn) to CTR/CPC/CPA/ROAS table | `ad-spend-roas-rollup` |
| RSA ad headlines & descriptions to strict 30/90-char & policy lint | `search-ads-copy-lint` |
| Search Console query-by-URL CSV to keyword cannibalization report | `keyword-cannibal-audit` |
| Multilingual site URL map to reciprocal BCP-47 hreflang audit JSON | `hreflang-matrix-validate` |
| Crawl CSV (URL -> status -> redirect -> canonical) to chain & loop audit | `canonical-redirect-chain` |
| Keyword export CSV to Informational/Commercial/Transactional cluster map | `keyword-intent-cluster` |
| DNS TXT records (SPF/DKIM/DMARC/BIMI) to sending-domain health JSON | `email-deliverability-card` |
| Approved launch facts + publish dates to platform-validated schedule CSV | `social-calendar-csv` |
| Media/podcast mention alerts to deduplicated coverage ledger CSV | `press-mention-clip-log` |
| Conduct trial runs of programs and software applications | `onet-1268-conduct-trial-runs-programs-software` |
| Write, analyze, review, and rewrite programs | `onet-1273-write-analyze-review-rewrite-programs` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
