#!/usr/bin/env python3
"""Blind cases for testing a system modification before implementation."""
import argparse
import hashlib
import json

SAMPLE_NO = 276

SYSTEMS = [
    "Lark County Permit Window",
    "Pebble Transit Yard Board",
    "Cinder Library Holds Desk",
    "Maple Clinic Intake",
    "Quartz Utility Ledger",
    "Sable Member Renewal",
    "Yarrow Route Cards",
    "Bramble Payroll Drawer",
    "Kestrel Parts Cage",
    "Ironwood Tax Folders",
    "Plover Dock Schedule",
    "Vale Safety Briefs",
]
REQUESTERS = [
    "Permit Clerks",
    "Yard Dispatch",
    "Circulation Desk",
    "Clinic Operations",
    "Utility Accounts",
    "Member Services",
    "Route Planners",
    "Payroll Office",
    "Cage Leads",
    "Records Unit",
    "Dock Supervisors",
    "Field Safety",
]
CHANGE_TYPES = ["feature", "bugfix", "configuration", "security_patch"]
CHANGE_CUES = {
    "feature": ["new feature", "feature change", "enhancement"],
    "bugfix": ["bug fix", "defect fix", "hotfix"],
    "configuration": ["configuration change", "config update"],
    "security_patch": ["security patch", "vulnerability fix"],
}
ENVS = ["staging", "integration", "production_mirror"]
ENV_CUES = {
    "staging": ["staging", "stage environment"],
    "integration": ["integration environment", "integration"],
    "production_mirror": ["production mirror", "prod-like"],
}
PREFIXES = ["LN", "CHG", "RFC", "MOD", "RQ", "WF", "SR", "TKT", "ADJ", "HD"]
DPREFIXES = ["Q", "BUG", "ISS", "FLT", "OBS", "NCR", "TD", "BR", "DF", "INC", "GAP", "REG"]
BUILDS = ["redwood", "linen", "cobalt", "amber", "slate", "hazel", "lark", "pebble", "cinder", "maple"]
MODES = [
    "all_pass",
    "mixed",
    "all_pass",
    "all_pass",
    "large_plain",
    "all_fail",
    "all_pass",
    "all_pass",
    "large_comma",
    "single_fail",
]
COV_STYLES = ["half", "int", "full", "zero", "half", "int", "full", "half", "int", "zero"]
PATTERNS = [
    [],
    [("critical", "open", "blocker", "open")],
    [("minor", "resolved", "low severity", "resolved"), ("major", "open", "major", "open")],
    [("critical", "resolved", "critical", "fixed"), ("minor", "resolved", "cosmetic", "closed")],
    [
        ("major", "resolved", "high severity", "resolved"),
        ("minor", "open", "minor", "unresolved"),
        ("critical", "open", "blocker", "open"),
    ],
    [("minor", "resolved", "cosmetic", "closed")],
    [("major", "open", "high severity", "open")],
    [("critical", "resolved", "critical", "fixed"), ("minor", "open", "low severity", "unresolved")],
    [
        ("major", "resolved", "major", "resolved"),
        ("critical", "resolved", "blocker", "closed"),
        ("minor", "resolved", "cosmetic", "fixed"),
    ],
    [("minor", "open", "minor", "open"), ("major", "resolved", "high severity", "resolved")],
]
EMPTY = [
    "No fault rows were written on this rehearsal.",
    "The register has no defect lines for this test.",
    "The defect block is blank because none were filed.",
    "No fault entries appear in the log.",
    "No defects were read out.",
    "I logged no defects before leaving.",
    "Scribe: no defect lines were spoken.",
    "The defect grid has no rows.",
    "The defect schedule has no rows.",
    "The shift wrote down no defects.",
]
TEMPLATES = [
    """{sys}
Implementation rehearsal notebook. Build tag {build}. The analyst tested the modification before the crew prepares implementation.
Change identifier on the notebook cover: {cid}.
Requester who filed the modification: {req}.
The modification is classified as {ccue}.
Session date written on the flyleaf: {date}.
Bench where the cases ran: {ecue}.
The run executed {tot} cases, and {pas} passed, with {fal} failed.
A measurement tool on the modified paths reported {cov}.
Fault rows from the test:
{defs}
The notebook is clipped to the implementation packet after the test.""",
    """Message to the implementation desk
Build tag {build}. We tested the modification so the desk can prepare implementation.
The cases ran on {date} in the {ecue} bench.
System exercised during the test: {sys}.
Group that asked for the modification: {req}.
Class recorded on the ticket: {ccue}.
Change token on the ticket: {cid}.
A measurement printout from the modified area came back as {cov}.
Failure tally from the execution log: {fal} failed.
Pass tally from that same log: {pas} passed.
Cases the bench actually executed: {tot} cases.
Defect register, in the order the tester wrote the lines:
{defs}
Hand this message across when you prepare the implementation package.""",
    """Evidence sheet for the release candidate
Build tag {build}. Purpose of the sheet: test this modification and prepare implementation.
Where the cases ran: {ecue}
When the cases ran: {date}
System name on the sheet: {sys}
Change identifier on the sheet: {cid}
Requested by: {req}
Modification class wording: {ccue}
The sheet records that {tot} cases were executed during the test.
It records that {pas} cases passed.
It records that {fal} cases failed.
The modified-area tool showed {cov} during that test.
Defect block in log order:
{defs}""",
    """Chronological session log
Build tag {build}. This log tracks a test of the modification while we prepare implementation.
Start: the tester pulled the packet for {sys}.
The packet identifier is {cid}, filed by {req}.
Class of work under test: {ccue}.
The log date is {date}. The bench named on the log is {ecue}.
Midway, executed cases stood in the tally column as {tot}.
The pass column showed {pas}.
The fail column showed {fal}.
Late, the measurement tool printed {cov} against the modified code.
Faults copied from the log in entry order:
{defs}
End: the log was clipped to the implementation folder after the test.""",
    """Minutes of the pre-implementation review
Build tag {build}. The room reviewed testing of the modification on {sys} so implementation can be prepared.
Identifier discussed: {cid}. Sponsor: {req}.
A speaker described the modification as {ccue}.
QA gave the session date {date} and said the bench was {ecue}.
On the modified-area reading, the figure read aloud was {cov}.
On execution, the chair repeated {tot} cases executed, then {pas} passed, then {fal} failed.
Defects were read in log order.
{defs}
The minutes exist because the group must test the modification before implementation.""",
    """Night handover from the tester
Build tag {build}. Morning crew, this handover is the test of modification {cid} on {sys}.
Please prepare implementation from these notes rather than from memory.
{req} requested the work. We classed it {ccue}.
Date on the board: {date}. Bench: {ecue}.
I executed {tot} cases before leaving.
Passed while I watched: {pas}.
Failed while I watched: {fal}.
The measurement printout I taped here says {cov}.
Defect lines, top to bottom as logged:
{defs}""",
    """Annotated bench transcript
Build tag {build}.
Tester: I am here to test the modification and prepare implementation notes.
System under the transcript: {sys}.
Change token spoken once: {cid}.
Requester spoken once: {req}.
The tester called the work {ccue}.
Date spoken: {date}. Place spoken: {ecue}.
Tester: I finished with {fal} failed cases after running {tot} cases, and {pas} passed.
Tester: the modified slice was recorded at {cov} by the tool, not by a guess.
Scribe: defect lines follow in spoken order.
{defs}""",
    """Worksheet the analyst carried into the lab
Build tag {build}. Task on the sheet: test the modification, then prepare implementation.
{cid} is the change we tested. The system printed on the sheet is {sys}.
Requester line: {req}.
Wording for the class of change: {ccue}.
Bench line: {ecue}. Date line: {date}.
Box for executed cases contains {tot}.
Box for passed cases contains {pas}.
Box for failed cases contains {fal}.
Box for the modified-area reading contains {cov}.
Defect grid in entry order:
{defs}""",
    """Cover note on the candidate packet
Build tag {build}. Read this before the implementation meeting so the lead can prepare the cutover. It records the test of the modification.
Packet system: {sys}
Packet change: {cid}
Packet requester: {req}
Packet class wording: {ccue}
Packet date: {date}
Packet bench: {ecue}
Schedule cell for cases executed: the cell holds {tot}.
Schedule cell for cases passed: the cell holds {pas}.
Schedule cell for cases failed: the cell holds {fal}.
Schedule cell for the modified-area reading: the cell holds {cov}.
Defect schedule, first row first:
{defs}""",
    """Shift report before the cutover briefing
Build tag {build}. This shift tested the modification so the crew can prepare implementation.
The system on the shift board was {sys}.
The change token on that board was {cid}.
{req} is who asked. The class wording was {ccue}.
We ran the test on {date} using {ecue}.
Shift tally of executed cases: see the figure {tot} beside the word executed.
Shift tally of passed cases: see the figure {pas} beside the word passed.
Shift tally of failed cases: see the figure {fal} beside the word failed.
The measurement slip says the modified area hit {cov}.
Defects the shift wrote down:
{defs}""",
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Stream:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def u(self):
        value = int.from_bytes(digest(self.seed, self.n)[:8], "big")
        self.n += 1
        return value

    def pick(self, seq):
        return seq[self.u() % len(seq)]

    def randint(self, lo, hi):
        return lo + self.u() % (hi - lo + 1)


def month_days(year, month):
    days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if month == 2 and year % 4 == 0:
        return 29
    return days[month - 1]


def pick_counts(stream, mode):
    if mode == "all_pass":
        total = stream.randint(4, 36)
        return total, total, 0
    if mode == "all_fail":
        total = stream.randint(3, 24)
        return total, 0, total
    if mode == "single_fail":
        return 1, 0, 1
    if mode == "large_plain":
        total = stream.randint(1100, 4800)
        failed = stream.randint(1, 25)
        return total, total - failed, failed
    if mode == "large_comma":
        total = stream.randint(1100, 4800)
        return total, total, 0
    total = stream.randint(8, 90)
    failed = stream.randint(1, min(9, total - 1))
    return total, total - failed, failed


def pick_coverage(stream, style, banned):
    if style == "zero":
        return 0
    if style == "full":
        return 100
    if style == "half":
        for _ in range(40):
            whole = stream.randint(15, 96)
            if whole not in banned:
                return whole + 0.5
        for whole in range(15, 97):
            if whole not in banned:
                return whole + 0.5
        return 33.5
    for _ in range(40):
        whole = stream.randint(8, 97)
        if whole not in banned:
            return whole
    for whole in range(8, 98):
        if whole not in banned:
            return whole
    return 64


def pick_date(stream, banned):
    for _ in range(48):
        year = stream.randint(2024, 2027)
        month = stream.randint(1, 12)
        day = stream.randint(1, month_days(year, month))
        if year in banned or month in banned or day in banned:
            continue
        return f"{year:04d}-{month:02d}-{day:02d}"
    for year in (2027, 2026, 2025, 2024):
        for month in range(12, 0, -1):
            for day in range(month_days(year, month), 0, -1):
                if year not in banned and month not in banned and day not in banned:
                    return f"{year:04d}-{month:02d}-{day:02d}"
    return "2027-11-27"


def pick_ident(stream, prefix, banned, used):
    for _ in range(30):
        number = stream.randint(12, 9800)
        if number in banned:
            continue
        ident = f"{prefix}-{number}"
        if ident not in used:
            used.add(ident)
            return ident
    number = 7777
    while number in banned or f"{prefix}-{number}" in used:
        number += 1
    ident = f"{prefix}-{number}"
    used.add(ident)
    return ident


def fmt_int(value, commas):
    if commas and value >= 1000:
        return f"{value:,}"
    return str(value)


def fmt_cov(value, style):
    if isinstance(value, float) and not value.is_integer():
        text = f"{value:.1f}"
    else:
        text = str(int(value))
    if style == "word":
        return text + " percent"
    return text + "%"


def defect_block(items, style):
    if not items:
        return EMPTY[style]
    lines = []
    for item in items:
        did = item["defect_id"]
        sev = item["sev_cue"]
        status = item["status_cue"]
        if style == 0:
            lines.append(f"Entry {did} is rated {sev} and remains {status}.")
        elif style == 1:
            lines.append(f"{did} | rating {sev} | mark {status}")
        elif style == 2:
            lines.append(f"Filed {did} with rating {sev}; disposition {status}.")
        elif style == 3:
            lines.append(f"Log {did}: rating {sev}, mark {status}.")
        elif style == 4:
            lines.append(f"Read aloud {did}, rating {sev}, mark {status}.")
        elif style == 5:
            lines.append(f"Handover line {did} carries rating {sev} and mark {status}.")
        elif style == 6:
            lines.append(f"Tester said {did} is {sev} and {status}.")
        elif style == 7:
            lines.append(f"Grid {did} shows rating {sev} and mark {status}.")
        elif style == 8:
            lines.append(f"Row {did}: rating {sev}; mark {status}.")
        else:
            lines.append(f"Shift line {did} lists rating {sev} and mark {status}.")
    return "\n".join(lines)


def build_row(seed, index):
    stream = Stream(str(seed), index * 10000)
    slot = index % 10
    mode = MODES[slot]
    total, passed, failed = pick_counts(stream, mode)
    banned = {total, passed, failed}
    coverage = pick_coverage(stream, COV_STYLES[slot], banned)
    banned.add(int(coverage))
    test_date = pick_date(stream, banned)
    system = SYSTEMS[(stream.u() + index) % len(SYSTEMS)]
    requester = REQUESTERS[(stream.u() + index * 3) % len(REQUESTERS)]
    if requester in system or system in requester:
        requester = REQUESTERS[(SYSTEMS.index(system) + 5) % len(REQUESTERS)]
    change_type = CHANGE_TYPES[index % len(CHANGE_TYPES)]
    change_cue = CHANGE_CUES[change_type][(index // len(CHANGE_TYPES)) % len(CHANGE_CUES[change_type])]
    environment = ENVS[index % len(ENVS)]
    env_cue = ENV_CUES[environment][(index // len(ENVS)) % len(ENV_CUES[environment])]
    used = set()
    change_id = pick_ident(stream, PREFIXES[slot], banned, used)
    defects = []
    for depth, (severity, status, sev_cue, status_cue) in enumerate(PATTERNS[slot]):
        prefix = DPREFIXES[(index + depth * 3) % len(DPREFIXES)]
        defects.append({
            "defect_id": pick_ident(stream, prefix, banned, used),
            "severity": severity,
            "status": status,
            "sev_cue": sev_cue,
            "status_cue": status_cue,
        })
    commas = mode == "large_comma"
    pct_style = "symbol" if slot % 2 == 0 else "word"
    text = TEMPLATES[slot].format(
        sys=system,
        cid=change_id,
        req=requester,
        ccue=change_cue,
        date=test_date,
        ecue=env_cue,
        tot=fmt_int(total, commas),
        pas=fmt_int(passed, commas),
        fal=fmt_int(failed, commas),
        cov=fmt_cov(coverage, pct_style),
        defs=defect_block(defects, slot),
        build=BUILDS[slot],
    )
    facts = {
        "modification": {
            "change_id": change_id,
            "system_name": system,
            "change_type": change_type,
            "requested_by": requester,
        },
        "tests": {
            "total_cases": total,
            "passed_cases": passed,
            "failed_cases": failed,
            "coverage_percent": coverage,
        },
        "defects": [
            {"defect_id": item["defect_id"], "severity": item["severity"], "status": item["status"]}
            for item in defects
        ],
        "environment": {
            "test_environment": environment,
            "test_date": test_date,
        },
    }
    return {
        "id": f"v-t276-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        print(json.dumps(build_row(args.seed, index), ensure_ascii=False))


if __name__ == "__main__":
    main()
