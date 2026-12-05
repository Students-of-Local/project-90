"""Answer key for s0880: build an inmate record from booking facts."""
import re

RANK = {"infraction": 1, "misdemeanor": 2, "felony": 3}


def _iso(text):
    s = str(text).strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    if m:
        mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return "%04d-%02d-%02d" % (y, mo, d)
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        return "%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return s


def answer(facts):
    charges = []
    active = []
    for c in facts["charges"]:
        charges.append({
            "statute": c["statute"],
            "description": c["description"],
            "level": c["level"],
            "status": c["status"],
        })
        if c["status"] != "dismissed":
            active.append(c["level"])
    top = "none"
    if active:
        top = max(active, key=lambda lv: RANK[lv])
    return {
        "inmate_name": facts["inmate_name"],
        "inmate_id": facts["inmate_id"],
        "birth_date": _iso(facts["birth_date"]),
        "booking_date": _iso(facts["booking_date"]),
        "charges": charges,
        "active_charge_count": len(active),
        "most_serious_active_level": top,
    }
