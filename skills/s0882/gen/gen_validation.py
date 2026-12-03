import argparse
import hashlib
import json
import sys


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), "big")


FIRST = (
    "Celia", "Harlan", "Ingrid", "Marcus", "Petra", "Owen", "Nadia", "Felix",
    "Rosa", "Ivan", "Willa", "Edgar", "Lila", "Nolan", "Sylvia", "Hugo",
    "Marta", "Colin", "Vera", "Anton", "Bess", "Clyde", "Dora", "Ellis",
)
LAST = (
    "Bergstrom", "Calloway", "Dunham", "Elwood", "Fisk", "Garner", "Hollis", "Irwin",
    "Jensen", "Keating", "Lowell", "Merrick", "Newcomb", "Osgood", "Parrish", "Redding",
    "Sorenson", "Tuttle", "Underwood", "Vickers", "Walden", "Yarrow", "Beckett", "Crowley",
)
OFFICERS = ("Beltran", "Cho", "Adler", "Singh", "Kovacs", "Moreau", "Nash", "Phelan")
CLERKS = ("Bram", "Soto", "Ivers", "Quill", "Daly", "Ebner", "Frost", "Gale")
WATERS = (
    "Lake Holt", "Beaver Slough", "Pine Reservoir", "Crow Creek",
    "Minnow Bay", "Otter Marsh", "Fiddle River", "Glass Pond",
)
TOWNS = (
    "Alder Falls", "Brookmont", "Cold Spring", "Dunmore",
    "Elk Ridge", "Fairhaven", "Gilead", "Harrow",
)
WOODS = ("ash", "birch", "cedar", "dogwood", "elm", "fir", "gorse", "hazel", "ivy", "juniper")
PRE = ("WL", "PN", "HK", "CD", "RF", "TG", "BR", "CP", "HV", "SK")
STYLES = ("sign", "dollars", "bare", "usd", "sign", "dollars", "bare", "usd", "sign", "dollars")
AGES = (16, 17, 72, 34, 45, 19, 63, 28, 81, 22)
VIOLS = (0, 2, 1, 4, 0, 3, 1, 6, 5, 2)
REQS = (25, 160, 55, 30, 210, 48, 150, 70, 95, 40)
PAID = (25, 160, 40, 30, 250, 48, 100, 70, 0, 55)
LTYPES = (
    "fishing", "hunting", "combined", "fishing", "hunting",
    "combined", "hunting", "combined", "fishing", "combined",
)
LT_CUE = (
    "angling", "hunting license", "combination", "fishing license", "big game",
    "combined", "hunting license", "combination", "angling", "combined",
)
RES = (
    "resident", "nonresident", "resident", "nonresident", "resident",
    "nonresident", "nonresident", "resident", "nonresident", "resident",
)
RES_CUE = (
    "resident of the state", "nonresident", "state resident", "out-of-state", "resident of the state",
    "nonresident", "out-of-state", "state resident", "out-of-state", "resident of the state",
)
DEC = ("issue", "issue", "issue", "deny", "deny", "deny", "issue", "issue", "issue", "deny")
DEC_CUE = (
    "approved", "issue", "approved", "denied", "reject",
    "denied", "issue", "approved", "issue", "reject",
)
SEASONS = {
    "fishing": ("trout opener", "walleye weekend", "catfish night"),
    "hunting": ("deer week", "turkey split", "waterfowl days"),
    "combined": ("fall privilege week", "spring sportsman week", "holiday privilege week"),
}
LT_PROSE = {
    "fishing license": "a fishing license",
    "angling": "angling",
    "hunting license": "a hunting license",
    "big game": "big game",
    "combination": "a combination license",
    "combined": "combined privileges",
}
RES_PROSE = {
    "resident of the state": "resident of the state",
    "state resident": "a state resident",
    "nonresident": "a nonresident",
    "out-of-state": "out-of-state",
}
TEMPLATES = (
    "CEDAR STATION BOAT-RAMP CLIPBOARD\n"
    "Pencil batch {mark}. Water on the board: {water}.\n\n"
    "{name} waited in a wet coat. The oath line the applicant signed says {res}. "
    "Requested privilege: {lt}. A wet driver card from {town} shows {age} full years of age beside a crooked photo. "
    "The hatchery laptop lists {viol} on the tally of prior violations for the five-year window. "
    "Bills handed over at the ramp were {paid}. The posted class schedule prints {req}. "
    "Draft folder {doc} was clipped under the photo. Rubber stamp pressed by warden {officer} reads {dec}.\n\n"
    "Wind pushed the line of trucks sideways. Clerk {clerk} blotted the ink twice. "
    "Warden {officer} kept the radio down while {witness} watched from a truck. "
    "The warden will issue the license before the boat leaves the ramp. Season board says {season}. "
    "Photo stapled crooked. Oath box ticked.",
    "REFUGE PERMIT JACKET\n"
    "Pencil batch {mark}. Water named on the jacket: {water}.\n\n"
    "{name} is the person named on the jacket. Oath on the jacket says {res}. Privilege line: {lt}. "
    "The refuge copied a driver card from {town} that shows {age} full years of age. "
    "Refuge screen lists {viol} on the tally of prior violations for the five-year window. "
    "The money order that cleared was {paid}. The refuge price list prints {req}. "
    "Jacket tab already carries {doc} in the corner. Refuge stamp by warden {officer} reads {dec}.\n\n"
    "The jacket was dog-eared when it reached the refuge desk. {witness} had signed the margin in the parking lot. "
    "Clerk {clerk} shook sand out of the folder. The refuge clerk will issue the permit once the jacket is signed. "
    "Season board says {season}. A staple missed the corner.",
    "TAG CAGE CARBON\n"
    "Pencil batch {mark}. Water named on the carbon: {water}.\n\n"
    "{name} is written across the carbon. The carbon oath says {res}. Privilege block: {lt}. "
    "Carbon copy of the driver card from {town} shows {age} full years of age under a smudge. "
    "Tag office screen lists {viol} on the tally of prior violations for the five-year window. "
    "Envelope cash counted on the blotter was {paid}. The regulation card for this class prints {req}. "
    "Carbon set {doc} is the top sheet. Counter stamp by warden {officer} reads {dec}.\n\n"
    "Both carbons were smudged from a damp counter. {witness} waited by the scale while clerk {clerk} looked for the hole punch. "
    "The counter will issue the other documentation with the tag set and the transport slip today. "
    "Season board says {season}. The string on the bundle came untied.",
    "DISTRICT MAIL RETURN\n"
    "Pencil batch {mark}. Water named on the form: {water}.\n\n"
    "{name} is the sender on the envelope. Oath on the mailed form says {res}. Privilege requested: {lt}. "
    "The mailed photocopy of a driver card from {town} shows {age} full years of age. "
    "Mail clerk screen lists {viol} on the tally of prior violations for the five-year window. "
    "The check taped to the form was {paid}. District price list for this class prints {req}. "
    "Return file {doc} is penciled on the envelope. Return stamp by warden {officer} reads {dec}.\n\n"
    "The envelope arrived already slit. Rain blurred the corner of the oath. "
    "Clerk {clerk} paper-clipped the return note while {witness} from the front desk watched. "
    "The mailed license file goes back unreleased. Season board says {season}.",
    "POCKET NOTEBOOK PAGE\n"
    "Pencil batch {mark}. Water named in the note: {water}.\n\n"
    "{name} is the person in the notebook. Oath copied into the notebook says {res}. Privilege jotted: {lt}. "
    "Pocket copy of the driver card from {town} shows {age} full years of age in pencil. "
    "Field printout lists {viol} on the tally of prior violations for the five-year window. "
    "Till slip from the field bag shows {paid}. Booklet price for this class prints {req}. "
    "Notebook margin carries {doc} under the heading. Field stamp by warden {officer} reads {dec}.\n\n"
    "The pocket page is creased and the pencil smeared. {witness} held a flashlight. "
    "Clerk {clerk} copied the note after the rain stopped. The permit jacket stays in the drawer. "
    "Season board says {season}. Mud on the lower corner.",
    "WAREHOUSE CAGE LOG\n"
    "Pencil batch {mark}. Water named on the log: {water}.\n\n"
    "{name} is on the cage form. Oath on the cage form says {res}. Privilege block: {lt}. "
    "Cage clerk read a driver card from {town} that shows {age} full years of age. "
    "Cage terminal lists {viol} on the tally of prior violations for the five-year window. "
    "Currency in the cage tray was {paid}. The wall chart for this class prints {req}. "
    "Cage tag {doc} hangs on the bundle. Cage stamp by warden {officer} reads {dec}.\n\n"
    "The cage light flickered and the carbon tore at the corner. {witness} from the loading door waited. "
    "Clerk {clerk} retied the string on the tag bundle. The other documentation stays in the cage. "
    "Season board says {season}. One corner of the carbon is missing.",
    "RAMP DIARY\n"
    "Pencil batch {mark}. Water named in the diary: {water}.\n\n"
    "{name} is the person in the diary. Oath in the diary says {res}. Privilege line: {lt}. "
    "Diary note: driver card from {town} shows {age} full years of age, photo damp. "
    "Ramp laptop lists {viol} on the tally of prior violations for the five-year window. "
    "Cash on the log was {paid}. The season price sheet prints {req}. "
    "Log header carries {doc} above the coffee ring. Log stamp by warden {officer} reads {dec}.\n\n"
    "The diary page has a coffee ring and a boot print. {witness} asked about the ramp hours. "
    "Clerk {clerk} turned the fan off. Before the ramp closes, the warden will issue the license from this log. "
    "Season board says {season}. Ink ran where the page got wet.",
    "CAMP HOST PERMIT NOTE\n"
    "Pencil batch {mark}. Water named at the gate: {water}.\n\n"
    "{name} is the camper named at the gate. Oath at the gate says {res}. Privilege line: {lt}. "
    "Host copied the driver card from {town}, which shows {age} full years of age. "
    "Camp laptop lists {viol} on the tally of prior violations for the five-year window. "
    "Gate cash dropped in the jar was {paid}. Camp price board prints {req}. "
    "Gate slip {doc} is pinned beside the lantern. Gate stamp by warden {officer} reads {dec}.\n\n"
    "Mosquitoes crowded the lantern at the camp gate. {witness} swatted the page. Clerk {clerk} taped a torn corner. "
    "Camp host papers show the warden will issue the permit at the gate. Season board says {season}. "
    "Lantern soot on the upper edge.",
    "HARVEST DESK PACKET\n"
    "Pencil batch {mark}. Water named on the packet: {water}.\n\n"
    "{name} is on the harvest form. Oath on the harvest form says {res}. Privilege block: {lt}. "
    "Harvest packet holds a driver card from {town} that shows {age} full years of age. "
    "Harvest screen lists {viol} on the tally of prior violations for the five-year window. "
    "The counted tender in the envelope was {paid}. The decal price list prints {req}. "
    "Decal worksheet {doc} sits under the sponge. Desk stamp by warden {officer} reads {dec}.\n\n"
    "The decal sheet stuck to its neighbor and tore a corner. {witness} brought a sponge. "
    "Clerk {clerk} peeled the sheets apart. The harvest desk will issue the other documentation, including the decal, this afternoon. "
    "Season board says {season}. Sponge water wrinkled the corner.",
    "SATURDAY WINDOW LETTER\n"
    "Pencil batch {mark}. Water named on the form: {water}.\n\n"
    "Dear {name},\n"
    "Your oath on the form says {res}. Privilege you asked for: {lt}. "
    "The letter file has a driver card from {town} that shows {age} full years of age. "
    "Window screen lists {viol} on the tally of prior violations for the five-year window. "
    "The enclosed check was {paid}. The window price list prints {req}. "
    "Our file number is {doc} on this letter. The stamp at the foot of this letter reads {dec}.\n\n"
    "This letter answers the Saturday window visit. {witness} saw the oath signed. "
    "Clerk {clerk} typed the return while the lobby fan rattled. Warden {officer} left the file on the spindle. "
    "No license card leaves the Saturday window. Season board says {season}.",
)


def money(amount, style):
    if style == "sign":
        return f"${amount}"
    if style == "dollars":
        return f"{amount} dollars"
    if style == "usd":
        return f"USD {amount}"
    return str(amount)


def mark_for(idx):
    size = len(WOODS)
    if idx < size:
        return WOODS[idx]
    return WOODS[idx % size] + " " + WOODS[(idx // size) % size]


def person(seed, idx, shift):
    base = idx * 16 + shift
    return FIRST[draw(seed, base) % len(FIRST)] + " " + LAST[draw(seed, base + 1) % len(LAST)]


def build(seed, idx):
    k = idx % 10
    kind = LTYPES[k]
    name = person(seed, idx, 0)
    witness = person(seed, idx, 2)
    if witness == name:
        witness = FIRST[(draw(seed, idx * 16 + 2) + 1) % len(FIRST)] + " " + LAST[draw(seed, idx * 16 + 3) % len(LAST)]
    serial = 100000 + draw(seed, idx * 16 + 4) % 900000
    doc = f"{PRE[k]}-{serial}"
    age = AGES[k]
    viol = VIOLS[k]
    paid = PAID[k]
    req = REQS[k]
    text = TEMPLATES[k].format(
        mark=mark_for(idx),
        water=WATERS[draw(seed, idx * 16 + 5) % len(WATERS)],
        season=SEASONS[kind][draw(seed, idx * 16 + 6) % 3],
        name=name,
        witness=witness,
        town=TOWNS[draw(seed, idx * 16 + 7) % len(TOWNS)],
        officer=OFFICERS[draw(seed, idx * 16 + 8) % len(OFFICERS)],
        clerk=CLERKS[draw(seed, idx * 16 + 9) % len(CLERKS)],
        res=RES_PROSE[RES_CUE[k]],
        lt=LT_PROSE[LT_CUE[k]],
        age=str(age),
        viol=str(viol),
        paid=money(paid, STYLES[k]),
        req=money(req, STYLES[k]),
        doc=doc,
        dec=DEC_CUE[k],
    )
    facts = {
        "applicant_name": name,
        "license_type": kind,
        "residency": RES[k],
        "age": age,
        "fee_paid_dollars": paid,
        "fee_required_dollars": req,
        "prior_violations": viol,
        "document_number": doc,
        "decision": DEC[k],
    }
    return {
        "id": f"v-t882-{idx:02d}",
        "sample_no": 882,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    rows = [build(args.seed, idx) for idx in range(args.per_task)]
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
