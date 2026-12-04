def answer(facts):
    ts = facts["last_run"].strip()
    date_part, time_part = ts.split(" ")
    hh, mm = time_part.split(":")[:2]
    return {
        "source": facts["source"],
        "destination": facts["destination"],
        "status": facts["status"],
        "last_run": date_part + "T" + hh + ":" + mm + ":00Z",
    }
