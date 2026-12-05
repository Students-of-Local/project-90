"""Generate development cases for skill s0819 (Dental Hygienist recall system)."""
import argparse
import hashlib
import json
import sys

FIRST_NAMES = [
    "Eleanor", "Marcus", "Sophia", "Liam", "Ava", "Noah", "Isabella", "Oliver",
    "Mia", "Ethan", "Charlotte", "Lucas", "Amelia", "Mason", "Harper", "Logan",
    "Evelyn", "Alexander", "Abigail", "Elijah", "Emily", "James", "Elizabeth", "Benjamin",
    "Mila", "Henry", "Ella", "Jackson", "Avery", "Sebastian"
]

LAST_NAMES = [
    "Vance", "Brody", "Chen", "Patel", "Miller", "Davis", "Garcia", "Rodriguez",
    "Wilson", "Martinez", "Anderson", "Taylor", "Thomas", "Hernandez", "Moore",
    "Martin", "Jackson", "Thompson", "White", "Lopez", "Lee", "Gonzalez", "Harris",
    "Clark", "Lewis", "Robinson", "Walker", "Perez", "Hall", "Young"
]

CLINIC_PREFIXES = ["CLINIC", "DENTAL", "ORALCARE", "SMILE", "HYGIENE"]

PERIODONTAL_CUES = {
    "healthy": ["healthy", "intact periodontium", "stage 0"],
    "gingivitis": ["gingivitis", "plaque-induced gingivitis", "mild inflammation"],
    "perio_maintenance": ["perio_maintenance", "periodontal maintenance", "periodontitis maintenance"]
}

CARIES_CUES = {
    "low": ["low caries risk", "low risk", "caries-free"],
    "moderate": ["moderate caries risk", "moderate risk", "medium risk"],
    "high": ["high caries risk", "high risk", "active decay"]
}

CONTACT_CUES = {
    "sms": ["sms", "text message", "mobile text"],
    "call": ["call", "phone call", "telephone"],
    "email": ["email", "e-mail", "electronic mail"],
    "mail": ["mail", "postcard", "postal mail"]
}

SCHEDULED_CUES = {
    "yes": ["already scheduled", "has booked appointment", "appointment on calendar", "yes"],
    "no": ["not scheduled", "no appointment booked", "unscheduled", "no"]
}


def pseudo_random(seed_str, counter):
    h = hashlib.sha256(f"{seed_str}-{counter}".encode()).hexdigest()
    return int(h, 16)


def generate_case(seed, idx):
    # We need realistic dental recall records
    # Each case has 2 to 4 patients
    key = f"case-{seed}-{idx}"
    c = 0
    
    # Clinic ID
    c += 1
    prefix = CLINIC_PREFIXES[pseudo_random(key, c) % len(CLINIC_PREFIXES)]
    c += 1
    clinic_num = 100 + (pseudo_random(key, c) % 800)
    office_id = f"{prefix}-{clinic_num}"
    
    # As of date
    c += 1
    as_of_year = 2025
    as_of_month = 6 + (pseudo_random(key, c) % 6)  # June - November 2025
    c += 1
    as_of_day = 10 + (pseudo_random(key, c) % 18)
    as_of_date = f"{as_of_year}-{as_of_month:02d}-{as_of_day:02d}"
    
    # Number of patients
    c += 1
    num_patients = 2 + (pseudo_random(key, c) % 3)  # 2, 3, or 4 patients
    
    patients = []
    perio_keys = ["healthy", "gingivitis", "perio_maintenance"]
    caries_keys = ["low", "moderate", "high"]
    contact_keys = ["sms", "call", "email", "mail"]
    sched_keys = ["yes", "no"]
    
    for p_i in range(num_patients):
        c += 1
        p_num = 100 + (idx * 10) + p_i
        patient_id = f"P-{p_num}"
        
        c += 1
        fn = FIRST_NAMES[(pseudo_random(key, c) + p_i) % len(FIRST_NAMES)]
        c += 1
        ln = LAST_NAMES[(pseudo_random(key, c) + idx + p_i) % len(LAST_NAMES)]
        patient_name = f"{fn} {ln}"
        
        # Visit date: 3 to 10 months before as_of_date
        c += 1
        visit_months_prior = 2 + (pseudo_random(key, c) % 8)
        c += 1
        day_offset = (pseudo_random(key, c) % 25) + 1
        
        # Simple calculation for last_visit_date
        vm = as_of_month - visit_months_prior
        vy = as_of_year
        if vm <= 0:
            vm += 12
            vy -= 1
        last_visit_date = f"{vy}-{vm:02d}-{day_offset:02d}"
        
        # Ensure diverse coverage across periodontal, caries, preferred_contact, scheduled
        c += 1
        perio = perio_keys[(pseudo_random(key, c) + p_i) % len(perio_keys)]
        c += 1
        caries = caries_keys[(pseudo_random(key, c) + p_i * 2) % len(caries_keys)]
        c += 1
        pref_contact = contact_keys[(pseudo_random(key, c) + p_i) % len(contact_keys)]
        c += 1
        scheduled = sched_keys[(pseudo_random(key, c) + p_i) % len(sched_keys)]
        
        # Pick cues
        c += 1
        p_cue = PERIODONTAL_CUES[perio][pseudo_random(key, c) % len(PERIODONTAL_CUES[perio])]
        c += 1
        c_cue = CARIES_CUES[caries][pseudo_random(key, c) % len(CARIES_CUES[caries])]
        c += 1
        con_cue = CONTACT_CUES[pref_contact][pseudo_random(key, c) % len(CONTACT_CUES[pref_contact])]
        c += 1
        s_cue = SCHEDULED_CUES[scheduled][pseudo_random(key, c) % len(SCHEDULED_CUES[scheduled])]
        
        patients.append({
            "fact": {
                "patient_id": patient_id,
                "patient_name": patient_name,
                "last_visit_date": last_visit_date,
                "periodontal_status": perio,
                "caries_risk": caries,
                "preferred_contact": pref_contact,
                "scheduled_appointment": scheduled
            },
            "cues": {
                "perio_cue": p_cue,
                "caries_cue": c_cue,
                "contact_cue": con_cue,
                "scheduled_cue": s_cue
            }
        })
        
    # Generate 3 distinct layout styles across tasks:
    # Style 0: Dental clinic clinical roster / schedule table
    # Style 1: Hygiene chart review notes / running prose
    # Style 2: Packet of patient audit slips
    layout_style = (idx + seed) % 3
    
    c += 1
    name_first = (pseudo_random(key, c) % 2 == 0)
    
    if layout_style == 0:
        # Clinical table format
        header_lines = [
            f"Dental Practice Recall Log -- Office ID: {office_id}",
            f"System Review As-Of Date: {as_of_date}",
            "=" * 75,
            "ID       | Patient Name         | Last Visit | Periodontal Diagnosis      | Caries Risk    | Pref Contact | Booked Appt",
            "-" * 75
        ]
        rows = []
        for p in patients:
            f = p["fact"]
            u = p["cues"]
            rows.append(
                f"{f['patient_id']:<8} | {f['patient_name']:<20} | {f['last_visit_date']} | "
                f"{u['perio_cue']:<26} | {u['caries_cue']:<14} | {u['contact_cue']:<12} | {u['scheduled_cue']}"
            )
        doc_text = "\n".join(header_lines + rows)
        
    elif layout_style == 1:
        # Prose audit report
        lines = [
            f"AUDIT REPORT FOR HYGIENE RECALL SYSTEM",
            f"Facility / Clinic: {office_id}",
            f"Evaluation Reference Date: {as_of_date}",
            ""
        ]
        for i, p in enumerate(patients, 1):
            f = p["fact"]
            u = p["cues"]
            if name_first:
                lines.append(
                    f"{f['patient_name']} (chart identifier {f['patient_id']}) last attended hygiene cleaning on {f['last_visit_date']}. "
                    f"Current periodontal assessment indicates {u['perio_cue']}, with risk categorized as {u['caries_cue']}. "
                    f"Preferred patient communication channel is {u['contact_cue']}. In the appointment book: {u['scheduled_cue']}."
                )
            else:
                lines.append(
                    f"Hygiene record {f['patient_id']} belongs to {f['patient_name']}. The previous prophylaxis was completed on {f['last_visit_date']}. "
                    f"Clinical findings report {u['perio_cue']} and caries evaluation demonstrates {u['caries_cue']}. "
                    f"Reach out via {u['contact_cue']} preference; booking calendar status: {u['scheduled_cue']}."
                )
        doc_text = "\n\n".join(lines)
        
    else:
        # Packet of slips / short documents
        sections = [
            f"=== RECALL MAINTENANCE ROSTER: {office_id} ===",
            f"AUDIT AS OF DATE: {as_of_date}",
            ""
        ]
        for i, p in enumerate(patients, 1):
            f = p["fact"]
            u = p["cues"]
            sec = [
                f"[PATIENT RECALL SLIP #{i}]",
                f"Patient Name: {f['patient_name']}",
                f"Patient ID: {f['patient_id']}",
                f"Prior Hygiene Treatment Date: {f['last_visit_date']}",
                f"Periodontal Classification: {u['perio_cue']}",
                f"Caries Susceptibility: {u['caries_cue']}",
                f"Notification Preference: {u['contact_cue']}",
                f"Calendar Reservation: {u['scheduled_cue']}"
            ]
            sections.append("\n".join(sec))
        doc_text = "\n\n".join(sections)
        
    facts = {
        "office_id": office_id,
        "as_of_date": as_of_date,
        "patients": [p["fact"] for p in patients]
    }
    
    case_id = f"d-s{seed}-t819-{idx:02d}"
    
    return {
        "id": case_id,
        "sample_no": 819,
        "input": doc_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()

    for i in range(args.per_task):
        case = generate_case(args.seed, i)
        print(json.dumps(case))


if __name__ == "__main__":
    main()
