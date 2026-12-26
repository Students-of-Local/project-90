---
name: n94-general-ops-16
description: Route tax packet, utility tier, budget, cancel parity, empty state, schema compat, NPS loop, OAuth scope, onboarding lift, privacy banner, push funnel, QPR tieout, rate limit, RBAC, flag parity, SCIM, SDK EOL, SOC2, and ALJ memos to 1 of 20 deterministic workflows.
---

# N94 General Ops 16

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Verified tax lines to completed official returns, schedules, attachments and payment vouchers | `us-tax-official-form-assembly` |
| Final U.S. tax packet with every filing, signer, deadline and payment accounted for | `us-tax-signature-ready-packet` |
| Tiered electric/water usage + rate tariff to verified bill tie-out | `utility-tier-bill-verify` |
| Monthly net income + fixed/variable bills to zero-based budget JSON | `zero-based-budget-plan` |
| Signup vs self-serve cancellation DOM click-step logs to FTC click-parity QA | `cx-cancel-flow-step-parity` |
| App route manifest + component test inventory to missing empty-state view QA | `cx-empty-state-coverage-qa` |
| Customer CSV/JSON self-serve export snapshots across releases to schema compat | `cx-export-schema-compat-qa` |
| NPS detractor (0-6) responses + PM/CSM follow-up tickets to 72h close-loop QA | `cx-nps-detractor-loop-tie` |
| Marketplace registered OAuth apps JSON to broad-wildcard scope & token-TTL QA | `cx-oauth-app-scope-audit` |
| Onboarding flow variant A/B cohort CSV to Day-1 setup & Day-14 retention lift | `cx-onboarding-lift-cohort` |
| Geo-targeted privacy/consent config JSON across EU/UK/CA/US-states to rule QA | `cx-privacy-banner-region-qa` |
| Mobile OS notification pre-prompt vs system-prompt logs to opt-in conversion | `cx-push-optin-prompt-funnel` |
| Quarterly Product Review slide numbers vs BI warehouse CSV to exact parity QA | `cx-qpr-deck-metric-tieout` |
| Per-tenant per-minute QPS histogram + proposed tier limits to 429-throttled list | `cx-ratelimit-429-impact-calc` |
| Role permission matrix (Owner/Admin/Editor/Viewer) vs API route ACLs to audit | `cx-rbac-seat-matrix-check` |
| Sandbox vs production tenant feature-flag & rate-limit config JSON to drift QA | `cx-sandbox-prod-flag-parity` |
| Okta/Entra SCIM provisioning logs vs active app user seats to sync mismatch | `cx-scim-seat-sync-audit` |
| User-Agent SDK version telemetry CSV + EOL policy to outdated-caller notify | `cx-sdk-version-eol-audit` |
| Production deploy tags, merged PRs & Jira tickets CSV to SOC2 2-person trail | `cx-soc2-pr-approval-trail` |
| Administrative law docket log CSV to APA hearing notice & order SLA | `leg-alj-hearing-notice-sla` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
