"""Answer key for s0819: maintain patient recall system."""
import calendar
import datetime

CONTACT = ("send_reminder", "call_patient", "final_notice")


def _add_months(d, n):
    idx = d.month - 1 + n
    y = d.year + idx // 12
    m = idx % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return datetime.date(y, m, day)


def answer(facts):
    report = datetime.date.fromisoformat(facts["report_date"])
    rows = []
    contact = 0
    for p in facts["patients"]:
        last = datetime.date.fromisoformat(p["last_visit"])
        due = _add_months(last, int(p["interval_months"]))
        status = p["status"]
        if status in ("opted_out", "transferred"):
            action = "remove_from_recall"
        elif status == "appointment_booked":
            action = "no_action"
        else:
            delta = (report - due).days
            if delta < -30:
                action = "not_yet_due"
            elif delta <= 0:
                action = "send_reminder"
            elif delta <= 90:
                action = "call_patient"
            else:
                action = "final_notice"
        if action in CONTACT:
            contact += 1
        rows.append({"chart_no": p["chart_no"], "next_due": due.isoformat(), "action": action})
    return {"patients": rows, "contact_count": contact}
