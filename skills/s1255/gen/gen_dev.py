import argparse
import hashlib
import json


CLERK_NAMES = [
    "Elena Rostova", "Marcus Vance", "DeShawn Taylor", "Sarah Jenkins",
    "Amina Al-Mansoor", "Carlos Mendoza", "Patricia Higgins", "Kwame Osei",
    "Mei-Ling Zhou", "Liam Gallagher", "Rachel Green", "David Kim"
]

TASK_CUES = {
    "take_dictation": ["taking dictation", "in-person stenography", "live dictation"],
    "transcribe_dictation": ["transcribing audio recording", "transcribing dictation tape", "dictation transcription"],
    "type_correspondence": ["typing formal letter", "typing draft notice", "typing correspondence"],
    "proofread_correspondence": ["proofreading legal correspondence", "reviewing draft letter for errors", "proofreading notice"],
    "distribute_forms": ["distributing official summons", "dispatching license forms", "mailing official forms"],
    "file_forms": ["filing docket forms", "archiving case files", "filing official application"],
    "schedule_appointment": ["scheduling hearing appointment", "scheduling license interview", "calendar appointment"],
}

AUDIO_CUES = {
    "clear": ["clear audio", "high fidelity"],
    "degraded": ["minor background noise", "degraded audio"],
    "unintelligible": ["inaudible", "unintelligible audio", "garbled"],
    "not_applicable": ["n/a", "no audio record", "not applicable"],
}

YES_NO_NA_CUES = {
    "is_certified": {
        "yes": ["certified court reporter", "certified clerk: yes"],
        "no": ["uncertified", "certified clerk: no"],
        "not_applicable": ["n/a", "not required"],
    },
    "address_verified": {
        "yes": ["recipient address confirmed", "address verified: yes"],
        "no": ["unverified mailing address", "address verified: no"],
        "not_applicable": ["n/a", "no mailing required"],
    },
    "signature_present": {
        "yes": ["duly signed by applicant", "signature present: yes"],
        "no": ["missing required signature", "signature present: no"],
        "not_applicable": ["n/a", "no signature requirement"],
    },
}

DEPT_CUES = {
    "judge_chambers": ["Judge Chambers", "bench delivery"],
    "records_archive": ["Central Archives", "records vault", "docket archive"],
    "service_recipient": ["external recipient", "service by mail", "license applicant"],
    "public_counter": ["public service desk", "intake counter"],
    "none": ["internal file", "no dispatch", "desk retention"],
}

CONFLICT_CUES = {
    "yes": ["scheduling conflict flagged", "room double-booked", "conflict: yes"],
    "no": ["slot open", "no conflict", "conflict: no"],
}


def pseudo_choice(rng_seq, options):
    return options[rng_seq % len(options)]


def generate_case(seed: int, sample_idx: int) -> dict:
    # Hash seed + idx
    h = hashlib.sha256(f"{seed}-{sample_idx}".encode()).digest()
    vals = [b for b in h]

    case_id = f"d-s{seed}-t1255-{sample_idx:02d}"
    batch_num = 1000 + (vals[0] * 10 + vals[1]) % 8000
    # Vary batch id format or separator
    batch_id = f"BATCH-2026-{batch_num:04d}"
    clerk_name = pseudo_choice(vals[2], CLERK_NAMES)
    log_day = 1 + (vals[3] % 28)
    log_month = 1 + (vals[4] % 12)
    log_date = f"2026-{log_month:02d}-{log_day:02d}"

    num_entries = 3 + (vals[5] % 3)  # 3, 4, or 5 entries
    entries = []
    
    all_task_cats = list(TASK_CUES.keys())
    # Ensure variety of tasks across entries
    for i in range(num_entries):
        sub_v = hashlib.sha256(f"{seed}-{sample_idx}-{i}".encode()).digest()
        v0, v1, v2, v3, v4, v5, v6, v7 = [b for b in sub_v[:8]]
        
        # Rotate task category
        cat = all_task_cats[(vals[6] + i * 2) % len(all_task_cats)]
        item_id = f"DTY-{100 + i * 15 + (v0 % 10):03d}"
        
        # Audio quality
        if cat in ["take_dictation", "transcribe_dictation"]:
            audio_quality = pseudo_choice(v1, ["clear", "degraded", "unintelligible"])
        else:
            audio_quality = "not_applicable"
            
        duration_minutes = 10 + (v2 % 50)
        # Session remaining minutes: occasionally below duration to test limits
        session_remaining_minutes = 10 + (v3 % 120)
        
        # Certified
        if cat in ["take_dictation", "transcribe_dictation"]:
            is_certified = pseudo_choice(v4, ["yes", "no"])
        else:
            is_certified = "not_applicable"
            
        # Typo count
        if cat in ["type_correspondence", "proofread_correspondence"]:
            typo_count = v5 % 6
        else:
            typo_count = 0
            
        # Address verified
        if cat == "distribute_forms":
            address_verified = pseudo_choice(v6, ["yes", "no"])
        else:
            address_verified = "not_applicable"
            
        # Signature present
        if cat == "file_forms":
            signature_present = pseudo_choice(v7, ["yes", "no"])
        else:
            signature_present = "not_applicable"
            
        # Target department
        if cat == "distribute_forms":
            target_department = "service_recipient"
        elif cat == "file_forms":
            target_department = pseudo_choice(v0, ["records_archive", "judge_chambers"])
        elif cat == "schedule_appointment":
            target_department = pseudo_choice(v1, ["public_counter", "judge_chambers"])
        else:
            target_department = pseudo_choice(v2, ["judge_chambers", "public_counter", "none"])
            
        # Appointment time & conflict
        if cat == "schedule_appointment":
            apt_day = 1 + (v3 % 28)
            apt_hour = 8 + (v4 % 9)
            apt_min = (v5 % 4) * 15
            appointment_time_iso = f"2026-{log_month:02d}-{apt_day:02d}T{apt_hour:02d}:{apt_min:02d}:00Z"
            calendar_conflict = pseudo_choice(v6, ["yes", "no"])
        else:
            appointment_time_iso = "1970-01-01T00:00:00Z"
            calendar_conflict = "no"
            
        entries.append({
            "item_id": item_id,
            "task_category": cat,
            "audio_quality": audio_quality,
            "duration_minutes": duration_minutes,
            "session_remaining_minutes": session_remaining_minutes,
            "is_certified": is_certified,
            "typo_count": typo_count,
            "address_verified": address_verified,
            "signature_present": signature_present,
            "target_department": target_department,
            "appointment_time_iso": appointment_time_iso,
            "calendar_conflict": calendar_conflict
        })

    # Generate realistic input text representing a court clerk daily log
    # Lay out the input in 3 different styles across samples
    style = sample_idx % 3
    
    # Formatting numbers: thousands commas or plain digits where applicable
    # For duration/session (could be small or large if we had large numbers)
    def fmt_mins(val, use_comma):
        return f"{val:,}" if (use_comma and val >= 1000) else str(val)

    use_comma = (sample_idx % 2 == 1)

    if style == 0:
        # Style 0: Form / Register table
        input_lines = []
        input_lines.append(f"MUNICIPAL COURT CLERK DIVISION - DAILY WORK ACTIVITY REGISTER")
        input_lines.append(f"Log Date: {log_date} | Clerk: {clerk_name} | Batch Ref: {batch_id}")
        input_lines.append("=" * 85)
        input_lines.append(f"{'Item ID':<10} | {'Duty Type':<32} | {'Dur (min)':<10} | {'Rem Shift':<10} | Audit / Notes")
        input_lines.append("-" * 85)
        for e in entries:
            c_cat = pseudo_choice(vals[7], TASK_CUES[e["task_category"]])
            c_aud = pseudo_choice(vals[0], AUDIO_CUES[e["audio_quality"]])
            c_cert = pseudo_choice(vals[1], YES_NO_NA_CUES["is_certified"][e["is_certified"]])
            c_addr = pseudo_choice(vals[2], YES_NO_NA_CUES["address_verified"][e["address_verified"]])
            c_sig = pseudo_choice(vals[3], YES_NO_NA_CUES["signature_present"][e["signature_present"]])
            c_dept = pseudo_choice(vals[4], DEPT_CUES[e["target_department"]])
            c_conf = pseudo_choice(vals[5], CONFLICT_CUES[e["calendar_conflict"]])
            
            notes = (
                f"Target: {c_dept}; Audio: {c_aud}; Cert: {c_cert}; "
                f"Typos: {e['typo_count']}; Addr: {c_addr}; Sig: {c_sig}; "
                f"Appt: {e['appointment_time_iso']}; Conflict: {c_conf}"
            )
            dur_str = fmt_mins(e["duration_minutes"], use_comma)
            rem_str = fmt_mins(e["session_remaining_minutes"], use_comma)
            input_lines.append(f"{e['item_id']:<10} | {c_cat:<32} | {dur_str:<10} | {rem_str:<10} | {notes}")
        doc_text = "\n".join(input_lines)
        
    elif style == 1:
        # Style 1: Running prose / administrative shift memorandum
        # Put clerk name first or mid-sentence
        if sample_idx % 2 == 0:
            header = f"{clerk_name} submitted daily operations log under identifier {batch_id} for shift date {log_date}. "
        else:
            header = f"Operational batch {batch_id} recorded on {log_date} by presiding clerk {clerk_name}. "
        
        entry_texts = []
        for idx_e, e in enumerate(entries):
            c_cat = pseudo_choice(idx_e + 1, TASK_CUES[e["task_category"]])
            c_aud = pseudo_choice(idx_e + 2, AUDIO_CUES[e["audio_quality"]])
            c_cert = pseudo_choice(idx_e + 3, YES_NO_NA_CUES["is_certified"][e["is_certified"]])
            c_addr = pseudo_choice(idx_e + 4, YES_NO_NA_CUES["address_verified"][e["address_verified"]])
            c_sig = pseudo_choice(idx_e + 5, YES_NO_NA_CUES["signature_present"][e["signature_present"]])
            c_dept = pseudo_choice(idx_e + 6, DEPT_CUES[e["target_department"]])
            c_conf = pseudo_choice(idx_e + 7, CONFLICT_CUES[e["calendar_conflict"]])
            dur_str = fmt_mins(e["duration_minutes"], use_comma)
            rem_str = fmt_mins(e["session_remaining_minutes"], use_comma)
            
            entry_texts.append(
                f"Action item {e['item_id']} involved {c_cat} assigned to {c_dept}. "
                f"The recorded duration was {dur_str} minutes against an available session of {rem_str} minutes. "
                f"Verification details indicate audio assessment was {c_aud}, credential check recorded {c_cert}, "
                f"review identified {e['typo_count']} errors, postal status was {c_addr}, document authorization was {c_sig}, "
                f"scheduled slot was {e['appointment_time_iso']}, and calendar audit resulted in {c_conf}."
            )
        doc_text = header + "\n\n" + "\n\n".join(entry_texts)
        
    else:
        # Style 2: Packet of itemized task slips / dispatch tickets
        blocks = []
        blocks.append(f"--- CLERK'S OFFICE DISPATCH PACKET ---\nBatch ID: {batch_id}\nAssigned Clerk: {clerk_name}\nFiling Date: {log_date}\nTotal Slips in Packet: {len(entries)}")
        for e in entries:
            c_cat = pseudo_choice(vals[2], TASK_CUES[e["task_category"]])
            c_aud = pseudo_choice(vals[3], AUDIO_CUES[e["audio_quality"]])
            c_cert = pseudo_choice(vals[4], YES_NO_NA_CUES["is_certified"][e["is_certified"]])
            c_addr = pseudo_choice(vals[5], YES_NO_NA_CUES["address_verified"][e["address_verified"]])
            c_sig = pseudo_choice(vals[6], YES_NO_NA_CUES["signature_present"][e["signature_present"]])
            c_dept = pseudo_choice(vals[7], DEPT_CUES[e["target_department"]])
            c_conf = pseudo_choice(vals[1], CONFLICT_CUES[e["calendar_conflict"]])
            dur_str = fmt_mins(e["duration_minutes"], use_comma)
            rem_str = fmt_mins(e["session_remaining_minutes"], use_comma)
            
            slip = (
                f"[Task Docket Slip: {e['item_id']}]\n"
                f"  - Task Nature: {c_cat}\n"
                f"  - Destination / Routing: {c_dept}\n"
                f"  - Time Budgeted: {dur_str} mins (Remaining session window: {rem_str} mins)\n"
                f"  - Sound Quality: {c_aud}\n"
                f"  - Clerk Certification: {c_cert}\n"
                f"  - Grammatical Typo Count: {e['typo_count']}\n"
                f"  - Address Status: {c_addr}\n"
                f"  - Signature Verification: {c_sig}\n"
                f"  - Target Booking Time: {e['appointment_time_iso']}\n"
                f"  - Schedule Collision Status: {c_conf}"
            )
            blocks.append(slip)
        doc_text = "\n\n".join(blocks)

    return {
        "id": case_id,
        "sample_no": 1255,
        "input": doc_text,
        "facts": {
            "batch_id": batch_id,
            "clerk_name": clerk_name,
            "log_date": log_date,
            "entries": entries
        }
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    for i in range(args.per_task):
        case = generate_case(args.seed, i)
        print(json.dumps(case))


if __name__ == "__main__":
    main()
