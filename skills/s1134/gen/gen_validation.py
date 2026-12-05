import argparse
import hashlib
import json
import sys

# Blind validation cases for a desktop publisher reading a proof monitor.
SAMPLE_NO = 1134
NL = chr(10)

PLACES = [
    "Cinder Wharf", "Red Lantern", "Moss Street", "Holly Court", "Birch Market",
    "Cedar Arcade", "Ivy Landing", "Copper Kettle", "Amber Yard", "Little Heron",
    "Glass Orchard", "Kindling Row", "Marble Annex", "Saffron Depot", "Quiet Harbor",
    "North Lantern", "Blue Finch", "Old Tramway", "River Basket", "Yellow Loom",
]
PUBS = [
    "Weekly Menu", "Civic Almanac", "County Circular", "Market Playbill", "Garden Cookbook",
    "Visitor Directory", "Season Brochure", "Choir Booklet", "Trail Pamphlet", "Museum Guide",
    "School Program", "Club Roster", "Fair Catalog", "Chapel Bulletin", "Harbor Handbook",
    "Workshop Flyer", "Library Calendar", "Clinic Booklet", "Theatre Insert", "Campus Mapbook",
]
PEOPLE = [
    "Ada Pell", "Nils Crowe", "Ruth Keene", "Omar Voss", "Lena Cho",
    "Paul Ives", "Mina Solt", "Evan Brock", "Cora Ng", "Seth Adler",
    "June Holt", "Theo Marsh", "Willa Kent", "Hugo Pell", "Ivy Ramon",
    "Bess Calder", "Ned Okada", "Cleo Brant", "Rosa Nguyen", "Earl Pym",
]
BAYS = [
    "north viewing bay", "east viewing bay", "loft viewing bay", "river viewing desk",
    "oak viewing desk", "mill viewing room", "south viewing table", "west light table",
    "annex viewing room", "clock room desk",
]
PAPERS = [
    "uncoated book stock", "silk cover stock", "smooth text stock",
    "cream offset stock", "recycled book stock", "bright white text",
]
INKS = ["soy ink", "carbon ink", "standard black ink"]
SHIFTS = ["morning", "afternoon", "evening", "overnight"]
RUNS = ["800", "1,200", "2,500", "4,200", "6,400", "12,000"]
SLIPS = [
    "alpha", "bravo", "cedar", "delta", "echo", "foxtrot", "ginger", "hazel",
    "ivory", "jasper", "kelp", "linen", "maple", "noble", "olive", "pebble",
    "quartz", "rowan", "sable", "topaz", "umber", "violet", "willow", "yarrow",
    "zircon", "amber", "birch", "coral", "dune", "fern", "grove", "heath",
]
PREFIXES = ["QW", "HX", "LN", "VT", "KD", "SJ", "RF", "YC", "BM", "GT"]
ELEMENTS = {
    "image_ppi": [
        "Opening picture", "Street banner", "Window scene", "Corner mark",
        "Catalog plate", "Route drawing", "Nameplate art",
    ],
    "margin_mm": [
        "Story column", "Gutter band", "Side panel", "Grid frame",
        "Note column", "Index band",
    ],
    "font_size_pt": [
        "Reading text", "Title letters", "Quote line", "Price line",
        "Note letters", "Spine letters",
    ],
    "bleed_mm": [
        "Trim edge", "Outer edge", "Panel edge", "Sheet edge", "Flap edge",
    ],
}
STAGE_CUES = {
    "draft": ["draft", "FPO", "rough layout"],
    "first_proof": ["first proof", "proof 1"],
    "final_proof": ["final proof", "final"],
}
PROP_CUES = {
    "image_ppi": ["image resolution (ppi)", "effective ppi"],
    "margin_mm": ["inside margin (mm)", "margin"],
    "font_size_pt": ["body type size (pt)", "font size"],
    "bleed_mm": ["bleed (mm)", "bleed"],
}
FB_CUES = {
    "approved": ["approved", "signed off", "OK as is"],
    "change_requested": ["change requested", "please revise", "revise"],
    "no_comment": ["no comment", "no feedback"],
}
SCENARIOS = [
    [
        {"page": 6, "stage": "first_proof", "prop": "image_ppi", "rel": "ppi_barely", "fb": "approved"},
    ],
    [
        {"page": 1, "stage": "draft", "prop": "image_ppi", "rel": "ppi_low", "fb": "no_comment"},
        {"page": 1, "stage": "draft", "prop": "margin_mm", "rel": "margin_under", "fb": "approved"},
    ],
    [
        {"page": 4, "stage": "final_proof", "prop": "bleed_mm", "rel": "bleed_over", "fb": "approved"},
        {"page": 5, "stage": "first_proof", "prop": "font_size_pt", "rel": "font_equal", "fb": "change_requested"},
    ],
    [
        {"page": 2, "stage": "first_proof", "prop": "image_ppi", "rel": "ppi_over", "fb": "no_comment"},
        {"page": 3, "stage": "final_proof", "prop": "bleed_mm", "rel": "bleed_equal", "fb": "approved"},
        {"page": 8, "stage": "draft", "prop": "font_size_pt", "rel": "font_equal", "fb": "no_comment"},
    ],
    [
        {"page": 7, "stage": "draft", "prop": "bleed_mm", "rel": "bleed_under", "fb": "change_requested"},
    ],
    [
        {"page": 2, "stage": "draft", "prop": "image_ppi", "rel": "ppi_low", "fb": "change_requested"},
        {"page": 3, "stage": "final_proof", "prop": "margin_mm", "rel": "margin_equal", "fb": "approved"},
        {"page": 3, "stage": "first_proof", "prop": "bleed_mm", "rel": "bleed_equal", "fb": "change_requested"},
    ],
    [
        {"page": 10, "stage": "first_proof", "prop": "font_size_pt", "rel": "font_half", "fb": "approved"},
        {"page": 11, "stage": "final_proof", "prop": "bleed_mm", "rel": "bleed_frac", "fb": "no_comment"},
    ],
    [
        {"page": 5, "stage": "final_proof", "prop": "margin_mm", "rel": "margin_over", "fb": "approved"},
        {"page": 5, "stage": "first_proof", "prop": "image_ppi", "rel": "ppi_equal", "fb": "change_requested"},
    ],
    [
        {"page": 3, "stage": "draft", "prop": "margin_mm", "rel": "margin_neg", "fb": "no_comment"},
        {"page": 4, "stage": "first_proof", "prop": "font_size_pt", "rel": "font_equal", "fb": "approved"},
        {"page": 4, "stage": "final_proof", "prop": "margin_mm", "rel": "margin_equal", "fb": "change_requested"},
    ],
    [
        {"page": 9, "stage": "final_proof", "prop": "font_size_pt", "rel": "font_under", "fb": "approved"},
        {"page": 2, "stage": "first_proof", "prop": "bleed_mm", "rel": "bleed_over", "fb": "no_comment"},
        {"page": 4, "stage": "draft", "prop": "image_ppi", "rel": "ppi_low", "fb": "approved"},
    ],
]
LINES = [
    "Diary line {id}: the operator viewed the monitor and saw the {element} on folio {page_s}. The pass on the bezel was {stage_cue}. The glass reported {prop_cue} reading {shown_s}. The job instructions, kept in the jacket beside the screen, ask the file to carry {required_s}. The reviewer note on that line says {fb_cue}.",
    "Minute for line {id}: the reviewer wrote {fb_cue} before the room discussed the {element}. Folio {page_s} stayed on the monitor. The bezel named the pass as {stage_cue}. The written instructions set {prop_cue} to the figure {required_s}, while the visual on the monitor put that same check at {shown_s}.",
    "Binder card {id} leads with the check {prop_cue}. Work in progress on the monitor showed {shown_s} for the {element}. The jacket instructions call the target {required_s}. That element sits on folio {page_s}, and the pass stamp reads {stage_cue}. Client handwriting on the card says {fb_cue}.",
    "About line {id}, please treat the {element} on folio {page_s} as belonging to the {stage_cue} pass. I viewed the monitor, where {prop_cue} stood near {shown_s}, and I read the instructions, which cite {required_s} for that same check. My feedback on the line is {fb_cue}.",
    "Hold memo {id} covers the {element} on folio {page_s}. The pass stamp is {stage_cue}. A screen capture of the work in progress lists {prop_cue} beside {shown_s}. The instruction sheet lists {required_s} beside that same check. The returned slip says {fb_cue}.",
    "Board copy {id} starts from the reviewer, who wrote {fb_cue}, then names the {stage_cue} pass for the {element}. Folio {page_s} stayed on the monitor while the room read {prop_cue}. The glowing figures were {shown_s} on the glass and {required_s} in the instructions.",
    "Calendar cell {id} records the {element} on folio {page_s}, opened during the {stage_cue} pass. A monitor check of the work in progress logged {prop_cue} at the figure {shown_s}. The instruction card logged {required_s}. Feedback copied into the cell says {fb_cue}.",
    "The note cites line {id} and the {element}. The {stage_cue} pass was on the screen when the monitor was viewed. The instructions quote {prop_cue} as needing {required_s}. The visual on the monitor instead presented {shown_s}. The folio cited is {page_s}. The feedback line says {fb_cue}.",
    "Traveler row {id} walks the desk through the {element} after the monitor view. The pass recorded underneath is {stage_cue}. On the glass, {prop_cue} came up {shown_s}. The instruction column came up {required_s}. The folio column came up {page_s}. Handwritten feedback came up {fb_cue}.",
    "Discrepancy {id} records reviewer words: {fb_cue}. It stays with the {element}. The process pass printed on the strip is {stage_cue}. The monitor visual for the work in progress shows {prop_cue} followed by {shown_s}. The instruction visual is followed by {required_s}. The strip folio is followed by {page_s}.",
]
HEADS = [
    (
        "{title}",
        "{bay}, {shift} shift, operator {person}.",
        "Diary kept while the desktop publisher viewed the monitor for a visual representation of work in progress.",
        "Packet mark {slip}. Press length {run} copies. Stock: {paper}. Ink: {ink}.",
    ),
    (
        "Art-room minutes",
        "Operator {person} opened the meeting at the {bay} during the {shift} shift.",
        "Jacket under discussion: {title}.",
        "The group looked at the monitor so the work in progress could be seen, and they had the instructions and the feedback on the table.",
        "Packet mark {slip}. Stock {paper}, ink {ink}, press length {run} copies.",
    ),
    (
        "Viewing-room binder",
        "Tab label: {title}",
        "{person} worked the {shift} shift at the {bay}.",
        "The binder records a monitor view of the work in progress.",
        "Packet mark {slip}. {paper} with {ink}. Press length {run} copies.",
    ),
    (
        "Letter from the client desk",
        "To the layout desk, from {person}.",
        "This letter is about {title}.",
        "I viewed the monitor for a visual representation of the work in progress during the {shift} shift at the {bay}.",
        "Packet mark {slip}. We are printing {run} copies on {paper} using {ink}.",
    ),
    (
        "Prepress hold memo",
        "Hold placed by {person} on the {shift} shift at the {bay}.",
        "Jacket: {title}.",
        "The memo follows a monitor view of the work in progress.",
        "Packet mark {slip}. Run length {run} copies, {paper}, {ink}.",
    ),
    (
        "Chalkboard transcription",
        "Room: {bay}. Shift: {shift}. Writer: {person}.",
        "Heading on the board: {title}.",
        "The board copies what was viewed on the monitor, including the work in progress.",
        "Packet mark {slip}. Copies ordered: {run}, on {paper}, {ink}.",
    ),
    (
        "Production calendar",
        "Column for the screen check. Clerk {person}, {shift} shift, {bay}.",
        "Job named on the calendar: {title}.",
        "Each cell comes from a monitor view of the work in progress.",
        "Packet mark {slip}. Calendar note: {run} copies on {paper}, {ink}.",
    ),
    (
        "Note from the viewing room to the layout desk",
        "Writer {person}. Place {bay}. {shift} shift.",
        "About {title}.",
        "The note records a monitor view of the work in progress, plus the instructions and the feedback.",
        "Packet mark {slip}. {paper}, {ink}, length {run} copies.",
    ),
    (
        "Press traveler",
        "Screen column filled by {person} on the {shift} shift at the {bay}.",
        "Traveler for {title}.",
        "The column was filled while the monitor showed a visual representation of the work in progress.",
        "Packet mark {slip}. Traveler run {run} copies. {paper}. {ink}.",
    ),
    (
        "Quality-desk discrepancy sheet",
        "Entered by {person} at the {bay} on the {shift} shift.",
        "Sheet for {title}.",
        "The sheet collects a monitor view of the work in progress together with instructions and feedback.",
        "Packet mark {slip}. Sheet run {run} copies on {paper} using {ink}.",
    ),
]
ASIDES = [
    "A pencil line higher on the diary was struck through and the digits were scratched out.",
    "Coffee dried on the corner of the minutes.",
    "A paper clip holds an older cover that is not part of this jacket.",
    "The writer stopped to view the monitor a second time.",
    "Spare bulbs on the shelf were 41, 43, and 47.",
    "Chalk dust covers the tray.",
    "The cell was copied from a verbal readout after the lamp flickered.",
    "The note was sent after the viewing and before the file was touched.",
    "A grease pencil tick sits in the corner with no figure beside it.",
    "These lines follow the jacket order, which is not the folio order.",
]
TAILS = [
    "After the viewing, modifications are made in the layout file only where the screen, the instructions, or the feedback make them necessary.",
    "The meeting closed by sending the jacket back for modifications where the monitor, the instructions, or the feedback require them.",
    "The binder goes back to the layout desk so modifications can be made as necessary.",
    "I am sending this letter so the layout desk can make modifications as necessary.",
    "Release the hold only after any necessary modifications are in the layout file.",
    "Wipe the board once the layout file has the necessary modifications.",
    "The calendar cell stays open until necessary modifications are saved.",
    "Please make the necessary modifications in the layout file and view the monitor again.",
    "The traveler stays with the jacket until necessary modifications are done.",
    "The quality desk keeps this sheet until necessary modifications are in the file.",
]


def mix(seed, tag):
    digest = hashlib.sha256(f"{seed}-{tag}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def as_num(number):
    if isinstance(number, float) and number.is_integer():
        return int(number)
    return number


def as_text(number):
    number = as_num(number)
    if isinstance(number, int):
        return str(number)
    return f"{number:.2f}".rstrip("0").rstrip(".")


def pair(rel, salt):
    if rel == "ppi_barely":
        required = (200, 240, 300, 350)[salt % 4]
        return required - 1, required
    if rel == "ppi_low":
        required = (200, 300, 350)[salt % 3]
        return 72, required
    if rel == "ppi_over":
        required = (150, 200, 300)[salt % 3]
        return required + (40, 80)[salt % 2], required
    if rel == "ppi_equal":
        required = (200, 300, 350)[salt % 3]
        return required, required
    if rel == "margin_over":
        required = (10, 12, 15)[salt % 3]
        return required + (2, 3)[salt % 2], required
    if rel == "margin_under":
        required = (12, 15, 18, 20)[salt % 4]
        return required - (1, 2)[salt % 2], required
    if rel == "margin_equal":
        required = (10, 12, 15, 18)[salt % 4]
        return required, required
    if rel == "margin_neg":
        required = (12, 15, 18)[salt % 3]
        return (-2, -5)[salt % 2], required
    if rel == "font_half":
        required = (9, 10, 11, 12)[salt % 4]
        return required + 0.5, required
    if rel == "font_equal":
        required = (8, 9, 10, 11, 12)[salt % 5]
        return required, required
    if rel == "font_under":
        required = (11, 12, 14)[salt % 3]
        return required - (1, 2)[salt % 2], required
    if rel == "bleed_over":
        required = (3, 5)[salt % 2]
        return required + (1, 2)[salt % 2], required
    if rel == "bleed_under":
        required = (3, 5)[salt % 2]
        return 0, required
    if rel == "bleed_equal":
        required = (3, 5, 6)[salt % 3]
        return required, required
    if rel == "bleed_frac":
        return 2.5, 3
    raise KeyError(rel)


def slip_words(index):
    primary = SLIPS[index % len(SLIPS)]
    if index < len(SLIPS):
        return primary
    extra = SLIPS[(index // len(SLIPS)) % len(SLIPS)]
    return primary + " " + extra


def pick_cue(table, value, salt):
    choices = table[value]
    return choices[salt % len(choices)]


def make_id(seed, row_index, item_index, used):
    salt = mix(seed, str(row_index) + "-" + str(item_index) + "-id")
    bump = 0
    while bump < 700:
        prefix = PREFIXES[(salt + bump) % len(PREFIXES)]
        serial = 21 + ((salt // 10 + bump) % 70)
        ident = prefix + "-" + str(serial).zfill(2)
        if ident not in used:
            used.add(ident)
            return ident
        bump += 1
    raise RuntimeError("id space")


def take_element(prop, salt, used):
    choices = ELEMENTS[prop]
    bump = 0
    while bump < len(choices):
        name = choices[(salt + bump) % len(choices)]
        if name not in used:
            used.add(name)
            return name
        bump += 1
    raise RuntimeError("elements")


def process_line(stages):
    if len(set(stages)) >= 2:
        return "The monitor was viewed throughout the process, with the instructions and the feedback kept beside the screen, and modifications are made only as necessary."
    return "The monitor was viewed at this point in the process, with the instructions and the feedback kept beside the screen, and modifications are made only as necessary."


def build_row(seed, index):
    layout = index % 10
    spec = SCENARIOS[layout]
    base = mix(seed, "base")
    title = PLACES[(base + index) % len(PLACES)] + " " + PUBS[(base + index * 3) % len(PUBS)]
    meta = {
        "title": title,
        "person": PEOPLE[(base + index) % len(PEOPLE)],
        "bay": BAYS[(base + index * 2) % len(BAYS)],
        "paper": PAPERS[(base + index) % len(PAPERS)],
        "ink": INKS[(base + index) % len(INKS)],
        "shift": SHIFTS[(base + index) % len(SHIFTS)],
        "run": RUNS[(base + index) % len(RUNS)],
        "slip": slip_words(index),
    }
    used_ids = set()
    used_elements = set()
    facts_items = []
    paragraphs = []
    stages = []
    item_index = 0
    while item_index < len(spec):
        raw = spec[item_index]
        salt = mix(seed, str(index) + "-" + str(item_index) + "-pick")
        shown, required = pair(raw["rel"], mix(seed, str(index) + "-" + str(item_index) + "-rel"))
        shown = as_num(shown)
        required = as_num(required)
        element = take_element(raw["prop"], salt, used_elements)
        ident = make_id(seed, index, item_index, used_ids)
        stage_cue = pick_cue(STAGE_CUES, raw["stage"], mix(seed, str(index) + "-" + str(item_index) + "-stage"))
        prop_cue = pick_cue(PROP_CUES, raw["prop"], mix(seed, str(index) + "-" + str(item_index) + "-prop"))
        fb_cue = pick_cue(FB_CUES, raw["fb"], mix(seed, str(index) + "-" + str(item_index) + "-fb"))
        facts_items.append({
            "item_id": ident,
            "page": raw["page"],
            "element": element,
            "stage": raw["stage"],
            "property": raw["prop"],
            "shown_value": shown,
            "required_value": required,
            "feedback": raw["fb"],
        })
        stages.append(raw["stage"])
        paragraphs.append(LINES[layout].format(
            id=ident,
            element=element,
            page_s=str(raw["page"]),
            stage_cue=stage_cue,
            prop_cue=prop_cue,
            shown_s=as_text(shown),
            required_s=as_text(required),
            fb_cue=fb_cue,
        ))
        item_index += 1
    meta["process"] = process_line(stages)
    head = NL.join(HEADS[layout]).format(**meta)
    aside = ASIDES[layout]
    tail = TAILS[layout]
    if layout % 2 == 0:
        parts = [head, aside, meta["process"], *paragraphs, tail]
    else:
        parts = [head, *paragraphs, aside, meta["process"], tail]
    return {
        "id": "v-1134-" + str(index).zfill(2),
        "sample_no": SAMPLE_NO,
        "input": (NL + NL).join(parts),
        "facts": {"job_title": title, "items": facts_items},
    }


def build(seed, count):
    if count < 0:
        count = 0
    rows = []
    index = 0
    while index < count:
        rows.append(build_row(seed, index))
        index += 1
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row))
        sys.stdout.write(NL)


if __name__ == "__main__":
    main()
