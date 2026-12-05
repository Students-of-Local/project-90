import argparse
import hashlib
import json
import sys

TASK_STMT = "Review physicians' orders to confirm prescribed exams."
SAMPLE_NO = 854

REGIONS = ["brain", "cervical_spine", "lumbar_spine", "knee", "shoulder", "abdomen"]
CONTRASTS = ["no_contrast", "with_contrast", "both"]
LATERALS = ["left", "right", "bilateral", "not_stated", "not_applicable"]

REGION_CUES = {
    "brain": ["MRI brain", "MRI head"],
    "cervical_spine": ["cervical spine", "C-spine"],
    "lumbar_spine": ["lumbar spine", "L-spine"],
    "knee": ["knee"],
    "shoulder": ["shoulder"],
    "abdomen": ["abdomen"],
}
CONTRAST_CUES = {
    "no_contrast": ["without contrast", "w/o contrast", "non-contrast"],
    "with_contrast": ["with contrast", "with IV contrast", "w/ contrast"],
    "both": ["without and with contrast", "w/o and w/ contrast", "pre and post contrast"],
}
LATERAL_CUES = {
    "left": ["left", "LT"],
    "right": ["right", "RT"],
    "bilateral": ["bilateral", "both sides"],
    "not_stated": ["side not stated", "laterality blank"],
    "not_applicable": ["N/A", "midline"],
}


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def add_days(date_str, days):
    import datetime
    y, m, d = map(int, date_str.split("-"))
    dt = datetime.date(y, m, d) + datetime.timedelta(days=days)
    return dt.isoformat()


def build_row(seed, n):
    region = pick(REGIONS, seed, n, "oreg")
    sched_region = region if h(seed, n, "match_r") % 5 else pick(REGIONS, seed, n, "sreg")
    contrast = pick(CONTRASTS, seed, n, "ocon")
    sched_contrast = contrast if h(seed, n, "match_c") % 4 else pick(CONTRASTS, seed, n, "scon")
    if region in ("knee", "shoulder"):
        olat = pick(["left", "right", "bilateral", "not_stated"], seed, n, "olat")
    else:
        olat = "not_applicable"
    slat = olat if h(seed, n, "match_l") % 4 else pick(LATERALS, seed, n, "slat")
    if region not in ("knee", "shoulder"):
        slat = "not_applicable"
    signed = "yes" if h(seed, n, "sig") % 4 else "no"
    indic = "yes" if h(seed, n, "ind") % 4 else "no"
    egfr = 20 + (h(seed, n, "egfr") % 90)
    order_date = f"2025-{1 + h(seed, n, 'mo') % 12:02d}-{1 + h(seed, n, 'dy') % 28:02d}"
    gap = (h(seed, n, "gap") % 120) - 10
    exam_date = add_days(order_date, gap)
    order_number = f"ORD-{10000 + h(seed, n, 'num') % 89999}"
    facts = {
        "order_number": order_number,
        "order_date": order_date,
        "exam_date": exam_date,
        "signature": signed,
        "indication": indic,
        "ordered_region": region,
        "ordered_contrast": contrast,
        "ordered_laterality": olat,
        "scheduled_region": sched_region,
        "scheduled_contrast": sched_contrast,
        "scheduled_laterality": slat,
        "egfr": egfr,
    }
    return facts


def region_phrase(seed, n, r):
    return pick(REGION_CUES[r], seed, n, "rc" + r)


def contrast_phrase(seed, n, c):
    return pick(CONTRAST_CUES[c], seed, n, "cc" + c)


def lateral_phrase(seed, n, l):
    return pick(LATERAL_CUES[l], seed, n, "lc" + l)


def render(seed, n, f):
    style = h(seed, n, "style") % 3
    ordno = f["order_number"]
    egfr_txt = str(f["egfr"])
    sig_txt = pick(CUES_SIG[f["signature"]], seed, n, "sig_txt")
    ind_txt = pick(CUES_IND[f["indication"]], seed, n, "ind_txt")
    oreg = region_phrase(seed, n, f["ordered_region"])
    ocon = contrast_phrase(seed, n, f["ordered_contrast"])
    olat = lateral_phrase(seed, n, f["ordered_laterality"])
    sreg = region_phrase(seed, n, f["scheduled_region"])
    scon = contrast_phrase(seed, n, f["scheduled_contrast"])
    slat = lateral_phrase(seed, n, f["scheduled_laterality"])
    if style == 0:
        return (
            f"REQUISITION {ordno}\n"
            f"Order date: {f['order_date']}\n"
            f"Order: {oreg}, {ocon}, side {olat}\n"
            f"Signature: {sig_txt}\n"
            f"{ind_txt}\n"
            f"Lab line: eGFR {egfr_txt} mL/min/1.73m2\n"
            f"RIS schedule: exam {f['exam_date']}, {sreg}, {scon}, side {slat}"
        )
    if style == 1:
        return (
            f"Requisition {ordno} was written on {f['order_date']} for {oreg} {ocon}, "
            f"side {olat}. {sig_txt.capitalize()} and {ind_txt}. The lab reports eGFR {egfr_txt}. "
            f"The RIS entry books {sreg} {scon}, side {slat}, on {f['exam_date']}."
        )
    return (
        f"Packet items:\n- Order {ordno} dated {f['order_date']}: {oreg}, {ocon}, laterality {olat}; {sig_txt}; {ind_txt}.\n"
        f"- Lab: eGFR = {egfr_txt}\n"
        f"- Schedule: {f['exam_date']} | {sreg} | {scon} | {slat}"
    )


CUES_SIG = {
    "yes": ["Electronically signed by Dr. Hale", "e-signed"],
    "no": ["NOT SIGNED", "signature missing", "unsigned"],
}
CUES_IND = {
    "yes": ["Clinical indication: given", "reason for exam stated"],
    "no": ["Clinical indication: not provided", "reason for exam left blank"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    seen = set()
    out = []
    for n in range(args.per_task):
        facts = build_row(seed, n)
        text = render(seed, n, facts)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        rid = f"d-s{seed}-t{SAMPLE_NO}-{n:02d}"
        out.append({"id": rid, "sample_no": SAMPLE_NO, "input": text, "facts": facts})
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
