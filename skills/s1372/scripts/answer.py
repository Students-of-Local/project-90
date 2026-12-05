"""Answer key for s1372: determine plating setups from a production schedule."""
from __future__ import annotations

LINE = {"zinc": "line_1", "nickel": "line_2", "chrome": "line_2", "tin": "line_3"}
FACTOR = {"zinc": 2, "nickel": 3, "chrome": 4, "tin": 2}
PRETREAT = {
    "steel": "acid_pickle",
    "brass": "alkaline_clean",
    "aluminum": "zincate",
    "plastic_abs": "etch_catalyze",
}
BARREL_MAX_MM = 40
BARREL_CAP = 500
RACK_CAP = 50


def answer(facts):
    jobs = []
    prev_line = None
    for job in facts["jobs"]:
        line = LINE[job["finish"]]
        if job["material"] != "plastic_abs" and job["length_mm"] <= BARREL_MAX_MM:
            rack, cap = "barrel", BARREL_CAP
        else:
            rack, cap = "rack", RACK_CAP
        loads = -(-int(job["qty"]) // cap)
        if loads < 1:
            loads = 1
        if prev_line is None:
            change = "initial_setup"
        elif prev_line == line:
            change = "same_line"
        else:
            change = "line_change"
        prev_line = line
        jobs.append({
            "job_no": job["job_no"],
            "line": line,
            "pretreatment": PRETREAT[job["material"]],
            "rack_type": rack,
            "loads": loads,
            "minutes_per_load": int(job["thickness_um"]) * FACTOR[job["finish"]],
            "setup_change": change,
        })
    return {"schedule_no": facts["schedule_no"], "jobs": jobs}
