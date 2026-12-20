---
name: onet-22438-analyze-performance-data-effectiveness-instructio
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze performance data to determine effectiveness of instructional systems, courses, or instructional materials | `onet-22438-analyze-performance-data-effectiveness-instructio` |
| Develop master course documentation or manuals according to applicable accreditation, certification | `onet-22445-develop-master-course-documentation-manuals` |
| Evaluate and grade students' work, including work performed in design studios | `onet-5731-evaluate-grade-students-performed-design` |
| Prepare and submit required reports related to instruction | `onet-5886-prepare-submit-required-reports-instruction` |
| Compile bibliographies of specialized materials for outside reading assignments | `onet-6188-compile-bibliographies-specialized-outside-reading` |
| Compile, administer, and grade examinations, or assign this work to others | `onet-6216-compile-administer-grade-examinations-assign` |
| Evaluate and grade students' class work, assignments, and papers | `onet-6311-evaluate-grade-students-class-assignments` |
| Prepare course materials, such as syllabi, homework assignments, and handouts | `onet-6335-prepare-course-syllabi-homework-assignments` |
| Maintain student attendance records, grades, and other required records | `onet-6337-maintain-student-attendance-records-grades` |
| Prepare reports and maintain records, such as student grades, attendance rolls, and training activity details | `onet-6449-prepare-reports-maintain-records-student` |
| Develop teaching aids, such as instructional software, multimedia visual aids, or study materials | `onet-6457-develop-teaching-aids-instructional-software` |
| Prepare and implement remedial programs for students requiring extra help | `onet-6509-prepare-implement-remedial-programs-students` |
| Assign and grade class work and homework | `onet-6542-assign-grade-class-homework` |
| Prepare, administer, and grade tests and assignments to evaluate students' progress | `onet-6576-prepare-administer-grade-tests-assignments` |
| Maintain accurate and complete student records, and prepare reports on children and activities | `onet-6784-maintain-accurate-complete-student-records` |
| Interpret and enforce provisions of state education codes and rules and regulations of state education boards | `onet-6867-interpret-enforce-provisions-state-education` |
| Prepare grant proposals, budgets, and program policies and goals or assist in their preparation | `onet-6873-prepare-grant-proposals-budgets-program` |
| Update the content of educational programs to ensure that students are being trained | `onet-6875-update-content-educational-programs-students` |
| Prepare or approve manuals, guidelines | `onet-6878-prepare-approve-manuals-guidelines-reports` |
| Prepare instructional program objectives, outlines, and lesson plans | `onet-8675-prepare-instructional-program-objectives-outlines` |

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
Example Intake: Develop teaching aids, such as instructional software, multimedia visual aids, or study materials
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-6457-develop-teaching-aids-instructional-software","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare instructional program objectives, outlines, and lesson plans
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-8675-prepare-instructional-program-objectives-outlines","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Analyze performance data to determine effectiveness of instructional systems, courses, or instructional materials
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-22438-analyze-performance-data-effectiveness-instructio","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
