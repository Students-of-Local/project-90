import argparse
import hashlib
import json
import sys


DRIVERS = [
    "Ilse Varga",
    "Marcus Vance",
    "Elena Rostova",
    "Devon Miller",
    "Carla Gomez",
    "Tariq Al-Mansoor",
    "Grace Chen",
    "Mateo Hernandez",
    "Nora Lindqvist",
    "Samuel O'Connor",
    "Amina Diallo",
    "Brian Kowalski"
]

VEHICLES = [
    "Unit TR-2201",
    "Unit TR-4471",
    "Unit TR-1090",
    "Unit TR-8842",
    "Unit TR-3315",
    "Unit TR-7704",
    "Unit TR-6021",
    "Unit TR-5519"
]

HOURS_ACTIVITIES = [
    ("Morning transit run", 4.5, "driving", "driving"),
    ("Warehouse freight loading", 1.5, "on_duty", "on-duty"),
    ("Mandatory rest period", 10.0, "off_duty", "off-duty"),
    ("Interstate line haul", 6.0, "driving", "driving"),
    ("Pre-trip vehicle safety inspection", 0.5, "on_duty", "on duty"),
    ("Overnight sleeper berth rest", 8.0, "off_duty", "rest"),
    ("Customer dock offloading", 2.0, "on_duty", "on-duty"),
    ("Afternoon regional relay run", 3.5, "driving", "driving"),
    ("Post-trip DVIR inspection", 0.5, "on_duty", "on duty"),
    ("Midday statutory meal rest", 1.0, "off_duty", "rest")
]

SERVICE_ACTIVITIES = [
    ("Drive axle brake pad replacement", 3.0, "completed", "completed"),
    ("Steer tire wear inspection", 1.0, "pending", "pending"),
    ("Engine oil and filter change", 2.5, "completed", "done"),
    ("Air brake line leak check", 1.5, "pending", "open"),
    ("Transmission fluid flush", 4.0, "completed", "closed"),
    ("Exhaust DEF doser diagnostics", 2.0, "pending", "awaiting"),
    ("Trailer electrical harness repair", 1.5, "completed", "completed"),
    ("Suspension air bag replacement", 3.5, "pending", "open"),
    ("Coolant radiator hose swap", 2.0, "completed", "done"),
    ("Fifth wheel hitch lubrication", 0.5, "completed", "closed")
]


def get_hash_int(seed, sample_no, idx, salt=""):
    key = f"{seed}-{sample_no}-{idx}-{salt}"
    h = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return int(h, 16)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    seed = args.seed
    per_task = args.per_task
    sample_no = 1468

    for idx in range(per_task):
        case_id = f"d-s{seed}-t{sample_no}-{idx:02d}"
        h_val = get_hash_int(seed, sample_no, idx)

        driver = DRIVERS[(h_val + idx) % len(DRIVERS)]
        vehicle = VEHICLES[(h_val // 7 + idx) % len(VEHICLES)]

        # Alternate or vary log_kind
        is_hours = ((h_val + idx) % 2 == 0)
        log_kind = "hours" if is_hours else "service"

        pool = HOURS_ACTIVITIES if is_hours else SERVICE_ACTIVITIES
        day_base = 10 + (idx % 18)
        date_str = f"2026-03-{day_base:02d}"

        # Select 2 to 4 entries
        num_entries = 2 + (h_val % 3)
        entries_facts = []
        entry_cues = []

        start_pos = (h_val // 13) % len(pool)
        for j in range(num_entries):
            label, hrs, status_enum, cue_word = pool[(start_pos + j) % len(pool)]
            entry_date = f"2026-03-{(day_base + (j // 2)):02d}"
            entries_facts.append({
                "date": entry_date,
                "label": label,
                "hours": float(hrs),
                "status": status_enum
            })
            entry_cues.append(cue_word)

        facts = {
            "driver": driver,
            "vehicle": vehicle,
            "log_kind": log_kind,
            "entries": entries_facts
        }

        # Pick layout style: 0 = table / register, 1 = running prose narrative, 2 = short document packet
        layout_style = (idx + seed) % 3

        # Kind cues
        if is_hours:
            kind_cues_list = ["duty status", "hours of service", "on-duty", "driving time"]
        else:
            kind_cues_list = ["service ticket", "repair order", "maintenance", "out of service"]
        kind_cue = kind_cues_list[(h_val // 3) % len(kind_cues_list)]

        # Formatting
        if layout_style == 0:
            # Register / Table format
            table_lines = [
                f"MOTOR CARRIER FLEET LOG - {kind_cue.upper()}",
                f"Assigned Operator: {driver}",
                f"Equipment Identifier: {vehicle}",
                "---------------------------------------------------------------------------------",
                "Date       | Activity / Work Description             | Hours | Recorded Status   ",
                "---------------------------------------------------------------------------------"
            ]
            for ent, cue in zip(entries_facts, entry_cues):
                table_lines.append(f"{ent['date']} | {ent['label']:39} | {ent['hours']:5.1f} | {cue}")
            table_lines.append("---------------------------------------------------------------------------------")
            input_text = "\n".join(table_lines)

        elif layout_style == 1:
            # Running narrative prose
            if (idx % 2 == 0):
                header = f"{driver} submitted documentation under standard {kind_cue} rules for {vehicle}. "
            else:
                header = f"Regarding fleet vehicle {vehicle}, records filed for driver {driver} establish the following {kind_cue} tracking log: "
            sentences = [header]
            for ent, cue in zip(entries_facts, entry_cues):
                sentences.append(f"On {ent['date']}, an entry for {ent['label']} recorded {ent['hours']} hours with status listed as {cue}.")
            input_text = " ".join(sentences)

        else:
            # Multi-document packet
            doc_lines = [
                "===== DISPATCH & SHOP COMPLIANCE DOSSIER =====",
                f"Section A - Personnel & Asset: Driver {driver} operating {vehicle}.",
                f"Section B - Regulatory Category: Filed under {kind_cue} requirements.",
                "Section C - Itemized Chronology:"
            ]
            for i_ent, (ent, cue) in enumerate(zip(entries_facts, entry_cues), 1):
                doc_lines.append(f"  [Record #{i_ent}] Date: {ent['date']} | Task: {ent['label']} | Duration: {ent['hours']} hours | Current State: {cue}")
            doc_lines.append("===== END OF DOSSIER =====")
            input_text = "\n".join(doc_lines)

        row = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
