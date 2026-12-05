import argparse
import hashlib
import json
import sys


TYPES = (
    ("EEG", ("EEG", "electroencephalogram")),
    ("EMG/NCS", ("EMG", "NCS", "nerve conduction")),
    ("EP", ("evoked potential", "VEP", "SSEP", "BAEP")),
    ("polysomnography", ("PSG", "polysomnography", "sleep study")),
)

NORMAL = {
    "EEG": (
        "Posterior rhythm well formed and reactive; no seizures were captured.",
        "Awake background organized for age; no spike or sharp wave seen.",
        "Symmetric photic driving; the tracing stays within laboratory limits.",
    ),
    "EMG/NCS": (
        "Motor and sensory responses preserved in the limbs that were tested.",
        "No focal conduction block and no active denervation on the sampled muscles.",
        "Comparison nerves match the symptomatic side; the screen is unremarkable.",
    ),
    "EP": (
        "Replicated waveforms are symmetric and the peak times sit inside laboratory limits.",
        "Peripheral and cortical responses were both obtained and look well formed.",
        "Side to side differences are negligible on the replicated averages.",
    ),
    "polysomnography": (
        "Sleep architecture was stable, arousals were few, and respiratory events stayed rare.",
        "Breathing stayed regular across positions, with no sustained oxygen dip.",
        "Limb movements were occasional only, and sleep continuity was acceptable.",
    ),
}

ABNORMAL = {
    "EEG": (
        "Intermittent slowing over the left temporal chain; no electrographic seizure.",
        "Diffuse background slowing; photic stimulation still produced a driving response.",
        "Excess fast activity throughout; a few sharp transients over the right frontal area.",
    ),
    "EMG/NCS": (
        "Right ulnar motor response slowed across the elbow segment.",
        "Sural sensory responses low on both sides; motor units recruit normally.",
        "Median sensory peak delayed at the wrist, with a preserved ulnar comparison.",
    ),
    "EP": (
        "Replicated responses were delayed relative to the laboratory norm.",
        "Peak timing on the tested pathway fell outside laboratory limits.",
        "A side to side difference remained after the averages were replicated.",
    ),
    "polysomnography": (
        "Obstructive events clustered while the patient lay supine.",
        "Sleep was fragmented by frequent arousals, and limb movements recurred.",
        "Long stretches of wake followed sleep onset, and sleep efficiency was poor.",
    ),
}

COLOR = {
    "EEG": "Eyes closed during the resting portion. Hyperventilation and photic stimulation were performed.",
    "EMG/NCS": "Limb temperature was checked before stimulation and called adequate.",
    "EP": "Impedances were acceptable and the replicated averages were stored with the tracing.",
    "polysomnography": "Lights out and lights on were marked, and the patient slept in more than one position.",
}

PHYSICIANS = (
    "Dr. Mara Ellison",
    "Dr. Owen Platt",
    "Dr. Helen Cho",
    "Dr. Samuel Ibarra",
    "Dr. Ruth Keller",
    "Dr. Patrick Ngo",
    "Dr. Adewale Mensah",
    "Dr. Nora Feldman",
    "Dr. Victor Lang",
    "Dr. Claire Brooks",
    "Dr. Edith Harlow",
    "Dr. Simon Park",
)

SITES = (
    "Northvale Community Hospital",
    "Red Cedar Medical Center",
    "Harborline Clinic",
    "Westford Medical Center",
    "Linden Neurologic Lab",
    "Birch Street Hospital",
    "Copper Ridge Medical",
    "Lakeview Outpatient Pavilion",
    "Millhouse General",
    "Sable Point Hospital",
)

TECHS = (
    "A. Cole",
    "R. Singh",
    "M. Ortega",
    "P. Nguyen",
    "J. Adler",
    "S. Brooks",
    "L. Rahman",
    "K. Doyle",
    "T. Ibrahim",
    "N. Carter",
)

SHIFTS = ("night", "day", "evening")

SERVICES = {
    "EEG": ("attending neurology", "epilepsy clinic", "clinical neurophysiology"),
    "EMG/NCS": ("physical medicine", "neuromuscular clinic", "consulting neurology"),
    "EP": ("clinical neurophysiology", "outpatient neurology", "consulting neurology"),
    "polysomnography": ("sleep medicine", "pulmonary service", "attending sleep clinic"),
}

TEMPLATES = (
"""{site}
Department of Clinical Neurophysiology
MEMORANDUM

To: {physician}, {service}
From: {tech}, neurodiagnostic technologist
Shift: {shift}
Subject: submit the study summary for chart {pid}

{color}

Procedure named on the requisition: {cue}

Acquisition worksheet
Samples entered on the acquisition worksheet: {total}
Samples the scorer flagged outside the published reference band: {abnormal}

Observation line the physician report must carry verbatim:
{text}

Submit the finished report to {physician} and file the copy on the chart.
""",
"""{site}
Morning readout packet

Verbatim technologist line for the physician summary:
{text}

This packet is submitted to {physician} ({service}) at the {shift} readout.
Scorer: {tech}
Chart: {pid}
Procedure on the order: {cue}

{color}

Scoring grid, bottom line
Kept in the scored set: {total}
Marked beyond the laboratory reference interval: {abnormal}
""",
"""OUTBOUND FAX, physician copy
Facility: {site}
Attention: {physician}
Department: {service}
Sending technologist: {tech}
Shift noted on the cover: {shift}

Patient sticker: {pid}
Exam printed by scheduling: {cue}

{color}

Cover note: submit this technologist summary of the test results for physician interpretation.

Tally carried onto the report
Recorded samples retained for interpretation: {total}
Recorded samples marked outside reference limits: {abnormal}

Impression line, unchanged:
{text}
""",
"""ELECTRONIC SIGNATURE QUEUE
Destination physician: {physician}
Service: {service}
Facility: {site}
Entering technologist: {tech}
Queue shift: {shift}

Release item: neurodiagnostic report submission
Patient: {pid}
Study ordered as: {cue}

{color}

Result block the summary must reflect
Retained on the final worksheet: {total}
Marked outside the reference range: {abnormal}

Free-text line:
{text}

Release the queue item to the physician once the summary matches this block.
""",
"""{site}
Health information management
Chart deficiency, physician report still to submit

Attending named on the deficiency: {physician}, {service}
Technologist who completed the study: {tech}
Shift of acquisition: {shift}

{color}

The jacket is chart {pid}. The procedure line reads {cue}.
The impression already approved by the technologist, verbatim, is:
{text}

Worksheet footer, samples retained: {total}
Worksheet footer, samples outside the reference band: {abnormal}

Submit the physician report to clear the deficiency. Do not paraphrase the impression.
""",
"""{site}
Neurodiagnostics study cover

Technologist: {tech}
Shift: {shift}
Chart number: {pid}
Requisition procedure: {cue}

{color}

Narrative quoted for the report:
{text}

Footer box for samples retained: {total}
Footer box for samples outside reference limits: {abnormal}

Route and submit the report to {physician} in {service}.
""",
"""{site}
Night log for a report that will be submitted to the physician

{tech} closed the recording on the {shift} shift and addressed the summary to {physician} in {service}.
{color}
The order names the procedure {cue}. The jacket sticker is {pid}.
The acquisition worksheet lists {total} samples retained for interpretation.
The scorer flagged {abnormal} samples outside the published reference band.
The line they want carried verbatim into the physician summary reads:
{text}
""",
"""{site} scoring sheet
Prepared for submission to {physician}
Service: {service}
Technologist initials on the sheet: {tech}
Shift: {shift}

Identification
Chart {pid}
Procedure {cue}

{color}

Columns added by the scorer, already written in ink
Retained column from the scoring grid: {total}
Outside-reference column from the scoring grid: {abnormal}

Comment field copied verbatim:
{text}
""",
"""{site}
Transcription of the technologist worksheet, for the physician report

Dictated by: {tech}
Shift: {shift}
Send the typed report to: {physician}, {service}

{color}

Patient mentioned in the dictation: {pid}
Procedure word they used: {cue}

Clerk transcribed the retained-sample figure as {total} from the inked worksheet.
Clerk transcribed the outside-reference figure as {abnormal} from the same worksheet.

Verbatim sentence at the end of the dictation:
{text}

Submit the typed report to the physician without editing that sentence.
""",
"""Physician submission slip
To: {physician}
Service: {service}
Facility: {site}
From: {tech}
Shift: {shift}

Impression, already final, do not edit:
{text}

{color}

After artifact rejection the kept-sample figure stands at {total}.
After the same review the outside-reference figure stands at {abnormal}.

Chart on the slip: {pid}
Procedure written on the slip: {cue}

Hand this slip to the physician with the tracing.
""",
)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def num(self, mod):
        seed, n = self.seed, self.n
        self.n = n + 1
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        return int.from_bytes(digest[:8], "big") % mod


def shuffle(draw, items):
    pool = list(items)
    ordered = []
    while pool:
        ordered.append(pool.pop(draw.num(len(pool))))
    return ordered


def fill(template, fields):
    parts = []
    i = 0
    while i < len(template):
        if template[i] == "{":
            j = template.find("}", i)
            if j < 0:
                parts.append(template[i:])
                break
            parts.append(fields[template[i + 1:j]])
            i = j + 1
        else:
            parts.append(template[i])
            i += 1
    return "".join(parts)


def counts(a, b, profile):
    if profile == 0:
        return 0, 8 + (a % 25), False
    if profile == 1:
        total = 4 + (a % 12)
        return total, total, False
    if profile == 2:
        return 0, 1, False
    if profile == 3:
        return 1, 1, False
    if profile == 4:
        return 1, 40 + (a % 80), False
    if profile == 5:
        total = 12 + (a % 13)
        abnormal = max(1, total // 2)
        if abnormal >= total:
            abnormal = total - 1
        return abnormal, total, False
    if profile == 6:
        total = 5 + (a % 11)
        return total - 1, total, False
    if profile == 7:
        return 0, 2 + (a % 5), False
    if profile == 8:
        total = 10 + (a % 11)
        floor = total // 2 + 1
        span = total - floor
        return floor + (b % span if span else 0), total, False
    return 2 + (b % 12), 1000 + (a % 1500), True


def show_number(n, grouped):
    if grouped:
        return f"{n:,}"
    return str(n)


def build(seed, per_task):
    draw = Draw(str(seed))
    type_start = draw.num(len(TYPES))
    template_order = shuffle(draw, list(range(len(TEMPLATES))))
    physicians = shuffle(draw, PHYSICIANS)
    sites = shuffle(draw, SITES)
    techs = shuffle(draw, TECHS)
    services = {key: shuffle(draw, values) for key, values in SERVICES.items()}
    normal_text = {key: shuffle(draw, values) for key, values in NORMAL.items()}
    abnormal_text = {key: shuffle(draw, values) for key, values in ABNORMAL.items()}
    seen = {key: 0 for key in SERVICES}
    seen_norm = {key: 0 for key in SERVICES}
    seen_abn = {key: 0 for key in SERVICES}
    used_ids = set()
    rows = []
    for i in range(per_task):
        name, cues = TYPES[(type_start + i) % len(TYPES)]
        appearance = seen[name]
        seen[name] = appearance + 1
        cue = cues[(type_start + appearance) % len(cues)]
        abnormal, total, grouped = counts(draw.num(1000), draw.num(1000), i % 10)
        while True:
            n_id = 10000 + draw.num(90000)
            if n_id not in used_ids:
                used_ids.add(n_id)
                break
        if abnormal == 0:
            pool = normal_text[name]
            k = seen_norm[name]
            seen_norm[name] = k + 1
        else:
            pool = abnormal_text[name]
            k = seen_abn[name]
            seen_abn[name] = k + 1
        text = pool[k % len(pool)]
        fields = {
            "site": sites[i % len(sites)],
            "physician": physicians[i % len(physicians)],
            "service": services[name][appearance % len(services[name])],
            "tech": techs[i % len(techs)],
            "shift": SHIFTS[i % len(SHIFTS)],
            "pid": f"PT-{n_id}",
            "cue": cue,
            "total": show_number(total, grouped),
            "abnormal": show_number(abnormal, False),
            "text": text,
            "color": COLOR[name],
        }
        rows.append({
            "id": f"v-t800-{i:02d}",
            "sample_no": 800,
            "input": fill(TEMPLATES[template_order[i % len(TEMPLATES)]].strip(), fields),
            "facts": {
                "patient_id": fields["pid"],
                "test_type": name,
                "abnormal_count": abnormal,
                "total_measures": total,
                "report_text": text,
            },
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
