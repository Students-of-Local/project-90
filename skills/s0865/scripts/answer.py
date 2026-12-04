from __future__ import annotations


def answer(facts):
    rooms = [{"room": r["room"], "animal_count": int(r["animal_count"])} for r in facts["rooms"]]
    return {
        "report_title": "Animal Census Report",
        "facility": facts["facility"],
        "total_animals": int(facts["total_animals"]),
        "rooms": rooms,
    }
