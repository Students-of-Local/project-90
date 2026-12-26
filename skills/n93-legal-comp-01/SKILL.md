---
name: n93-legal-comp-01
description: Route SLA, JDA IP, force majeure, AI opt-out, indemnity, contract diff, COI, VPAT, definitions, amendments, FDD, retainage, Davis-Bacon & Buy America memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Legal Comp 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| SLA maintenance & credit text to exclusion flags & claim-window JSON | `leg-sla-exclusion-parse` |
| Joint Development Agreement text to foreground vs background IP JSON | `leg-jda-ip-ownership-split` |
| Force Majeure clause text to covered events, payment & walkaway JSON | `leg-force-majeure-trigger` |
| AI/Data clause text to input/output ownership & training restriction JSON | `leg-ai-training-optout-clause` |
| Counterparty indemnity clause vs standard template to missing-prong JSON | `leg-indemnity-reciprocity-diff` |
| Baseline v1 text vs clean v2 contract text to untracked section diff JSON | `leg-silent-contract-diff` |
| Contract insurance section + ACORD COI fields to coverage gap matrix JSON | `leg-insurance-clause-vs-coi` |
| Outsourcing agreement benchmarking text to trigger, panel & fee-reset JSON | `leg-bpo-benchmarking-extract` |
| Software procurement accessibility text to WCAG level & VPAT SLA JSON | `leg-accessibility-vpat-clause` |
| Contract body parenthetical definitions to usage-vs-definition parity JSON | `leg-inline-definition-reconcile` |
| Execution page text + entity table to signature-block completeness JSON | `leg-signature-block-audit` |
| Base MSA + Amendments 1..N text to current consolidated effective terms | `leg-amendment-chain-rollup` |
| Global MSA + local affiliate joinders to entity hierarchy & cap-pool JSON | `leg-affiliate-joinder-lineage` |
| Franchise agreement & FDD Items 5-7 text to fees, royalty & radius JSON | `leg-franchise-fdd-fee-extract` |
| Construction subcontract text to progress billing, retainage % & lien JSON | `leg-aia-subcontract-retainage` |
| Cyber policy schedule + MSA minimums to sublimit & retro-date audit JSON | `leg-cyber-insurance-endorsement` |
| Contractual vuln SLA table + open CVE aging CSV to breach-flag report | `leg-vuln-remediation-sla-match` |
| Federal grant subaward text + budget CSV to 2 CFR 200 de minimis tie-out | `leg-2cfr200-grant-cost-check` |
| Certified payroll CSV + DOL wage determination to Davis-Bacon compliance | `leg-davis-bacon-wage-audit` |
| Contract BOM component CSV to Buy American Act domestic-content % JSON | `leg-buy-america-bom-pct` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
