import argparse
import hashlib
import json
import sys

TASK_STATEMENT = "Record and maintain patient information, such as vital signs, eating habits, behavior, progress notes, treatments, or discharge plans."

NAMES = ["Harbor Ellis", "Marisol Quint", "Tobin Ashgrove", "Veda Kallisto", "Pell Orrin", "Sunniva Dorp", "Bram Lidell", "Oriel Tancred"]
UNITS = ["Cedar Ward B", "Birch Unit 3", "Alder Wing C", "Juniper Ward A", "Maple Annex", "Willow Unit 2"]
MEDS = ["Lorazine", "Risperdone", "Sertralex", "Quetiapex", "Lithamide", "Haloperin"]
INTAKE = [("full", ["ate all", "finished tray", "full meal"]), ("partial", ["ate some", "partial", "picked at"]), ("refused", ["refused meal", "declined", "would not eat"])]
BEHAV = [("calm", ["calm", "cooperative", "settled"]), ("restless", ["restless", "pacing", "fidgety"]), ("agitated", ["agitated", "yelling", "aggressive"]), ("withdrawn", ["withdrawn", "isolated", "did not interact"])]
GOAL = [("met", ["goal met", "achieved", "met goal"]), ("partially met", ["partly met", "partial progress", "partially met"]), ("not met", ["goal not met", "no progress", "did not meet"])]
DISCH = [("not started", ["not started", "pending", "no plan"]), ("in progress", ["in progress", "being drafted", "underway"]), ("ready", ["ready", "finalized", "approved"])]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, seq):
    return seq[h(seed, n, k) % len(seq)]


def fmt_int(v, comma):
    return f"{v:,}" if comma and v >= 1000 else str(v)


def build(seed, n):
    name = pick(seed, n, 1, NAMES)
    unit = pick(seed, n, 2, UNITS)
    med = pick(seed, n, 3, MEDS)
    temp = round(35.8 + (h(seed, n, 4) % 26) / 10.0, 1)
    pulse = 58 + h(seed, n, 5) % 60
    sys_bp = 100 + h(seed, n, 6) % 50
    dia_bp = 60 + h(seed, n, 7) % 25
    resp = 12 + h(seed, n, 8) % 12
    sched = 2 + h(seed, n, 9) % 2 + 1
    taken = h(seed, n, 10) % (sched + 1)
    intake = pick(seed, n, 11, INTAKE)
    behav = pick(seed, n, 12, BEHAV)
    agit = h(seed, n, 13) % 4
    goal = pick(seed, n, 14, GOAL)
    ordered = 1 + h(seed, n, 15) % 3
    given = h(seed, n, 16) % (ordered + 1)
    disch = pick(seed, n, 17, DISCH)
    month = 1 + h(seed, n, 18) % 12
    day = 1 + h(seed, n, 19) % 28
    date = f"2026-{month:02d}-{day:02d}"
    comma = h(seed, n, 20) % 2 == 0
    style = n % 3
    intake_cue = pick(seed, n, 21, intake[1])
    behav_cue = pick(seed, n, 22, behav[1])
    goal_cue = pick(seed, n, 23, goal[1])
    disch_cue = pick(seed, n, 24, disch[1])

    if style == 0:
        text = (f"{name} on {unit}. Shift log: temp {temp} C, pulse {pulse} bpm, "
                f"BP {sys_bp}/{dia_bp} mmHg, resp {resp}/min. Meals: {taken} of {sched} taken, "
                f"{intake_cue}. Behavior {behav_cue}, agitation episodes {agit}. "
                f"Treatment goal {goal_cue}. Medication {med}: {given} of {ordered} doses given. "
                f"Discharge plan {disch_cue}, target discharge {date}.")
    elif style == 1:
        text = (f"Patient record | Unit: {unit} | Name: {name}\n"
                f"Vitals: T {temp} C; P {fmt_int(pulse, comma)}; BP {sys_bp}/{dia_bp}; RR {resp}\n"
                f"Intake: {taken}/{sched} meals, {intake_cue}\n"
                f"Behavior: {behav_cue}; agitation episodes {agit}\n"
                f"Progress: {goal_cue}\n"
                f"Meds: {med} given {given} of {ordered} ordered\n"
                f"Discharge: {disch_cue}; target {date}")
    else:
        text = (f"Shift note packet.\n"
                f"Note 1 (nursing): {name}, {unit}. Temperature {temp} degrees C, pulse {fmt_int(pulse, comma)} beats per minute, "
                f"blood pressure {sys_bp} over {dia_bp}, respirations {resp} per minute.\n"
                f"Note 2 (dietary): {taken} of {sched} meals eaten, {intake_cue}.\n"
                f"Note 3 (behavior): {behav_cue}, {agit} agitation episodes logged.\n"
                f"Note 4 (pharmacy): {med}, {given} doses given of {ordered} ordered. Progress: {goal_cue}.\n"
                f"Note 5 (discharge): plan {disch_cue}, target date {date}.")

    facts = {
        "patient": {"name": name, "unit": unit},
        "vitals": {"temperature_c": temp, "pulse_bpm": pulse, "systolic_mmhg": sys_bp,
                   "diastolic_mmhg": dia_bp, "respirations_per_min": resp},
        "eating": {"meals_taken": taken, "meals_scheduled": sched, "intake": intake[0]},
        "behavior": {"observation": behav[0], "agitation_episodes": agit},
        "progress": {"goal_status": goal[0]},
        "treatments": {"medication_given": med, "doses_given": given, "doses_ordered": ordered},
        "discharge": {"plan_status": disch[0], "target_date": date},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t874-{n:02d}",
            "sample_no": 874,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
