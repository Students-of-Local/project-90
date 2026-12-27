---
name: n94-general-ops-08
description: Route OOO coverage, email signature, VIP SLA, CRC32, VaR, LP MOIC/TVPI, cash-flow, golf handicap, race timing, and HR benefits memos to 1 of 20 deterministic workflows.
---

# N94 General Ops 08

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Vacation auto-responder configs + PTO CSV to missing-backup & date gap QA | `ops-email-ooo-coverage-verify` | `pto_ids, covered_ids` |
| Email signature footers + existing vCard CSV to updated phone/title diff | `ops-email-signature-contact-sync` | `sig_ph, vcard_ph` |
| VIP customer email timestamps + business hours to SLA breach report CSV | `ops-email-vip-sla-breach-log` | `wait_min, sla_min` |
| Bootloader image header layout + poly (CRC-16/32) to exact test vectors | `sw-fw-crc32-bootloader-vectors` | `poly, data_len` |
| Daily portfolio return series CSV to 95%/99% Hist/Param VaR & CVaR | `fin-tres-hist-param-var-cvar` | `rets_bp` |
| LP capital calls, distributions & ending NAV CSV to DPI/RVPI/TVPI/MOIC | `fin-tres-lp-moic-tvpi-dpi-pme` | `called, dist, nav` |
| Dated irregular cash-flow CSV + discount rate to XNPV & Newton XIRR | `fin-tres-xirr-xnpv-dated-cf` | `cfs` |
| 20-round golf score CSV (Score/Rating/Slope) to WHS Handicap Index | `golf-handicap-index-calc` | `score, rating, slope` |
| Raw chip mat crossing CSV (gun vs net) to division podium & DNF audit | `ops-fit-race-bib-chip-timing` | `gun_s, start_s` |
| Develop individual or group activities or programs in schools to deal with behavior, speech, language | `onet-18525-develop-individual-group-programs-schools` | `students, sessions` |
| Conduct or direct research on speech or hearing topics and report findings for use in developing procedures | `onet-1885-conduct-direct-research-speech-hearing` | `sample_n, p_milli` |
| Assess client needs or disorders, using drawing, painting, sculpting, or other artistic processes | `onet-19141-assess-client-needs-disorders-drawing` | `domains, flag_n` |
| Domestic-partner health elections + fair-market-value table to tax | `hr-ben-domestic-partner-impute` | `fmv, emp_paid` |
| Medical plan family OOP max design JSON to ACA embedded individual limit | `hr-ben-ehb-oop-max-family-embed` | `fam_oop, ind_cap` |
| Supplemental life/LTD elections + carrier EOI status CSV to cap hold | `hr-ben-eoi-pending-cap-hold` | `elected_k, gi_cap_k, eoi_ok` |
| QSEHRA / ICHRA monthly employee allowance CSV to IRS statutory limits | `hr-ben-hra-qsehra-ichra-caps` | `monthly, cap` |
| Active employees age 65/70/75+ life insurance CSV to age-reduction math | `hr-ben-life-gi-age-reduction` | `base_k, age` |
| Open-enrollment elections CSV vs Jan 1 payroll deductions to diff QA | `hr-ben-oe-payroll-deduct-diff` | `oe_c, pay_c` |
| Open-enrollment default rules vs unsubmitted staff to rollover audit | `hr-ben-passive-rollover-audit` | `staff, submitted` |
| Mid-year Qualifying Life Event requests CSV to 30/60d & Sec 125 QA | `hr-ben-qle-30d-tagalong-check` | `event_type, days_ago` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug. Check the `Keys` column to confirm the row matches the bullets.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
