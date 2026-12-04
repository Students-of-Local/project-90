---
name: s0367
description: Document penetration test findings from an engagement log into a structured findings record with severity, asset, status, reproduction count and totals.
---

# Document Penetration Test Findings (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else (no fences, no prose):

{"client": "...", "test_window_end": "YYYY-MM-DD", "tester_count": N, "findings": [ {"finding_id": "...", "title": "...", "severity": "...", "asset": "...", "status": "...", "cvss_score": N.N, "repro_steps_count": N, "retested": "yes|no"} ], "open_count": N, "critical_or_high_count": N}

## Steps

1. Read the engagement header. Copy the client name exactly, character for character, with original capitalization (`Harbor Supply Co`).
2. Copy the test window end date as YYYY-MM-DD.
3. Copy the tester count as an integer.
4. For each finding, in input order, copy finding_id and title exactly. Do not include the identifier in the title.
5. Severity: map the stated rating to one of critical, high, medium, low, informational. `sev 1` is critical and `sev 5` is informational.
6. Asset: copy the affected host or application exactly.
7. Status: map to open, remediated, accepted_risk or false_positive. `unresolved` means open.
8. cvss_score: copy the number as written.
9. repro_steps_count: count the numbered reproduction steps under that finding.
10. retested: yes or no.
11. open_count: the number of findings whose status is open.
12. critical_or_high_count: the number of findings whose severity is critical or high.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop, reorder or merge findings.
- Do not change capitalization of client, title or asset.
- Do not write severity as the number 1 or 9.8; use the enum word.
- Counts are integers, not strings.

## Examples

### Example 1
Input:
Client: Harbor Supply Co. Test window closed 2026-02-11. Testers on roster: 3.
PT-0412 Default credentials on admin console, Critical (CVSS 9.8), host ledger-api.internal, status open, 4 repro steps, not retested.
PT-0415 Verbose stack traces in error responses, Low (CVSS 3.1), host portal.harborsupply.example, remediated, 2 repro steps, retest passed.
Output:
{"client": "Harbor Supply Co", "test_window_end": "2026-02-11", "tester_count": 3, "findings": [{"finding_id": "PT-0412", "title": "Default credentials on admin console", "severity": "critical", "asset": "ledger-api.internal", "status": "open", "cvss_score": 9.8, "repro_steps_count": 4, "retested": "no"}, {"finding_id": "PT-0415", "title": "Verbose stack traces in error responses", "severity": "low", "asset": "portal.harborsupply.example", "status": "remediated", "cvss_score": 3.1, "repro_steps_count": 2, "retested": "yes"}], "open_count": 1, "critical_or_high_count": 1}
