#!/usr/bin/env python3
"""Blind validation cases for family s0528 (research-results packets)."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 528

DESIGNS = (
    "Pilot Survey",
    "Second Wave",
    "Campus Panel",
    "Community Sample",
    "Follow-up Wave",
    "Baseline Wave",
    "Spring Panel",
    "County Sample",
)

TOPICS = (
    ("Evening Mood after Neighborhood Walks", "evening mood rating"),
    ("Reading Confidence Following Tutoring Hours", "reading confidence score"),
    ("Visit Satisfaction and Waiting Time", "visit satisfaction rating"),
    ("Sleep Quality across Shift Lengths", "sleep quality score"),
    ("Loneliness among Garden Volunteers", "loneliness score"),
    ("Study Focus during Extended Library Hours", "study focus rating"),
    ("Campus Belonging and Transit Pass Uptake", "belonging rating"),
    ("Safety Knowledge after Workshop Attendance", "safety knowledge score"),
    ("Weekly Stress and Distance to Parks", "weekly stress score"),
    ("Job Search Confidence under Mentoring", "job search confidence score"),
    ("Household Recycling after Block Visits", "recycling frequency score"),
    ("Cafeteria Noise and Reported Concentration", "concentration rating"),
    ("Crosswalk Timing and Pedestrian Comfort", "comfort rating"),
    ("Museum Labels and Exhibit Recall", "exhibit recall score"),
    ("Tenant Meetings and Trust in Building Staff", "trust rating"),
    ("Farmers Market Use and Produce Intake", "produce intake score"),
    ("Trail Maintenance and Repeat Visits", "repeat visit score"),
    ("Language Exchange and Speaking Ease", "speaking ease rating"),
    ("Budget Coaching and Bill Confidence", "bill confidence score"),
    ("Playground Shade and Afternoon Use", "afternoon use score"),
)

GROUPS = (
    "North Campus", "South Campus", "East Campus", "West Campus",
    "River Ward", "Hill Ward", "Harbor Ward", "Cedar Ward",
    "Day Shift", "Night Shift", "Weekend Shift", "Swing Shift",
    "First Cohort", "Second Cohort", "Third Cohort", "Fourth Cohort",
    "Online Section", "Evening Section", "Morning Section", "Weekend Section",
    "Parent Mentors", "Peer Mentors", "Staff Mentors", "Faculty Mentors",
    "Full Time Clerks", "Part Time Clerks", "Seasonal Clerks",
    "Urban Sites", "Suburban Sites", "Rural Sites",
    "Workshop Only", "Workshop Plus Coaching", "Materials Only",
    "Spring Entrants", "Fall Entrants", "Summer Entrants", "Winter Entrants",
    "Branch Library", "Main Library", "Bookmobile Stop",
    "Rail Riders", "Bus Riders", "Bike Riders", "Walk Commuters",
    "Red Clinic", "Blue Clinic", "Gold Clinic", "Green Clinic",
    "Maple Arm", "Birch Arm", "Aspen Arm", "Willow Arm",
)

ROUTES = (
    "March route",
    "April route",
    "June route",
    "August route",
    "October route",
    "November route",
)

# kind is the deliverable the row asks the assistant to prepare.
SPECS = (
    {"render": 0, "kind": "table", "k": 2, "places": 1, "nstyle": "small", "where": "last", "mode": "one_neg"},
    {"render": 1, "kind": "graph", "k": 4, "places": 2, "nstyle": "mid", "where": "middle", "mode": "spread"},
    {"render": 2, "kind": "fact", "k": 3, "places": 1, "nstyle": "large", "where": "first", "mode": "spread"},
    {"render": 3, "kind": "report", "k": 5, "places": 2, "nstyle": "mixed", "where": "last", "mode": "all_neg"},
    {"render": 4, "kind": "table", "k": 3, "places": 0, "nstyle": "small", "where": "middle", "mode": "integers"},
    {"render": 5, "kind": "graph", "k": 2, "places": 2, "nstyle": "large", "where": "last", "mode": "close"},
    {"render": 6, "kind": "fact", "k": 4, "places": 1, "nstyle": "mid", "where": "middle", "mode": "with_zero"},
    {"render": 7, "kind": "report", "k": 3, "places": 2, "nstyle": "mixed", "where": "first", "mode": "spread"},
    {"render": 8, "kind": "fact", "k": 4, "places": 1, "nstyle": "large", "where": "last", "mode": "spread"},
    {"render": 9, "kind": "graph", "k": 5, "places": 2, "nstyle": "small", "where": "middle", "mode": "mixed_signs"},
)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def bits(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest, "big")

    def below(self, span):
        if span <= 1:
            return 0
        return self.bits() % span

    def between(self, lo, hi):
        return lo + self.below(hi - lo + 1)

    def shuffle(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]
        return items


def titles():
    found = []
    for design in DESIGNS:
        for topic, outcome in TOPICS:
            found.append((f"{topic}, {design}", outcome))
    return found


def stated(text, phrase):
    if not phrase or not phrase.strip():
        return False
    size = len(phrase)
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ""
        after = text[at + size] if at + size < len(text) else ""
        if not before.isalnum() and not after.isalnum() and before != "_" and after != "_":
            return True
        start = at + 1


def mean_value(units, places):
    sign = "-" if units < 0 else ""
    mag = abs(units)
    if places <= 0:
        text = sign + str(mag)
    else:
        scale = 10 ** places
        whole, frac = divmod(mag, scale)
        digits = f"{frac:0{places}d}".rstrip("0")
        if digits:
            text = sign + str(whole) + "." + digits
        else:
            text = sign + str(whole)
    if text in ("-0", "-0.0"):
        text = "0"
    return json.loads(text), text


def n_text(value):
    if value >= 1000:
        return f"{value:,}"
    return str(value)


def finish(lines):
    body = "\n".join(line.rstrip() for line in lines)
    return body + "\n"


def cover_kinds(chosen, rest):
    chosen = list(chosen)
    rest = list(rest)
    needed = [kind for kind in ("table", "graph", "fact", "report") if kind not in [SPECS[i]["kind"] for i in chosen]]
    for kind in needed:
        donor = None
        for item in rest:
            if SPECS[item]["kind"] == kind:
                donor = item
                break
        if donor is None:
            continue
        rest.remove(donor)
        for at, idx in enumerate(chosen):
            kind_here = SPECS[idx]["kind"]
            copies = sum(SPECS[j]["kind"] == kind_here for j in chosen)
            if copies > 1:
                rest.append(chosen[at])
                chosen[at] = donor
                break
    return chosen


def choose_specs(draw, count):
    idxs = list(range(len(SPECS)))
    if count <= len(SPECS):
        order = draw.shuffle(idxs)
        chosen = order[:count]
        if 4 <= count < len(SPECS):
            chosen = cover_kinds(chosen, order[count:])
        return chosen
    chosen = []
    while len(chosen) < count:
        chosen.extend(draw.shuffle(list(idxs)))
    return chosen[:count]


def pick_n(draw, style):
    if style == "small":
        return draw.between(8, 46)
    if style == "mid":
        return draw.between(60, 480)
    if style == "large":
        return draw.between(1100, 9800)
    raise RuntimeError("bad n style")


def pick_ns(draw, k, style):
    found = []
    guard = 0
    while len(found) < k:
        guard += 1
        if guard > 5000:
            raise RuntimeError("n draw")
        if style == "mixed":
            which = "large" if len(found) == 0 else ("small" if draw.below(2) == 0 else "mid")
            value = pick_n(draw, which)
        else:
            value = pick_n(draw, style)
        if value not in found:
            found.append(value)
    if style == "mixed" and all(value < 1000 for value in found):
        found[0] = pick_n(draw, "large")
    return found


def pick_units(draw, k, places, mode):
    if mode == "one_neg":
        return [-draw.between(4, 35), draw.between(4, 40)]
    if mode == "close":
        base = draw.between(250, 640)
        offsets = draw.shuffle(list(range(12)))[:k]
        return [base + offset for offset in offsets]
    if mode == "with_zero":
        found = [0]
        guard = 0
        while len(found) < k:
            guard += 1
            if guard > 5000:
                raise RuntimeError("zero draw")
            value = draw.between(3, 70)
            if value not in found:
                found.append(value)
        return found
    if mode == "all_neg":
        span = 400 if places >= 2 else 40
        found = []
        guard = 0
        while len(found) < k:
            guard += 1
            if guard > 5000:
                raise RuntimeError("neg draw")
            value = -draw.between(3, span)
            if value not in found:
                found.append(value)
        return found
    if mode == "integers":
        found = []
        guard = 0
        while len(found) < k:
            guard += 1
            if guard > 5000:
                raise RuntimeError("int draw")
            value = draw.between(-4, 15)
            if value not in found:
                found.append(value)
        return found
    if mode == "mixed_signs":
        negs = []
        poss = []
        guard = 0
        while len(negs) < 2 or len(poss) < k - 2:
            guard += 1
            if guard > 5000:
                raise RuntimeError("sign draw")
            if len(negs) < 2:
                value = -draw.between(5, 180)
                if value not in negs:
                    negs.append(value)
            else:
                value = draw.between(5, 180)
                if value not in poss:
                    poss.append(value)
        return negs + poss
    span = 900 if places >= 2 else (90 if places == 1 else 18)
    lo = -(span // 3)
    found = []
    guard = 0
    while len(found) < k:
        guard += 1
        if guard > 5000:
            raise RuntimeError("spread draw")
        value = draw.between(lo, span)
        if value not in found:
            found.append(value)
    return found


def materialize(units, places, ns):
    used = set()
    nset = set(ns)
    ntexts = {n_text(value) for value in ns}
    made = []
    for unit in units:
        guard = 0
        while True:
            guard += 1
            if guard > 10000:
                raise RuntimeError("mean draw")
            if unit in used:
                unit = unit + 1 if unit >= 0 else unit - 1
                continue
            value, text = mean_value(unit, places)
            if value in nset or text in ntexts:
                unit = unit + 1 if unit >= 0 else unit - 1
                continue
            used.add(unit)
            made.append((unit, value, text))
            break
    return made


def usable_group(group, title, outcome, chosen):
    if stated(title, group) or stated(outcome, group) or stated(group, title):
        return False
    for other in chosen:
        if stated(other, group) or stated(group, other):
            return False
    return True


def pick_groups(draw, k, title, outcome):
    chosen = []
    for group in draw.shuffle(GROUPS):
        if not usable_group(group, title, outcome, chosen):
            continue
        chosen.append(group)
        if len(chosen) == k:
            return chosen
    raise RuntimeError("group draw")


def arrange(draw, rows, where):
    top_at = 0
    for i, row in enumerate(rows):
        if row["units"] > rows[top_at]["units"]:
            top_at = i
    top = rows[top_at]
    rest = [row for i, row in enumerate(rows) if i != top_at]
    rest = draw.shuffle(rest)
    if where == "first":
        return [top, *rest]
    if where == "last":
        return [*rest, top]
    mid = len(rest) // 2
    return [*rest[:mid], top, *rest[mid:]]


def render_table_memo(pack):
    lines = [
        "MEMO",
        "From: Mara Ellison, Faculty Supervisor",
        "To: Social science research desk",
        "Cleared by RK for the Thursday lab meeting",
        "",
        "Please prepare a table summarizing the research results.",
        "Keep every arm that was keyed. Do not rank the rows and do not drop a small cell.",
        "The banner on the table must use the project title exactly as written on its own line below.",
        "",
        pack["title"],
        "",
        "Outcome measure, unweighted",
        pack["outcome"],
        "",
        "How to read the export: Arm is the stratum. Cases is completed interviews. Score is the average on the outcome. Status is only a check mark.",
        "Descriptives export, completed questionnaires only. Keyed order.",
        "Arm    Cases    Score    Status",
    ]
    for row in pack["rows"]:
        lines.append(f"{row['group']}    {row['n_text']}    {row['mean_text']}    final")
    lines += [
        "",
        "The pilot arm was removed before scoring and is not in this export.",
        "Bring the printed table. The slide deck is a different assignment.",
    ]
    return finish(lines)


def render_graph_notebook(pack):
    lines = [
        "LAB NOTEBOOK, figure request",
        "From: Helen Cho, Methods instructor",
        "Book: seminar figures, social science lab",
        "",
        "Please prepare a graph summarizing the research results for the methods seminar.",
        "One vertical bar per stratum. Bar height is the average score. Print completed interviews under the bar.",
        "Do not sort bars from tallest to shortest. Follow the roster order on this page.",
        "The figure title must be copied exactly from the line below.",
        "",
        pack["title"],
        "",
        "Vertical axis label",
        pack["outcome"],
        "",
        "Roster key: the stratum name sits on its own line, then completed interviews, then the average score.",
        "Keyed order, not ranked.",
    ]
    for row in pack["rows"]:
        lines.append("Stratum")
        lines.append(row["group"])
        lines.append("Completed interviews")
        lines.append(row["n_text"])
        lines.append("Average score")
        lines.append(row["mean_text"])
        lines.append("")
    lines.append("Ink the axis from the lowest score through the highest. No trend line. A blank roster line was not keyed.")
    return finish(lines)


def render_fact_council(pack):
    lines = [
        "COMMUNITY BRIEFING PACKET",
        "From: Priya Nand, Community liaison",
        "For: neighborhood council packet",
        "",
        "Please prepare a fact sheet summarizing the research results.",
        "Two pages, plain language, every stratum included. Do not add a recommendation block.",
        "Working title, use this wording on the fact sheet:",
        "",
        pack["title"],
        "",
        "Field outcome",
        pack["outcome"],
        "",
        "Schedule key: stratum, then average score, then completed interviews. The schedule is not sorted.",
        "Stratum    ::    Rating    ::    Interviews",
    ]
    for row in pack["rows"]:
        lines.append(f"{row['group']}    ::    {row['mean_text']}    ::    {row['n_text']}")
    lines += [
        "",
        "A crew that never fielded was left off this schedule on purpose.",
        "Deliver the fact sheet before the council packet is copied.",
    ]
    return finish(lines)


def render_report_editor(pack):
    lines = [
        "EDITORIAL ASSIGNMENT",
        "From: Owen Blake, Journal production",
        "Section wanted: Results only",
        "",
        "Please prepare a written report summarizing the research results.",
        "The Results section should stand alone for reviewers. Do not add a limitations essay.",
        "Cover-sheet title, copy it exactly:",
        "",
        pack["title"],
        "",
        "Outcome named in the interview log",
        pack["outcome"],
        "",
        "Register key: stratum, then forms in, then scale score. Rows follow enrollment, not rank.",
        "Stratum    --    forms in    --    scale",
    ]
    for row in pack["rows"]:
        lines.append(f"{row['group']}    --    {row['n_text']}    --    {row['mean_text']}")
    lines += [
        "",
        "One stratum was closed before interviews and is not on the register.",
        "File the written report with the production desk, not with the slide folder.",
    ]
    return finish(lines)


def render_table_poster(pack):
    lines = [
        "POSTER WORKSHEET",
        "From: Ruth Keller, Poster crew",
        "Sheet: results table under the figure",
        "",
        "Please prepare a table summarizing the research results.",
        "The table sits under the figure. There is no narrative on this sheet.",
        "Outcome posted in the column note",
        pack["outcome"],
        "",
        "Cell key: stratum, then completed interviews, then the result score. Enrollment order, not rank.",
        "Stratum    /    completed    /    result",
    ]
    for row in pack["rows"]:
        lines.append(f"{row['group']}    /    {row['n_text']}    /    {row['mean_text']}")
    lines += [
        "",
        "Poster title line, set in the banner exactly as written here:",
        "",
        pack["title"],
        "",
        "A practice row from the design class was erased and is not part of the table.",
    ]
    return finish(lines)


def render_graph_slides(pack):
    lines = [
        "SLIDE TICKET, grand rounds",
        "From: Samir Shah, Seminar coordinator",
        "Deck: one results figure",
        "",
        "Please prepare a graph summarizing the research results.",
        "Horizontal bars, one per stratum. Bar length is the point score. Leave the strata in file order.",
        "Header that must appear on the slide, copied exactly:",
        "",
        pack["title"],
        "",
        "Axis title",
        pack["outcome"],
        "",
        "File key: the first cell is the point score, the middle cell is the stratum, and the last cell is completed interviews.",
        "Point    //    Stratum    //    Sample",
    ]
    for row in pack["rows"]:
        lines.append(f"{row['mean_text']}    //    {row['group']}    //    {row['n_text']}")
    lines += [
        "",
        "Do not reorder the bars by length. A header row in the source file was not a stratum.",
        "Send the graph to the seminar folder when the bars match this file.",
    ]
    return finish(lines)


def render_fact_irb(pack):
    lines = [
        "CONTINUING REVIEW MEMO",
        "Office of Research Integrity",
        "From: Elena Voss, Protocol coordinator",
        "",
        "Please prepare a fact sheet summarizing the research results for the board packet.",
        "One block per enrolled stratum. Do not combine strata and do not add a consent note.",
        "Protocol title",
        "",
        pack["title"],
        "",
        "Primary outcome",
        pack["outcome"],
        "",
        "Block key: the stratum name, then returns (completed interviews), then level (average score).",
        "Blocks follow the enrollment log, not the size of the level.",
    ]
    for row in pack["rows"]:
        lines.append("Block")
        lines.append("Stratum name")
        lines.append(row["group"])
        lines.append("Returns")
        lines.append(row["n_text"])
        lines.append("Level")
        lines.append(row["mean_text"])
        lines.append("")
    lines.append("A withdrawn stratum was omitted before this memo was typed. Initials on the file copy: EV.")
    return finish(lines)


def render_report_codebook(pack):
    lines = [
        "ANALYSIS PACKET",
        "From: Chris Dalton, Faculty analyst",
        "Contents: codebook plus raw summary file",
        "",
        "Please prepare a written report summarizing the research results.",
        "Reconcile the codebook with the raw summary file. Do not invent a stratum that is not in the file.",
        "Study title on the codebook cover, copy exactly:",
        "",
        pack["title"],
        "",
        "Item wording",
        pack["outcome"],
        "",
        "CODEBOOK",
        "Variable S is the stratum label.",
        "Variable C is valid completed interviews.",
        "Variable A is the average score on the item.",
        "Variable letters are not stratum names. Only raw summary rows are strata.",
        "",
        "RAW SUMMARY FILE",
        "Keyed order. Not sorted.",
        "S    ;    C    ;    A",
    ]
    for row in pack["rows"]:
        lines.append(f"{row['group']}    ;    {row['n_text']}    ;    {row['mean_text']}")
    lines += [
        "",
        "A comment line in the export tool was dropped and is not shown here.",
        "The written report uses this file, not the earlier pilot extract.",
    ]
    return finish(lines)


def render_fact_delivery(pack):
    lines = [
        "FIELD DELIVERY LOG",
        "From: Nora Feldman, Field supervisor",
        "Office: county interview crew",
        "",
        "Please prepare a fact sheet summarizing the research results before the Friday briefing.",
        "Crew names are the strata. Route labels mark when a crew turned the packet in and are not strata.",
        "Campaign title",
        "",
        pack["title"],
        "",
        "Scale recorded in the last cell",
        pack["outcome"],
        "",
        "Log key: route, then crew (stratum), then interviews completed, then scale score.",
        "Route    ..    Crew    ..    Interviews completed    ..    Scale",
    ]
    for i, row in enumerate(pack["rows"]):
        route = ROUTES[i]
        lines.append(f"{route}    ..    {row['group']}    ..    {row['n_text']}    ..    {row['mean_text']}")
    lines += [
        "",
        "A blank crew row on the paper log was not keyed.",
        "The fact sheet should follow this log and ignore the route labels as groups.",
    ]
    return finish(lines)


def render_graph_appendix(pack):
    letters = "abcde"
    lines = [
        "FIGURE REQUEST",
        "From: Luis Ortega, Poster session desk",
        "Attachment: appendix of keyed scores",
        "",
        "Please prepare a graph summarizing the research results for the poster session.",
        "Use a simple bar chart. Scores below zero stay below the zero line. Do not drop a negative bar.",
        "Chart title, exact wording:",
        "",
        pack["title"],
        "",
        "What the bar encodes",
        pack["outcome"],
        "",
        "Appendix key: block letter, then stratum, then valid cases, then outcome score.",
        "Block letters are not strata. Follow appendix order, which is not rank order.",
    ]
    for i, row in enumerate(pack["rows"]):
        lines.append(f"Block {letters[i]}")
        lines.append("Stratum")
        lines.append(row["group"])
        lines.append("Valid cases")
        lines.append(row["n_text"])
        lines.append("Outcome score")
        lines.append(row["mean_text"])
        lines.append("")
    lines.append("The design-class practice block was removed before this appendix was copied.")
    return finish(lines)


RENDER = (
    render_table_memo,
    render_graph_notebook,
    render_fact_council,
    render_report_editor,
    render_table_poster,
    render_graph_slides,
    render_fact_irb,
    render_report_codebook,
    render_fact_delivery,
    render_graph_appendix,
)


def row_id(index):
    body = f"s528-{index:02d}" if index < 100 else f"s528-{index}"
    if not 1 <= len(body) <= 40:
        raise RuntimeError("id length")
    return "v-" + body


def build_case(draw, index, spec, title, outcome):
    groups = pick_groups(draw, spec["k"], title, outcome)
    ns = pick_ns(draw, spec["k"], spec["nstyle"])
    units = pick_units(draw, spec["k"], spec["places"], spec["mode"])
    means = materialize(units, spec["places"], ns)
    paired = []
    for group, count, (unit, value, text) in zip(groups, ns, means):
        paired.append({
            "group": group,
            "n": count,
            "n_text": n_text(count),
            "mean": value,
            "mean_text": text,
            "units": unit,
        })
    paired = arrange(draw, paired, spec["where"])
    if len({row["units"] for row in paired}) != len(paired):
        raise RuntimeError("tied means")
    highest = paired[0]
    for row in paired[1:]:
        if row["units"] > highest["units"]:
            highest = row
    facts = {
        "study": {"title": title, "highest_group": highest["group"]},
        "results": [{"group": row["group"], "n": row["n"], "mean": row["mean"]} for row in paired],
    }
    text = RENDER[spec["render"]]({"title": title, "outcome": outcome, "rows": paired})
    if not stated(text, title) or not stated(text, highest["group"]):
        raise RuntimeError("unstated string fact")
    for row in paired:
        if not stated(text, row["group"]) or row["n_text"] not in text or row["mean_text"] not in text:
            raise RuntimeError("unstated fact")
    return {
        "id": row_id(index),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def build_rows(seed, count):
    draw = Draw(str(seed))
    spec_ids = choose_specs(draw, count)
    pool = draw.shuffle(titles())
    if count > len(pool):
        raise RuntimeError("title pool")
    rows = []
    for index, spec_id in enumerate(spec_ids):
        title, outcome = pool[index]
        rows.append(build_case(draw, index, SPECS[spec_id], title, outcome))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        return 2
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
