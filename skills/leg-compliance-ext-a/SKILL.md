---
name: leg-compliance-ext-a
description: Route unstructured legal compliance memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Legal Compliance Memo Router & Field Extractor

Read the memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited deterministic script computes and verifies it from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Vendor DPA transfer list + DPF registry CSV to active-cert & fallback audit | `leg-dpf-active-cert-verify` |
| NYDFS 23 NYCRR 500 control evidence CSV to April-15 annual filing audit | `leg-nydfs-500-annual-cert` |
| Consumer loan Closing Disclosure CSV to Reg Z APR 1/8% tolerance check | `leg-tila-regz-apr-tolerance` |
| Custodian hold notice log CSV to overdue ack & 90d reminder escalation | `leg-litigation-hold-ack-ledger` |
| Deposition transcript + witness errata sheet CSV to 30-day & delta JSON | `leg-depo-errata-apply-diff` |
| Multi-witness deposition exhibit logs CSV to unified Bates master index | `leg-depo-exhibit-bates-xwalk` |
| Matter UTBMS L100-L500 budget CSV + WIP/billed CSV to accrual variance | `leg-matter-phase-budget-var` |
| Municipal tax-lien certificate CSV to per-diem interest & redemption | `leg-tax-lien-redemption-calc` |
| Parcel GIS buffer CSV (300ft) vs variance mailing list to abutter gap | `leg-zoning-abutter-notice-qa` |
| Public property surplus disposition CSV to reserve, bid & title transfer | `leg-gov-surplus-auction-audit` |
| Planned site layoff roster CSV to federal WARN 60d & state mini-WARN | `leg-warn-act-60d-headcount` |
| Forensic collection chain-of-custody CSV + E01 logs to SHA-256 parity | `leg-ediscovery-custody-hash-qa` |
| Employee equity trade requests CSV + MNPI blackout calendar to clear QA | `leg-insider-window-preclear-qa` |
| Litigation VDR audit log CSV to unauthorized download & AEO-tier check | `leg-litigation-vdr-access-audit` |
| Incident forensic timeline CSV + artifact store to evidence hash-chain QA | `leg-forensic-timeline-hash-link` |
| Trademark search hits CSV + target mark to DuPont confusion triage | `leg-trademark-dupont-triage` |
| Carta/Shareworks stock certificate ledger CSV to Rule 144 legend audit | `leg-stock-ledger-rule144-qa` |
| Pre-split stockholder CSV + split ratio + FMV to post-split & cash-in-lieu | `leg-stock-split-fractional-cash` |
| USPTO Patent Center bibliographic XML vs internal IPMS docket CSV | `leg-patent-center-xml-reconcile` |
| Registered US trademark reg dates CSV to Section 8, 9 & 15 filing .ics | `leg-uspto-tm-sec8-9-15-calc` |

## Extraction Rules

1. Match the ENTIRE title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to the single exact row above and copy the EXACT `workflow` slug. Never guess from one word and never kebab-case the title.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets into `"fields"`:
   - NEVER copy example keys unless that exact `- key:` line is in the memo. NEVER turn title words or symbols (`+`, `&`, `/`) into keys, and NEVER split a prose bullet into extra keys.
   - Unquoted integers become JSON numbers (`8` -> `8`); unquoted `true`/`false`/`null` become JSON literals. Already-quoted values (`"..."`) are valid JSON strings: copy the inner text ONCE, keep inner escapes verbatim. A quoted value containing `|` or `:` is ONE single JSON string verbatim: NEVER split it into a JSON array or object.
3. Copy EVERY `- key:` bullet from the memo into `"fields"` in order, spelling keys character-for-character. Dropping any bullet is an error, including a middle bullet or one named `fields`, `workflow`, or `note_text`. Keep inner characters (`'`, `^`, `~`, `=`, `?`, `;`, `|`, `,`) unchanged.
4. Output minified JSON only, starting `{` and ending `}`. No prose, no thinking, no markdown fences.

## Examples (synthetic; never copy these keys into real outputs)

```
Subject: Sample Alpha Ledger Check
- count_total: 10
- count_done: 7
- label: "north|east"
=> {"workflow":"<exact-column-2-slug>","fields":{"count_total":10,"count_done":7,"label":"north|east"}}

Memo - Sample Mid-Key Audit
- alpha: 2
- beta_flag: true
- gamma_note: "ok:go"
- delta: 5
=> {"workflow":"<exact-column-2-slug>","fields":{"alpha":2,"beta_flag":true,"gamma_note":"ok:go","delta":5}}
```
