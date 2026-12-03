import argparse
import hashlib
import json

TASK = {
    "sample_no": 699,
    "task_id": "19093",
}

STATUS_CUES = {
    "iep": {
        "current": ["IEP current", "review on schedule"],
        "overdue": ["IEP overdue", "review past due"],
        "missing": ["no IEP on file", "IEP missing"],
    },
    "consent": {
        "on_file": ["consent on file", "consent signed"],
        "missing": ["consent missing", "no consent"],
        "expired": ["consent expired", "consent lapsed"],
    },
    "service": {
        "complete": ["service log complete", "all sessions logged"],
        "incomplete": ["service log incomplete", "sessions missing"],
    },
}

NAMES = ["Mira Ostrowe", "Tobias Lind", "Ava Quintero", "Samir Okafor",
         "Lena Brandt", "Joon Park", "Priya Venkat", "Dylan Marsh"]
STREETS = ["Cedar Ave", "Harbor Rd", "Lark Lane", "Ridge Way"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def build(seed, n):
    name = pick(NAMES, seed, n, "name")
    sid = f"PS-{40000 + h(seed, n, 'sid') % 9000}"
    age = 3 + h(seed, n, "age") % 3
    interval = 365
    days = h(seed, n, "days") % 520
    if days <= interval:
        iep_status = "current"
    elif days <= interval + 60:
        iep_status = "overdue"
    else:
        iep_status = "overdue"
    if h(seed, n, "iepmiss") % 7 == 0:
        iep_status = "missing"
        days = 0
    consent_status = ["on_file", "missing", "expired"][h(seed, n, "cons") % 3]
    required = 24 + h(seed, n, "req") % 30
    logged = required - (h(seed, n, "miss") % 4)
    if logged < 0:
        logged = 0
    svc = "complete" if logged == required else "incomplete"
    fields_required = 12 + h(seed, n, "freq") % 6
    fields_present = fields_required - (h(seed, n, "fmiss") % 3)
    record_complete = (
        iep_status == "current" and consent_status == "on_file"
        and svc == "complete" and fields_present == fields_required
    )

    facts = {
        "student": {"student_name": name, "student_id": sid, "age_years": age},
        "iep": {"iep_status": iep_status, "days_since_iep_review": days,
                "review_interval_days": interval},
        "consent": {"consent_status": consent_status},
        "services": {"service_log_status": svc, "sessions_logged": logged,
                     "sessions_required": required},
        "record_fields": {"fields_present": fields_present,
                          "fields_required": fields_required},
    }

    iep_cue = pick(STATUS_CUES["iep"][iep_status], seed, n, "iepcue")
    cons_cue = pick(STATUS_CUES["consent"][consent_status], seed, n, "conscue")
    svc_cue = pick(STATUS_CUES["service"][svc], seed, n, "svccue")

    req_disp = f"{required:,}" if h(seed, n, "comma") % 2 == 0 else str(required)
    style = h(seed, n, "style") % 3
    addr = pick(STREETS, seed, n, "addr")
    if style == 0:
        text = (
            f"Student record extract. {name} (ID {sid}), age {age} years at record date. "
            f"Last IEP review was {days} days before the record date; the required review "
            f"interval is {interval} days; {iep_cue}. Parental {cons_cue}. "
            f"Service log: {svc_cue}, {logged} of {req_disp} required sessions logged. "
            f"Record fields: {fields_present} of {fields_required} required fields filled in."
        )
    elif style == 1:
        text = (
            f"Register row | {sid} | {name} | DOB-age {age} | mailing {addr}\n"
            f"IEP: {iep_cue}; days since review {days}; interval {interval} (YTD audit)\n"
            f"Consent: {cons_cue}\n"
            f"Services: {svc_cue}; logged {logged}/{req_disp} sessions required\n"
            f"Fields filled: {fields_present}/{fields_required}"
        )
    else:
        text = (
            f"Packet, part 1 of 2. Student {name}, district ID {sid}, aged {age}. "
            f"Part 2 follows.\n"
            f"Part 2: {cons_cue}. {iep_cue}, with {days} days since the last review against "
            f"a {interval}-day interval. Sessions: {logged} logged of {req_disp} required; "
            f"{svc_cue}. Required record fields completed: {fields_present} of {fields_required}."
        )

    answer = {
        "student_id": sid,
        "iep_status": iep_status,
        "consent_status": consent_status,
        "service_log_status": svc,
        "record_complete": record_complete,
    }
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = build(args.seed, n)
        out = {
            "id": f"d-s{args.seed}-t{TASK['sample_no']}-{n:02d}",
            "sample_no": TASK["sample_no"],
            "input": row["input"],
            "facts": row["facts"],
        }
        print(json.dumps(out))


if __name__ == "__main__":
    main()
