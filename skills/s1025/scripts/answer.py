def answer(facts):
    applicant = facts["applicant"]
    program = facts["program"]
    if facts["eligible"] == "no":
        status = "rejected"
        notice = "Not eligible for this program."
    elif facts["seats_remaining"] > 0:
        status = "accepted"
        notice = "Enrollment confirmed."
    else:
        status = "waitlisted"
        notice = "Added to waitlist."
    return {
        "applicant": applicant,
        "program": program,
        "status": status,
        "notify_via": facts["contact_method"],
        "notice": notice,
    }
