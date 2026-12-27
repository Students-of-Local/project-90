---
name: n94-general-ops-06
description: Route ZFS sanoid, SSL/TLS cert, systemd timer, Terraform, shipping DIM, GTIN, marketplace, VAT, warehouse, DAG, abstract lint, consortium aid, PAR, export control, FAFSA, FCOI, and FERPA memos to 1 of 20 workflows.
---

# N94 General Ops 06

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| ZFS dataset list + RPO spec to sanoid.conf & syncoid cron | `sec-zfs-sanoid-syncoid` |
| PEM bundle metadata (subject/issuer/dates) to leaf->intermediate order check | `ssl-cert-chain-order` |
| Recurring Linux job spec to paired .timer & .service units | `systemd-timer-gen` |
| Terraform .tf module to synced variables.tf & outputs.tf | `terraform-vars-sync` |
| X.509 cert dump to expiry, SAN & chain health JSON | `tls-cert-san-audit` |
| Box LxWxH & actual weight CSV to billable DIM-weight table | `dim-weight-shipping` |
| Raw UPC/EAN/GTIN-14 list to check-digit verified & normalized CSV | `gtin-barcode-validate` |
| Raw product sheet to Shopify/Amazon/Etsy compliant upload CSV | `marketplace-csv-normalize` |
| Old vs new supplier wholesale CSV to margin & MAP-alert table | `supplier-price-diff` |
| Cross-border EU/UK order CSV to VAT rate & net/gross tie-out | `vat-invoice-reconcile` |
| Physical bin count CSV vs system stock to shrinkage variance report | `warehouse-cycle-count` |
| Study-guide concept dependency CSV to cycle-free topological study order JSON | `gov-edu-concept-graph-dag-check` |
| Conference abstract draft + submission rules to word/char cap & blind-leak QA | `gov-edu-conf-abstract-blind-lint` |
| Study-abroad consortium budget + home/host bills to financial-aid disbursement | `gov-edu-consortium-aid-disburse` |
| Faculty/staff Personnel Activity Report (PAR) CSV to 100% FTE & cost-share audit | `gov-edu-effort-par-100pct-audit` |
| Research international travel & foreign-collaborator log to EAR/ITAR screening | `gov-edu-export-control-travel-log` |
| FAFSA SAI, Cost of Attendance (COA) & outside aid to federal financial need | `gov-edu-fafsa-sai-coa-need-math` |
| Investigator Significant Financial Interest (SFI) CSV to PHS $5k FCOI gate | `gov-edu-fcoi-5k-disclosure-audit` |
| Student directory export CSV + FERPA privacy-flag table to safe redacted export | `gov-edu-ferpa-dir-optout-filter` |
| Education-record third-party release log CSV to 34 CFR 99.32 FERPA audit JSON | `gov-edu-ferpa-disclosure-log-qa` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that exact `workflow` slug (read to the final words of the title).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
