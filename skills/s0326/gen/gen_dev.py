import argparse
import hashlib
import json

STUDIES = [
    "Harbor Trial HX-14", "Lakeside Study LS-22", "Cedar Protocol CP-07",
    "Summit Trial ST-31", "Riverbend Study RB-09", "Northgate Protocol NG-45",
    "Meadow Trial MT-18", "Ironwood Study IW-03", "Bluestone Protocol BS-60",
    "Crescent Trial CR-12",
]
STATUS_CUES = {
    "compliant": ["quality review passed", "review: pass"],
    "non_compliant": ["quality review failed", "review: fail"],
}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def fmt_int(n, style):
    return f"{n:,}" if style else str(n)


def build(seed, n):
    key = f"{seed}-{n}"
    study = pick(STUDIES, key + "s")
    total = 20 + h(key + "t") % 60
    completed = h(key + "c") % (total + 1)
    on_time = h(key + "o") % (completed + 1)
    target = pick([80.0, 85.0, 90.0, 75.0, 95.0], key + "p")
    qmax = 5 + h(key + "m") % 15
    qopen = h(key + "q") % (qmax + 6)
    qstatus = pick(["compliant", "non_compliant"], key + "v")
    cue = pick(STATUS_CUES[qstatus], key + "w")
    comma = h(key + "x") % 2 == 0
    lead = h(key + "y") % 2 == 0
    tgt_str = f"{target:.1f}%" if h(key + "z") % 2 else f"{target:.1f} percent"

    lines = [
        f"Report header: {study}",
        f"Work items listed: {fmt_int(total, comma)}",
        f"Items with status completed: {fmt_int(completed, comma)}",
        f"Completed on or before due date: {fmt_int(on_time, comma)}",
        f"SOP on-time completion target: {tgt_str}",
        f"Data queries still open: {fmt_int(qopen, comma)}",
        f"SOP maximum open queries allowed: {fmt_int(qmax, comma)}",
        f"Quality line: {cue}",
    ]
    if lead:
        body = "\n".join(lines)
        text = f"{study} monitoring extract.\n" + body
    else:
        text = ("Monitoring extract covering the period. " + "; ".join(lines[1:])
                + f". Header: {study}.")
    facts = {
        "study": study,
        "items_total": total,
        "items_completed": completed,
        "items_on_time": on_time,
        "on_time_target_pct": target,
        "queries_open": qopen,
        "queries_target_max": qmax,
        "quality_status": qstatus,
    }
    return {
        "id": f"d-s{seed}-t326-{n:02d}",
        "sample_no": 326,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n), ensure_ascii=False))


if __name__ == "__main__":
    main()
