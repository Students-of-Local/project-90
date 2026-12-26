---
name: n93-legal-comp-03
description: Route HIPAA Safe Harbor, shadow OAuth, SOC 2 sampling/CC8.1/UAR/vendor, ISO 27001, NIST CSF, NIS2, SOX SoD, AML SAR, OFAC & FINRA 17a-4 memos to 1 of 20 deterministic workflows.
---

# N93 Legal Comp 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| De-identified clinical dataset CSV to Safe Harbor 18-identifier scan | `leg-hipaa-safeharbor-csv-audit` |
| Workspace/Entra OAuth grant CSV + approved app list to risk register | `leg-shadow-oauth-app-triage` |
| Cloud drive/SharePoint file inventory CSV to missing sensitivity label | `leg-drive-label-coverage-audit` |
| Pseudonymization key-vault metadata CSV to key-separation & rotation audit | `leg-pseudo-salt-rotation-audit` |
| Audit control population counts CSV to AICPA SOC 2 sampling plan JSON | `leg-soc2-sample-size-calc` |
| Merged GitHub PR JSON + Jira ticket CSV to SOC 2 CC8.1 parity report | `leg-soc2-pr-change-mgmt-tieout` |
| IdP/AWS user entitlements CSV + manager signoffs to SOC 2 UAR audit | `leg-soc2-quarterly-uar-audit` |
| Critical vendor register CSV + SOC 2 report dates to 365d overdue audit | `leg-soc2-vendor-annual-review` |
| Enterprise risk register CSV to inherent/residual score & owner lint JSON | `leg-soc2-risk-register-math` |
| Active employee roster CSV vs LMS policy-ack CSV to 100% completion diff | `leg-soc2-policy-ack-reconcile` |
| ISO 27001:2022 Statement of Applicability CSV to 93-control gap report | `leg-iso27001-soa-93-audit` |
| HIPAA Security Rule matrix CSV to Required vs Addressable audit JSON | `leg-hipaa-safeguard-eval-lint` |
| Covered-entity workforce CSV + HIPAA LMS log to annual compliance audit | `leg-hipaa-training-sanction-log` |
| ePHI asset inventory CSV vs Security Risk Analysis rows to coverage audit | `leg-hipaa-sra-ephi-coverage` |
| NIST CSF 2.0 subcategory assessment CSV to Tier gap & priority JSON | `leg-nist-csf-2-tier-gap` |
| NIS2 security incident log CSV to 24h early-warning & 72h CSIRT clock | `leg-nis2-24h-72h-notice-calc` |
| ERP/GitHub/AWS user-role CSV + SoD rule pairs to segregation conflict JSON | `leg-sox-sod-conflict-matrix` |
| Cash/wire transaction alerts CSV to $10k structuring & 30d SAR deadline | `leg-aml-structuring-sar-clock` |
| Sanctions alert queue CSV + SDN export to fuzzy score & signoff audit | `leg-ofac-sdn-disposition-audit` |
| Broker-dealer archive manifest JSON to FINRA 4511 / 17a-4 WORM check | `leg-finra-17a4-worm-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
