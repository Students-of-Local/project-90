---
name: n94-general-ops-07
description: N94 General Ops 07
---

# N94 General Ops 07

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Image-occlusion / TTS flashcard deck + media folder listing to missing-asset QA | `gov-edu-flashcard-media-manifest` | `refs, media` |
| Federal Work-Study (FWS) award limits vs biweekly timesheets to remaining cap | `gov-edu-fws-award-timesheet-cap` | `award_usd, used_usd` |
| IACUC approved protocol species counts vs vivarium census log to overrun audit | `gov-edu-iacuc-animal-headcount` | `approved, census` |
| Biosafety IBC BSL-1/2/3 lab roster CSV to bloodborne/rDNA training expiry audit | `gov-edu-ibc-biosafety-training-qa` | `bsl, expired` |
| Active Incomplete ('I') grade contracts CSV to deadline & auto-F revert audit | `gov-edu-incomplete-grade-revert` | `days_left, submitted` |
| IRB approved-protocol registry CSV to exempt/expedited/full category & expiry .ics | `gov-edu-irb-continuing-review-ics` | `category, days_due` |
| Markdown lecture notes to source-cited Anki Q&A & cloze TSV with line anchors | `gov-edu-md-notes-to-cited-anki` | `cards, cited` |
| Sponsored-research budget lines CSV to 2 CFR 200 MTDC base & F&A indirect tie | `gov-edu-mtdc-indirect-base-calc` | `direct_usd, excl_usd` |
| NIH R01/modular grant budget worksheet to salary-cap, fringe & F&A tie-out | `gov-edu-nih-r01-budget-cap-tie` | `direct_usd, modular` |
| NSF proposal budget JSON to 2-month senior-personnel cap & participant F&A check | `gov-edu-nsf-2mo-salary-partic` | `months, partic_ok` |
| Financial-aid offer + late outside scholarship to COA over-award reduction | `gov-edu-overaward-coa-waterfall` | `coa_usd, aid_usd` |
| Forwarded message ARC-Seal & ARC-AMS headers to chain integrity audit | `ops-email-arc-chain-verify` | `hops, cv_state` |
| SMTP DSN bounce logs CSV to hard-vs-soft bounce & suppression roster | `ops-email-bounce-suppression-csv` | `dsn_codes, min_hard` |
| Prospect CSV + per-mailbox daily cap to staggered send-window schedule | `ops-email-cold-sequence-throttle` | `prospects, daily_cap` |
| Active HR roster CSV vs Google/M365 group members to stale-member diff | `ops-email-distribution-list-diff` | `hr_ids, grp_ids` |
| DNS DKIM selector inventory + key ages to >180-day overdue rotation plan | `ops-email-dkim-key-rotation-log` | `selector, age_days` |
| ISP ARF Feedback Loop reports to complainant address & campaign CSV | `ops-email-feedback-loop-fbl` | `reports, camp_id` |
| Sent vs received thread CSV to aged awaiting-reply & SLA-breach queue | `ops-email-followup-sla-aging` | `wait_hrs, sla_hrs` |
| Outbound HTML email body to missing alt-text, image-ratio & size QA JSON | `ops-email-html-alt-text-lint` | `imgs, alts` |
| Custodian email header export + legal-hold criteria to preservation index | `ops-email-legal-hold-preserve` | `custodian, msg_cnt` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
