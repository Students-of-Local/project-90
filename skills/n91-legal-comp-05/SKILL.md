---
name: n91-legal-comp-05
description: Route IP/USPTO, corporate governance, VAT/EORI, Rule 10b5-1 & M&A diligence memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 Legal Comp 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Product/service descriptions CSV + USPTO ID Manual to Nice 1-45 JSON | `leg-nice-class-id-manual-map` |
| Nonprofit director questionnaire & comp CSV to IRS 990 Part VI governance | `leg-nonprofit-990-indep-board` |
| Public Benefit Corp charter purpose + annual KPI CSV to DGCL 366(b) audit | `leg-pbc-annual-benefit-report` |
| Global subsidiary tax/trade ID CSV to EIN, EU VAT & EORI syntax audit | `leg-vat-eori-ein-master-lint` |
| California corporate registration CSV to biennial/annual SI-550/LLC-12 | `leg-ca-statement-info-si550` |
| New York LLC formation log to 120-day Section 206 newspaper pub audit | `leg-ny-biennial-pub-llc-audit` |
| Food/wine SKU labels & product specs CSV to EU PDO/PGI & cert-mark audit | `leg-tm-geographical-indication` |
| PCT Chapter I RO/US filing metadata + page count to transmittal/search fee | `leg-patent-pct-ro-us-fee-split` |
| Madrid IR portfolio + target expansion countries CSV to MM4 fee & class | `leg-wipo-madrid-subseq-desig` |
| M&A FOSSID/BlackDuck code-scan CSV to AGPL/GPL contamination remediation | `leg-ma-oss-copyleft-remediate` |
| Crown-jewel trade-secret repo/vault ACL CSV to need-to-know & NDA audit | `leg-trade-secret-access-tier` |
| Corporate registrar domain CSV + RDAP JSON to lock, DNSSEC & expiry QA | `leg-brand-domain-lock-dnssec` |
| Executive Rule 10b5-1 trading plans CSV to 90d/120d cooling-off audit | `leg-rule10b51-cooling-off-qa` |
| Option grant ledger CSV + board UWC timestamps + 409A dates to anomaly QA | `leg-equity-grant-backdate-scan` |
| M&A/Diligence VDR invite CSV + NDA registry to ungated-access audit | `leg-vdr-watermark-nda-log-qa` |
| IoT/telematics device activation telemetry CSV to SEP patent-pool report | `leg-patent-pool-avanci-royalty` |
| Equity platform (Carta/Pulley) admin permissions CSV to least-priv & 2FA | `leg-stock-admin-carta-rbac-qa` |
| Source escrow deposit tarball + deterministic build log to binary hash QA | `leg-escrow-build-repro-verify` |
| SEC EDGAR Next user account & Login.gov API token CSV to delegation QA | `leg-sec-edgar-filer-next-auth` |
| R&D facility print-spooler & badge logs CSV to uncollected M&A print alert | `leg-trade-secret-print-dlp-qa` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
