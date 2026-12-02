import argparse
import hashlib
import json
import sys

FAMILY = "s1485"
SAMPLE_NO = 1485

CARRIERS = [
    "Harbor Supply Co", "Northfield Freight LLC", "Ridgeway Rail Services",
    "Coastal Haul Inc", "Prairie Line Transport", "Summit Bus Lines",
    "Cedar Point Logistics", "Ironwood Carriers", "Bluewater Shipping", "Meadow Express",
]
PROGRAMS = [
    "Driver Qualification and Training Manual",
    "Operating Rules and Employee Qualification Guide",
    "Training and Testing Program Handbook",
    "Crew Qualification Procedures",
]
STANDARDS = [
    "Sample Carrier Safety Standard 391",
    "Operating Rules Regulation 217",
    "Employee Qualification Standard 242",
]
REQ_TOPICS = [
    "Verify driving record annually",
    "Conduct road test with pass criteria",
    "Document hours of service training",
    "Test knowledge of operating rules",
    "Retain qualification records for three years",
    "Provide refresher training every twelve months",
    "Confirm medical fitness before assignment",
    "Brief employees on signal and speed rules",
]
STATUS_CUES = {
    "addressed": ["fully addressed", "meets requirement", "complies", "included"],
    "partially_addressed": ["partially addressed", "partly covered", "incomplete"],
    "not_addressed": ["not addressed", "missing", "absent", "not included"],
}
PROGRAM_TEXTS = {
    "addressed": ["Annual record check is performed each year", "Road test with written pass criteria",
                  "Hours of service training logged each quarter", "Rules test given at hire and yearly"],
    "partially_addressed": ["Road test referenced but no pass criteria", "Refresher mentioned without schedule"],
    "not_addressed": ["none"],
}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def build(seed, n):
    key = f"{seed}-{n}"
    carrier = pick(CARRIERS, key + "c")
    program = pick(PROGRAMS, key + "p")
    standard = pick(STANDARDS, key + "s")
    count = 3 + h(key + "k") % 4
    reqs = []
    for i in range(count):
        k = f"{key}-r{i}"
        status = ["addressed", "partially_addressed", "not_addressed"][h(k + "st") % 3]
        reqs.append({
            "requirement_id": f"R{i + 1}",
            "requirement_text": REQ_TOPICS[h(k + "t") % len(REQ_TOPICS)],
            "program_status": status,
            "program_text": PROGRAM_TEXTS[status][h(k + "x") % len(PROGRAM_TEXTS[status])],
        })
    # Build a realistic excerpt document.
    lines = [f"{carrier} - {program}", f"Checked against: {standard}", "Requirement review table:"]
    for r in reqs:
        cue = STATUS_CUES[r["program_status"]][h(key + r["requirement_id"] + "cue") % len(STATUS_CUES[r["program_status"]])]
        lines.append(f"{r['requirement_id']}. {r['requirement_text']} -> {cue}. Program wording: {r['program_text']}")
    text = "\n".join(lines)
    facts = {
        "carrier_name": carrier,
        "program_name": program,
        "standard_name": standard,
        "requirements": reqs,
    }
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
