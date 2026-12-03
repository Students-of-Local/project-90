import argparse
import hashlib
import json
import sys

SAMPLE_NO = 345

JOBS = [
    "Nightly-Core-Alpha",
    "Weekday-Files-Birch",
    "Sync-East-Cedar",
    "Quarter-Close-Blue",
    "Mailbox-Dump-Main",
    "Image-Store-Lab",
    "Directory-Pull-West",
    "App-Tier-Gold",
    "Edge-Config-South",
    "Print-Spool-Central",
    "Camera-Archive-Yard",
    "Identity-Sync-Primary",
]

TARGETS = [
    "NAS-Vault-West",
    "Tape-Library-Blue",
    "Object-Store-East",
    "Cold-Shelf-North",
    "Replica-Rack-South",
    "Offsite-Array-Main",
    "Disk-Pool-Amber",
    "Vault-Node-Cedar",
]

SYSTEMS = [
    "FILE-SRV-NORTH",
    "DB-SRV-EAST",
    "MAIL-HUB-MAIN",
    "DNS-EDGE-WEST",
    "APP-NODE-SOUTH",
    "DIR-SRV-PRIMARY",
    "PROXY-LAB-OAK",
    "PRINT-SRV-CENTRAL",
    "NVR-YARD-PINE",
    "ID-SRV-CORE",
    "WEB-FRONT-BLUE",
    "LOG-COLLECT-AMBER",
    "ERP-APP-GOLD",
    "VOICE-PBX-RIVER",
    "WIFI-CTRL-EAST",
    "SCAN-SRV-MAPLE",
]

SITES = [
    "North Hall closet",
    "Cedar Annex cage",
    "West Plant mezzanine",
    "Lakeside phone room",
    "Maple Lab rack row",
    "Redwood basement cage",
    "Harbor wiring closet",
    "Pine Street rack",
    "Summit equipment room",
    "Elm Field hut",
]

BANDS = [
    "Lantern",
    "Harbor",
    "Quarry",
    "Meadow",
    "Cinder",
    "Fathom",
    "Bramble",
    "Orchard",
    "Nimbus",
    "Keystone",
]

EXTRAS = [
    "Northwind",
    "Stone",
    "River",
    "Ash",
    "Glen",
    "Hill",
    "Dale",
    "Moss",
    "Flint",
    "Vale",
]

# status, force a zero volume
PLANS = [
    [("success", False)],
    [("failed", True)],
    [("partial", False), ("success", False)],
    [("success", False), ("partial", False), ("failed", False)],
    [("failed", False), ("success", False), ("success", False), ("partial", False)],
    [("success", False), ("success", False)],
    [("failed", False), ("partial", False), ("success", False)],
    [
        ("partial", False),
        ("success", False),
        ("failed", True),
        ("success", False),
        ("partial", False),
    ],
    [("failed", False), ("partial", False)],
    [("success", False), ("failed", True), ("partial", False)],
]

CUE_WORDS = (
    "succeeded",
    "completed",
    "ok",
    "partial",
    "failed",
    "error",
    "partially completed",
)


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def next_int(self, modulo):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:4], "big") % modulo

    def pick(self, options):
        return options[self.next_int(len(options))]

    def take(self, options, count):
        pool = list(options)
        chosen = []
        for _ in range(count):
            chosen.append(pool.pop(self.next_int(len(pool))))
        return chosen


def assert_number_format():
    for sample in ("0.0", "1.5", "1.25", "1.75"):
        if json.dumps(float(sample)) != sample:
            raise RuntimeError("number format")


def make_size(bag):
    whole = bag.next_int(4201)
    frac = bag.pick(("5", "25", "75"))
    text = f"{whole}.{frac}"
    value = float(text)
    if json.dumps(value) != text:
        raise RuntimeError("size did not round-trip")
    return value


def cues_for(plan, index):
    success_word = "completed" if index % 2 else "succeeded"
    fail_word = "error" if index % 2 else "failed"
    cues = []
    for status, _zero in plan:
        if status == "success":
            cues.append(success_word)
        elif status == "partial":
            cues.append("partial")
        else:
            cues.append(fail_word)
    return cues


def binder_for(index):
    if index < len(BANDS):
        return BANDS[index]
    extra = EXTRAS[(index // len(BANDS) - 1) % len(EXTRAS)]
    return BANDS[index % len(BANDS)] + "-" + extra


def count_phrase(text, phrase):
    found = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return found
        before = text[i - 1] if i else " "
        end = i + len(phrase)
        after = text[end] if end < len(text) else " "
        if (not before.isalnum()) and (not after.isalnum()):
            found += 1
        start = i + 1


def contains_amount(text, canon):
    start = 0
    while True:
        i = text.find(canon, start)
        if i < 0:
            return False
        before = text[i - 1] if i else " "
        end = i + len(canon)
        after = text[end] if end < len(text) else " "
        if before not in "0123456789.," and after not in "0123456789.":
            return True
        start = i + 1


def zero_lines(bit):
    if bit["size"] == "0.0":
        return ["No bytes were stored for this host."]
    return []


def layout_console(job, target, bits, site, binder):
    parts = [
        "HARBORKEEP CONSOLE EXCERPT",
        f"Change packet {binder}, taken at {site}.",
        "Work performed: back up network data from the hosts below.",
        "The network support desk mounted the file system read write, saw steady link lights, and saved this excerpt before the window closed.",
        f"Repository {target}",
        f"Run title {job}",
        "Entries follow console order.",
    ]
    for bit in bits:
        parts.append(f"Host {bit['system']}")
        parts.append(f"Gigabytes written {bit['size']}")
        parts.append(f"Console mark {bit['cue']}")
        parts.extend(zero_lines(bit))
    parts.append("File the excerpt in the network operations binder.")
    return "\n".join(parts) + "\n"


def layout_ticket(job, target, bits, site, binder):
    parts = [
        "NETWORK CHANGE TICKET",
        f"Ticket CHG-{binder}",
        f"Cabinet {site}",
        "Request: back up network data during the quiet window.",
        "The duty tech confirmed the repository file system was mounted, then wrote each host after the appliance finished with it.",
        f"Landing repository {target}",
        "Recorded in appliance order.",
    ]
    for bit in bits:
        parts.append(f"Wording {bit['cue']}")
        parts.append(f"Volume in gigabytes {bit['size']}")
        parts.append(f"From host {bit['system']}")
        parts.extend(zero_lines(bit))
    parts.append(f"Schedule name {job}")
    parts.append("Ticket stays with the night packet.")
    return "\n".join(parts) + "\n"


def layout_handoff(job, target, bits, site, binder):
    parts = [
        "SHIFT HANDOFF",
        f"Desk binder {binder}",
        f"From the closet at {site}.",
        f"Run filed as {job}.",
        "This handoff is the record of the crew on duty to back up network data.",
        "File shares, name services, and electronic mail were in scope, and the next shift should leave the repository mounted for the morning check.",
        "Notes follow log order.",
    ]
    for bit in bits:
        parts.append(
            f"Host {bit['system']} was marked {bit['cue']} after {bit['size']} gigabytes."
        )
        parts.extend(zero_lines(bit))
    parts.append(f"Repository used for the handoff: {target}.")
    parts.append("End of handoff.")
    return "\n".join(parts) + "\n"


def layout_appliance(job, target, bits, site, binder):
    parts = [
        "LUMEN ARCHIVE APPLIANCE PRINTOUT",
        f"Seal {binder}",
        f"Printed for the rack at {site}.",
        "Appliance task: back up network data onto the repository named at the foot of this printout.",
        "Each block below is one source host, in the order the appliance wrote the log.",
    ]
    for bit in bits:
        parts.append(f"Gigabytes {bit['size']}")
        parts.append(f"Result word {bit['cue']}")
        parts.append(f"Source host {bit['system']}")
        parts.extend(zero_lines(bit))
    parts.append(f"Job label {job}")
    parts.append(f"Repository {target}")
    parts.append("End of appliance printout.")
    return "\n".join(parts) + "\n"


def layout_register(job, target, bits, site, binder):
    parts = [
        "BACKUP REGISTER",
        f"Folio {binder}",
        f"Room {site}",
        "This register is the network desk copy of work to back up network data.",
        "Column guide: the gigabyte figure is the volume stored from that host, and the wording is the appliance result word.",
        f"Job heading {job}",
        f"Repository column value {target}",
        "Rows are in log order.",
        "Host | Wording | Gigabytes",
    ]
    for bit in bits:
        parts.append(f"{bit['system']} | {bit['cue']} | {bit['size']}")
        parts.extend(zero_lines(bit))
    parts.append("Register closed by the night desk.")
    return "\n".join(parts) + "\n"


def layout_window(job, target, bits, site, binder):
    parts = [
        "MAINTENANCE WINDOW RECORD",
        f"Window tag {binder}",
        f"Building spot {site}",
        f"Repository for the window: {target}",
        "Activity during the quiet hours: back up network data while user traffic was idle.",
        "The on-call engineer stayed with the console and wrote each host in the order it finished.",
    ]
    for bit in bits:
        parts.append(
            f"On {bit['system']} the console showed {bit['cue']} with volume {bit['size']} gigabytes."
        )
        parts.extend(zero_lines(bit))
    parts.append(f"The scheduler name for this window was {job}.")
    parts.append("Record filed with facilities access notes.")
    return "\n".join(parts) + "\n"


def layout_mail(job, target, bits, site, binder):
    parts = [
        "From: network-support-desk",
        "To: storage-oncall",
        f"Subject: {job} packet {binder}",
        f"We were at {site} to back up network data.",
        "Lines below were written while the copy was still on the console.",
        "Host lines follow the order on the console.",
    ]
    for bit in bits:
        parts.append(
            f"{bit['system']} stored {bit['size']} gigabytes and the mark was {bit['cue']}"
        )
        parts.extend(zero_lines(bit))
    parts.append(f"Please keep the repository {target} mounted until the morning review.")
    parts.append("Sent from the network support desk.")
    return "\n".join(parts) + "\n"


def layout_procedure(job, target, bits, site, binder):
    parts = [
        "PROCEDURE SHEET",
        f"Sheet {binder}",
        f"Location {site}",
        "Title on the sheet: back up network data.",
        f"Step one. Confirm repository {target} is mounted read write.",
        "Step two. Start the scheduled copy and record each host in console order.",
        "Filled entries:",
    ]
    for bit in bits:
        parts.append(f"Mark {bit['cue']}")
        parts.append(f"Host {bit['system']}")
        parts.append(f"Gigabytes {bit['size']}")
        parts.extend(zero_lines(bit))
    parts.append(f"Step three. Write the job name {job} on the sheet and leave it on the desk.")
    parts.append("Procedure sheet is ready for filing.")
    return "\n".join(parts) + "\n"


def layout_worksheet(job, target, bits, site, binder):
    parts = [
        "NETWORK DESK WORKSHEET",
        f"Worksheet {binder}",
        f"Filled at {site} after the copy window.",
        "Crew task on this sheet: back up network data.",
        "Figures below were copied from the appliance screen in log order, one host per block.",
    ]
    for bit in bits:
        parts.append(
            f"Gigabytes {bit['size']} from host {bit['system']}, wording {bit['cue']}"
        )
        parts.extend(zero_lines(bit))
    parts.append(f"Job on the worksheet: {job}")
    parts.append(f"Landing repository {target}")
    parts.append("Worksheet goes into the nightly envelope.")
    return "\n".join(parts) + "\n"


def layout_timeline(job, target, bits, site, binder):
    parts = [
        "OPERATIONS TIMELINE",
        f"Timeline {binder}",
        f"Site note: {site}",
        f"Repository in use {target}",
        "The timeline records the night effort to back up network data.",
        "Beats follow the source order from the console.",
    ]
    for bit in bits:
        parts.append(f"Source {bit['system']} reached the repository.")
        parts.append(f"The mark on that beat was {bit['cue']}.")
        parts.append(f"Volume stored was {bit['size']} gigabytes.")
        parts.extend(zero_lines(bit))
    parts.append(f"Scheduler label for the timeline: {job}.")
    parts.append("Timeline closed and clipped to the change packet.")
    return "\n".join(parts) + "\n"


LAYOUTS = (
    layout_console,
    layout_ticket,
    layout_handoff,
    layout_appliance,
    layout_register,
    layout_window,
    layout_mail,
    layout_procedure,
    layout_worksheet,
    layout_timeline,
)


def make_id(seed, index):
    digest = hashlib.sha256(f"{seed}-row-{index}".encode()).hexdigest()
    body = f"s345-{digest[:6]}-{index:02d}"
    if not 1 <= len(body) <= 40:
        raise RuntimeError("id length")
    for ch in body:
        if not (ch.isalnum() or ch == "-"):
            raise RuntimeError("id charset")
    return "v-" + body


def fold_input(text):
    return " ".join(text.lower().split())


def fold_wording(text):
    raw = " ".join(text.split())
    out = []
    in_digits = False
    for ch in raw:
        if ch.isdigit():
            if not in_digits:
                out.append("0")
            in_digits = True
        else:
            in_digits = False
            out.append(ch)
    return "".join(out).lower()


def facts_are_disjoint(tokens):
    for left in tokens:
        for right in tokens:
            if left != right and left in right:
                return False
    return True


def build(seed, count):
    assert_number_format()
    seed = str(seed)
    bag = Bag(seed)
    rows = []
    seen_ids = set()
    seen_inputs = set()
    seen_wording = {}
    statuses = set()
    for index in range(count):
        plan = PLANS[index % len(PLANS)]
        job = bag.pick(JOBS)
        target = bag.pick(TARGETS)
        systems = bag.take(SYSTEMS, len(plan))
        site = bag.pick(SITES)
        cue_words = cues_for(plan, index)
        sources = []
        bits = []
        for (status, is_zero), system, cue in zip(plan, systems, cue_words):
            size = 0.0 if is_zero else make_size(bag)
            serial = json.dumps(size)
            sources.append({"system": system, "status": status, "size_gb": size})
            bits.append({"system": system, "size": serial, "cue": cue})
            statuses.add(status)
        if not facts_are_disjoint([job, target] + systems):
            raise RuntimeError("nested fact string")
        text = LAYOUTS[index % len(LAYOUTS)](job, target, bits, site, binder_for(index))
        if "ok" in text.lower():
            raise RuntimeError("ok substring")
        if count_phrase(text, job) < 1 or count_phrase(text, target) < 1:
            raise RuntimeError("name not stated")
        expect = {}
        for bit in bits:
            expect[bit["cue"]] = expect.get(bit["cue"], 0) + 1
            if count_phrase(text, bit["system"]) < 1:
                raise RuntimeError("host not stated")
            if not contains_amount(text, bit["size"]):
                raise RuntimeError("size not stated")
        for cue in CUE_WORDS:
            if count_phrase(text, cue) != expect.get(cue, 0):
                raise RuntimeError("cue count")
        ident = make_id(seed, index)
        folded = fold_input(text)
        if ident in seen_ids or folded in seen_inputs:
            raise RuntimeError("duplicate row")
        seen_ids.add(ident)
        seen_inputs.add(folded)
        wording = fold_wording(text)
        seen_wording[wording] = seen_wording.get(wording, 0) + 1
        rows.append(
            {
                "id": ident,
                "sample_no": SAMPLE_NO,
                "input": text,
                "facts": {
                    "job_name": job,
                    "target": target,
                    "sources": sources,
                },
            }
        )
    if count and len(statuses) < 2:
        raise RuntimeError("status variety")
    for times in seen_wording.values():
        if times * 2 > count:
            raise RuntimeError("wording variety")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", dest="per_task", type=int, required=True)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True))
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
