import argparse
import hashlib
import json
import sys

FAMILY = "s0800"
TASK = {
    "sample_no": 800,
    "statement": "Submit reports to physicians summarizing test results.",
}

TEST_TYPES = [
    ("EEG", ["EEG", "electroencephalogram"]),
    ("EMG/NCS", ["EMG", "NCS", "nerve conduction"]),
    ("EP", ["evoked potential", "VEP", "SSEP", "BAEP"]),
    ("polysomnography", ["PSG", "polysomnography", "sleep study"]),
]

NORMAL_TEXTS = [
    "Background within normal limits; no epileptiform discharges.",
    "Sleep architecture within normal limits; no significant apnea events.",
    "Latencies and amplitudes symmetric and within reference.",
    "Conduction velocities preserved; no focal slowing.",
]
ABNORMAL_TEXTS = [
    "Reduced left median sensory amplitude; findings consistent with carpal tunnel.",
    "Focal slowing over the right temporal region.",
    "Prolonged P100 latency bilaterally.",
    "Frequent obstructive events with desaturation.",
]


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def make_row(seed, n):
    pid = f"PT-{10000 + h(seed, n, 'pid') % 89999}"
    tt_name, cues = TEST_TYPES[h(seed, n, 'tt') % len(TEST_TYPES)]
    total = 6 + h(seed, n, 'tot') % 20
    abnormal = h(seed, n, 'ab') % (total // 2 + 1)
    if abnormal == 0:
        text = NORMAL_TEXTS[h(seed, n, 'txt') % len(NORMAL_TEXTS)]
    else:
        text = ABNORMAL_TEXTS[h(seed, n, 'txt') % len(ABNORMAL_TEXTS)]
    cue = cues[h(seed, n, 'cue') % len(cues)]
    total_s = f"{total:,}" if total >= 1000 else str(total)
    layout = h(seed, n, 'lay') % 3
    if layout == 0:
        doc = (f"Lab register row: patient {pid} | modality {cue} | measured values {total_s} "
               f"| flagged outside range {abnormal} | tech note: {text}")
    elif layout == 1:
        doc = (f"Patient {pid} underwent a {cue} study. Of {total_s} measured values, "
               f"{abnormal} fell outside reference range. Technologist observation: {text}")
    else:
        doc = (f"Packet cover: study for {pid}.\nModality: {cue}.\nValues recorded: {total_s}.\n"
               f"Outside range: {abnormal}.\nNote: {text}")
    facts = {
        "patient_id": pid,
        "test_type": tt_name,
        "abnormal_count": abnormal,
        "total_measures": total,
        "report_text": text,
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": TASK["sample_no"],
        "input": doc,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = make_row(a.seed, n)
        key = row["input"].lower()
        if key in seen:
            continue
        seen.add(key)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
