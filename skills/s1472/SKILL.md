---
name: s1472
description: Document and prepare railroad conductor and yardmaster reports for accidents, unscheduled stops, and train delays.
---

# Railroad Conductor Incident & Delay Report (Project 90, <= 3B Tier)

Produce an incident/delay report object from railroad dispatch records, conductor tour logs, and delay event logs.

## Output Format

Return ONLY a single valid JSON object without markdown code fences or conversational text:
{
  "report_id": "...",
  "reporting_role": "conductor" | "yardmaster",
  "train_id": "...",
  "subdivision": "...",
  "events": [
    {
      "log_id": "...",
      "event_type": "accident" | "unscheduled_stop" | "delay",
      "location_mp": "...",
      "start_time": "YYYY-MM-DDTHH:MM:SSZ",
      "end_time": "YYYY-MM-DDTHH:MM:SSZ",
      "delay_minutes": 0,
      "primary_cause": "equipment_failure" | "track_obstruction" | "signal_failure" | "medical_emergency" | "dispatcher_hold",
      "fra_reportable": "yes" | "no"
    }
  ],
  "total_delay_minutes": 0,
  "incident_summary": {
    "has_accident": "yes" | "no",
    "has_unscheduled_stop": "yes" | "no",
    "has_delay": "yes" | "no",
    "total_fra_reportable_events": 0
  }
}

## Ordered Steps

1. Copy `report_id`, `reporting_role`, `train_id`, and `subdivision` directly from the input.
2. For each log entry in `events_logged` (preserve exact array order):
   - Copy `log_id`, `location_mp`, `start_time`, and `end_time` character-for-character.
   - Classify `event_type`:
     * `"accident"` if collision, derailment, or struck equipment/crossing impact.
     * `"unscheduled_stop"` if train was forced to stop without advance schedule or authority (emergency brake application, sudden stop, trespasser stop).
     * `"delay"` if train experienced speed restriction, signal wait, or yard hold without full emergency/unscheduled stopping.
   - Classify `primary_cause` from input notes/cues:
     * `equipment_failure` (locomotive failure, broken knuckle, air brake defect)
     * `track_obstruction` (debris, fallen tree, rockslide, disabled vehicle)
     * `signal_failure` (dark signal, red signal stop, CTC malfunction)
     * `medical_emergency` (crew illness, passenger medical call)
     * `dispatcher_hold` (dispatch meet/pass hold, traffic congestion, track work window hold)
   - Determine `delay_minutes`: difference in whole minutes between `end_time` and `start_time` (or stated duration).
   - Determine `fra_reportable`: `"yes"` if `event_type` is `"accident"` OR `delay_minutes` >= 60; otherwise `"no"`.
3. Compute `total_delay_minutes`: sum of `delay_minutes` across all events.
4. In `incident_summary`:
   - `has_accident`: `"yes"` if at least one event is `"accident"`, else `"no"`.
   - `has_unscheduled_stop`: `"yes"` if at least one event is `"unscheduled_stop"`, else `"no"`.
   - `has_delay`: `"yes"` if at least one event is `"delay"`, else `"no"`.
   - `total_fra_reportable_events`: count of events with `fra_reportable` equal to `"yes"`.

## EXAMPLE ONLY

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
Conductor Shift Log: Report ID RPT-8821
Reporting Role: conductor
Train ID: Q-342-North
Subdivision: Mohawk Valley Subdivision
Logged Incidents:
1. Log ID: LOG-101. Location: MP 142.3. Start: 2026-05-12T08:00:00Z. End: 2026-05-12T08:45:00Z (45 min). Impact: Derailment of trailing wheelset on turnout. Cause: broken rail.
2. Log ID: LOG-102. Location: MP 168.0. Start: 2026-05-12T10:15:00Z. End: 2026-05-12T10:35:00Z (20 min). Unscheduled emergency stop due to fallen tree across track.

Output:
{
  "report_id": "RPT-8821",
  "reporting_role": "conductor",
  "train_id": "Q-342-North",
  "subdivision": "Mohawk Valley Subdivision",
  "events": [
    {
      "log_id": "LOG-101",
      "event_type": "accident",
      "location_mp": "MP 142.3",
      "start_time": "2026-05-12T08:00:00Z",
      "end_time": "2026-05-12T08:45:00Z",
      "delay_minutes": 45,
      "primary_cause": "equipment_failure",
      "fra_reportable": "yes"
    },
    {
      "log_id": "LOG-102",
      "event_type": "unscheduled_stop",
      "location_mp": "MP 168.0",
      "start_time": "2026-05-12T10:15:00Z",
      "end_time": "2026-05-12T10:35:00Z",
      "delay_minutes": 20,
      "primary_cause": "track_obstruction",
      "fra_reportable": "no"
    }
  ],
  "total_delay_minutes": 65,
  "incident_summary": {
    "has_accident": "yes",
    "has_unscheduled_stop": "yes",
    "has_delay": "no",
    "total_fra_reportable_events": 1
  }
}
