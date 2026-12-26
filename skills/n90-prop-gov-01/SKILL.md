---
name: n90-prop-gov-01
description: Route commercial insurance & underwriting memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Prop Gov 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Builders-risk dec page + construction budget to hard/soft/DSU limit tie-out | `gov-ins-builders-risk-hard-soft` |
| Expiring D&O/E&O/medmal policy + 1/2/3-yr ERP table to tail-coverage cost | `gov-ins-erp-tail-premium-calc` |
| Commercial P&L + CP 15 15 worksheet to Business Income insurable limit & coin | `gov-ins-bi-ee-worksheet-math` |
| Employee-mileage & rental-car log + HNOA endorsement to radius & exposure audit | `gov-ins-hnoa-exposure-audit` |
| Expiring vs renewal policy form schedules to added/dropped endorsement diff JSON | `gov-ins-renewal-endorsement-diff` |
| Policy term dates, cancel date & short-rate table to exact unearned return cents | `gov-ins-prorata-shortrate-cancel` |
| Auto crash call transcript & police report to fault, VIN & coverage-code JSON | `gov-ins-auto-fnol-fault-struct` |
| Premises slip-and-fall incident log to claimant, witness & vendor-tender JSON | `gov-ins-gl-incident-tender-json` |
| Inland-marine scheduled jewelry/equipment list vs loss claim to sublimit payout | `gov-ins-scheduled-floater-tieout` |
| Independent adjuster (IA) time-and-expense invoice vs carrier fee schedule audit | `gov-ins-ia-tpa-fee-bill-audit` |
| Large-deductible casualty paid-loss bordereau to monthly insured reimbursement | `gov-ins-high-deductible-billing` |
| Interrupted monthly revenue/COGS/payroll logs to net BI loss after makeup sales | `gov-ins-bi-saved-expense-makeup` |
| GL policy composite rate + audited revenue/subcontractor CSV to final audit bill | `gov-ins-gl-sales-payroll-audit` |
| Expiring vs renewed policy book CSV to policy-retention, premium-retention & rate | `gov-ins-renewal-retention-cohort` |
| Multi-year claim list + variable loss-cap options ($50k/$100k/$250k) to summary | `gov-ins-shock-cap-experience` |
| Policy exposure schedule CSV to earned car-years, building-years & $100 payroll | `gov-ins-exposure-unit-normalize` |
| MGA monthly bound-policy bordereaux CSV vs binder-authority rules to audit JSON | `gov-ins-binding-auth-bordereaux` |
| Policy state/ZIP & property/auto premium CSV to guaranty-fund & municipal tax | `gov-ins-guaranty-fire-surcharge` |
| Commercial driver MVR violations CSV + carrier point table to driver eligibility | `gov-ins-fleet-driver-mvr-matrix` |
| Property address PPC class (1-10), hydrant ft & fire-station miles to eligibility | `gov-ins-iso-ppc-hydrant-check` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
