import argparse
import hashlib
import json
import sys

TASK = {"sample_no": 579, "task_id": "254"}

STATUS_CUES = {
    "income_at_or_below_limit": ["at or below the limit", "within the income limit", "under the threshold"],
    "income_above_limit": ["above the limit", "exceeds the income limit", "over the threshold"],
}

FAMILY_NAMES = ["Okafor", "Lindqvist", "Ramirez", "Haddad", "Nakamura", "Brennan", "Petrov", "Mensah", "Duarte", "Kowalski"]
PLACES = ["Riverside County", "Oak Hollow District", "Lakeview Parish", "Cedar Falls Township", "Harbor Ridge Office"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build(seed, n):
    r = h(seed, n)
    status_keys = list(STATUS_CUES.keys())
    status = status_keys[(r + n) % 2]
    household = 1 + (h(seed, n, "hh") % 7)
    limit = 1200 + household * 380 + (h(seed, n, "lim") % 150)
    if status == "income_at_or_below_limit":
        income = limit - (h(seed, n, "inc") % 400) - 1
    else:
        income = limit + 1 + (h(seed, n, "inc") % 900)
    if income < 0:
        income = 100
    name = FAMILY_NAMES[h(seed, n, "nm") % len(FAMILY_NAMES)]
    place = PLACES[h(seed, n, "pl") % len(PLACES)]
    cue_list = STATUS_CUES[status]
    cue = cue_list[h(seed, n, "cue") % len(cue_list)]
    style = h(seed, n, "style") % 3
    inc_txt = f"${income:,}"
    lim_txt = f"${limit:,}"
    if style == 0:
        text = (f"Intake record for the {name} household, {place}. Household size: {household} people. "
                f"Total monthly gross household income: {inc_txt}. Program income limit for this household size: {lim_txt}. "
                f"Income is {cue}. Please determine eligibility for financial assistance.")
    elif style == 1:
        text = (f"CASE FILE / {place}\nClient surname: {name}\nHH members: {household}\n"
                f"Gross monthly income (all earners): {inc_txt}\nMonthly limit for HH size {household}: {lim_txt}\n"
                f"Note: household income is {cue}. Assess eligibility.")
    else:
        text = (f"Referral from {place}: client {name} reports {household} persons in the home. "
                f"Monthly gross earnings total {inc_txt}. The applicable limit is {lim_txt}, and the income is {cue}. "
                f"Determine whether the client qualifies.")
    facts = {
        "household_size": household,
        "monthly_gross_income": income,
        "income_limit": limit,
    }
    row_id = f"d-s{seed}-t{TASK['sample_no']}-{n:02d}"
    return {"id": row_id, "sample_no": TASK["sample_no"], "input": text, "facts": facts}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-task", type=int, required=True)
    a = p.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
