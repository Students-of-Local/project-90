import argparse
import hashlib
import json
import sys

SAMPLE_NO = 285

CUES = {
    "architecture_decision": ["design decision", "we decided", "chosen because"],
    "interface_contract": ["interface contract", "API endpoint", "message format"],
    "data_model": ["data model", "table schema", "record layout"],
    "prerequisite": ["prerequisite", "must be present before install"],
    "install_step": ["install step", "run the installer", "deploy the package"],
    "configuration_step": ["configuration step", "edit the config file", "set the parameter"],
    "verification_step": ["verification step", "smoke test", "confirm after install"],
    "support_contact": ["support contact", "on-call owner", "escalate to"],
    "capacity_limit": ["capacity limit", "sizing", "maximum of"],
    "known_issue": ["known issue", "workaround"],
    "recovery_info": ["backup", "restore procedure", "recovery"],
}

FRAMES = {
    "design decision": "The review board recorded a design decision for {s} and kept one writer on the log.",
    "we decided": "During the review we decided that {s} stays in the main service.",
    "chosen because": "The shape used for {s} was chosen because a second network hop added delay.",
    "interface contract": "Partners signed the interface contract covering {s} with one payload and one ack.",
    "API endpoint": "Callers reach {s} through the API endpoint published for this cut.",
    "message format": "The message format on {s} is a versioned JSON object.",
    "data model": "The data model for {s} gained a status column and a foreign key.",
    "table schema": "The updated table schema for {s} adds an index on the status column.",
    "record layout": "The record layout of {s} is length-prefixed text.",
    "prerequisite": "Hosts fail the window when the prerequisite named {s} is absent.",
    "must be present before install": "Ops wrote that {s} must be present before install on every target host.",
    "install step": "The install step that follows covers {s} and is done one host at a time.",
    "run the installer": "On each host run the installer that lays down {s}.",
    "deploy the package": "The pipeline will deploy the package that carries {s}.",
    "configuration step": "One configuration step still open covers {s} and it differs by environment.",
    "edit the config file": "Next the crew will edit the config file so that {s} matches the site.",
    "set the parameter": "Then set the parameter that governs {s} to the site value.",
    "verification step": "The verification step for this cut checks {s} from the jump host.",
    "smoke test": "Run a smoke test against {s} and record the result on the ticket.",
    "confirm after install": "After the hosts come back confirm after install that {s} answers.",
    "support contact": "The support contact for {s} is the desk listed on the rota.",
    "on-call owner": "The on-call owner for {s} rotates every Monday.",
    "escalate to": "When {s} pages escalate to the desk lead.",
    "capacity limit": "Testing hit the capacity limit on {s} during the last peak drill.",
    "sizing": "The sizing for {s} follows last quarter load.",
    "maximum of": "The cap on {s} is a maximum of {n} per node.",
    "known issue": "There is a known issue with {s} right after a restart.",
    "workaround": "Until the next cut the workaround for {s} is to restart the worker once.",
    "backup": "Take a backup of {s} before the window opens.",
    "restore procedure": "The restore procedure for {s} was rehearsed last month.",
    "recovery": "A full recovery of {s} is still a manual job.",
}

TAILS = {
    "architecture_decision": "The diagram sits in the shared folder.",
    "interface_contract": "Partners heard it on the last call.",
    "data_model": "Keys are listed on the shared diagram.",
    "prerequisite": "Missing pieces stop the window.",
    "install_step": "Use the service account on each host.",
    "configuration_step": "Keep the previous file beside the new one.",
    "verification_step": "Expect a green status before signoff.",
    "support_contact": "The rota changes each month.",
    "capacity_limit": "Do not go past it without a new drill.",
    "known_issue": "A fix is aimed at the next cut.",
    "recovery_info": "The rehearsal took about an hour.",
}

DIST = {
    "design decision": "A crossed-out margin note mentions a design decision that was rejected.",
    "we decided": "An older struck-through line says we decided on a different split.",
    "chosen because": "A rejected option was chosen because it was familiar and that line is struck through.",
    "interface contract": "Ignore the stale interface contract scribbled below the line.",
    "API endpoint": "A stale API endpoint in the margin is not part of this note.",
    "message format": "A discarded message format is scribbled underneath.",
    "data model": "A rejected data model is crossed out underneath.",
    "table schema": "An old table schema in the margin is not this note.",
    "record layout": "A discarded record layout sits underneath and is crossed out.",
    "prerequisite": "A stray prerequisite in the margin belongs to another ticket.",
    "must be present before install": "Someone wrote that a library must be present before install and then crossed it out.",
    "install step": "A rejected install step is crossed out underneath.",
    "run the installer": "A margin line says run the installer twice and it is struck through.",
    "deploy the package": "A discarded line says deploy the package early and it is struck through.",
    "configuration step": "A rejected configuration step is crossed out below.",
    "edit the config file": "A margin scribble says edit the config file twice and then it is crossed out.",
    "set the parameter": "A rejected line says set the parameter to 0 and it is struck through.",
    "verification step": "A discarded verification step is crossed out below.",
    "smoke test": "A margin scribble says smoke test the old host and it is struck through.",
    "confirm after install": "Someone wrote confirm after install on the old host and then crossed it out.",
    "support contact": "A stale support contact in the margin is not this note.",
    "on-call owner": "An old on-call owner is scribbled below and crossed out.",
    "escalate to": "A rejected line says escalate to the vendor and it is struck through.",
    "capacity limit": "A discarded capacity limit is crossed out underneath.",
    "sizing": "An old sizing figure in the margin is struck through.",
    "maximum of": "A rejected maximum of 9 is scribbled below and crossed out.",
    "known issue": "A stale known issue in the margin belongs to another ticket.",
    "workaround": "A discarded workaround is crossed out underneath.",
    "backup": "A margin word backup was crossed out and is not this note.",
    "restore procedure": "A stale restore procedure underneath is crossed out.",
    "recovery": "A discarded recovery line is crossed out underneath.",
}

SUBJECTS = {
    "architecture_decision": ["billing queue", "event bus", "session cache", "audit trail", "read replica", "retry policy", "tenant split", "fanout path", "blob tier", "clock source"],
    "interface_contract": ["order intake", "status feed", "partner hook", "stock lookup", "pay callback", "report pull", "directory sync", "lane tracking", "rate quote", "token exchange"],
    "data_model": ["customer profile", "invoice header", "shipment ledger", "asset register", "claim history", "price book", "account tree", "stock movement", "work ticket", "dose index"],
    "prerequisite": ["java 17 runtime", "postgres client", "service account", "open port 443", "root certificate", "storage mount", "time sync", "dns alias", "license file", "vault token"],
    "install_step": ["gateway package", "scheduler unit", "worker image", "migration bundle", "agent binary", "web front", "cache node", "broker unit", "report module", "batch loader"],
    "configuration_step": ["certificate path", "log level", "pool size", "queue depth", "idle timeout", "proxy host", "retention days", "flag set", "mail relay", "worker count"],
    "verification_step": ["health route", "runner start", "login page", "round trip", "queue drain", "report render", "chain check", "lag check", "schedule fire", "audit write"],
    "support_contact": ["night shift", "platform desk", "billing crew", "vendor desk", "network group", "data crew", "weekend rota", "security desk", "release lead", "field crew"],
    "capacity_limit": ["open sessions", "daily volume", "upload bytes", "queue length", "tenant count", "call rate", "disk quota", "report rows", "batch minutes", "node count"],
    "known_issue": ["slow first login", "stale cache", "duplicate alerts", "zone drift", "export stall", "blank header", "orphan locks", "retry storm", "skewed clock", "short names"],
    "recovery_info": ["nightly dump", "snapshot set", "offsite copy", "config archive", "message journal", "hot replica", "cold standby", "log archive", "cert store", "job history"],
}

SKELETON = [
    ["architecture_decision", "interface_contract", "prerequisite", "support_contact", "recovery_info"],
    ["interface_contract", "install_step", "capacity_limit"],
    ["data_model", "configuration_step", "known_issue"],
    ["architecture_decision", "verification_step", "support_contact"],
    ["interface_contract", "prerequisite", "known_issue", "install_step"],
    ["data_model", "recovery_info"],
    ["architecture_decision", "verification_step", "capacity_limit"],
    ["interface_contract", "configuration_step"],
    ["install_step", "known_issue", "support_contact"],
    ["data_model"],
]

P1 = ["Ashford", "Bramley", "Cinder", "Dunlow", "Elkton", "Farrier", "Graylock", "Halden", "Iverson", "Jasper"]
P2 = ["Civic Works", "Harbor Trust", "Inland Mills", "Parcel Union", "Ridge Clinic", "Stone Mutual"]
P3 = ["Case Router", "Dose Registry", "Fleet Board", "Gate Keeper", "Lane Planner", "Meter Hub"]
FIRST = ["Willa", "Soren", "Petra", "Callum", "Ida", "Hugo", "Nia", "Omar", "Leif", "Esme"]
LAST = ["Croft", "Hale", "Pell", "Voss", "Breen", "Kline", "Archer", "Doyle", "Shah", "Berg"]
PLACES = ["Red Cedar yard", "Milltown dock", "Quarry Hill", "Low Bend", "Pine Switch", "West Siding", "Cold Harbor", "Dry Lake"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PREFIXES = ["B", "C", "D", "F", "G", "K", "M", "P", "Q", "W", "X", "Y"]
CAPS = [40, 80, 120, 250, 400, 800, 1500, 2400]
PURPOSES = [
    "File these yard notes into the design specification, the installation instructions, and the other system information.",
    "These register rows are what gets filed into the design specification, the installation instructions, and the other system information.",
    "The docs desk will file this message into the design specification, the installation instructions, and the other system information.",
    "The scribe will file these minutes into the design specification, the installation instructions, and the other system information.",
    "File these form fields into the design specification, the installation instructions, and the other system information.",
    "File these chat lines into the design specification, the installation instructions, and the other system information.",
    "File the appendix into the design specification, the installation instructions, and the other system information.",
    "File this letter into the design specification, the installation instructions, and the other system information.",
    "File this checklist into the design specification, the installation instructions, and the other system information.",
    "File these block entries into the design specification, the installation instructions, and the other system information.",
]
ENDINGS = [
    "End of yard notebook.",
    "End of register export.",
    "End of message.",
    "End of minutes.",
    "End of form.",
    "End of channel log.",
    "End of appendix.",
    "End of letter.",
    "End of checklist.",
    "End of block notes.",
]


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


class Bag:
    def __init__(self, seed, row):
        self.seed = str(seed)
        self.n = row * 1000

    def draw(self, mod):
        value = draw(self.seed, self.n) % mod
        self.n += 1
        return value


def boundary(text, at, length):
    before = text[at - 1] if at else " "
    after_at = at + length
    after = text[after_at] if after_at < len(text) else " "
    return not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_")


def find_phrase(text, phrase, ignore_case=False):
    if not phrase or not phrase.strip():
        return -1
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return -1
        if boundary(text, at, len(phrase)):
            return at
        start = at + 1


def earliest_kind(text):
    best_at = None
    best = None
    for kind, cues in CUES.items():
        for cue in cues:
            at = find_phrase(text, cue, True)
            if at >= 0 and (best_at is None or at < best_at):
                best_at = at
                best = kind
    return best


def csv_cell(value):
    if any(ch in value for ch in ",\"\n"):
        return '"' + value.replace('"', '""') + '"'
    return value


def take_name(bag, used_names):
    name = None
    for _ in range(80):
        name = f"{P1[bag.draw(len(P1))]} {P2[bag.draw(len(P2))]} {P3[bag.draw(len(P3))]}"
        if name not in used_names:
            used_names.add(name)
            return name
    name = (name or "Ashford Civic Works Case Router") + " Wing"
    while name in used_names:
        name += " Wing"
    used_names.add(name)
    return name


def take_subject(bag, kind, used):
    pool = [s for s in SUBJECTS[kind] if earliest_kind(s) is None]
    start = bag.draw(len(pool))
    for offset in range(len(pool)):
        cand = pool[(start + offset) % len(pool)]
        if cand in used:
            continue
        if any(find_phrase(cand, prev) >= 0 or find_phrase(prev, cand) >= 0 for prev in used):
            continue
        used.add(cand)
        return cand
    cand = pool[start] + " lane"
    extra = 2
    while cand in used:
        cand = pool[start] + f" lane {extra}"
        extra += 1
    used.add(cand)
    return cand


def take_id(bag, used):
    for _ in range(300):
        eid = PREFIXES[bag.draw(len(PREFIXES))] + f"{bag.draw(100):02d}"
        if eid not in used:
            used.add(eid)
            return eid
    raise RuntimeError("entry id")


def header(style, name, rel, person, place, packet):
    purpose = PURPOSES[style]
    order = "Keep the written order."
    if style == 0:
        lines = [
            "Field notebook from a yard visit",
            f"Cover title: {name}",
            f"Stamp on the cover: {rel}",
            f"Written by {person} at {place}",
            f"Packet {packet}",
            purpose,
            order,
        ]
    elif style == 1:
        lines = [
            "register export",
            f"product,{csv_cell(name)}",
            f"build,{csv_cell(rel)}",
            f"clerk,{csv_cell(person)}",
            f"site,{csv_cell(place)}",
            f"packet,{packet}",
            csv_cell(purpose),
            order,
            "tag,narrative",
        ]
    elif style == 2:
        lines = [
            f"From: {person}",
            "To: docs desk",
            f"Site: {place}",
            f"Packet: {packet}",
            f"About: notes on build {rel}",
            f"The product those notes belong to is {name}.",
            purpose,
            order,
        ]
    elif style == 3:
        lines = [
            "Minutes",
            f"Room: {place}",
            f"Scribe: {person}",
            f"Packet: {packet}",
            f"Build under discussion: {rel}",
            f"Product under discussion: {name}",
            purpose,
            order,
        ]
    elif style == 4:
        lines = [
            "DOCUMENT CONTROL FORM",
            f"BUILD {rel}",
            f"PRODUCT {name}",
            f"ORIGINATOR {person}",
            f"LOCATION {place}",
            f"PACKET {packet}",
            purpose,
            order,
        ]
    elif style == 5:
        lines = [
            "channel cutover",
            f"{person} at {place}, packet {packet}",
            f"{person}: the build on the table is {rel}",
            f"{person}: the product is {name}",
            purpose,
            order,
        ]
    elif style == 6:
        lines = [
            "COVER SHEET",
            f"Prepared by {person}",
            f"Location: {place}",
            f"Packet: {packet}",
            f"This packet documents {name}",
            f"It belongs to build {rel}",
            purpose,
            order,
            "",
            "APPENDIX raw engineer notes",
        ]
    elif style == 7:
        lines = [
            place,
            f"{person} to the control room",
            f"Packet {packet}",
            "",
            f"I am leaving notes for build {rel} of {name}. Please take them in that sequence.",
            purpose,
            order,
        ]
    elif style == 8:
        lines = [
            "Rollout checklist cover",
            f"{rel} is the build",
            f"{name} is the product",
            f"Owner {person} at {place}",
            f"Packet {packet}",
            purpose,
            order,
        ]
    else:
        lines = [
            "Block notes",
            name,
            rel,
            f"Clerk {person}",
            f"Site {place}",
            f"Packet {packet}",
            purpose,
            order,
        ]
    return "\n".join(lines) + "\n"


def wrap(style, eid, prose, person):
    if style == 0:
        return f"Item {eid}\n{prose}"
    if style == 1:
        return f"{eid},{csv_cell(prose)}"
    if style == 2:
        return f"ref {eid}\n{prose}"
    if style == 3:
        return f"({eid}) {prose}"
    if style == 4:
        return f"{prose}\nmarker {eid}"
    if style == 5:
        return f"{person}: tag {eid} -- {prose}"
    if style == 6:
        return f"Ref line {eid}\n{prose}"
    if style == 7:
        return f"Regarding tag {eid}, {prose}"
    if style == 8:
        return f"[ ] {prose}\ntag={eid}"
    return f"{eid}\n    {prose}"


def render(style, name, rel, person, place, packet, notes):
    sep = "\n" if style in (1, 3, 5, 8) else "\n\n"
    body = sep.join(wrap(style, eid, prose, person) for eid, prose in notes)
    text = header(style, name, rel, person, place, packet) + body
    if not text.endswith("\n"):
        text += "\n"
    text += ENDINGS[style] + "\n"
    return text


def with_distractor(bag, prose, kind):
    if bag.draw(2) == 0:
        return prose
    options = [cue for key, cues in CUES.items() if key != kind for cue in cues]
    start = bag.draw(len(options))
    for offset in range(len(options)):
        cue = options[(start + offset) % len(options)]
        trial = prose + " " + DIST[cue]
        if earliest_kind(trial) == kind:
            return trial
    return prose


def build(seed, row, used_names):
    bag = Bag(seed, row)
    style = row % 10
    name = take_name(bag, used_names)
    major = bag.draw(8)
    minor = bag.draw(10)
    patch = bag.draw(12)
    if row % 5 == 0:
        rel = f"v{major}.{minor}"
    else:
        rel = f"v{major}.{minor}.{patch}"
    person = f"{FIRST[bag.draw(len(FIRST))]} {LAST[bag.draw(len(LAST))]}"
    place = PLACES[bag.draw(len(PLACES))]
    packet = 1000 + bag.draw(9000)
    kinds = list(SKELETON[style])
    ranks = [bag.draw(1000000) for _ in kinds]
    kinds = [kinds[j] for j in sorted(range(len(kinds)), key=lambda j: (ranks[j], j))]
    used_subj = set()
    used_ids = set()
    entries = []
    notes = []
    for kind in kinds:
        eid = take_id(bag, used_ids)
        if kind == "prerequisite" and style == 0:
            subj = "java 17 runtime"
            used_subj.add(subj)
        else:
            subj = take_subject(bag, kind, used_subj)
        cue = CUES[kind][bag.draw(len(CUES[kind]))]
        cap = CAPS[bag.draw(len(CAPS))]
        day = 1 + bag.draw(28)
        month = MONTHS[bag.draw(len(MONTHS))]
        prose = FRAMES[cue].format(s=subj, n=cap) + " " + TAILS[kind]
        if earliest_kind(prose) != kind or find_phrase(prose, cue, True) < 0 or find_phrase(prose, subj) < 0:
            raise RuntimeError(f"row {row} note facts")
        prose = with_distractor(bag, prose, kind)
        prose = f"{prose} Noted {day} {month}."
        if earliest_kind(prose) != kind:
            raise RuntimeError(f"row {row} late cue")
        chunk = wrap(style, eid, prose, person)
        if earliest_kind(chunk) != kind or find_phrase(chunk, eid) < 0:
            raise RuntimeError(f"row {row} wrap")
        entries.append({"entry_id": eid, "subject": subj, "kind": kind})
        notes.append((eid, prose))
    dummy = render(style, name, rel, person, place, packet, [(eid, "PLAINTEXT") for eid, _prose in notes])
    if earliest_kind(dummy) is not None:
        raise RuntimeError(f"row {row} header cue")
    text = render(style, name, rel, person, place, packet, notes)
    if find_phrase(text, name) < 0 or find_phrase(text, rel) < 0:
        raise RuntimeError(f"row {row} header facts")
    pos = -1
    for entry in entries:
        at = find_phrase(text, entry["entry_id"])
        if at < 0 or at <= pos or find_phrase(text, entry["subject"]) < 0:
            raise RuntimeError(f"row {row} id order")
        pos = at
    facts = {"system_name": name, "release_label": rel, "entries": entries}
    return {"id": f"v-t285-{row:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    used_names = set()
    for row in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, row, used_names), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
