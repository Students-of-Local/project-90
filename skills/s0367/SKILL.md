---
name: s0367
description: Turn a penetration test engagement record into a structured findings document with severity counts and remediation due dates.
---

# Document Penetration Test Findings (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order:

{"client_name": "...", "target_name": "...", "tester_name": "...", "test_end_date": "YYYY-MM-DD", "severity_counts": {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0}, "findings": [{"title": "...", "severity": "...", "cvss_score": 0.0, "status": "...", "remediation_due_date": "YYYY-MM-DD"}]}

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy `client_name`, `target_name`, `tester_name` and `test_end_date` from the engagement record. Copy text exactly, keeping original capitalization and spacing. Do not add or remove punctuation.
2. For each finding, in input order, copy `title` from the raw finding title exactly as written.
3. Map each finding's severity to one of: critical, high, medium, low, informational. Use the cue words listed in the input's wording: `moderate` means medium, `info` means informational, and `CRIT` means critical.
4. Copy `cvss_score` as a plain number (`7.5`, not `7.5/10`).
5. Map status: `fixed` or `patched` means remediated; `unresolved` means open; `risk accepted` or `waived` means accepted; `awaiting retest` means retest_pending.
6. Compute `remediation_due_date` from the test end date by adding the SLA days for the severity: critical 15, high 30, medium 60, low 90, informational 180. Add the days to `test_end_date` and write the result as YYYY-MM-DD. Use real calendar arithmetic (months have 28 to 31 days, and leap years matter).
7. Count findings by severity into `severity_counts`. Every severity key appears, with 0 when none match.
8. Keep every finding, in input order. Do not drop findings with status remediated or accepted.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of client, target, tester or finding titles. `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not invent fields. Do not add a `notes` or `summary` key.
- Do not write the severity cue word itself (`moderate`, `CRIT`) as the value; write the enum value.
- Do not reorder findings.
- A `cvss_score` of 9.8 stays 9.8. Do not round it.
- The SLA days are added to the end date; do not use the start date.

## Examples

### Example 1
Input:
Engagement: client Harbor Supply Co, target Quillon Portal, tester Dara Okonkwo, test end 2026-02-20.
Findings:
- SQL injection in login form | CRIT | cvss 9.8 | open
- Verbose stack traces on 500 errors | info | cvss 3.1 | fixed

Output:
{"client_name": "Harbor Supply Co", "target_name": "Quillon Portal", "tester_name": "Dara Okonkwo", "test_end_date": "2026-02-20", "severity_counts": {"critical": 1, "high": 0, "medium": 0, "low": 0, "informational": 1}, "findings": [{"title": "SQL injection in login form", "severity": "critical", "cvss_score": 9.8, "status": "open", "remediation_due_date": "2026-03-07"}, {"title": "Verbose stack traces on 500 errors", "severity": "informational", "cvss_score": 3.1, "status": "remediated", "remediation_due_date": "2026-08-19"}]}
