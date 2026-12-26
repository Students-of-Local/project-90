---
name: n92-hr-ops-01
description: Route recruiting, resume parsing, JD compliance, screening rubrics & interview-loop SLA memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Hr Ops 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Skilled-trades resume text to apprenticeship hours & OSHA/EPA certs | `hr-resume-trades-certs-extract` |
| Candidate resume employment dates to net tenure & >90-day gap report | `hr-resume-tenure-gap-audit` |
| Application intake responses to work-authorization & sponsorship JSON | `hr-resume-work-auth-parse` |
| Illinois job posting + internal promo tracker to HB 3129 compliance JSON | `hr-jd-il-hb3129-notice-check` |
| Job description prose to gender-coded word & neutral-alternative report | `hr-jd-gender-coded-lexicon` |
| Approved HRIS req JSON vs published ATS job board text to parity diff | `hr-jd-internal-external-parity` |
| Req minimum qualifications + candidate JSON to pass/fail evidence table | `hr-screen-min-qual-checklist` |
| Candidate knockout-question answers vs resume timeline to conflict audit | `hr-screen-knockout-consistency` |
| Role dates tagged with skills to non-overlapping years-of-experience sum | `hr-screen-nonoverlap-skill-yrs` |
| Candidate degree & years + req substitution rule to qualification result | `hr-screen-degree-equiv-sub` |
| Candidate COI disclosure + org-chart CSV to reporting-chain conflict | `hr-screen-nepotism-coi-check` |
| Internal applicant HRIS CSV + transfer policy to eligibility checklist | `hr-screen-internal-mobility-gate` |
| Candidate structured criteria ratings + weights to ranked shortlist JSON | `hr-screen-weighted-rubric-score` |
| Bilingual role req + ACTFL/ALTA test score JSON to fluency pass/fail | `hr-screen-language-score-gate` |
| Dispatch/clerical typing & accuracy test log to net-WPM pass/fail CSV | `hr-screen-typed-skills-test-qa` |
| ATS pipeline snapshot CSV to stage-aging & stalled-candidate alert list | `hr-screen-ats-stage-sla-age` |
| Weekly interviewer calendar export to daily/weekly cap violation audit | `hr-loop-burnout-load-cap` |
| Completed interview timestamps + debrief invites to 48-business-hr SLA | `hr-loop-48h-debrief-sla` |
| Standard loop template + ADA accommodation JSON to extended-time .ics | `hr-loop-ada-accomm-padding` |
| Take-home sent/submitted/graded CSV to candidate & grader SLA aging | `hr-loop-takehome-sla-tracker` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
