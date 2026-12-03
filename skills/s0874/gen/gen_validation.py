import argparse
import hashlib
import json
import sys

FIRST = ["Harbor", "Marlow", "Sable", "Kestrel", "Orin", "Tamsin", "Vale", "Bram", "Nessa", "Corin", "Lark", "Dune"]
LAST = ["Ellis", "Vance", "Moss", "Ferrer", "Quill", "Ashby", "Rook", "Sloane", "Pike", "Wren"]
UNITS = ["Cedar Ward B", "Birch Unit 3", "Maple Wing A", "Willow Ward C", "Aspen Unit 2", "Elm Ward D"]
MEDS = ["Lorazine", "Metforal", "Cardizol", "Neuroprin", "Serenil"]
TEMPS = [round(36.4 + 0.1 * k, 1) for k in range(16)]

INTAKE_CUES = {
    "full": ["ate all", "finished tray", "full meal"],
    "partial": ["ate some", "partial", "picked at"],
    "refused": ["refused meal", "declined", "would not eat"],
}
BEHAV_CUES = {
    "calm": ["calm", "cooperative", "settled"],
    "restless": ["restless", "pacing", "fidgety"],
    "agitated": ["agitated", "yelling", "aggressive"],
    "withdrawn": ["withdrawn", "isolated", "did not interact"],
}
GOAL_CUES = {
    "met": ["goal met", "achieved", "met goal"],
    "partially met": ["partly met", "partial progress", "partially met"],
    "not met": ["goal not met", "no progress", "did not meet"],
}
DISCH_CUES = {
    "not started": ["not started", "pending", "no plan"],
    "in progress": ["in progress", "being drafted", "underway"],
    "ready": ["ready", "finalized", "approved"],
}


def tpl_a(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"SHIFT HANDOFF SHEET - {p['unit']}\n"
        f"Patient: {p['name']}\n"
        f"Night shift summary, 19:00 to 07:00.\n\n"
        f"Vital signs at 06:15: temperature {v['temperature_c']} C, pulse {v['pulse_bpm']} bpm, "
        f"blood pressure {v['systolic_mmhg']}/{v['diastolic_mmhg']} mmHg, respirations {v['respirations_per_min']} per minute.\n\n"
        f"Nutrition: {e['meals_taken']} of {e['meals_scheduled']} meals taken this shift - {c['intake']}.\n\n"
        f"Behavior: {c['behavior']} through the shift; {b['agitation_episodes']} agitation episodes recorded.\n\n"
        f"Progress toward the stated goal: {c['progress']}.\n\n"
        f"Medications: {t['medication_given']} administered, {t['doses_given']} of {t['doses_ordered']} doses given.\n\n"
        f"Discharge planning: {c['discharge']}; target discharge date {d['target_date']}.\n"
    )


def tpl_b(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"CARE FLOWSHEET - {p['unit']} - {p['name']}\n"
        f"06:00  T {v['temperature_c']} C    P {v['pulse_bpm']}    BP {v['systolic_mmhg']}/{v['diastolic_mmhg']}    R {v['respirations_per_min']}\n"
        f"06:20  Meal service: {e['meals_taken']}/{e['meals_scheduled']} trays eaten, {c['intake']}\n"
        f"07:00  Behavior check: {c['behavior']}; agitation episodes {b['agitation_episodes']}\n"
        f"07:30  Goal review: {c['progress']}\n"
        f"08:00  MAR: {t['medication_given']}, {t['doses_given']} of {t['doses_ordered']} doses given\n"
        f"08:30  Discharge plan {c['discharge']}, target {d['target_date']}\n"
    )


def tpl_c(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"PROGRESS NOTE - {d['target_date']}\n"
        f"{p['name']}, {p['unit']}. Seen during the day shift.\n\n"
        f"Vitals this morning were {v['temperature_c']} C, pulse {v['pulse_bpm']}, blood pressure "
        f"{v['systolic_mmhg']}/{v['diastolic_mmhg']}, respirations {v['respirations_per_min']}.\n\n"
        f"Ate {e['meals_taken']} of {e['meals_scheduled']} meals; {c['intake']}.\n\n"
        f"Behavior was {c['behavior']}, with {b['agitation_episodes']} agitation episodes.\n\n"
        f"Regarding the stated goal, {c['progress']}.\n\n"
        f"{t['medication_given']} was given, {t['doses_given']} of {t['doses_ordered']} doses.\n\n"
        f"Discharge planning is {c['discharge']}, with a target date of {d['target_date']}.\n"
    )


def tpl_d(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"DISCHARGE PLANNING FORM - {p['unit']}\n"
        f"Patient {p['name']}. Plan status {c['discharge']}; target date {d['target_date']}.\n\n"
        f"Current shift data attached for the review:\n"
        f"Meals {e['meals_taken']} of {e['meals_scheduled']}; {c['intake']}.\n"
        f"Behavior {c['behavior']}; {b['agitation_episodes']} episodes.\n"
        f"Goal {c['progress']}.\n"
        f"{t['medication_given']}: {t['doses_given']} of {t['doses_ordered']} doses.\n"
        f"T {v['temperature_c']} C, P {v['pulse_bpm']}, BP {v['systolic_mmhg']}/{v['diastolic_mmhg']}, R {v['respirations_per_min']}.\n"
    )


def tpl_e(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"MEDICATION ADMINISTRATION RECORD - {p['unit']}\n"
        f"{p['name']}. {t['medication_given']} - {t['doses_given']} of {t['doses_ordered']} doses given this shift.\n\n"
        f"Vital signs 05:45 - {v['temperature_c']} C, {v['pulse_bpm']} bpm, {v['systolic_mmhg']}/{v['diastolic_mmhg']} mmHg, "
        f"{v['respirations_per_min']} rpm.\n"
        f"Meals: {e['meals_taken']} of {e['meals_scheduled']}, {c['intake']}.\n"
        f"Behavior: {c['behavior']}; agitation episodes {b['agitation_episodes']}.\n"
        f"Goal: {c['progress']}.\n"
        f"Discharge: {c['discharge']}, target {d['target_date']}.\n"
    )


def tpl_f(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"CARE PLAN REVIEW - {p['unit']}\n"
        f"Resident: {p['name']}. Review date {d['target_date']}.\n\n"
        f"Nutrition and hydration: {e['meals_taken']} of {e['meals_scheduled']} meals consumed, {c['intake']}.\n"
        f"Behavioral observations: {c['behavior']}, {b['agitation_episodes']} episodes of agitation.\n"
        f"Goal progress: {c['progress']}.\n"
        f"Medication: {t['medication_given']}, {t['doses_given']} of {t['doses_ordered']} doses administered.\n"
        f"Discharge: {c['discharge']}; anticipated {d['target_date']}.\n"
        f"Vitals: {v['temperature_c']} C, pulse {v['pulse_bpm']}, BP {v['systolic_mmhg']}/{v['diastolic_mmhg']}, "
        f"respirations {v['respirations_per_min']}.\n"
    )


def tpl_g(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"From: charge nurse\nTo: day shift\nSubject: handoff for {p['name']}, {p['unit']}\n\n"
        f"Morning vitals: {v['temperature_c']} C, pulse {v['pulse_bpm']}, BP {v['systolic_mmhg']}/{v['diastolic_mmhg']}, "
        f"respirations {v['respirations_per_min']}.\n"
        f"Nutrition: {e['meals_taken']} of {e['meals_scheduled']} meals, {c['intake']}.\n"
        f"Behavior: {c['behavior']}; {b['agitation_episodes']} agitation episodes.\n"
        f"Goal: {c['progress']}.\n"
        f"Meds: {t['medication_given']}, {t['doses_given']} of {t['doses_ordered']} doses given.\n"
        f"Discharge plan {c['discharge']}, target {d['target_date']}.\n"
    )


def tpl_h(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"SHIFT REPORT - {p['unit']}\nPatient: {p['name']}\n\n"
        f"The night was uneventful apart from {b['agitation_episodes']} agitation episodes; overall the patient was "
        f"{c['behavior']}. Breakfast and lunch were served, and {e['meals_taken']} of {e['meals_scheduled']} meals were "
        f"eaten ({c['intake']}).\n\n"
        f"Vital signs at 06:00: temperature {v['temperature_c']} C, pulse {v['pulse_bpm']}, blood pressure "
        f"{v['systolic_mmhg']}/{v['diastolic_mmhg']}, respirations {v['respirations_per_min']}.\n\n"
        f"The stated goal was {c['progress']}. {t['medication_given']} was administered "
        f"({t['doses_given']} of {t['doses_ordered']} doses).\n\n"
        f"Discharge planning remains {c['discharge']}; the target date is {d['target_date']}.\n"
    )


def tpl_i(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"OBSERVATION LOG - {p['unit']}\n"
        f"0615 {p['name']}: T {v['temperature_c']} C, P {v['pulse_bpm']}, BP {v['systolic_mmhg']}/{v['diastolic_mmhg']}, "
        f"R {v['respirations_per_min']}.\n"
        f"0700 breakfast tray - {e['meals_taken']} of {e['meals_scheduled']} meals eaten, {c['intake']}.\n"
        f"0800 {c['behavior']}; {b['agitation_episodes']} agitation episodes noted.\n"
        f"0900 goal review - {c['progress']}.\n"
        f"1000 {t['medication_given']} given, {t['doses_given']} of {t['doses_ordered']} doses.\n"
        f"1100 discharge plan {c['discharge']}; target {d['target_date']}.\n"
    )


def tpl_j(f, c):
    p, v, e, b, g, t, d = f["patient"], f["vitals"], f["eating"], f["behavior"], f["progress"], f["treatments"], f["discharge"]
    return (
        f"ASSIGNMENT SHEET - {p['unit']}\n"
        f"Assigned: {p['name']}. Report times and observations below.\n"
        f"- 06:00 vitals {v['temperature_c']} C, pulse {v['pulse_bpm']}, BP {v['systolic_mmhg']}/{v['diastolic_mmhg']}, "
        f"respirations {v['respirations_per_min']}\n"
        f"- meals {e['meals_taken']} of {e['meals_scheduled']} taken, {c['intake']}\n"
        f"- behavior {c['behavior']}, {b['agitation_episodes']} episodes\n"
        f"- goal {c['progress']}\n"
        f"- {t['medication_given']} {t['doses_given']} of {t['doses_ordered']} doses\n"
        f"- discharge {c['discharge']}, target {d['target_date']}\n"
    )


TEMPLATES = [tpl_a, tpl_b, tpl_c, tpl_d, tpl_e, tpl_f, tpl_g, tpl_h, tpl_i, tpl_j]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()

    rows = args.per_task
    sample_no = 874
    out = []
    for i in range(rows):
        base = hashlib.sha256(f"{args.seed}-{i}".encode()).digest()

        def r(salt, mod):
            return int.from_bytes(hashlib.sha256(base + salt.encode()).digest()[:4], "big") % mod

        first = FIRST[r("first", len(FIRST))]
        last = LAST[r("last", len(LAST))]
        unit = UNITS[r("unit", len(UNITS))]
        med = MEDS[r("med", len(MEDS))]
        temp = TEMPS[r("temp", len(TEMPS))]

        pulse = 60 + r("pulse", 40)
        sys_bp = 100 + r("sys", 40)
        dia_bp = 60 + r("dia", 30)
        resp = 12 + r("resp", 10)

        meals_sched = 3
        meals_taken = r("mt", meals_sched + 1)
        ag = r("ag", 4)

        doses_ord = 2 + r("do", 3)
        doses_giv = r("dg", doses_ord + 1)

        month = 1 + r("mon", 12)
        day = 1 + r("day", 28)
        target = f"2026-{month:02d}-{day:02d}"

        intake_vals = ["full", "partial", "refused"]
        behav_vals = ["calm", "restless", "agitated", "withdrawn"]
        goal_vals = ["met", "partially met", "not met"]
        disch_vals = ["not started", "in progress", "ready"]

        intake = intake_vals[(i + r("oi", 3)) % 3]
        behav = behav_vals[(i + r("ob", 4)) % 4]
        goal = goal_vals[(i + r("og", 3)) % 3]
        disch = disch_vals[(i + r("od", 3)) % 3]

        cues = {
            "intake": INTAKE_CUES[intake][r("ci", 3)],
            "behavior": BEHAV_CUES[behav][r("cb", 3)],
            "progress": GOAL_CUES[goal][r("cg", 3)],
            "discharge": DISCH_CUES[disch][r("cd", 3)],
        }

        facts = {
            "patient": {"name": f"{first} {last}", "unit": unit},
            "vitals": {
                "temperature_c": temp,
                "pulse_bpm": pulse,
                "systolic_mmhg": sys_bp,
                "diastolic_mmhg": dia_bp,
                "respirations_per_min": resp,
            },
            "eating": {
                "meals_taken": meals_taken,
                "meals_scheduled": meals_sched,
                "intake": intake,
            },
            "behavior": {
                "observation": behav,
                "agitation_episodes": ag,
            },
            "progress": {"goal_status": goal},
            "treatments": {
                "medication_given": med,
                "doses_given": doses_giv,
                "doses_ordered": doses_ord,
            },
            "discharge": {"plan_status": disch, "target_date": target},
        }

        text = TEMPLATES[i % len(TEMPLATES)](facts, cues)
        if i >= len(TEMPLATES):
            text += f"Copy {i // len(TEMPLATES) + 1} of the shift packet.\n"

        out.append({
            "id": f"v-{sample_no}-{i:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        })

    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
