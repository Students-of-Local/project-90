---
name: s0874
description: Record and maintain psychiatric patient shift records covering vital signs, eating habits, behavior, progress notes, treatments, and discharge planning.
---

# Psychiatric Patient Shift Record

## Output Format
Return ONLY a raw JSON object matching the exact structure below. No markdown fences, no explanatory text.

{
  "patient_id": "<PATIENT_ID>",
  "patient_name": "<PATIENT_NAME>",
  "shift_date": "<YYYY-MM-DD>",
  "vital_signs": {
    "systolic_bp": <integer>,
    "diastolic_bp": <integer>,
    "heart_rate_bpm": <integer>,
    "respiratory_rate_bpm": <integer>,
    "temperature_f": <number>,
    "bp_status": "normal" | "elevated" | "hypertensive"
  },
  "eating_habits": {
    "meal_percentage_consumed": <integer>,
    "fluid_intake_ml": <integer>,
    "appetite_rating": "poor" | "fair" | "good"
  },
  "behavior": {
    "agitation_level": "calm" | "mild" | "moderate" | "severe",
    "social_interaction": "withdrawn" | "participative" | "disruptive"
  },
  "progress_notes": {
    "mood_affect": "depressed" | "euthymic" | "anxious" | "labile",
    "goal_progress": "regression" | "stable" | "improving"
  },
  "treatments": {
    "medication_adherence": "full" | "partial" | "refused",
    "therapy_session_attended": "yes" | "no"
  },
  "discharge_plans": {
    "readiness_status": "not_ready" | "pending_placement" | "ready_for_discharge"
  }
}

## Step-by-Step Instructions
1. Extract `patient_id`, `patient_name`, and `shift_date` (format YYYY-MM-DD) verbatim.
2. Extract vital signs:
   - `systolic_bp`: integer mmHg
   - `diastolic_bp`: integer mmHg
   - `heart_rate_bpm`: integer beats per minute
   - `respiratory_rate_bpm`: integer breaths per minute
   - `temperature_f`: float or integer degrees Fahrenheit (e.g. 98.6)
   - Determine `bp_status`:
     - "hypertensive" if systolic_bp >= 140 OR diastolic_bp >= 90
     - "elevated" if (systolic_bp >= 120 AND systolic_bp < 140) AND diastolic_bp < 90
     - "normal" if systolic_bp < 120 AND diastolic_bp < 90
3. Extract eating habits:
   - `meal_percentage_consumed`: integer percent (0-100)
   - `fluid_intake_ml`: integer milliliters (e.g., 1800 from 1,800 ml)
   - `appetite_rating`: "poor" (<=25%), "fair" (26-74%), "good" (>=75%)
4. Extract behavior:
   - `agitation_level`: "calm", "mild", "moderate", or "severe"
   - `social_interaction`: "withdrawn", "participative", or "disruptive"
5. Extract progress notes:
   - `mood_affect`: "depressed", "euthymic", "anxious", or "labile"
   - `goal_progress`: "regression", "stable", or "improving"
6. Extract treatments:
   - `medication_adherence`: "full", "partial", or "refused"
   - `therapy_session_attended`: "yes" or "no"
7. Extract discharge plans:
   - `readiness_status`: "not_ready", "pending_placement", or "ready_for_discharge"

## Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)
Input:
Unit Shift Log - Patient Eleanor Vance, ID: PT-4421, Date: 2026-04-12.
Vitals: BP 118/76 mmHg, Pulse 72 bpm, Resp 16 bpm, Temp 98.4 F.
Meals: Consumed 85% of meals, fluid intake 1,600 ml. Appetite rated as good.
Behavior: Patient was calm throughout the day, participative in peer group.
Progress: Euthymic affect, stable progress towards weekly milestones.
Treatments: Full medication adherence, attended group therapy session (yes).
Discharge planning: Pending placement evaluation.

Output:
{
  "patient_id": "PT-4421",
  "patient_name": "Eleanor Vance",
  "shift_date": "2026-04-12",
  "vital_signs": {
    "systolic_bp": 118,
    "diastolic_bp": 76,
    "heart_rate_bpm": 72,
    "respiratory_rate_bpm": 16,
    "temperature_f": 98.4,
    "bp_status": "normal"
  },
  "eating_habits": {
    "meal_percentage_consumed": 85,
    "fluid_intake_ml": 1600,
    "appetite_rating": "good"
  },
  "behavior": {
    "agitation_level": "calm",
    "social_interaction": "participative"
  },
  "progress_notes": {
    "mood_affect": "euthymic",
    "goal_progress": "stable"
  },
  "treatments": {
    "medication_adherence": "full",
    "therapy_session_attended": "yes"
  },
  "discharge_plans": {
    "readiness_status": "pending_placement"
  }
}
