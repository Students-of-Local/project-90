---
name: s0367
description: Document penetration test findings as a structured report with per-severity counts.
---

# Document Penetration Test Findings (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no markdown fences, no prose:

{"engagement": "<engagement name>", "total": <integer>, "counts": {"critical": <int>, "high": <int>, "medium": <int>, "low": <int>, "informational": <int>}, "entries": [{"id": "...", "host": "...", "title": "...", "severity": "...", "status": "..."}]}

## Steps

1. Copy the engagement name exactly as written, keeping original capitalization.
2. List every finding in input order. Do not drop any finding.
3. For each finding copy id, host and title exactly, character for character, keeping original capitalization.
4. Set severity to exactly one of: critical, high, medium, low, informational. Use the cue words: "Sev 1" is critical, "Sev 2" is high, "Sev 3" or "moderate" is medium, "Sev 4" is low, "info" is informational.
5. Set status to exactly one of: open, remediated, accepted, false_positive. "false positive" or "not reproducible" is false_positive. "fixed" is remediated.
6. counts: count how many entries have each severity. total equals the number of entries.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent findings, hosts or identifiers.
- Do not change capitalization of copied names.
- A severity word inside a title is not the severity field; use the severity label.

## Examples

### Example 1
Input:
Engagement: Harbor Supply Co External
PT-010 | web.harbor.example | SQL injection in login | Sev 1 | open
PT-011 | web.harbor.example | Missing HSTS header | low | fixed
Output:
{"engagement": "Harbor Supply Co External", "total": 2, "counts": {"critical": 1, "high": 0, "medium": 0, "low": 1, "informational": 0}, "entries": [{"id": "PT-010", "host": "web.harbor.example", "title": "SQL injection in login", "severity": "critical", "status": "open"}, {"id": "PT-011", "host": "web.harbor.example", "title": "Missing HSTS header", "severity": "low", "status": "remediated"}]}
