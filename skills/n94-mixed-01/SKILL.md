---
name: n94-mixed-01
description: Route GL accounting (JE audit, pension, OH, RE roll, accrual, RSU, ASC 842/718/280, Sec 174), gettext/XLIFF, and clinical lab (panel, ABG, BSC, CAP, RCF, meta, kappa, KM, unblinding) memos to 1 of 20 workflows.
---

# N94 Mixed 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Period manual journal entries CSV to weekend, round-$ & Benford flags | `fin-gl-manual-je-anomaly-audit` | `amts`, `is_weekend`, `sod_break` |
| Union pension withdrawal installment stream + IBR to discounted liab JE | `fin-gl-multiemployer-withdrawal` | `pmt`, `years`, `ibr_bps` |
| Budgeted vs actual factory OH & machine hours to under/over-applied split | `fin-gl-overhead-absorption-true` | `applied`, `actual` |
| Prior RE + net income - dividends + prior-period adj to ending RE proof | `fin-gl-retained-earnings-roll` | `prior_re`, `net_inc`, `div`, `adj` |
| Prior month-end auto-reversing accruals vs current JEs to orphan/dup flags | `fin-gl-reversing-accrual-audit` | `accruals`, `reversals` |
| RSU grant tranches + termination dates to cumulative forfeiture true-up JE | `fin-gl-rsu-forfeiture-trueup` | `booked`, `earned` |
| Asset NBV, sale proceeds, FV & lease PV to ASC 842 sale-leaseback gain JE | `fin-gl-sale-leaseback-asc842` | `proceeds`, `nbv`, `fv` |
| Stock option grants + graded/cliff vesting to ASC 718 period SBC expense | `fin-gl-sbc-black-scholes-asc718` | `grant_fv`, `months_n` |
| Domestic vs foreign R&D spend to IRC Sec 174 5-yr/15-yr mid-year amort | `fin-gl-sec174-rd-cap-amort` | `us_rd`, `nonus_rd` |
| Operating segment rev, profit & assets to ASC 280 10% & 75% test table | `fin-gl-segment-asc280-10pct` | `seg_revs`, `total_rev` |
| XLIFF / GNU gettext .po file to plural-form & format-specifier audit | `xliff-gettext-po-lint` | `src_fmt`, `dst_fmt`, `nplurals` |
| Immunohematology 11-cell antibody panel reaction matrix rule-out solver | `med-lab-bloodbank-antibody-panel-grid` | `cells`, `rxn` |
| ABG/VBG analyzer log pH/pCO2/HCO3 Henderson-Hasselbalch consistency check | `med-lab-bloodgas-quality-bounds` | `ph_x100`, `pco2`, `hco3` |
| Biosafety cabinet (BSC), chemical fume hood & eyewash log compliance | `med-lab-bsc-hood-cert-compliance` | `unit_id`, `fpm`, `cert_days`, `flush_ok` |
| CAP accreditation lab self-inspection checklist items to deficiency tracker | `med-lab-cap-checklist-deficiency-log` | `item_codes`, `open_n`, `has_capa` |
| Centrifuge rotor radius (mm) + protocol RCF (x g) to exact RPM table | `med-lab-centrifuge-rpm-to-rcf-calc` | `rpm`, `max_rpm` |
| Study effect-size + SE CSV to fixed/random-effects inverse-variance pool | `med-meta-analysis-forest-weight-calc` | `q_x10`, `df` |
| Dual-reviewer systematic review screening CSV to deduplication & kappa | `med-prisma-citation-dedup-kappa` | `agree_n`, `total_n` |
| Time-to-event study CSV (index, event, censor, loss-to-followup dates) | `med-survival-km-followup-day-math` | `index_d`, `end_d`, `is_event` |
| Double-blind study IWRS emergency unblinding audit log & justification check | `med-trial-blinding-code-break-audit` | `has_reason`, `notify_hr` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
