import argparse
import hashlib
import json
import sys


def get_hash(seed: int, sample_no: int, index: int, salt: str = "") -> int:
    h = hashlib.sha256(f"{seed}-{sample_no}-{index}-{salt}".encode("utf-8"))
    return int(h.hexdigest(), 16)


PROJECT_NAMES = [
    "Northgate Pumping Station",
    "Quillon Mill Feeder Addition",
    "Riverview Wastewater Plant",
    "Apex Data Center Hall B",
    "Crestview Hospital Central Plant",
    "Westwood Industrial Park Substation",
    "Pine Creek Water Filtration Facility",
    "Harbor Cold Storage Facility",
    "Summit Valley Logistics Terminal",
    "Oakridge Civic Center Expansion",
    "Highland Terrace Research Complex",
    "St. Jude Medical Pavilion Substation",
    "Delta Manufacturing Plant 4",
    "Grand Prairie Distribution Center",
    "Lakeview Transit Operations Yard",
]


def fmt_num(n: int, use_comma: bool) -> str:
    return f"{n:,}" if use_comma and n >= 1000 else str(n)


def generate_case(seed: int, sample_no: int, index: int) -> dict:
    h_val = get_hash(seed, sample_no, index, "main")
    project_name = PROJECT_NAMES[(h_val) % len(PROJECT_NAMES)]

    # Alternating/varied study_type
    is_existing = ((h_val >> 4) % 2) == 0
    study_type = "existing" if is_existing else "potential"

    existing_cues = ["existing installation", "in service", "as-built"]
    potential_cues = ["proposed installation", "planned", "potential project"]
    cues = existing_cues if is_existing else potential_cues
    cue_phrase = cues[(h_val >> 8) % len(cues)]

    growth_percents = [5, 8, 10, 12, 15, 20]
    growth_percent = growth_percents[(h_val >> 12) % len(growth_percents)]

    # Number of circuits: 2 to 4
    n_circuits = 2 + ((h_val >> 16) % 3)
    circuits = []

    feeder_letters = ["F", "B", "MCC", "DP", "SWG", "P"]
    prefix = feeder_letters[(h_val >> 20) % len(feeder_letters)]

    ratings = [100, 200, 250, 400, 600, 800, 1000, 1200, 1600]

    for i in range(n_circuits):
        c_hash = get_hash(seed, sample_no, index, f"circuit-{i}")
        circuit_id = f"{prefix}-{i + 1}"
        rated_amps = ratings[(c_hash) % len(ratings)]

        # Target util: low, moderate, or high
        target_ratio = [0.55, 0.72, 0.85, 0.95][(c_hash >> 4) % 4]
        base_val = int(rated_amps * target_ratio)
        delta1 = ((c_hash >> 8) % 15) - 7
        delta2 = ((c_hash >> 12) % 15) - 7
        delta3 = ((c_hash >> 16) % 15) - 7

        r1 = max(10, base_val + delta1)
        r2 = max(10, base_val + delta2)
        r3 = max(10, base_val + delta3)
        circuits.append({
            "circuit_id": circuit_id,
            "rated_amps": rated_amps,
            "readings_amps": [r1, r2, r3],
        })

    facts = {
        "project_name": project_name,
        "study_type": study_type,
        "growth_percent": growth_percent,
        "circuits": circuits,
    }

    case_id = f"d-s{seed}-t{sample_no}-{index:02d}"
    layout_mode = ((h_val >> 24) % 3)  # 0: table, 1: prose, 2: packet
    use_comma = (((h_val >> 28) % 2) == 1)

    # Growth format
    growth_str = f"{growth_percent}%" if ((h_val >> 30) % 2 == 0) else f"{growth_percent} percent"

    # Construct layout
    if layout_mode == 0:
        # Table layout
        lines = [
            f"ELECTRICAL LOAD STUDY - ENGINEERING FIELD REGISTER",
            f"Project Name: {project_name}",
            f"Classification: {cue_phrase}",
            f"Anticipated Load Growth: {growth_str}",
            "",
            "CIRCUIT SCHEDULE & LOGGED CURRENT READINGS",
            "--------------------------------------------------------------------------------",
            "Circuit ID | Rating (A) | Phase A (A) | Phase B (A) | Phase C (A)",
            "--------------------------------------------------------------------------------",
        ]
        for c in circuits:
            c_id = c["circuit_id"]
            rt = fmt_num(c["rated_amps"], use_comma)
            r_a = fmt_num(c["readings_amps"][0], use_comma)
            r_b = fmt_num(c["readings_amps"][1], use_comma)
            r_c = fmt_num(c["readings_amps"][2], use_comma)
            lines.append(f"{c_id:<10} | {rt:<10} | {r_a:<11} | {r_b:<11} | {r_c:<11}")
        lines.append("--------------------------------------------------------------------------------")
        doc_text = "\n".join(lines)

    elif layout_mode == 1:
        # Prose layout
        c_prose = []
        for c in circuits:
            c_id = c["circuit_id"]
            rt = fmt_num(c["rated_amps"], use_comma)
            ra = fmt_num(c["readings_amps"][0], use_comma)
            rb = fmt_num(c["readings_amps"][1], use_comma)
            rc = fmt_num(c["readings_amps"][2], use_comma)
            c_prose.append(f"feeder {c_id} has a circuit rating of {rt} amps with recorded phase current readings of {ra} A, {rb} A, and {rc} A")
        circ_block = "; ".join(c_prose)

        if index % 2 == 0:
            doc_text = (
                f"{project_name} load evaluation engineering memo. This review examines an {cue_phrase} "
                f"under a baseline load growth rate of {growth_str}. Field measurement logging confirms the "
                f"following circuit parameters: {circ_block}. All logged figures reflect true RMS amperage."
            )
        else:
            doc_text = (
                f"Engineering study summary: Field measurements for {project_name} were conducted to assess "
                f"the system capacity. The facility is documented as a {cue_phrase} subject to an estimated load growth of "
                f"{growth_str}. Circuit log data gathered across monitored phases indicate: {circ_block}."
            )

    else:
        # Packet of short documents
        doc_text = (
            f"=== ELECTRICAL ENGINEERING STUDY TRANSMITTAL ===\n"
            f"PROJECT IDENTIFIER: {project_name}\n"
            f"STUDY STATUS / SCOPE: Documented as {cue_phrase}\n"
            f"LOAD PROJECTION ASSUMPTION: {growth_str}\n\n"
            f"=== ATTACHMENT A: RECORDER LOGS & PANEL RATINGS ===\n"
        )
        for c in circuits:
            c_id = c["circuit_id"]
            rt = fmt_num(c["rated_amps"], use_comma)
            r_list = ", ".join(fmt_num(x, use_comma) for x in c["readings_amps"])
            doc_text += f"[CIRCUIT {c_id}] Nominal Ampere Rating: {rt} A | Logged Phase Current Readings: {r_list} A\n"
        doc_text += "=== END TRANSMITTAL ==="

    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": doc_text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate dev cases for s0383")
    parser.add_argument("--seed", type=int, default=0, help="Random seed")
    parser.add_argument("--per-task", type=int, default=10, help="Cases per task")
    args = parser.parse_args()

    sample_no = 383
    for i in range(args.per_task):
        case = generate_case(args.seed, sample_no, i)
        sys.stdout.write(json.dumps(case) + "\n")


if __name__ == "__main__":
    main()
