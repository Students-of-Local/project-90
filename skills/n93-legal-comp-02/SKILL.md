---
name: n93-legal-comp-02
description: Route procurement, GSA/NASPO, Byrd, DBE, DCAA, GDPR DSAR, CPRA, legal-hold, consent UX, and RoPA memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Legal Comp 02 (GSA, Byrd, DBE, DCAA, GDPR, CPRA & RoPA)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Agency PO lines vs GSA Schedule / NASPO price-list CSV to overcharge audit | `leg-gsa-naspo-price-ceiling` |
| Federal contract packet + SF-LLL disclosure to Byrd Amendment audit JSON | `leg-byrd-lobbying-cert-check` |
| Prime contractor spend CSV vs DBE/WBE/SDVOSB goals to attainment % JSON | `leg-dbe-sdvosb-goal-reconcile` |
| Utility/cable gross-receipts CSV + franchise ordinance to fee remittance JSON | `leg-municipal-franchise-fee` |
| Vendor bid disclosures + former-official roster to cooling-off audit JSON | `leg-procurement-coi-coolingoff` |
| Subrecipient federal expenditure CSV to $1M Single Audit risk tier JSON | `leg-grant-single-audit-screen` |
| Public union CBA text + employee seniority CSV to step-raise & longevity | `leg-municipal-cba-step-pay` |
| Agency/nonprofit exemption certificates + invoice CSV to tax-exempt audit | `leg-gov-tax-exempt-cert-audit` |
| GovCon GL expense CSV to FAR Part 31 unallowable cost segregation JSON | `leg-dcaa-unallowable-cost-flag` |
| RFP debriefing & award notice dates to 5d/10d GAO protest & CICA stay .ics | `leg-bid-protest-gao-clock` |
| Sealed RFP bid submissions + mandatory checklist to responsive/reject JSON | `leg-municipal-rfp-responsiveness` |
| Economic-development PILOT agreement + headcount CSV to clawback check | `leg-municipal-tax-abatement-kpi` |
| GDPR DSAR intake log CSV to 1-month & Art. 12(3) 2-month extension .ics | `leg-gdpr-dsar-extension-calc` |
| CCPA/CPRA privacy ticket log CSV to 10-biz-day ack & 45-day SLA audit | `leg-cpra-dsar-clock-audit` |
| Erasure queue CSV + legal-hold & tax-retention flags to safe purge plan | `leg-dsar-legal-hold-filter` |
| Sensitive-PI opt-out events CSV vs downstream CRM/ad webhook logs diff | `leg-spi-limit-use-propagate` |
| CMP banner DOM & button-metrics JSON to symmetric consent-UX audit | `leg-dark-pattern-consent-audit` |
| Email, SMS & web CMP consent logs CSV to timestamped latest-wins table | `leg-preference-center-merge` |
| Controller RoPA CSV/JSON inventory to GDPR Article 30(1) gap report | `leg-ropa-art30-controller-lint` |
| Retention schedule CSV vs S3/GCS Terraform lifecycle JSON to TTL drift | `leg-s3-retention-lifecycle-sync` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
