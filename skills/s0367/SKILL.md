---
name: s0367
description: Document a penetration test finding as a structured record.
---

# Document Penetration Test Findings (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
{"title": ..., "host": ..., "severity": ..., "cvss_score": ..., "status": ..., "evidence": ..., "remediation": ...}

No markdown fences. No extra prose.

## Steps

1. Copy title, host, evidence and remediation exactly as written, keeping original capitalization.
2. Copy severity as one of: critical, high, medium, low, informational. "Moderate" means medium.
3. Copy cvss_score as a number.
4. Copy status as one of: open, remediated, accepted. "Fixed" means remediated.
5. Check the JSON before answering.

## Traps

- Do not wrap output in ``` fences.
- Do not invent fields.
- Do not change the capitalization of host or title.

## Examples

### Example 1
Input: Finding: Weak TLS on api.Harbor Supply Co, severity Medium, CVSS 5.3, status open. Evidence: TLS 1.0 accepted. Remediation: Disable TLS 1.0.
Output:
{"title": "Weak TLS", "host": "api.Harbor Supply Co", "severity": "medium", "cvss_score": 5.3, "status": "open", "evidence": "TLS 1.0 accepted.", "remediation": "Disable TLS 1.0."}
