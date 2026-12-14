---
name: hr-immig-itar-ear-deemed-export
description: Copy one four line HR immigration and job description brief into a two key JSON card; a deterministic renderer runs twenty dedicated compliance and audit solvers.
---

Pick task_id from the table below by matching the brief's Task line. Copy every line of the user's input verbatim into lines[] without computing answers.

| task_id | cue |
| --- | --- |
| hr-immig-itar-ear-deemed-export | deemed export gate |
| hr-immig-l1-1yr-abroad-gate | l1 abroad days |
| hr-immig-perm-recruit-windows | perm filing gate |
| hr-immig-stem-opt-i983-clocks | stem opt clocks |
| hr-immig-visa-expiry-180-90-30 | visa expiry buckets |
| hr-immig-visa-maxout-recapture | visa maxout recapture |
| hr-it-onboarding-sla-handoff | it onboarding sla |
| hr-jd-ma-md-mn-ct-transparency | pay law matrix |
| hr-jd-markdown-ats-html-clean | ats html cleanup |
| hr-jd-multilingual-req-parity | multilingual req parity |
| hr-jd-nyc-ll144-aedt-notice | ll144 aedt notice |
| hr-jd-nyc-salary-law-lint | nyc salary lint |
| hr-jd-ofccp-eeo-tagline-audit | ofccp eeo tagline |
| hr-jd-ote-commission-clarity | ote commission clarity |
| hr-jd-relocation-travel-bounds | travel onsite bounds |
| hr-jd-remote-state-nexus-check | remote state nexus |
| hr-jd-salary-history-ban-form | salary history ban |
| hr-jd-shift-schedule-predict | shift schedule predict |
| hr-jd-union-bargaining-post | union cba posting |
| hr-jd-visa-citizenship-lint | visa citizenship lint |

NEVER copy words or rows from this table into lines[]; copy only the exact lines from the user's input.

Return JSON with keys task_id and lines.

## Example shape

Input:

Task: deemed export gate
Entity: Sample Lab | Date: 2029-01-15
deemed_params: regime=itar; lic=ddtc
deemed_rows: A1|citizen|none|2030-01-01; A2|foreign|ddtc|2030-06-01

Output:

{"task_id":"hr-immig-itar-ear-deemed-export","lines":["Task: deemed export gate","Entity: Sample Lab | Date: 2029-01-15","deemed_params: regime=itar; lic=ddtc","deemed_rows: A1|citizen|none|2030-01-01; A2|foreign|ddtc|2030-06-01"]}
