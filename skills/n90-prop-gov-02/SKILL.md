---
name: n90-prop-gov-02
description: Route education, registrar, assessment, and academic-compliance memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# Prop Gov 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Moodle/Blackboard question-bank XML to fraction-sum & orphan-tag lint JSON | `gov-edu-moodle-blackboard-xml-lint` |
| Multiple-choice item bank JSON to duplicate-option, missing-key & cue lint | `gov-edu-mcq-distractor-quality-qa` |
| Dichotomous/polytomous exam response matrix CSV to KR-20 & Cronbach alpha | `gov-edu-kr20-cronbach-alpha` |
| Assignment submission timestamps + slip-day bank policy to adjusted grade CSV | `gov-edu-late-grace-bank-penalty` |
| Checkbox multi-select responses CSV to partial-credit +1/-1 floor-zero scores | `gov-edu-multiselect-partial-score` |
| Clinical OSCE / oral-exam station scorecards to station-pass & critical-fail | `gov-edu-osce-station-checklist` |
| Raw LMS scores + bonus items CSV to capped extra-credit ceiling reconciliation | `gov-edu-extra-credit-cap-audit` |
| Course section requests + building room inventory to conflict-free room grid | `gov-edu-classroom-cap-ada-fit` |
| Faculty teaching roster CSV (credits, enrollment, releases) to overload stipend | `gov-edu-faculty-load-overload-pay` |
| Department textbook adoption CSV to ISBN-13 check-digit & HEOA OER price audit | `gov-edu-isbn13-oer-booklist-qa` |
| Class field-trip / clinical roster CSV to signed-waiver & emergency-contact QA | `gov-edu-fieldtrip-permission-chk` |
| Academic term census & tuition-refund schedule (100/75/50/25%) to deadline .ics | `gov-edu-drop-add-refund-ics` |
| Graduating senior audit CSV to diploma name, Latin-honors cord & seat manifest | `gov-edu-commencement-honors-roll` |
| PhD/MS defense form, committee roster & notice date to grad-school clearance | `gov-edu-dissertation-defense-chk` |
| Study-abroad European ECTS transcript CSV to US semester-hour & grade mapping | `gov-edu-ects-us-credit-convert` |
| Student IEP/504 accommodation roster + exam timetable to extended-time room plan | `gov-edu-iep-504-testing-accomm` |
| High-school student transcript + state diploma table to credit & exam gap JSON | `gov-edu-hs-graduation-pathway` |
| High-school athlete courses & SAT/ACT to NCAA Div I/II 16-core & 10/7 lock | `gov-edu-ncaa-16-core-eligibility` |
| High-school + dual-enrollment college schedule to state max combined load audit | `gov-edu-dual-enroll-load-cap` |
| Joint Services Transcript (JST) ACE recommendations to degree credit mapping | `gov-edu-jst-ace-military-credit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
5. Copy ONLY the exact `- key:` names from the bullets (NEVER invent key names from the Subject line). Unquoted numbers stay bare JSON integers with NO quotes.
