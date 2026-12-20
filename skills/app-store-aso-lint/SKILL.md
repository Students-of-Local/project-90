---
name: app-store-aso-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| App Store / Google Play listing draft to exact character & keyword lint | `app-store-aso-lint` |
| Channel spend, new customers, ARPU & gross margin to CAC/LTV/payback | `cac-ltv-payback-calc` |
| Google/Meta/LinkedIn campaign & ad-set names to strict delimited taxonomy QA | `cx-ad-campaign-naming-lint` |
| Performance agency monthly retainer + % of media spend bill vs ad logs tie | `cx-agency-media-fee-invoice-tie` |
| Outbound marketing email MIME + HTML to RFC 8058 One-Click Unsub & footer QA | `cx-canspam-footer-header-lint` |
| Ad creative test log (production cost, spend, CPA vs control) to creative ROI | `cx-creative-winrate-cost-calc` |
| Subject-line / CTA A/B holdout email metrics to statistical winner & roll-out | `cx-email-ab-ztest-winner` |
| Scheduled email campaign HTML links + probe table to UTM & 404 pre-send check | `cx-email-cta-utm-200-audit` |
| Lifecycle email automation workflow JSON to reachability & cycle-free DAG QA | `cx-email-drip-dag-validator` |
| Marketing HTML email template to 600px table, alt-text & zero-script lint | `cx-email-html-inline-alt-lint` |
| Indexed PDF spec-sheets & whitepapers HTTP dump to X-Robots-Tag & canonical QA | `cx-pdf-xrobots-canonical-qa` |
| Sponsored podcast episode transcripts + ad-buy sheet to read-duration & link QA | `cx-podcast-adread-ts-attrib` |
| Search campaign keyword export to cross-adgroup duplicate & cannibalization QA | `cx-ppc-matchtype-overlap-qa` |
| User preference-center opt-ins vs ESP list memberships to topic-consent diff | `cx-pref-center-topic-sync` |
| Draft press release text + fact sheet to AP dateline, embargo UTC & quote QA | `cx-press-release-ap-embargo` |
| PDP AggregateRating JSON-LD vs verified review database counts to drift audit | `cx-product-rating-schema-qa` |
| Programmatic SEO landing pages text dump to 5-gram Jaccard dup & word-count QA | `cx-pseo-thin-dup-shingle-qa` |
| Mobile push campaign JSON payloads to APNs/FCM 4KB byte cap & deep-link lint | `cx-push-payload-bytes-deeplink` |
| Customer referral signups log to self-referral IP, card & email-alias block | `cx-referral-self-fraud-audit` |
| Site robots.txt file + critical URL test suite to crawl-allow/block matrix | `cx-robots-txt-precedence-qa` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}
