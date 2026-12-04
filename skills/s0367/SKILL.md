---
name: s0367
description: Turn raw penetration test working notes into structured, documented finding records (asset, severity, status, evidence, remediation).
---

# Document Penetration Test Findings (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"findings": [ {"finding_id": "...", "title": "...", "affected_asset": "...", "severity": "...", "status": "...", "cvss_score": 0.0, "evidence_ref": "...", "remediation": "..."} ]}

One object per finding, in the order the findings appear in the notes.

## Steps

1. Read the notes. Each finding is one block with an id, a title, an affected asset, a severity, a status, a CVSS base score, an evidence reference and a fix note.
2. Copy `finding_id`, `title`, `affected_asset`, `evidence_ref` exactly, character for character, keeping original capitalization and punctuation.
3. `severity`: pick the enum value whose cue appears in the block. Use exactly one of: critical, high, medium, low, informational.
4. `status`: pick one of: open, exploited, mitigated, not_reproduced. Use the cue phrase in the block.
5. `cvss_score`: copy the CVSS base score as a number (for example 9.8, or 0.0). Do not round it.
6. `remediation`: map the fix note to one of: patch (vendor patch, upgrade), configuration_change (disable, restrict, change a setting), compensating_control (WAF rule, segmentation), accept_risk (risk accepted).
7. Check that every finding in the notes appears exactly once.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent a finding, asset, evidence file or score that is not in the notes.
- Do not drop the leading finding id from `title`; the id goes only in `finding_id`.
- Do not change the case of hostnames or evidence names.
- Do not use "moderate" as a severity value; write "medium".
- Status `exploited` requires an explicit exploitation cue; a finding that was only identified is `open`.

## Examples

### Example 1
Input:
PT-014 | Default credentials on admin console | mgmt-02.lab.example:9090
Severity: CRITICAL. Status: exploited (shell obtained). CVSS 9.8. Evidence evd-0142.png. Fix: upgrade to vendor build 4.2.

Output:
{"findings": [{"finding_id": "PT-014", "title": "Default credentials on admin console", "affected_asset": "mgmt-02.lab.example:9090", "severity": "critical", "status": "exploited", "cvss_score": 9.8, "evidence_ref": "evd-0142.png", "remediation": "patch"}]}

### Example 2
Input:
PT-015 | Verbose server banner | web-01.lab.example
Severity: info. Status: open. CVSS 0.0. Evidence evd-0143.txt. Fix: disable version string in config.

Output:
{"findings": [{"finding_id": "PT-015", "title": "Verbose server banner", "affected_asset": "web-01.lab.example", "severity": "informational", "status": "open", "cvss_score": 0.0, "evidence_ref": "evd-0143.txt", "remediation": "configuration_change"}]}
