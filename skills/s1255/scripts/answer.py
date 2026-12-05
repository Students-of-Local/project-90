from __future__ import annotations
from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    batch_id: str = facts["batch_id"]
    entries: list[dict[str, Any]] = facts.get("entries", [])
    
    processed_items: list[dict[str, Any]] = []
    conflict_found = False
    total_proof_errors = 0
    
    for e in entries:
        category = e["task_category"]
        item_id = e["item_id"]
        target = e["target_department"]
        slot_iso = e["appointment_time_iso"]
        
        status = "completed"
        errors = 0
        
        if category == "transcribe_dictation":
            if e.get("audio_quality") == "unintelligible":
                status = "flagged_for_review"
            elif e.get("duration_minutes", 0) > e.get("session_remaining_minutes", 0):
                status = "deferred"
            else:
                status = "completed"
        elif category == "take_dictation":
            if e.get("is_certified") == "no":
                status = "deferred"
            else:
                status = "completed"
        elif category == "proofread_correspondence":
            errors = int(e.get("typo_count", 0))
            total_proof_errors += errors
            if errors > 0:
                status = "flagged_for_review"
            else:
                status = "completed"
        elif category == "type_correspondence":
            status = "completed"
        elif category == "distribute_forms":
            if e.get("address_verified") == "no":
                status = "flagged_for_review"
            else:
                status = "completed"
        elif category == "file_forms":
            if e.get("signature_present") == "no":
                status = "flagged_for_review"
            else:
                status = "completed"
        elif category == "schedule_appointment":
            if e.get("calendar_conflict") == "yes":
                conflict_found = True
                status = "flagged_for_review"
            else:
                status = "completed"
                
        processed_items.append({
            "item_id": item_id,
            "duty_type": category,
            "action_status": status,
            "detected_error_count": errors,
            "routing_destination": target,
            "scheduled_slot_iso": slot_iso
        })
        
    return {
        "batch_id": batch_id,
        "total_items_processed": len(processed_items),
        "items": processed_items,
        "schedule_conflict_detected": "yes" if conflict_found else "no",
        "total_proofreading_errors": total_proof_errors
    }
