---
name: s0571
description: Produce a JSON client-report record with paperwork fields from one clinical session note.
---

# Client Report and Paperwork (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with keys in this order:
client_id, session_date, session_type, duration_minutes, presenting_concern, interventions, status, next_session

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy client_id and session_date exactly as written in the note.
2. session_type: one of individual, group, family, intake.
3. duration_minutes: the integer minutes of the session.
4. presenting_concern: copy the main concern exactly as written.
5. interventions: list only those named in the note, using the allowed values: cognitive_behavioral, supportive, psychoeducation, crisis_management, assessment_only.
6. status: complete, incomplete, or referred.
7. next_session: scheduled, not_scheduled, or termination.
8. Do not add a diagnosis, advice, or any fact not in the note.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent interventions or dates.
- Do not convert minutes to hours.

## Examples

### Example 1
Input:
Client C-1042. Individual session on March 3, 2024, 50 minutes. Presenting concern: sleep disruption after a work transition. We used cognitive restructuring and educated the client on sleep hygiene. Note complete. Next session scheduled.
Output:
{"client_id": "C-1042", "session_date": "March 3, 2024", "session_type": "individual", "duration_minutes": 50, "presenting_concern": "sleep disruption after a work transition", "interventions": ["cognitive_behavioral", "psychoeducation"], "status": "complete", "next_session": "scheduled"}
