# gov-edu-phd-stipend-tuition-tie

Return one JSON object with keys task_id and lines. Pick the task_id whose cue matches the brief and copy the brief lines verbatim into lines.

| task_id | cue |
|---|---|
| gov-edu-phd-stipend-tuition-tie | grad stipend tuition tie |
| gov-edu-prereq-coreq-enrol-gate | prereq coreq enrol gate |
| gov-edu-qti-xml-schema-validate | qti item key audit |
| gov-edu-quarter-to-semester-norm | quarter semester gpa norm |
| gov-edu-r2t4-withdrawal-calc | r2t4 withdrawal return |
| gov-edu-random-pool-blueprint | pool quota draw audit |
| gov-edu-reading-page-quota-ics | reading page quota plan |
| gov-edu-redcap-visit-window-audit | visit window deviation log |
| gov-edu-repeat-forgiveness-cap | repeat forgiveness gpa cap |
| gov-edu-research-dmp-retention | dmp retention doi |
| gov-edu-rubric-point-monotonic | rubric level point check |
| gov-edu-sap-pace-gpa-150pct | sap pace gpa status |
| gov-edu-sbg-mastery-to-letter | mastery decay letter grade |
| gov-edu-scantron-omr-key-score | omr form key score |
| gov-edu-school-instructional-mins | bell minutes floor |
| gov-edu-sec127-tuition-waiver-tax | sec127 waiver taxable excess |
| gov-edu-similarity-citation-triage | similarity citation net rate |
| gov-edu-sm2-fsrs-interval-audit | sm2 ease interval audit |
| gov-edu-state-grant-30cr-renewal | state grant credit renewal |
| gov-edu-student-loan-repay-sim | idr pslf loan repay |

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

The card has exactly two keys, task_id and lines: task_id is one listed value and lines is the ordered array of copied brief lines.

## Example shape

Input:

Task: grad stipend tuition tie
Entity: Sample Grad | Date: 2029-01-15
Split: dept=50; grant=50; res=8000; nonres=16000
Apts: A1,RA,3000,nonresident;A2,TA,2600,resident

Output:

{"task_id":"gov-edu-phd-stipend-tuition-tie","lines":["Task: grad stipend tuition tie","Entity: Sample Grad | Date: 2029-01-15","Split: dept=50; grant=50; res=8000; nonres=16000","Apts: A1,RA,3000,nonresident;A2,TA,2600,resident"]}
