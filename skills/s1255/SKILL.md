---
name: s1255
description: Process court and municipal clerk daily administrative task logs, verifying correspondence, form routing, dictation audio, and appointment schedule conflicts.
---

# Court, Municipal, and License Clerk Duty Processing

Process the daily administrative log for court, municipal, and license clerks. For each logged duty item, classify actions, detect typographical errors, verify routing or transcription, and check appointment conflicts.

## Output Format
Return a single JSON object. No markdown formatting, backticks, or extra text.
```json
{
  "batch_id": "string",
  "total_items_processed": 0,
  "items": [
    {
      "item_id": "string",
      "duty_type": "transcribe_dictation",
      "action_status": "completed",
      "detected_error_count": 0,
      "routing_destination": "judge_chambers",
      "scheduled_slot_iso": "2026-05-18T09:00:00Z"
    }
  ],
  "schedule_conflict_detected": "no",
  "total_proofreading_errors": 0
}
```

## Steps
1. Copy `batch_id` directly from the log.
2. Count total items into `total_items_processed`.
3. For each item in `items` in original order:
   - Copy `item_id` directly.
   - Set `duty_type`: `take_dictation` (taking live dictation), `transcribe_dictation` (audio/recorded transcription), `type_correspondence` (typing draft letters/notices), `proofread_correspondence` (reviewing/proofreading drafts), `distribute_forms` (serving/sending forms), `file_forms` (archiving/docket filing), or `schedule_appointment` (hearings/weddings/permits).
   - Determine `action_status` based on item criteria:
     - For `transcribe_dictation`: if audio quality is `unintelligible`, status is `flagged_for_review`; if audio minutes exceed remaining session minutes, status is `deferred`; else `completed`.
     - For `take_dictation`: if reporter certified is `no`, status is `deferred`; else `completed`.
     - For `proofread_correspondence`: status is `completed` if error count is 0, else `flagged_for_review`.
     - For `type_correspondence`: `completed`.
     - For `distribute_forms`: if address verified is `no`, status is `flagged_for_review`; else `completed`.
     - For `file_forms`: if signature present is `no`, status is `flagged_for_review`; else `completed`.
     - For `schedule_appointment`: if slot conflicts with an existing appointment in the batch or calendar, status is `flagged_for_review`; else `completed`.
   - Count errors in text: for `proofread_correspondence`, set `detected_error_count` to the integer count of typos/errors noted; for all other duties, set to 0.
   - Set `routing_destination`: `records_archive` (for filing forms), `service_recipient` (distributing forms), `judge_chambers` (dictation / correspondence to bench), `public_counter` (licensing / permits / appointments), or `none` (if no physical/electronic routing needed).
   - Set `scheduled_slot_iso`: if `schedule_appointment`, format as `YYYY-MM-DDTHH:MM:SSZ` (always UTC `Z`); for other duties, use null placeholder `1970-01-01T00:00:00Z`.
4. Set `schedule_conflict_detected`: `yes` if any appointment has conflict or duplicate slot, otherwise `no`.
5. Sum `detected_error_count` across all items into `total_proofreading_errors`.

## Traps
- Do not wrap JSON in ``` fences.
- Maintain exact input ordering of `items`.
- Match all string identifiers character-for-character.

## Worked Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
Batch ID: CLK-2026-990
Item 1: ID ITM-01, Duty: Proofread draft zoning notice. Typos noted: 2 typos found. Destination: Public notice board.
Item 2: ID ITM-02, Duty: Archive probate application form. Verified signature present: yes. Destination: Archive vault.

Output:
{"batch_id":"CLK-2026-990","total_items_processed":2,"items":[{"item_id":"ITM-01","duty_type":"proofread_correspondence","action_status":"flagged_for_review","detected_error_count":2,"routing_destination":"public_counter","scheduled_slot_iso":"1970-01-01T00:00:00Z"},{"item_id":"ITM-02","duty_type":"file_forms","action_status":"completed","detected_error_count":0,"routing_destination":"records_archive","scheduled_slot_iso":"1970-01-01T00:00:00Z"}],"schedule_conflict_detected":"no","total_proofreading_errors":2}
