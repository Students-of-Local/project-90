import argparse
import hashlib
import json
import datetime

ADJ = ["Riverside", "Harbor", "Northgate", "Maple Court", "Summit", "Lakeview", "Cedar Park", "Bluewater", "Ironbridge", "Eastfield", "Granite", "Willow Creek"]
NOUN = ["Depot Upgrade", "Data Migration", "Clinic Expansion", "Billing Platform Rollout", "Warehouse Retrofit", "Network Refresh", "Library Renovation", "Fleet Telematics Install", "Records Digitization", "Solar Canopy Build", "Call Center Move", "Pump Station Overhaul"]
MS = ["Design sign-off", "Site survey", "Permit approval", "Vendor selection", "Procurement complete", "Pilot launch", "User acceptance testing", "Data migration", "Training rollout", "Go-live", "Foundation pour", "Security review", "Budget approval", "Kickoff", "Final inspection", "Handover", "Requirements baseline", "Prototype demo", "Contract award", "Cutover rehearsal", "Equipment delivery", "Close-out report"]
FIRST = ["Mara", "Tobias", "Lena", "Dev", "Ines", "Caleb", "Noor", "Selma", "Jonas", "Aiko"]
LAST = ["Varga", "Holloway", "Okonkwo", "Lindqvist", "Brandt", "Castellan", "Mbeki", "Torres", "Hale", "Ivanov"]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def nxt(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(d[:12], 16) % m


def money(r, v):
    if r.nxt(2):
        return "${:,}".format(v)
    return "$" + str(v)


def build(seed, i):
    r = Rng(seed, i)
    proj = ADJ[r.nxt(len(ADJ))] + " " + NOUN[r.nxt(len(NOUN))]
    count = [1, 2, 3, 3, 4, 4, 5, 6][r.nxt(8)]
    pool = list(MS)
    names = []
    for _ in range(count):
        names.append(pool.pop(r.nxt(len(pool))))
    planned = datetime.date(2025, 1, 6) + datetime.timedelta(days=r.nxt(800))
    ms = []
    for nm in names:
        roll = r.nxt(100)
        if roll < 22:
            var = 0
        elif roll < 62:
            var = [1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60, 90][r.nxt(12)]
        else:
            var = -[1, 2, 3, 5, 7, 10, 14, 21][r.nxt(8)]
        actual = planned + datetime.timedelta(days=var)
        total = [0, 1, 2, 3, 4, 5, 6, 8][r.nxt(8)]
        if total and r.nxt(100) < 40:
            comp = total
        else:
            comp = r.nxt(total + 1)
        ms.append({"name": nm, "planned_date": planned.isoformat(), "actual_date": actual.isoformat(),
                   "deliverables_complete": comp, "deliverables_total": total})
        planned = planned + datetime.timedelta(days=7 + r.nxt(60))
    pm = FIRST[r.nxt(len(FIRST))] + " " + LAST[r.nxt(len(LAST))]
    budget = (r.nxt(400) + 20) * 1000 + r.nxt(10) * 100
    rep = datetime.date(2026, 1, 1) + datetime.timedelta(days=r.nxt(300))
    t = (i + seed * 2) % 5
    if t == 0:
        lines = [f"{proj} - Milestone Status Packet", f"Prepared by {pm} for the steering group. Approved budget {money(r, budget)}. Status date {rep.isoformat()}.", "",
                 "| Milestone | Planned | Actual | Deliverables done |"]
        for m in ms:
            lines.append(f"| {m['name']} | {m['planned_date']} | {m['actual_date']} | {m['deliverables_complete']} of {m['deliverables_total']} |")
        lines.append("")
        lines.append("Deliverables done is shown as complete of total for each milestone.")
    elif t == 1:
        lines = [f"Status packet for the {proj} project, written by {pm} on {rep.isoformat()}. The project budget is {money(r, budget)}."]
        for m in ms:
            lines.append(f"{m['name']} was planned for {m['planned_date']} and actually finished on {m['actual_date']}; {m['deliverables_complete']} of {m['deliverables_total']} deliverables are marked complete.")
        lines.append("Please review and confirm the milestone positions before the next gate review.")
    elif t == 2:
        lines = [f"MILESTONE REGISTER extract - project: {proj}", f"Owner: {pm}; as of {rep.isoformat()}"]
        for k, m in enumerate(ms):
            lines.append(f"M{k+1:02d} {m['name']}: baseline {m['planned_date']}, actual {m['actual_date']}, deliverables {m['deliverables_complete']} complete out of {m['deliverables_total']} total")
        lines.append(f"Budget at completion {money(r, budget)}.")
    elif t == 3:
        lines = [f"Hi team,", f"Below is this week's tracker export for {proj}. Budget unchanged at {money(r, budget)}. Questions to {pm}.", ""]
        for m in ms:
            lines.append(f"- {m['name']} | plan {m['planned_date']} | actual {m['actual_date']} | deliverables: {m['deliverables_complete']} complete, {m['deliverables_total']} total")
        lines.append("")
        lines.append("Thanks, PMO")
    else:
        lines = [f"{proj} | PMO tracker | owner {pm} | report date {rep.isoformat()}",
                 "Ref | Milestone | Baseline finish (BL) | Actual finish (AF) | Deliv. complete (DC) | Deliv. total (DT)"]
        for k, m in enumerate(ms):
            lines.append(f"M{k+1:02d} | {m['name']} | {m['planned_date']} | {m['actual_date']} | {m['deliverables_complete']} | {m['deliverables_total']}")
        lines.append(f"Contract value {money(r, budget)}.")
    text = "\n".join(lines)
    return text, {"project_name": proj, "milestones": ms}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        text, facts = build(a.seed, i)
        row = {"id": f"d-s{a.seed}-t218-{i:02d}", "sample_no": 218, "input": text, "facts": facts}
        print(json.dumps(row))


main()
