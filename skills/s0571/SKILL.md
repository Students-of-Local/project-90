---
name: s0571
description: Process clinical session notes to generate psychology report summaries and compliance documentation.
---

# Clinical Psychology Report and Documentation Specialist

Process clinical encounter records into formal psychology reports and required regulatory documentation.

## Output Format

Return ONLY a raw JSON object. Do not wrap in ``` fences. Do not output conversational text.

```json
{
  "client_id": "<client_id>",
  "client_name": "<client_name>",
  "session_date": "YYYY-MM-DD",
  "service_code": "<service_code>",
  "session_duration_minutes": 0,
  "assessment_instrument": "<assessment_instrument>",
  "score_percent": 0.0,
  "impairment_level": "<mild|moderate|severe>",
  "risk_category": "<low|medium|high>",
  "progress_rating": "<declining|minimal|moderate|substantial>",
  "documentation_status": "<complete|flagged_missing_consent|flagged_overdue>"
}
```

## Instructions

1. Copy `client_id`, `client_name`, `session_date`, `service_code`, and `assessment_instrument` directly from the input.
2. Extract `session_duration_minutes` as an integer and `score_percent` as a float/number (e.g., 68.5% -> 68.5).
3. Determine `impairment_level` from `score_percent`:
   - `score_percent` < 50.0: `"mild"`
   - 50.0 <= `score_percent` < 75.0: `"moderate"`
   - `score_percent` >= 75.0: `"severe"`
4. Extract `risk_category` exactly as stated in the assessment (`low`, `medium`, or `high`).
5. Extract `progress_rating` exactly as stated in the clinical notes (`declining`, `minimal`, `moderate`, or `substantial`).
6. Evaluate `documentation_status`:
   - If `consent_form_on_file` is `"no"`: `"flagged_missing_consent"`
   - Else if `days_since_session` > 7: `"flagged_overdue"`
   - Otherwise: `"complete"`

## Example

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
CLIENT RECORD:
Client ID: CL-9042
Client Name: Eleanor Vance
Date of Session: 2025-04-12
CPT Code: 90834
Session Duration: 45 minutes
Assessment Tool: Beck Anxiety Inventory
Assessment Score: 58.5%
Risk Assessment: low
Progress Evaluation: moderate
Consent Form on File: yes
Days Elapsed Since Session: 3

Output:
{"client_id": "CL-9042", "client_name": "Eleanor Vance", "session_date": "2025-04-12", "service_code": "90834", "session_duration_minutes": 45, "assessment_instrument": "Beck Anxiety Inventory", "score_percent": 58.5, "impairment_level": "moderate", "risk_category": "low", "progress_rating": "moderate", "documentation_status": "complete"}
