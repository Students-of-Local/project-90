import argparse
import hashlib
import json

SAMPLE_NO = 1175

CUSTOMERS = [
    "Northwind Outfitters",
    "Lark Street Books",
    "Pell Marin",
    "Juniper Holt",
    "Marlow Finch",
    "Brightwater Clinic",
    "Sable Transit",
    "Ivy Chen",
    "Rowan Hale",
    "Elm City Grocers",
    "Nadia Voss",
    "Quill Barrel Co",
    "Theo Marsh",
    "Westline Bakery",
    "Priya Sen",
    "Oakmont Library",
    "Helen Cho",
    "Fieldstone Mill",
    "Owen Drake",
    "Mina Kovacs",
    "Cedar Ridge Farm",
    "Hugo Pell",
    "Aster Lane Studio",
    "York Ferry Club",
    "Bram Holt",
    "Lila Ortiz",
    "Ned Shapiro",
    "Cora Voss",
    "Whit Acre Inn",
    "Pema Dolma",
    "Gus Harlow",
]
DATES = [
    "2026-03-11", "2026-03-18", "2026-04-07", "2026-04-22",
    "2026-05-09", "2026-05-16", "2026-08-04", "2026-08-21",
    "2026-09-12", "2026-09-27", "2026-10-13", "2026-10-19",
    "2026-11-03", "2026-11-14", "2026-12-08", "2027-01-15",
    "2027-02-11", "2027-03-06", "2027-04-17", "2027-05-20",
]
ROUTES = [
    "Lakefront Spur", "Cedar Cutoff", "Mill Valley Local", "Red Clay Loop",
    "North Pier Link", "Glass Bend Road", "Orchard Line", "Quiet Switch",
    "Paper Lantern Run", "Silver Thistle", "Low Birch Local", "Kind Current",
]
VESSELS = [
    "Grey Finch", "Little Osprey", "Calm Meridian", "Paper Lantern",
    "Silver Thistle", "Low Birch", "Kind Current", "Quiet Orchard",
    "Red Clay", "Mill Pond", "Glass Bend", "Cedar Cutoff",
]
CLERKS = [
    "Moss Adel", "R Penn", "C Vogel", "N Shah", "L Ortiz", "K Blum",
    "S Adey", "T Okada", "H Berg", "P Quinn", "A Duarte", "W Soltis",
]
POOLS = [
    ["Car 2 Seat 4A", "Car 2 Seat 4B", "Car 2 Seat 5C", "Car 3 Seat 6D",
     "Car 3 Seat 8A", "Car 5 Seat 2B", "Car 6 Seat 9C", "Car 7 Seat 3D",
     "Car 8 Seat 11A", "Car 8 Seat 12B", "Car 9 Seat 7C", "Car 9 Seat 10D"],
    ["Cabin 4", "Cabin 7", "Cabin 11", "Cabin 14", "Cabin 18", "Cabin 21",
     "Cabin 23", "Cabin 26", "Cabin 29", "Cabin 32", "Cabin 35", "Cabin 38"],
    ["Berth 2 Lower", "Berth 2 Upper", "Berth 4 Lower", "Berth 5 Upper",
     "Berth 8 Lower", "Berth 9 Upper", "Berth 11 Lower", "Berth 12 Upper",
     "Berth 14 Lower", "Berth 15 Upper", "Berth 17 Lower", "Berth 18 Upper"],
    ["Seat 4 Window", "Seat 5 Aisle", "Seat 8 Window", "Seat 9 Aisle",
     "Seat 12 Window", "Seat 13 Aisle", "Seat 16 Window", "Seat 17 Aisle",
     "Seat 20 Window", "Seat 21 Aisle", "Seat 24 Window", "Seat 28 Aisle"],
    ["Roomette 3", "Roomette 6", "Roomette 9", "Stateroom 12", "Stateroom 15",
     "Stateroom 18", "Suite 2", "Suite 5", "Suite 8", "Suite 11", "Suite 14", "Suite 17"],
    ["Bunk 3 Port", "Bunk 3 Starboard", "Bunk 5 Port", "Bunk 6 Starboard",
     "Bunk 8 Port", "Bunk 9 Starboard", "Bunk 12 Port", "Bunk 14 Starboard",
     "Bunk 16 Port", "Bunk 18 Starboard", "Bunk 21 Port", "Bunk 22 Starboard"],
    ["Chair 3", "Chair 6", "Chair 8", "Chair 11", "Chair 14", "Chair 17",
     "Chair 19", "Chair 22", "Chair 25", "Chair 28", "Chair 31", "Chair 34"],
    ["Deck B Room 3", "Deck B Room 6", "Deck C Room 2", "Deck C Room 5",
     "Deck D Room 4", "Deck D Room 8", "Deck E Room 7", "Deck E Room 9",
     "Deck F Room 1", "Deck F Room 6", "Deck G Room 4", "Deck G Room 8"],
    ["Seat 4A", "Seat 4B", "Seat 5C", "Seat 8D", "Seat 11A", "Seat 12B",
     "Seat 15C", "Seat 16D", "Seat 19A", "Seat 20B", "Seat 23C", "Seat 24D"],
    ["Compartment 3", "Compartment 5", "Compartment 8", "Compartment 11",
     "Compartment 14", "Compartment 17", "Compartment 19", "Compartment 22",
     "Compartment 25", "Compartment 28", "Compartment 31", "Compartment 34"],
]
SCENARIOS = [
    (
        [(0, 0, "standard", "open"), (1, 0, "standard", "open"), (2, 0, "standard", "booked"),
         (3, 0, "premium", "open"), (4, 0, "premium", "blocked"), (0, 1, "standard", "open")],
        [(0, 0, "standard", 2), (1, 0, "premium", 1)],
    ),
    (
        [(0, 0, "standard", "open"), (1, 0, "standard", "booked"), (2, 0, "standard", "open"),
         (3, 0, "premium", "open"), (4, 0, "standard", "blocked"), (5, 0, "premium", "booked")],
        [(0, 0, "standard", 2), (1, 0, "standard", 1)],
    ),
    (
        [(0, 0, "premium", "booked"), (1, 0, "standard", "open"), (2, 0, "premium", "blocked"),
         (3, 0, "standard", "booked"), (4, 0, "standard", "open"), (5, 1, "premium", "open")],
        [(0, 0, "premium", 1), (1, 0, "standard", 2)],
    ),
    (
        [(0, 0, "standard", "booked"), (1, 0, "standard", "blocked"), (2, 0, "premium", "booked"),
         (0, 1, "standard", "open"), (1, 1, "standard", "open"), (2, 1, "premium", "open")],
        [(0, 0, "standard", 1), (1, 1, "standard", 2), (2, 1, "premium", 1)],
    ),
    (
        [(0, 0, "standard", "open"), (1, 0, "standard", "open"), (2, 0, "standard", "open"),
         (3, 0, "standard", "booked"), (4, 0, "premium", "blocked"), (5, 0, "premium", "open")],
        [(0, 0, "standard", 4), (1, 0, "standard", 3), (2, 0, "premium", 1)],
    ),
    (
        [(0, 0, "premium", "blocked"), (1, 0, "premium", "open"), (2, 0, "premium", "booked"),
         (3, 0, "standard", "open"), (4, 0, "standard", "booked"), (5, 1, "standard", "blocked")],
        [(0, 0, "premium", 2), (1, 0, "premium", 1), (2, 0, "standard", 2)],
    ),
    (
        [(0, 0, "standard", "open"), (1, 0, "standard", "open"), (2, 0, "standard", "open"),
         (3, 0, "standard", "booked"), (0, 1, "standard", "open"), (1, 1, "premium", "open"),
         (2, 1, "standard", "blocked")],
        [(0, 0, "standard", 3), (1, 1, "standard", 2), (2, 1, "premium", 1), (3, 1, "standard", 1)],
    ),
    (
        [(0, 0, "premium", "open"), (1, 0, "premium", "open"), (2, 0, "premium", "booked"),
         (3, 0, "standard", "open"), (4, 0, "standard", "open"), (5, 0, "standard", "blocked"),
         (6, 1, "premium", "open")],
        [(0, 0, "premium", 2), (1, 0, "standard", 5), (2, 0, "standard", 1)],
    ),
    (
        [(0, 0, "standard", "open"), (1, 0, "standard", "open"), (2, 0, "standard", "open"),
         (3, 0, "standard", "open"), (4, 0, "standard", "open"), (5, 0, "standard", "open"),
         (6, 0, "premium", "booked"), (7, 0, "standard", "blocked"), (8, 1, "premium", "open")],
        [(0, 0, "standard", 6), (1, 0, "standard", 1), (2, 1, "premium", 1)],
    ),
    (
        [(0, 0, "standard", "open"), (1, 0, "standard", "booked"), (2, 0, "standard", "open"),
         (3, 0, "standard", "open"), (4, 0, "premium", "blocked"), (5, 1, "standard", "open"),
         (6, 1, "premium", "booked")],
        [(0, 0, "standard", 1), (1, 0, "standard", 2), (2, 0, "standard", 1), (3, 2, "premium", 1)],
    ),
]
CLASS_CUE = [
    {"standard": "coach", "premium": "first class"},
    {"standard": "standard", "premium": "premium"},
    {"standard": "coach", "premium": "premium"},
    {"standard": "standard", "premium": "first class"},
    {"standard": "coach", "premium": "first class"},
    {"standard": "standard", "premium": "premium"},
    {"standard": "coach", "premium": "premium"},
    {"standard": "standard", "premium": "first class"},
    {"standard": "coach", "premium": "premium"},
    {"standard": "standard", "premium": "first class"},
]
STATUS_CUE = [
    {"open": "open", "booked": "booked", "blocked": "blocked"},
    {"open": "available", "booked": "sold", "blocked": "out of service"},
    {"open": "open", "booked": "sold", "blocked": "blocked"},
    {"open": "available", "booked": "booked", "blocked": "out of service"},
    {"open": "open", "booked": "sold", "blocked": "out of service"},
    {"open": "available", "booked": "sold", "blocked": "blocked"},
    {"open": "open", "booked": "booked", "blocked": "out of service"},
    {"open": "available", "booked": "booked", "blocked": "blocked"},
    {"open": "open", "booked": "sold", "blocked": "blocked"},
    {"open": "available", "booked": "sold", "blocked": "out of service"},
]
HEADS = [
    "PELL STREET TICKET DESK\nRail board for {vessel} on the {route} run\nClerk {clerk}. File {slip}.\nMargin note: the prior sheet was smudged and was not retyped.\nRead the board from top to bottom, then the call list. Seat a call only when enough printed rows fit that departure and accommodation.",
    "KIND CURRENT FERRY OFFICE\nPurser packet {slip} for {vessel}\nRoute {route}. Prepared by {clerk}.\nA coffee ring sits on the back of this packet. Ignore it.\nWork the telephone slips and assign a cabin only when the whole party fits the sailing.",
    "LOW BIRCH SLEEPER DESK\nTelex copy {slip}\nTrain {vessel}, line {route}, clerk {clerk}.\nTape noise on the last inch was left off this copy.\nGive berths in the order printed. Leave a request unassigned when the count does not fit.",
    "WESTLINE MOTORCOACH COUNTER\nFrom: {clerk}\nTo: night dispatcher\nSubject: {vessel} on {route}, file {slip}\nThe dispatcher sent this after the late road check.\nMessages are listed before the seat list. Do not split a party across departures.",
    "ASTER LANE CRUISE DESK\nDeck sheet {slip} / {vessel} / {route}\nTyped by {clerk}.\nLinen counts are on another sheet and are not part of this one.\nGroup notes come before the rooms. Assign rooms in sheet order when the group fits.",
    "GLASS BEND NIGHT AUDIT\nPage copy for {vessel}\nAuditor {clerk}, batch {slip}, road {route}.\nFigures from the gift shop till are not on this audit.\nAudit lines are the inventory. A hold that does not fit stays off the inventory.",
    "ORCHARD PARLOR CAR\nCard {slip} for {vessel} along {route}\nWriter {clerk}.\nThe parlor lamp flickered. Seating still follows this card.\nCalls are printed before the chairs. Earlier calls take chairs before later ones.",
    "YORK FERRY RADIO LOG\nWatch {slip}, boat {vessel}, crossing {route}\nOperator {clerk}.\nStatic on the channel cut a greeting. Lines below are complete.\nThe calls are listed before the transmissions. Assign only when the whole count matches.",
    "CEDAR CUTOFF RAIL\nCarbon {slip}\nCar host {clerk} on {vessel}, {route}.\nThe carbon slipped. This copy is the one the car host kept.\nEach block is one seat, printed before the queue. Work the queue from its top slip and take seats from the top block downward.",
    "MILL POND TOUR FOLDER\nFolder {slip} / {vessel} / {route}\nClerk {clerk}.\nA map was stapled here and removed. The typed lines below are complete.\nThe request list is typed before the grid. Seat that list from the grid in typed order.",
]
CHART_TITLES = [
    "BOARD", "CABIN LOG", "BERTH TAPE", "SEAT LIST", "ROOM SHEET",
    "AUDIT LINES", "PARLOR CARD", "TRANSMISSIONS", "SEAT BLOCKS", "GRID",
]
QUEUE_TITLES = [
    "CALL LIST", "TELEPHONE SLIPS", "REQUEST TAPE", "MESSAGES WAITING", "GROUP NOTES",
    "HOLD LIST", "CALLS", "CALLS AFTER THE LOG", "QUEUE SLIPS", "REQUEST LIST",
]
TAILS = [
    "End of file {slip}. Filed by {clerk} at the Pell Street desk.",
    "Purser {clerk} finished packet {slip} for {vessel}.",
    "End of telex {slip} on {route}.",
    "Night counter copy, file {slip}, kept with the road check.",
    "Room sheet {slip} ends. Return it to {clerk}.",
    "Audit batch {slip} is the inventory the morning desk inherits.",
    "Card {slip} stays with the parlor until {vessel} departs.",
    "Watch {slip} signed by {clerk} after the crossing.",
    "Carbon {slip} stays with the car host on {route}.",
    "Folder {slip} goes back to {clerk} after the list is worked.",
]
SPACE_FMTS = [
    "{space_id} | {travel_date} | {klass} | {mark} | {route} board",
    "{vessel} sails {travel_date} with {space_id} marked {mark} in {klass} passage.",
    "MARK {mark} :: ACCOM {klass} :: BERTH {space_id} :: DAY {travel_date} :: {route}",
    "departure {travel_date} / place {space_id} / accommodation {klass} / mark {mark} / {vessel}",
    "{mark} for room {space_id} on {travel_date}, accommodation {klass}, sheet {route}",
    "Line {space_id} carries date {travel_date}, accommodation {klass}, and mark {mark} for {vessel}",
    "{travel_date} -- {mark} -- {klass} -- {space_id} -- parlor {route}",
    "Transmission {space_id} for {travel_date} reads {mark} under {klass} on {vessel}",
    "{space_id} [{travel_date}] accommodation {klass}; mark {mark}; host copy {slip}",
    "{travel_date} / {mark} / {space_id} / {klass} / grid {route}",
]
REQUEST_FMTS = [
    "Slip {n}. {customer} asked for {party_size} travelers in {klass} on {travel_date}.",
    "{customer} phoned for {party_size} travelers, {klass}, sailing {travel_date}, boat {vessel}.",
    "REQ {n} | {customer} | {travel_date} | {klass} | {party_size} travelers | {route}",
    "{party_size} travelers | {travel_date} | {klass} | {customer} | night counter {slip}",
    "Note {n}. {customer} listed {party_size} travelers for {travel_date} in {klass} on {vessel}.",
    "{customer} / {party_size} travelers / {travel_date} / {klass} / batch {slip}",
    "Queue {n}: {customer} needs {party_size} travelers on {travel_date}, accommodation {klass}.",
    "Call {n} from {customer}: {party_size} travelers, date {travel_date}, accommodation {klass}.",
    "{travel_date} entry for {customer}; {party_size} travelers; {klass} only; carbon {slip}",
    "Line {n}: {klass} on {travel_date} for {party_size} travelers under {customer}",
]
QUEUE_FIRST = {3, 4, 6, 7, 9}


def digester(seed, n):
    state = hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def take(modulo):
        nonlocal state
        value = int.from_bytes(state[:8], "big") % modulo
        state = hashlib.sha256(state).digest()
        return value

    return take


def shuffled(items, take):
    pool = list(items)
    for i in range(len(pool) - 1, 0, -1):
        j = take(i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    return pool


def pick_dates(take):
    count = len(DATES)
    first = take(count)
    second = (first + 1 + take(count - 1)) % count
    third = (second + 1 + take(count - 1)) % count
    while third == first or third == second:
        third = (third + 1) % count
    return [DATES[first], DATES[second], DATES[third]]


def fill_row(fmt, row, scenario, meta, n):
    return fmt.format(
        space_id=row.get("space_id", ""),
        travel_date=row["travel_date"],
        klass=CLASS_CUE[scenario][row["space_class"]],
        mark=STATUS_CUE[scenario].get(row.get("status", ""), ""),
        customer=row.get("customer", ""),
        party_size=row.get("party_size", ""),
        n=n,
        vessel=meta["vessel"],
        route=meta["route"],
        slip=meta["slip"],
        clerk=meta["clerk"],
    )


def render(facts, scenario, meta):
    spaces = [fill_row(SPACE_FMTS[scenario], row, scenario, meta, 0) for row in facts["spaces"]]
    requests = [
        fill_row(REQUEST_FMTS[scenario], row, scenario, meta, n)
        for n, row in enumerate(facts["requests"], 1)
    ]
    parts = [HEADS[scenario].format(**meta), ""]
    if scenario in QUEUE_FIRST:
        parts.append(QUEUE_TITLES[scenario])
        parts.extend(requests)
        parts.append("")
        parts.append(CHART_TITLES[scenario])
        parts.extend(spaces)
    else:
        parts.append(CHART_TITLES[scenario])
        parts.extend(spaces)
        parts.append("")
        parts.append(QUEUE_TITLES[scenario])
        parts.extend(requests)
    parts.append("")
    parts.append(TAILS[scenario].format(**meta))
    return "\n".join(parts)


def build(seed, n):
    take = digester(seed, n)
    scenario = n % 10
    space_spec, request_spec = SCENARIOS[scenario]
    dates = pick_dates(take)
    labels = shuffled(POOLS[scenario], take)
    names = shuffled(CUSTOMERS, take)
    meta = {
        "route": ROUTES[take(len(ROUTES))],
        "vessel": VESSELS[take(len(VESSELS))],
        "clerk": CLERKS[take(len(CLERKS))],
        "slip": 2400 + take(7000),
    }
    spaces = []
    for id_i, date_i, klass, status in space_spec:
        spaces.append({
            "space_id": labels[id_i],
            "travel_date": dates[date_i],
            "space_class": klass,
            "status": status,
        })
    requests = []
    for cust_i, date_i, klass, party in request_spec:
        requests.append({
            "customer": names[cust_i],
            "travel_date": dates[date_i],
            "space_class": klass,
            "party_size": party,
        })
    facts = {"spaces": spaces, "requests": requests}
    return render(facts, scenario, meta), facts


def case_id(seed, n):
    token = f"t9754-{n:02d}"
    if len(token) > 40:
        token = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:12]
    return "v-" + token


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {"id": case_id(args.seed, n), "sample_no": SAMPLE_NO, "input": text, "facts": facts}
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
