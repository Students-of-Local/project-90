#!/usr/bin/env python3
"""Blind validation case generator for family s0571 (task 571)."""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 571

CONSENT_CUES = {
    "signed": ["consent signed", "consent on file"],
    "missing": ["consent missing", "no consent"],
}
INTAKE_CUES = {
    "complete": ["intake complete"],
    "incomplete": ["intake incomplete", "intake pending"],
}
PREFIXES = ["CL-", "CX-", "CV-"]


def dig(seed, *parts):
    h = hashlib.sha256()
    h.update(seed.encode("utf-8"))
    for p in parts:
        h.update(b"\x1f")
        h.update(str(p).encode("utf-8"))
    return h.digest()


def t_register(c, s, a, r, cc, ic):
    return "\n".join([
        "WESTHAVEN COUNSELING ASSOCIATION",
        "Attendance register, cycle 4 (03/01/2024 - 03/31/2024)",
        "-" * 66,
        "client            sched  att  rate",
        "%-17s%5d%5d%6s%%" % (c, s, a, r),
        "-" * 66,
        "file note: %s; %s." % (cc, ic),
    ])


def t_note(c, s, a, r, cc, ic):
    return "\n".join([
        "Progress note, 04/12/2024",
        "%s (%s) attended %d of %d scheduled sessions this quarter, an attendance rate of %s percent. Intake packet status: %s." % (c, cc, a, s, r, ic),
    ])


def t_export(c, s, a, r, cc, ic):
    return "\n".join([
        "RIVERSIDE BEHAVIORAL HEALTH | scheduling export | 2024-Q2",
        "client_id|scheduled|attended|rate|consent|intake",
        "%s|%d|%d|%s%%|%s|%s" % (c, s, a, r, cc, ic),
    ])


def t_memo(c, s, a, r, cc, ic):
    return "\n".join([
        "MEMORANDUM",
        "To: clinical file",
        "Re: %s" % c,
        "Consent status: %s." % cc,
        "Intake: %s." % ic,
        "Attendance for the period: %d attended out of %d scheduled (%s%%)." % (a, s, r),
    ])


def t_roster(c, s, a, r, cc, ic):
    return "\n".join([
        "GROUP ROSTER - Tuesdays, 6:00 pm",
        "client     sessions        show rate",
        "%-10s %d of %d     %s%%" % (c, a, s, r),
        "paperwork: %s; %s." % (cc, ic),
    ])


def t_letter(c, s, a, r, cc, ic):
    return "\n".join([
        "To the case record:",
        "During the review period the client identified as %s was scheduled for %d sessions and attended %d, giving an attendance rate of %s%%. The file shows %s; %s." % (c, s, a, r, cc, ic),
    ])


def t_util(c, s, a, r, cc, ic):
    return "\n".join([
        "UTILIZATION REPORT - March",
        "rate   client   attended  scheduled",
        "%s%%  %-8s %8d  %10d" % (r, c, a, s),
        "consent: %s | intake: %s" % (cc, ic),
    ])


def t_handoff(c, s, a, r, cc, ic):
    return "\n".join([
        "Handoff note, 05/02",
        "Re %s: %d sessions on the schedule, %d kept, %s%% attendance." % (c, s, a, r),
        "Paperwork: %s, %s." % (cc, ic),
    ])


TEMPLATES = [t_register, t_note, t_export, t_memo, t_roster, t_letter, t_util, t_handoff]


def build_row(seed, i, off):
    b = dig(seed, i)
    num = 1000 + i * 97 + b[3] % 97
    client = PREFIXES[b[4] % 3] + str(num)
    sched = 4 + b[0] % 27
    att = b[1] % (sched + 1)
    rate = round(100.0 * att / sched, 1)
    r = "%.1f" % rate
    consent = "signed" if (i + off) % 2 == 0 else "missing"
    intake = "complete" if ((i + off) // 2) % 2 == 0 else "incomplete"
    cc = CONSENT_CUES[consent][b[5] % len(CONSENT_CUES[consent])]
    ic = INTAKE_CUES[intake][b[6] % len(INTAKE_CUES[intake])]
    tpl = TEMPLATES[(i + off) % len(TEMPLATES)]
    text = tpl(client, sched, att, r, cc, ic)
    facts = {
        "client_id": client,
        "sessions_attended": att,
        "sessions_scheduled": sched,
        "attendance_rate": rate,
        "paperwork": {"consent_form": consent, "intake_status": intake},
    }
    rid = "v-" + dig(seed, "id", i).hex()[:12]
    return {"id": rid, "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    n = args.per_task
    off = dig(args.seed, "offset")[0] % len(TEMPLATES)
    out = sys.stdout
    for i in range(n):
        row = build_row(args.seed, i, off)
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
