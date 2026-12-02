import argparse
import hashlib
import json

APPLICANTS = [
    "Dana Whitfield", "Omar Reyes", "Priya Natarajan", "Lucas Brennan", "Mei Lin Zhou",
    "Gideon Okafor", "Harriet Vance", "Tomas Duarte", "Aisha Rahman", "Felix Hartmann",
]
PROGRAMS = [
    "Community Literacy Track", "Evening Language Course", "Digital Skills Workshop",
    "Youth Mentorship Program", "Adult Numeracy Series", "Workforce Readiness Cohort",
]
EMAIL_CUES = ["email", "e-mail"]
PHONE_CUES = ["phone", "call"]
MAIL_CUES = ["postal", "mail", "letter"]
YES_CUES = ["meets eligibility", "eligible", "qualifies"]
NO_CUES = ["does not meet", "not eligible", "fails eligibility"]
CONTACT_CUES = {"email": EMAIL_CUES, "phone": PHONE_CUES, "mail": MAIL_CUES}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def build(seed, n):
    applicant = APPLICANTS[h(seed, n, "a") % len(APPLICANTS)]
    program = PROGRAMS[h(seed, n, "p") % len(PROGRAMS)]
    seats = h(seed, n, "s") % 6
    eligible = "yes" if h(seed, n, "e") % 2 == 0 else "no"
    contact = ["email", "phone", "mail"][h(seed, n, "c") % 3]
    ccues = CONTACT_CUES[contact]
    ccue = ccues[h(seed, n, "cc") % len(ccues)]
    ecues = YES_CUES if eligible == "yes" else NO_CUES
    ecue = ecues[h(seed, n, "ec") % len(ecues)]
    style = h(seed, n, "st") % 3
    seat_txt = f"{seats} open seat" + ("s" if seats != 1 else "")
    if style == 0:
        text = (f"Enrollment request log. Applicant {applicant} applied to {program}. "
                f"Seats: {seat_txt} remaining at time of request. "
                f"Eligibility review: applicant {ecue} under program rules. "
                f"Preferred notice channel: {ccue}.")
    elif style == 1:
        text = (f"Row: {program} intake sheet | open seats {seats} | "
                f"applicant {applicant} | review result: {ecue} | notify by {ccue}")
    else:
        text = (f"Intake memo for {program}. We have {seat_txt} left. "
                f"{applicant} {ecue} for this program, and the family asked for {ccue} notification.")
    facts = {
        "applicant": applicant,
        "program": program,
        "seats_remaining": seats,
        "eligible": eligible,
        "contact_method": contact,
    }
    return {"id": f"d-s{seed}-t1025-{n:02d}", "sample_no": 1025, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
