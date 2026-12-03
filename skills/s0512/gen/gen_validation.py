#!/usr/bin/env python3
"""Blind validation cases for locating and obtaining geographic databases."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 512

THEMES = [
    "hydrology",
    "land_cover",
    "roads",
    "elevation",
    "parcels",
    "population",
]

THEME_CUES = {
    "hydrology": ["hydrography", "streams and rivers"],
    "land_cover": ["land cover", "land use"],
    "roads": ["road centerlines", "street network"],
    "elevation": ["elevation model", "DEM"],
    "parcels": ["parcel boundaries", "cadastral"],
    "population": ["census population", "demographic counts"],
}

ACCESS_CUES = {
    "open_download": ["free download", "open data"],
    "request_required": ["request form", "data sharing agreement"],
    "paid_license": ["paid license", "purchase"],
    "unavailable": ["restricted", "discontinued", "not available"],
}

SERIES = {
    "hydrology": [
        "Waterways",
        "Channel File",
        "Drainage Lines",
        "Flow Lines",
        "Creek File",
        "Runoff Lines",
    ],
    "land_cover": [
        "Surface Classes",
        "Mosaic Sheet",
        "Class Grid",
        "Habitat Sheet",
        "Mantle Sheet",
        "Canopy Grid",
    ],
    "roads": [
        "Route File",
        "Transport Lines",
        "Corridor File",
        "Passage Lines",
        "Link File",
        "Way File",
    ],
    "elevation": [
        "Height Grid",
        "Terrain Sheet",
        "Relief File",
        "Altitude Sheet",
        "Contour File",
        "Slope Grid",
    ],
    "parcels": [
        "Lot Fabric",
        "Tract File",
        "Ownership Sheet",
        "Holding Lines",
        "Plat Sheet",
        "Tenure File",
    ],
    "population": [
        "Resident Totals",
        "Headcount Sheet",
        "Inhabitant Grid",
        "People Totals",
        "Settlement Sheet",
        "Household Grid",
    ],
}

TOWNS = [
    "Marlow", "Tern", "Holm", "Linnet", "Osprey", "Harrow", "Quinn", "Belton",
    "Mossley", "Calder", "Redhook", "Venn", "Sable", "Iver", "Quill", "Bram",
    "Pell", "Oram", "Telsin", "Naverly", "Indral", "Calesh", "Morvant", "Dunley",
    "Hast", "Coburn", "Elwick", "Farren", "Gable", "Hollis",
]

AREA_KINDS = [
    "County", "Valley", "Parish", "Basin", "District", "Mesa", "Reach", "Ward",
    "Fen", "Flats",
]

STATE_KINDS = ["State", "Province", "Territory", "Region"]

COUNTRIES = [
    "Valdoria", "Lorvania", "Brenth", "Ostmark", "Quenland", "Harthia", "Sennara",
    "Peldria", "Aldenmar", "Corveth", "Dunwick", "Estran", "Falken", "Gossam",
    "Hent", "Iribe", "Jast", "Korrin",
]

PURPOSES = {
    "hydrology": (
        "The crew is tracing drainage ahead of a bridge replacement and will load a published water database."
    ),
    "land_cover": (
        "A habitat survey needs a published surface classification before field plots are laid out."
    ),
    "roads": (
        "A routing test needs a published transport database so nobody digitizes every corridor by hand."
    ),
    "elevation": (
        "A cut and fill estimate needs a published height database rather than a new flight."
    ),
    "parcels": (
        "An ownership review needs a published lot database before notices go out."
    ),
    "population": (
        "A service area sketch needs a published resident database rather than a door to door tally."
    ),
}

EXTRAS = [
    "The bridge office wants the copy on the shared drive before the Friday review.",
    "Field plots start once the lab confirms the file opens.",
    "The routing desk will not digitize this corridor by hand.",
    "The flight contract stays on hold until the file is in hand.",
    "Mailing labels wait until the lot file is in the case folder.",
    "The clinic siting sketch waits on this file.",
    "The analyst will load the copy into the existing map project.",
    "Accounts will not pay twice for a file the archive already holds.",
    "The crew leaves at dawn and needs the copy on the field laptop.",
    "The reading room will bind the copy into the project folio.",
]

# where, theme role, year delta from the floor, access
# Scales, stale years, blocked copies, and wrong grounds are mixed on purpose.
PLANS = [
    [
        ("decoy", "need", 2, "open_download"),
        ("study", "need", -3, "open_download"),
        ("study", "other", 4, "request_required"),
        ("state", "need", 1, "paid_license"),
        ("country", "need", 3, "unavailable"),
        ("study", "need", 6, "open_download"),
    ],
    [
        ("study", "need", 1, "unavailable"),
        ("country", "other", 2, "open_download"),
        ("state", "need", 0, "request_required"),
        ("decoy", "need", 5, "open_download"),
    ],
    [
        ("country", "need", 4, "paid_license"),
        ("study", "need", -2, "request_required"),
        ("state", "need", 2, "unavailable"),
        ("study", "other", 3, "open_download"),
        ("decoy", "need", 1, "open_download"),
    ],
    [
        ("decoy", "need", 6, "open_download"),
        ("study", "need", -1, "open_download"),
        ("state", "other", 2, "paid_license"),
        ("country", "need", 1, "request_required"),
    ],
    [
        ("study", "need", 2, "unavailable"),
        ("study", "need", 3, "paid_license"),
        ("state", "other", 1, "open_download"),
        ("country", "need", -4, "request_required"),
        ("decoy", "need", 2, "open_download"),
    ],
    [
        ("state", "need", 0, "open_download"),
        ("study", "need", 0, "unavailable"),
        ("country", "need", 2, "paid_license"),
        ("study", "other", 1, "request_required"),
        ("decoy", "need", -1, "open_download"),
    ],
    [
        ("study", "need", 2, "unavailable"),
        ("state", "need", 1, "unavailable"),
        ("country", "need", -2, "open_download"),
        ("decoy", "need", 3, "open_download"),
        ("study", "other", 4, "request_required"),
    ],
    [
        ("country", "need", 1, "open_download"),
        ("study", "need", 2, "paid_license"),
        ("state", "need", 3, "request_required"),
        ("study", "need", -5, "unavailable"),
        ("decoy", "other", 1, "open_download"),
    ],
    [
        ("state", "need", 2, "request_required"),
        ("study", "other", 1, "open_download"),
        ("country", "need", -1, "paid_license"),
        ("decoy2", "need", 4, "open_download"),
        ("study", "need", 5, "unavailable"),
    ],
    [
        ("study", "need", 1, "open_download"),
        ("study", "need", 2, "request_required"),
        ("state", "need", 2, "paid_license"),
        ("country", "other", 3, "open_download"),
        ("decoy", "need", 8, "unavailable"),
        ("state", "need", -6, "open_download"),
    ],
]

OFFSETS = (2, 3, 5, 4, 6, 8)


def digest(seed, n, slot):
    root = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return hashlib.sha256(root + str(slot).encode()).digest()


class Slots:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.slot = 0

    def pick(self, options):
        drawn = digest(self.seed, self.n, self.slot)
        self.slot += 1
        return options[int.from_bytes(drawn[:4], "big") % len(options)]

    def take(self, options, count):
        pool = list(options)
        chosen = []
        for _ in range(count):
            drawn = digest(self.seed, self.n, self.slot)
            self.slot += 1
            idx = int.from_bytes(drawn[:4], "big") % len(pool)
            chosen.append(pool.pop(idx))
        return chosen

    def randint(self, lo, hi):
        drawn = digest(self.seed, self.n, self.slot)
        self.slot += 1
        return lo + int.from_bytes(drawn[:4], "big") % (hi - lo + 1)


def make_name(coverage, theme, release_year, seq, trap):
    series = SERIES[theme][seq]
    offset = OFFSETS[seq] if trap else 0
    return f"{coverage} {series} {release_year - offset}"


def join(lines):
    return "\n".join(line.rstrip() for line in lines).strip() + "\n"


def layout_0(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Clearinghouse note",
        "Letter date 12 April 2026",
        f"Desk of the {country} Mapping Office",
        "",
        purpose,
        EXTRAS[0],
        f"{study_area} lies in {state_name}, and {state_name} lies in {country}.",
        (
            f"Locate an existing geographic information database of {theme_cue} "
            "and obtain a working copy for the project folder."
        ),
        f"The oldest release year the crew will accept is {min_year}.",
        "",
        "The extract below is in catalog order. Each block is one existing database.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.extend([
            f"Database {i}",
            f"Title: {entry['name']}",
            f"Footprint: {entry['coverage']}",
            f"Content: {entry['theme_cue']}",
            f"Release year: {entry['year']}",
            f"How a copy is obtained: {entry['access_cue']}",
            "",
        ])
    return join(lines)


def layout_1(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if not trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Scope memorandum",
        "Sent 3 May 2026",
        f"Office of Regional Surveys, {country}",
        "",
        purpose,
        EXTRAS[1],
        (
            f"The work sits in {study_area}. {study_area} is part of {state_name}, "
            f"and {state_name} is part of {country}."
        ),
        "Please locate the existing geographic information database that fits and obtain a copy for the lab.",
        f"The layer to locate is {theme_cue}.",
        f"Holdings must be from {min_year} onward.",
        "",
        (
            "A title may carry an older series number. The release year is the figure "
            "given as released, not the number inside the title."
        ),
        "Inventory follows in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.append(
            f"Entry {i}. Released in {entry['year']}, this database is titled {entry['name']}. "
            f"Its coverage is {entry['coverage']}. The catalog marks the subject as {entry['theme_cue']} "
            f"and the copy terms as {entry['access_cue']}."
        )
        lines.append("")
    return join(lines)


def layout_2(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Kickoff notes",
        "Notes taken 18 June 2026",
        f"Map unit, {country}",
        "",
        purpose,
        EXTRAS[2],
        (
            f"{study_area} is the ground. It falls inside {state_name}, "
            f"and {state_name} falls inside {country}."
        ),
        (
            "Action for the librarian: locate existing geographic information databases "
            "and obtain the one the project can use."
        ),
        f"The layer they asked for is {theme_cue}.",
        f"Leave aside any edition whose year is under {min_year}.",
        "",
        "Candidate holdings were read in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.append(
            f"Holding {i}. Copy terms {entry['access_cue']}. Edition {entry['year']}. "
            f"Subject {entry['theme_cue']}. Covers {entry['coverage']}. Title {entry['name']}."
        )
    return join(lines)


def layout_3(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if not trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Data management excerpt",
        f"Project file for {country}",
        "Prepared 9 July 2026",
        "",
        purpose,
        EXTRAS[3],
        f"All mapping stays within {study_area}, a part of {state_name} in {country}.",
        (
            f"Locate an existing geographic information database of {theme_cue}, "
            "then obtain a working copy."
        ),
        f"The floor for the edition year is {min_year}, and {min_year} itself still counts.",
        "",
        "Titles can keep a series number from an earlier issue. Trust the edition figure on each record.",
        "Catalog clip, entries in catalog order.",
        "",
    ]
    for entry in entries:
        lines.extend([
            entry["name"],
            f"    coverage {entry['coverage']}",
            f"    subject {entry['theme_cue']}",
            f"    edition {entry['year']}",
            f"    terms {entry['access_cue']}",
            "",
        ])
    return join(lines)


def layout_4(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Interagency letter",
        f"{country} Spatial Archive",
        "Dated 21 August 2026",
        "",
        f"To the {state_name} desk.",
        purpose,
        EXTRAS[4],
        (
            f"We are assembling materials for {study_area}, which is inside {state_name}, "
            f"which is inside {country}."
        ),
        f"We must locate an existing geographic information database of {theme_cue} and obtain it.",
        f"Accept {min_year} and every later release year.",
        "",
        "Appendix of holdings in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.append(
            f"{i}. {entry['name']} | covers {entry['coverage']} | {entry['theme_cue']} | "
            f"updated {entry['year']} | terms {entry['access_cue']}"
        )
    return join(lines)


def layout_5(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if not trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Search log",
        f"Archive room, {country}",
        "Logged 14 September 2026",
        "",
        purpose,
        EXTRAS[5],
        f"The patron ground is {study_area} in {state_name}, and {state_name} is in {country}.",
        (
            f"The desk will locate existing geographic information databases of {theme_cue} "
            "and obtain a usable copy."
        ),
        f"Do not bring in a file released before {min_year}.",
        "",
        (
            "The number printed inside a title is only a series tag. "
            "The release year is the one written after the words release year."
        ),
        "Results were written in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.append(
            f"Result {i}. The page heading reads {entry['name']}. "
            f"Under that heading the footprint is {entry['coverage']}, "
            f"the subject line reads {entry['theme_cue']}, the release year is {entry['year']}, "
            f"and the terms line reads {entry['access_cue']}."
        )
        lines.append("")
    return join(lines)


def layout_6(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Lab intake sheet",
        f"{country} Geographic Lab",
        "Received 2 October 2026",
        "",
        purpose,
        EXTRAS[6],
        f"Job ground {study_area}, located in {state_name}, located in {country}.",
        (
            f"Intake task: locate an existing geographic information database of {theme_cue} "
            "and obtain a working copy for the analyst."
        ),
        f"The vintage must be {min_year} or newer.",
        "",
        "Shelf list in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.append(f"[{i}] {entry['coverage']} -- {entry['name']}")
        lines.append(f"subject {entry['theme_cue']}")
        lines.append(f"terms {entry['access_cue']}")
        lines.append(f"release year {entry['year']}")
        lines.append("")
    return join(lines)


def layout_7(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if not trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Procurement note",
        f"Buyer desk, {country}",
        "Written 19 November 2026",
        "",
        purpose,
        EXTRAS[7],
        f"{study_area} is in {state_name}, and {state_name} is in {country}.",
        (
            f"The buyer will locate an existing geographic information database of {theme_cue} "
            "and obtain a copy under the holder terms."
        ),
        f"A release from {min_year} still qualifies, as does any later release year.",
        "",
        (
            "Where a product title includes a year, that figure is the series tag. "
            "Year of release is stated on its own."
        ),
        "Vendor and archive list, in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.extend([
            f"Item {i}",
            f"Product name: {entry['name']}",
            f"Area covered: {entry['coverage']}",
            f"Described as: {entry['theme_cue']}",
            f"Year of release: {entry['year']}",
            f"Stated terms: {entry['access_cue']}",
            "",
        ])
    return join(lines)


def layout_8(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Field packet cover",
        f"Crew lead copy, {country}",
        "Packet day 7 January 2026",
        "",
        purpose,
        EXTRAS[8],
        f"The traverse stays in {study_area}, within {state_name} and within {country}.",
        (
            f"Crew instruction: locate an existing geographic information database of {theme_cue} "
            "and obtain a copy before departure."
        ),
        f"Anything updated prior to {min_year} is retired for this study.",
        "",
        "Clippings from the catalog, top to bottom, in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.append(
            f"Clipping {i}: terms are {entry['access_cue']}. "
            f"The release year printed on the clipping is {entry['year']}. "
            f"Subject wording is {entry['theme_cue']}. Coverage wording is {entry['coverage']}. "
            f"The title line is {entry['name']}."
        )
        lines.append("")
    return join(lines)


def layout_9(study_area, state_name, country, theme_cue, min_year, purpose, entries, trap):
    if not trap:
        raise SystemExit("layout trap mismatch")
    lines = [
        "Repository cover slip",
        f"{country} Map Repository",
        "Slip date 28 February 2026",
        "",
        purpose,
        EXTRAS[9],
        f"Slip for {study_area}, in {state_name}, in {country}.",
        (
            f"Staff will locate an existing geographic information database of {theme_cue} "
            "and obtain a copy for the reading room."
        ),
        f"Keep releases in {min_year} and the years after it.",
        "",
        (
            "A year inside a title is not the release year. "
            "The release figure sits before the coverage on each row."
        ),
        "Printout of repository rows in catalog order.",
        "",
    ]
    for i, entry in enumerate(entries, 1):
        lines.append(
            f"Row {i}: [{entry['access_cue']}] ({entry['theme_cue']}) release {entry['year']}; "
            f"coverage {entry['coverage']}; title {entry['name']}"
        )
    return join(lines)


LAYOUTS = [
    layout_0,
    layout_1,
    layout_2,
    layout_3,
    layout_4,
    layout_5,
    layout_6,
    layout_7,
    layout_8,
    layout_9,
]


def _boundary(ch):
    return ch == "" or (not ch.isalnum() and ch != "_")


def phrase_present(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        before = text[i - 1] if i else ""
        after = text[end] if end < len(text) else ""
        if _boundary(before) and _boundary(after):
            return True
        start = i + 1


def number_present(text, number):
    phrase = str(number)
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        before = text[i - 1] if i else ""
        after = text[end] if end < len(text) else ""
        if before.isdigit() or after.isdigit() or before == "-":
            start = i + 1
            continue
        return True


def window_has(text, anchor, probe, numeric=False, width=2000):
    start = 0
    while True:
        i = text.find(anchor, start)
        if i < 0:
            return False
        lo = max(0, i - width)
        hi = min(len(text), i + len(anchor) + width)
        chunk = text[lo:hi]
        if numeric:
            ok = number_present(chunk, probe)
        else:
            ok = phrase_present(chunk, probe)
        if ok:
            return True
        start = i + len(anchor)


def all_cues():
    cues = []
    for group in (THEME_CUES, ACCESS_CUES):
        for options in group.values():
            cues.extend(options)
    return cues


ALL_CUES = all_cues()


def cues_found(text):
    return {cue for cue in ALL_CUES if phrase_present(text, cue)}


def audit(text, facts, brief_cue, shown):
    keys = [
        "study_area",
        "state_name",
        "country_name",
        "required_theme",
        "min_year",
        "datasets",
    ]
    if list(facts.keys()) != keys:
        raise SystemExit("fact keys")
    if facts["required_theme"] not in THEME_CUES:
        raise SystemExit("theme enum")
    if brief_cue not in THEME_CUES[facts["required_theme"]]:
        raise SystemExit("brief cue")
    if not isinstance(facts["min_year"], int) or isinstance(facts["min_year"], bool):
        raise SystemExit("min_year type")
    if facts["min_year"] < 1000 or facts["min_year"] > 9999:
        raise SystemExit("min_year width")
    for field in ("study_area", "state_name", "country_name"):
        value = facts[field]
        if not isinstance(value, str) or value.strip() == "" or value != value.strip():
            raise SystemExit("bad string")
        if not phrase_present(text, value):
            raise SystemExit("missing string")
    if not phrase_present(text, brief_cue) or not number_present(text, facts["min_year"]):
        raise SystemExit("missing brief fact")
    if not isinstance(facts["datasets"], list) or not facts["datasets"]:
        raise SystemExit("datasets")
    if len(facts["datasets"]) != len(shown):
        raise SystemExit("shown length")
    item_keys = ["name", "coverage_area", "theme", "release_year", "access"]
    intended = {brief_cue}
    cursor = 0
    for item, show in zip(facts["datasets"], shown):
        if list(item.keys()) != item_keys:
            raise SystemExit("item keys")
        if item["theme"] not in THEME_CUES or item["access"] not in ACCESS_CUES:
            raise SystemExit("item enum")
        if show["theme_cue"] not in THEME_CUES[item["theme"]]:
            raise SystemExit("theme cue map")
        if show["access_cue"] not in ACCESS_CUES[item["access"]]:
            raise SystemExit("access cue map")
        if item["theme"] == facts["required_theme"] and show["theme_cue"] == brief_cue:
            raise SystemExit("cue not swapped")
        if not isinstance(item["release_year"], int) or isinstance(item["release_year"], bool):
            raise SystemExit("year type")
        if item["release_year"] < 1000 or item["release_year"] > 9999:
            raise SystemExit("year width")
        for field in ("name", "coverage_area"):
            value = item[field]
            if not isinstance(value, str) or value.strip() == "" or value != value.strip():
                raise SystemExit("bad item string")
            if not phrase_present(text, value):
                raise SystemExit("missing item string")
        if not phrase_present(text, show["theme_cue"]) or not phrase_present(text, show["access_cue"]):
            raise SystemExit("missing cue")
        if not number_present(text, item["release_year"]):
            raise SystemExit("missing year")
        if not window_has(text, item["name"], show["theme_cue"]):
            raise SystemExit("theme far")
        if not window_has(text, item["name"], show["access_cue"]):
            raise SystemExit("access far")
        if not window_has(text, item["name"], item["release_year"], numeric=True):
            raise SystemExit("year far")
        found_at = text.find(item["name"], cursor)
        if found_at < 0:
            raise SystemExit("name order")
        cursor = found_at + len(item["name"])
        intended.add(show["theme_cue"])
        intended.add(show["access_cue"])
    found = cues_found(text)
    if found - intended:
        raise SystemExit("extra cues")
    if intended - found:
        raise SystemExit("intended cues missing")


def build(seed, index):
    layout_i = index % len(PLANS)
    theme = THEMES[index % len(THEMES)]
    other = THEMES[(index + 3) % len(THEMES)]
    slots = Slots(seed, index)
    study_town, state_town, decoy_town, decoy2_town, _spare = slots.take(TOWNS, 5)
    study_area = study_town + " " + slots.pick(AREA_KINDS)
    state_name = state_town + " " + slots.pick(STATE_KINDS)
    decoy = decoy_town + " " + slots.pick(AREA_KINDS)
    decoy2 = decoy2_town + " " + slots.pick(AREA_KINDS)
    country = slots.pick(COUNTRIES)
    min_year = slots.randint(2010, 2015)
    trap = index % 2 == 1
    brief_cue = slots.pick(THEME_CUES[theme])
    alternate = THEME_CUES[theme][0]
    if alternate == brief_cue:
        alternate = THEME_CUES[theme][1]
    places = {
        "study": study_area,
        "state": state_name,
        "country": country,
        "decoy": decoy,
        "decoy2": decoy2,
    }
    seen_access = {}
    datasets = []
    shown = []
    for seq, (where, which, delta, access) in enumerate(PLANS[layout_i]):
        data_theme = theme if which == "need" else other
        if data_theme == theme:
            data_cue = alternate
        else:
            data_cue = slots.pick(THEME_CUES[data_theme])
        if access == "unavailable":
            access_cue = ACCESS_CUES["unavailable"][(index * 2 + seq) % 3]
        elif access == "request_required":
            access_cue = ACCESS_CUES["request_required"][index % 2]
        elif access == "paid_license":
            access_cue = ACCESS_CUES["paid_license"][index % 2]
        else:
            access_cue = slots.pick(ACCESS_CUES[access])
            if access in seen_access and access_cue == seen_access[access]:
                options = ACCESS_CUES[access]
                access_cue = options[(options.index(access_cue) + 1) % len(options)]
            seen_access.setdefault(access, access_cue)
        year = min_year + delta
        coverage = places[where]
        name = make_name(coverage, data_theme, year, seq, trap)
        datasets.append({
            "name": name,
            "coverage_area": coverage,
            "theme": data_theme,
            "release_year": year,
            "access": access,
        })
        shown.append({
            "name": name,
            "coverage": coverage,
            "theme_cue": data_cue,
            "year": year,
            "access_cue": access_cue,
        })
    facts = {
        "study_area": study_area,
        "state_name": state_name,
        "country_name": country,
        "required_theme": theme,
        "min_year": min_year,
        "datasets": datasets,
    }
    text = LAYOUTS[layout_i](
        study_area=study_area,
        state_name=state_name,
        country=country,
        theme_cue=brief_cue,
        min_year=min_year,
        purpose=PURPOSES[theme],
        entries=shown,
        trap=trap,
    )
    audit(text, facts, brief_cue, shown)
    ident = f"v-t512-{index:02d}"
    return {
        "id": ident,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def fold_input(text):
    return " ".join(text.lower().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    rows = [build(args.seed, index) for index in range(args.per_task)]
    seen_inputs = set()
    seen_ids = set()
    for row in rows:
        folded = fold_input(row["input"])
        if folded in seen_inputs or row["id"] in seen_ids:
            raise SystemExit("duplicate row")
        seen_inputs.add(folded)
        seen_ids.add(row["id"])
        if row["sample_no"] != SAMPLE_NO or "expected" in row:
            raise SystemExit("bad row")
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
