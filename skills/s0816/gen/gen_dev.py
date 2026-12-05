"""Case generator for family s0816: Nurse Midwives medical records & narrative summaries."""

import argparse
import hashlib
import json
import sys


FIRST_NAMES = [
    "Hannah", "Beatrice", "Claire", "Elena", "Danielle", "Fiona", "Grace", "Iris",
    "Jasmine", "Kendra", "Leah", "Maya", "Nora", "Olivia", "Penelope", "Ruth",
    "Sophia", "Talia", "Valerie", "Willa", "Yasmine", "Zoe", "Abigail", "Brooke",
    "Camilla", "Daisy", "Evelyn", "Faith", "Gemma", "Harper"
]

LAST_NAMES = [
    "Morgan", "Thorne", "Chen", "Rodriguez", "Patel", "Sullivan", "Brooks", "Vance",
    "Sinclair", "Mercer", "Ramirez", "Alvarez", "Gallagher", "Whitaker", "Lindqvist",
    "Bauer", "Kowalski", "O'Connor", "Dubois", "Nakamura", "Holt", "Castillo", "Fletcher"
]


def pseudo_random_int(hash_val: int, low: int, high: int) -> int:
    span = high - low + 1
    return low + (hash_val % span)


def generate_case(seed: int, task_sample_no: int, idx: int):
    key_str = f"{seed}-{task_sample_no}-{idx}"
    h = hashlib.sha256(key_str.encode("utf-8")).hexdigest()
    h_ints = [int(h[i : i + 8], 16) for i in range(0, 64, 8)]

    first_name = FIRST_NAMES[h_ints[0] % len(FIRST_NAMES)]
    last_name = LAST_NAMES[h_ints[1] % len(LAST_NAMES)]
    patient_full_name = f"{first_name} {last_name}"

    rec_num = 10000 + (h_ints[2] % 89999)
    record_id = f"REC-{rec_num}"

    year = 2026
    month = 1 + (h_ints[3] % 12)
    day = 1 + (h_ints[4] % 28)
    encounter_date = f"{year:04d}-{month:02d}-{day:02d}"

    # Gestational age in completed weeks: 24 to 41
    gestational_age_weeks = pseudo_random_int(h_ints[5], 24, 41)

    # Cervical dilation in cm (0.0 to 10.0, step 0.5 or integer)
    dilation_raw = pseudo_random_int(h_ints[6], 0, 20) * 0.5
    cervical_dilation_cm = round(dilation_raw, 1)

    # Maternal blood pressure
    # Vary systolic from 100 to 175, diastolic from 60 to 115
    systolic_bp_mmhg = pseudo_random_int(h_ints[7], 102, 175)
    diastolic_bp_mmhg = pseudo_random_int(h_ints[0] >> 3, 62, 114)

    # Fetal heart rate bpm: 95 to 175
    fetal_heart_rate_bpm = pseudo_random_int(h_ints[1] >> 3, 95, 175)

    # Gravida / Para status for narrative
    gravida = 1 + (h_ints[2] % 4)
    para = h_ints[3] % gravida

    # Narrative summaries crafted clinically
    narratives = [
        f"G{gravida}P{para} at {gestational_age_weeks} weeks admitted in active labor. Cervix {cervical_dilation_cm} cm dilated. FHT baseline {fetal_heart_rate_bpm} bpm with moderate variability.",
        f"Patient presenting at {gestational_age_weeks} completed weeks gestation for triage evaluation. Cervix assessed at {cervical_dilation_cm} cm. Maternal BP noted at {systolic_bp_mmhg}/{diastolic_bp_mmhg} mmHg and fetal heart rate recorded at {fetal_heart_rate_bpm} bpm.",
        f"G{gravida}P{para} evaluated in midwifery triage at {gestational_age_weeks} weeks. Cervical examination shows {cervical_dilation_cm} cm dilation with reassuring fetal heart tracing at {fetal_heart_rate_bpm} bpm.",
        f"Transfer narrative summary: G{gravida}P{para} at {gestational_age_weeks} weeks admitted with cervical dilation of {cervical_dilation_cm} cm and fetal monitoring at {fetal_heart_rate_bpm} bpm; provider handoff completed.",
        f"Midwife encounter report: Gestational age {gestational_age_weeks} weeks, cervical dilation {cervical_dilation_cm} cm. Patient stable on labor deck with baseline FHR {fetal_heart_rate_bpm} bpm.",
    ]
    narrative_summary = narratives[h_ints[4] % len(narratives)]

    facts = {
        "record_id": record_id,
        "patient_full_name": patient_full_name,
        "encounter_date": encounter_date,
        "gestational_age_weeks": gestational_age_weeks,
        "fetal_heart_rate_bpm": fetal_heart_rate_bpm,
        "cervical_dilation_cm": cervical_dilation_cm,
        "systolic_bp_mmhg": systolic_bp_mmhg,
        "diastolic_bp_mmhg": diastolic_bp_mmhg,
        "narrative_summary": narrative_summary,
    }

    # Lay out the input in 3 varied formats:
    # 0: Structured clinical handoff report / table
    # 1: Midwifery encounter note (running prose / narrative)
    # 2: Tri-part triage admission packet (Triage Flowsheet, Physical Exam, Midwife Narrative Note)
    layout_mode = (h_ints[5] + idx) % 3

    # Name position: first words vs mid-sentence
    name_first = (idx % 2 == 0)

    # Comma formatting for record number or year/general numbers
    thousands_val = 1000 + (h_ints[6] % 500)
    if idx % 2 == 1:
        thousands_str = f"{thousands_val:,}"
    else:
        thousands_str = f"{thousands_val}"

    bp_label = "Blood Pressure (BP)" if idx % 2 == 0 else "Maternal Vitals BP"
    hr_label = "Fetal Heart Rate (FHR)" if idx % 2 == 0 else "Fetal Heart Rate (bpm)"
    dil_label = "Cervical Dilation" if idx % 2 == 0 else "Cervix exam dilation"

    if layout_mode == 0:
        # Clinical encounter register / handoff table
        if name_first:
            header_line = f"{patient_full_name} is documented in Clinical Chart {record_id} on encounter date {encounter_date}. (Facility census ID #{thousands_str})."
        else:
            header_line = f"Clinical Chart {record_id} specifies patient {patient_full_name} seen on encounter date {encounter_date} (census #{thousands_str})."

        input_text = f"""{header_line}
MIDWIFE TRIAGE & INTAKE REGISTER:
- Patient Full Name: {patient_full_name}
- Encounter Date: {encounter_date}
- Medical Record ID: {record_id}
- Gestational Age: {gestational_age_weeks} weeks
- {bp_label}: {systolic_bp_mmhg} systolic / {diastolic_bp_mmhg} diastolic mmHg
- {hr_label}: {fetal_heart_rate_bpm} bpm
- {dil_label}: {cervical_dilation_cm} cm

CLINICAL NARRATIVE SUMMARY:
{narrative_summary}
"""

    elif layout_mode == 1:
        # Running prose encounter document
        if name_first:
            input_text = f"""{patient_full_name} presented to the community birth center triage unit under chart {record_id} on encounter date {encounter_date}. Admission intake sequence #{thousands_str} was assigned.

On physical evaluation, the midwife assessed gestational age at {gestational_age_weeks} completed weeks. Maternal vitals recorded a systolic blood pressure of {systolic_bp_mmhg} mmHg and diastolic blood pressure of {diastolic_bp_mmhg} mmHg. Continuous Doppler auscultation identified the fetal heart rate at {fetal_heart_rate_bpm} bpm. Sterile digital vaginal examination determined cervical dilation to be {cervical_dilation_cm} cm.

Narrative Provider Transfer Note:
\"{narrative_summary}\"
Midwife signoff submitted for continuity of care.
"""
        else:
            input_text = f"""Under clinical file {record_id}, patient {patient_full_name} was seen on encounter date {encounter_date} (tracking code {thousands_str}).

Nurse-midwifery assessment revealed a gestational age of {gestational_age_weeks} weeks. Maternal hemodynamic monitoring showed systolic blood pressure of {systolic_bp_mmhg} mmHg and diastolic blood pressure of {diastolic_bp_mmhg} mmHg. Fetal evaluation demonstrated a fetal heart rate of {fetal_heart_rate_bpm} bpm. Cervical dilation was measured at {cervical_dilation_cm} cm on pelvic assessment.

Provider Clinical Summary:
{narrative_summary}
"""

    else:
        # Tri-part triage admission packet
        if name_first:
            doc1_header = f"{patient_full_name} - Triage Flowsheet | Chart ID: {record_id}"
        else:
            doc1_header = f"Triage Flowsheet | Chart ID: {record_id} | Subject: {patient_full_name}"

        input_text = f"""=== DOCUMENT 1: TRIAGE INTAKE LOG ===
{doc1_header}
Encounter Date: {encounter_date}
Department Log Ref: {thousands_str}
Estimated Gestational Age: {gestational_age_weeks} weeks

=== DOCUMENT 2: CLINICAL VITALS & CERVICAL EXAM ===
Systolic Blood Pressure: {systolic_bp_mmhg} mmHg
Diastolic Blood Pressure: {diastolic_bp_mmhg} mmHg
Fetal Heart Rate: {fetal_heart_rate_bpm} bpm
Cervical Dilation: {cervical_dilation_cm} cm

=== DOCUMENT 3: MIDWIFE NARRATIVE SUMMARY ===
{narrative_summary}
"""

    case_id = f"d-s{seed}-t{task_sample_no}-{idx:02d}"
    return {
        "id": case_id,
        "sample_no": task_sample_no,
        "input": input_text.strip(),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate dev cases for s0816")
    parser.add_argument("--seed", type=int, required=True, choices=[0, 1, 2])
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    sample_no = 816
    for i in range(args.per_task):
        case = generate_case(args.seed, sample_no, i)
        sys.stdout.write(json.dumps(case) + "\n")


if __name__ == "__main__":
    main()
