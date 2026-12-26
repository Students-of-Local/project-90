---
name: hr-people-ops-ext-a
description: Route HR/public-agency workforce memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# HR People Ops Ext A

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| New-hire start dates + first-quota/ticket milestone CSV to ramp days | `hr-analytics-time-to-productivity` |
| Coded exit-interview tags + voluntary terms CSV to dept attrition driver | `hr-analytics-stay-vs-exit-themes` |
| Plant cumulative OT-offered hours CSV + urgent shift to fair callout | `hr-wfm-ot-equalization-wheel` |
| Per-diem/PRN healthcare worker shifts CSV to monthly minimum-shift QA | `hr-wfm-prn-perdiem-min-shifts` |
| Travel clinician assignment miles + GSA per-diem CSV to tax-home QA | `hr-wfm-travel-nurse-stipend-tax` |
| Child-welfare/social-worker active cases CSV to statutory caseload cap | `hr-soc-caseworker-caseload-cap` |
| School/social-agency staff CSV to mandated-reporter & abuse cert audit | `hr-soc-mandated-reporter-train` |
| Public-agency bilingual-differential staff CSV to 3-yr oral recert QA | `hr-soc-bilingual-stipend-recert` |
| Nonprofit/gov employee weekly hours CSV to DOE PSLF Form >=30h audit | `hr-soc-pslf-30h-qualifying-cert` |
| Substitute teacher daily assignments CSV to long-term >20d cert cap | `hr-soc-sub-teacher-cert-daycap` |
| Head Start lead/assistant teacher degrees CSV to 50% BA federal gate | `hr-soc-headstart-credential-pct` |
| Municipal/state civil-service tenure CSV to longevity step bonus table | `hr-soc-longevity-pay-anniv-tier` |
| Nonprofit payroll + NICRA fringe/indirect rate table to grant billing CSV | `hr-soc-grant-indirect-fringe-rate` |
| State HCBS pass-through rate bump CSV to direct-care worker 80% rule | `hr-soc-medicaid-direct-care-wage` |
| 988 / crisis hotline counselor shifts CSV to 24/7 clinical backup SLA | `hr-soc-crisis-line-247-coverage` |
| Title I school paraprofessionals CSV to ESSA 48-credit/ParaPro audit | `hr-soc-title-i-parapro-qual-qa` |
| Municipal library/parks part-time hours CSV to pension & ACA 1000h cap | `hr-soc-library-page-parttime-cap` |
| School cafeteria & soup-kitchen staff CSV to ServSafe & food-handler QA | `hr-soc-food-handler-serve-safe` |
| Open union grievance tracker CSV to CBA Step 1/2/3 response deadlines | `hr-soc-union-grievance-step-sla` |
| Foster/guardian caseworker assignments CSV to household conflict audit | `hr-soc-ombudsman-ethics-conflict` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
