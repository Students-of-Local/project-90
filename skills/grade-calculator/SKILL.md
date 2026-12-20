---
name: grade-calculator
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Weighted scores to exact course grade JSON | `grade-calculator` |
| Evaluate and grade examinations, assignments, or papers, and record grades | `onet-10956-evaluate-grade-examinations-assignments-papers` |
| Notify instructors of errors or problems with assignments | `onet-10961-notify-instructors-errors-problems-assignments` |
| Collect and evaluate data to determine community program needs | `onet-10979-collect-evaluate-data-community-program` |
| Maintain records of services provided and the effects of advice given | `onet-10980-maintain-records-services-provided-effects` |
| Schedule and make regular visits to farmers | `onet-10981-schedule-make-regular-visits-farmers` |
| Conduct agricultural research, analyze data, and prepare research reports | `onet-10985-conduct-agricultural-research-analyze-data` |
| Schedule tutoring appointments with students or their parents | `onet-17020-schedule-tutoring-appointments-students-parents` |
| Research or recommend textbooks, software, equipment, or other learning materials to complement tutoring | `onet-17021-research-recommend-textbooks-software-equipment` |
| Review class material with students by discussing text, working solutions to problems | `onet-17026-review-class-material-students-discussing` |
| Maintain records of students' assessment results, progress, feedback, or school performance | `onet-17029-maintain-records-students-assessment-results` |
| Maintain accurate and complete student records as required by laws, district policies | `onet-19093-maintain-accurate-complete-student-records` |
| Prepare reports on students and activities as required by administration | `onet-19097-prepare-reports-students-required-administration` |
| Prepare materials for laboratory activities and course materials | `onet-20061-prepare-laboratory-course-syllabi-homework` |
| Select, store, order, issue, inventory, and maintain classroom equipment, materials, and supplies | `onet-20241-select-store-order-issue-inventory` |
| Develop or write Individualized Education Programs (IEPs) for students | `onet-21063-develop-write-individualized-education-programs` |
| Develop department and course schedules | `onet-21110-develop-department-course-schedules` |
| Write letters of recommendation for students | `onet-21131-write-letters-recommendation-students` |
| Prepare assignments for teacher assistants or volunteers | `onet-22351-prepare-assignments-teacher-volunteers` |
| Distribute or collect tests or homework assignments | `onet-22393-distribute-collect-tests-homework-assignments` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Maintain records of students' assessment results, progress, feedback, or school performance
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-17029-maintain-records-students-assessment-results","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Distribute or collect tests or homework assignments
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-22393-distribute-collect-tests-homework-assignments","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Weighted scores to exact course grade JSON
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"grade-calculator","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
