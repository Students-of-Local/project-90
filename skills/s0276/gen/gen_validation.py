#!/usr/bin/env python3
"""Blind validation cases for a system change tested before implementation."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 276

NAMES = [
    "Checkout Tax Rounding Fix",
    "Session Idle Timeout Change",
    "Inventory Sync Queue Update",
    "Password Reset Mailer Rewrite",
    "Search Index Rebuild Hook",
    "Invoice PDF Font Swap",
    "Warehouse Pick List Filter",
    "Nightly Ledger Close Job",
    "Customer Portal Theme Switch",
    "Refund Approval Workflow",
    "Shipment Label Reprint",
    "Role Grant Audit Trail",
    "Catalog Price Batch Load",
    "Help Desk Macro Cleanup",
    "Mobile Receipt Barcode",
    "Vendor File Ingest Guard",
    "Appointment Slot Lock",
    "Expense Card Feed Adapter",
    "Classroom Roster Export",
    "Parking Permit Renewal Form",
]

PLACES = [
    "Riverside lab",
    "Maple staging room",
    "North warehouse bench",
    "Cedar release desk",
]

SHIFTS = [
    "morning shift",
    "afternoon shift",
    "night shift",
    "weekend crew",
]

ENVS = [
    "staging ledger",
    "preview tenant",
    "rehearsal sandbox",
    "cutover clone",
]


def mix(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), "big")


def fmt(value):
    return f"{value:,}"


def counts(seed, i):
    kind = i % 10
    a = mix(seed, i * 8 + 1)
    b = mix(seed, i * 8 + 2)
    if kind == 0:
        total = 8 + (a % 35)
        failed = 0
    elif kind == 1:
        total = 3 + (a % 12)
        failed = total
    elif kind == 2:
        total = 1
        failed = 0
    elif kind == 3:
        total = 1
        failed = 1
    elif kind == 4:
        total = 1000 + (a % 500)
        failed = 1 + (b % 9)
    elif kind == 5:
        total = 1100 + (a % 2500)
        failed = 0
    elif kind == 6:
        total = 14 + (a % 40)
        failed = 1 + (b % (total - 1))
    elif kind == 7:
        total = 1300 + (a % 900)
        failed = total
    elif kind == 8:
        total = 2 + (a % 6)
        failed = 0
    else:
        total = 5 + (a % 20)
        failed = total - 1
    return total, total - failed, failed


def pick_names(seed, per_task):
    used = []
    chosen = []
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for i in range(per_task):
        start = mix(seed, i * 8) % len(NAMES)
        name = None
        for step in range(len(NAMES)):
            cand = NAMES[(start + step) % len(NAMES)]
            if cand not in used:
                name = cand
                break
        if name is None:
            name = NAMES[i % len(NAMES)] + " Followup " + letters[i % 26]
        used.append(name)
        chosen.append(name)
    return chosen


def render(layout, name, total, passed, failed, place, shift, env):
    p = fmt(passed)
    f = fmt(failed)
    t = fmt(total)
    if layout == 0:
        tally = f"{p} passed, {f} failed, {t} executed"
        return (
            "Lab day sheet\n"
            f"Place: {place}\n"
            f"Crew: {shift}\n"
            f"Environment: {env}\n"
            "\n"
            "System change under test\n"
            f"{name}\n"
            "\n"
            f"The {shift} tested the staged system change, ran the scheduled case set, and logged each outcome "
            "before implementation planning.\n"
            "\n"
            "Run sheet\n"
            f"{tally}\n"
            "\n"
            f"Filed at the {place} with the implementation folder."
        )
    if layout == 1:
        tally = f"{t} executed, {f} failed, {p} passed"
        return (
            "Change advisory minutes\n"
            f"{shift}, {place}, {env}\n"
            "\n"
            "Item under review\n"
            f"{name}\n"
            "\n"
            f"The board heard how the {shift} tested the staged change on the {env}. "
            "The run sheet is the record they will use when they put implementation on the calendar.\n"
            "\n"
            "Motion attachment\n"
            f"{tally}\n"
            "\n"
            "Clerk note: no other run sheet was accepted for this item."
        )
    if layout == 2:
        tally = f"{f} failed, {p} passed, {t} executed"
        return (
            "Message to the release coordinator\n"
            f"From: quality desk, {shift}\n"
            f"Bench: {place}\n"
            f"Environment: {env}\n"
            "\n"
            "System change in the subject\n"
            f"{name}\n"
            "\n"
            "We tested that change this shift. Use the run sheet below for implementation planning. "
            "I am not pasting a dashboard screenshot.\n"
            "\n"
            f"{tally}\n"
            "\n"
            "Reply if the window needs a different crew."
        )
    if layout == 3:
        tally = f"{p} passed, {t} executed, {f} failed"
        return (
            "Work order packet\n"
            f"Doc A. Change record filed at the {place}.\n"
            f"Target environment: {env}\n"
            "\n"
            "Title line\n"
            f"{name}\n"
            "\n"
            f"Doc B. Execution log from the {shift}.\n"
            "The analyst tested the staged modification, marked each case, and clipped the log to the "
            "implementation checklist.\n"
            "\n"
            "Log strip\n"
            f"{tally}\n"
            "\n"
            "End of packet."
        )
    if layout == 4:
        line = (
            f"During the cutover rehearsal at the {place} the {shift} recorded passed {p} "
            f"on the {env} sheet while failed {f} stayed open and the executed tally reached {t}."
        )
        return (
            "Cutover checklist\n"
            f"Desk: {place}\n"
            f"Crew on duty: {shift}\n"
            f"Box: {env}\n"
            "\n"
            "Steps already done, in words: open the staged build, test the case set, mark the sheet, "
            "compare the sheet with the implementation list.\n"
            "\n"
            "System change named on the checklist\n"
            f"{name}\n"
            "\n"
            "Results written across the bottom of the checklist\n"
            f"{line}"
        )
    if layout == 5:
        line = (
            f"After testing ended, the {shift} listed failed {f} at the {place} on the {env} "
            f"before the executed tally reached {t} and passed {p} was copied onto the implementation checklist."
        )
        return (
            "Defect triage worksheet\n"
            f"{place} / {shift} / {env}\n"
            "\n"
            "Change brought to triage\n"
            f"{name}\n"
            "\n"
            "Triage is using this worksheet, not a verbal count, to decide whether implementation prep continues.\n"
            "\n"
            "Worksheet band\n"
            f"{line}\n"
            "\n"
            "Facilitator: quality analyst."
        )
    if layout == 6:
        line = (
            f"Executed tally reached {t} when the {shift} tested the staged change on the {env} "
            f"at the {place} with passed {p} beside failed {f} for the implementation folder."
        )
        return (
            "Build promotion form\n"
            f"Requesting crew: {shift}\n"
            f"From bench: {place}\n"
            f"Candidate environment: {env}\n"
            "\n"
            "Promotion candidate\n"
            f"{name}\n"
            "\n"
            "Testing block. Outcomes were copied onto the form so the promotion board can prepare, or refuse, "
            "implementation.\n"
            "\n"
            f"{line}"
        )
    if layout == 7:
        return (
            "Test charter plus column tally\n"
            f"Charter location: {place}\n"
            f"Charter crew: {shift}\n"
            f"Charter box: {env}\n"
            "\n"
            "Charter subject\n"
            f"{name}\n"
            "\n"
            "Charter. Test the staged system change and record every outcome before the implementation meeting. "
            "Do not summarize from memory.\n"
            "\n"
            "Tally pasted from the charter log\n"
            "passed | failed | executed\n"
            f"{p} | {f} | {t}"
        )
    if layout == 8:
        return (
            "Shift handover\n"
            f"Outgoing crew: {shift}\n"
            f"Bench: {place}\n"
            f"Environment left running: {env}\n"
            "\n"
            "System change left on the bench\n"
            f"{name}\n"
            "\n"
            "We tested it this shift and pinned the column strip to the implementation folder.\n"
            "\n"
            "Pinned strip\n"
            "failed | executed | passed\n"
            f"{f} | {t} | {p}\n"
            "\n"
            "Incoming crew should read the strip before moving the change."
        )
    return (
        "Implementation calendar slip\n"
        f"Posted at the {place} by the {shift}\n"
        f"Slot environment: {env}\n"
        "\n"
        "Slip subject\n"
        f"{name}\n"
        "\n"
        "The quality desk tested the modification and stapled this column cell to the slip so the calendar "
        "owner can keep or drop the implementation slot.\n"
        "\n"
        "Stapled cell\n"
        "executed | passed | failed\n"
        f"{t} | {p} | {f}"
    )


def build(seed, per_task):
    rows = []
    for i, name in enumerate(pick_names(seed, per_task)):
        total, passed, failed = counts(seed, i)
        place = PLACES[mix(seed, i * 8 + 3) % len(PLACES)]
        shift = SHIFTS[mix(seed, i * 8 + 4) % len(SHIFTS)]
        env = ENVS[mix(seed, i * 8 + 5) % len(ENVS)]
        rows.append(
            {
                "id": f"v-t276-{i:02d}",
                "sample_no": SAMPLE_NO,
                "input": render(i % 10, name, total, passed, failed, place, shift, env),
                "facts": {
                    "modification": name,
                    "total_tests": total,
                    "passed": passed,
                    "failed": failed,
                },
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
