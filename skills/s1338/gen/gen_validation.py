import argparse
import hashlib
import json

SAMPLE_NO = 1338

CUSTOMERS = [
    "Lantern County Parks",
    "Red Clay Orchards",
    "Hollow Brook Farm",
    "Eastgate Property Care",
    "Stone Mill Grounds",
    "Brightwater Marina",
    "Cedar Ridge Golf Club",
    "Northline Landscaping",
    "Westfield Athletic Dept",
    "Maple Street Parks",
    "Oak Bend Cemetery",
    "River Ward Grounds",
    "Pine Hollow Nurseries",
    "Summit Trail Crew",
    "Basin Road Stables",
    "Claymore Civic Works",
]
EQUIPMENT = [
    "Fieldking 21 Walk Mower",
    "Marshreel 30 Greens Unit",
    "Northwind 36 Blower",
    "Harvestrail 18 Saw",
    "Brookside 14 Tiller",
    "Lanternpro 45 Deck",
    "Pondmaster 8 Pump",
    "Cedarline 22 Edger",
    "Arbor LT Trimmer",
    "Claymore Hedge Unit",
    "Summit Walk Behind",
    "Orchard Cart Sprayer",
    "Basin Aerator Two",
    "Ridgeback Reel Five",
    "Holt 28 Brush Saw",
    "Keel 16 Pump",
]
REPAIRS = [
    "Gapped the flywheel magneto",
    "Cleared the deck discharge",
    "Installed a new primer bulb",
    "Set the governor linkage",
    "Rebuilt the rewind starter",
    "Flushed stale fuel from the tank",
    "Replaced the worn spindle",
    "Seated a new kill switch",
    "Dressed the mower blade",
    "Resealed the crankcase cover",
    "Freed a stuck choke plate",
    "Changed the gearbox lubricant",
    "Spliced the throttle cable",
    "Fitted a new recoil grip",
    "Timed the ignition module",
    "Patched the fuel tank seam",
]
PARTS = [
    "Primer bulb",
    "Governor spring",
    "Rewind spring",
    "Spindle assembly",
    "Kill switch",
    "Mower blade",
    "Crankcase gasket",
    "Choke plate",
    "Gearbox lubricant",
    "Throttle cable",
    "Recoil grip",
    "Ignition module",
    "Tank sealant",
    "Flywheel key",
    "Discharge chute",
    "Fuel cap",
]
SHOPS = [
    "Crowe Bench Shop",
    "Hollow Lane Repair",
    "West Dock Power",
    "Millrace Engine Room",
    "Orchard Gate Service",
    "Cinder Lot Cycles",
    "River Bend Mowers",
    "Uphill Two Stroke",
    "Saltbox Equipment",
    "Fence Line Repair",
]
TECHS = [
    "Pell", "Okonkwo", "Alvarez", "Berg", "Nguyen",
    "Crowe", "Petrov", "Shah", "Ibrahim", "Cho",
]
COMPLAINTS = [
    "Will not restart after winter storage",
    "Stalls when the lever is opened",
    "Smokes heavily on first start",
    "Vibrates once brought up to speed",
    "Rope does not catch the pawls",
    "Fuel odor around the filler neck",
    "No spark at the plug boot",
    "Deck will not lift on the lever",
    "Surges at idle in the shade",
    "Oil film at the fill neck",
]
BAYS = ["bay C", "bay F", "bay H", "bay K", "bay M", "bay R"]
MONTHS = ["March", "April", "May", "June", "September", "October"]
DAYS = [17, 19, 23, 27, 29]
HOURS = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 3.5, 4]
QTYS = [1, 2, 3, 4, 5, 6]
PRICES = ["11.35", "16.80", "23.10", "7.45"]
TAGS = ["4412", "4418", "4421", "4426"]
METERS = [268, 412, 537, 690, 824, 1036]
SHAPES = [
    (2, 2), (3, 1), (1, 2), (4, 3), (2, 4),
    (3, 2), (4, 1), (1, 3), (3, 4), (2, 1),
]


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def nat(self):
        seed, n = self.seed, self.n
        raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return int.from_bytes(raw, "big")

    def take(self, items, k):
        pool = list(items)
        rot = self.nat() % len(pool)
        pool = pool[rot:] + pool[:rot]
        chosen = []
        for _ in range(k):
            at = self.nat() % len(pool)
            chosen.append(pool.pop(at))
        return chosen


def fmt(value):
    if isinstance(value, int):
        return str(value)
    return f"{value:.2f}".rstrip("0").rstrip(".")


def as_hours(value):
    if value == int(value):
        return int(value)
    return float(value)


def labor_lines(ctx, pattern):
    lines = []
    for entry in ctx["log"]:
        lines.append(pattern.format(
            h=fmt(entry["hours"]), repair=entry["repair"], tech=ctx["tech"],
        ))
    return lines


def part_lines(ctx, pattern):
    lines = []
    for i, part in enumerate(ctx["parts"]):
        lines.append(pattern.format(
            n=part["quantity"], name=part["name"], tech=ctx["tech"],
            price=PRICES[i], tag=TAGS[i],
        ))
    return lines


def render_counter(ctx):
    body = [
        ctx["shop"].upper(),
        "COUNTER HARD CARD",
        f"Filed {ctx['day']} {ctx['month']}. Ticket {ctx['wo']} on {ctx['bay']}. Tech {ctx['tech']}.",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        "",
        f"Hang tag account: {ctx['customer']}",
        f"Shroud model plate: {ctx['equipment']}",
        f"Trouble written at the counter: {ctx['complaint']}",
        "",
        "Actions the tech wrote, top to bottom",
    ]
    body += labor_lines(
        ctx,
        "Action written on the card: {repair}. Clock stopped for that action at {h} hours, then {tech} initialed the line.",
    )
    body += ["", "Pink cage release stapled behind the card"]
    body += part_lines(
        ctx,
        "Cage line lists {name}, stock tag {tag}. Pieces handed to {tech} on that line, count of {n}. Shelf tag beside it shows ${price}.",
    )
    body.append("Unit washed and parked for pickup.")
    return "\n".join(body)


def render_mail(ctx):
    body = [
        f"From: {ctx['tech']} at {ctx['shop']}",
        "To: the bookkeeper",
        f"Subject: close the bench ticket from {ctx['day']} {ctx['month']}",
        "",
        f"Please post ticket {ctx['wo']}. The drop sheet says: {ctx['complaint']}.",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        "",
        "Parts the cage actually released, top to bottom",
    ]
    body += part_lines(
        ctx,
        "Released {name} from the cage. Piece count written on the bin card was {n}.",
    )
    body += ["", "Time the bench kept, in the order the actions were written"]
    body += labor_lines(
        ctx,
        "Bench note says {repair}. Labor clock on that note was {h} hours and the note was closed.",
    )
    body += [
        "",
        f"The model plate copied onto the yellow copy is {ctx['equipment']}.",
        f"The account named on that yellow copy is {ctx['customer']}.",
        f"Work stood on {ctx['bay']}.",
    ]
    return "\n".join(body)


def render_fleet(ctx):
    body = [
        f"FLEET CLOSEOUT, {ctx['shop']}",
        f"Calendar day {ctx['day']} {ctx['month']}. Internal ticket {ctx['wo']}.",
        f"Unit assigned to {ctx['customer']}",
        f"Equipment brought into {ctx['bay']}: {ctx['equipment']}",
        f"Reported trouble: {ctx['complaint']}",
        f"Closer {ctx['tech']}. Engine hour meter on arrival read {ctx['meter']}.",
        "",
        "Labor grid. Clock figure first, then the action as written.",
    ]
    body += labor_lines(ctx, "{h} hours | {repair} | initialed by the closer")
    body += ["", "Stores issue. Piece count first, then the part as written."]
    body += part_lines(ctx, "{n} | {name} | bin card signed by the closer")
    body.append("Returned to the yard pool after the closer signed.")
    return "\n".join(body)


def render_dealer(ctx):
    body = [
        f"DEALER TEXT EXPORT, {ctx['shop']}",
        f"Export day {ctx['day']} {ctx['month']}. Ticket {ctx['wo']}. {ctx['bay']}.",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        f"Trouble text: {ctx['complaint']}",
        "",
        "Model field",
        ctx["equipment"],
        "",
        "Labor rows. The time cell is followed by the action text.",
    ]
    body += labor_lines(
        ctx,
        "Time cell {h} hours on the row whose action text is {repair}.",
    )
    body += ["", "Bill-to account", ctx["customer"], "", "Issue rows. The part text is followed by the piece count."]
    body += part_lines(
        ctx,
        "Part text {name}, stock tag {tag}, with piece count {n} on the same issue row.",
    )
    body.append(f"Export closed by {ctx['tech']}.")
    return "\n".join(body)


def render_board(ctx):
    body = [
        f"BAY BOARD TRANSCRIPTION, {ctx['shop']}",
        f"Wiped {ctx['day']} {ctx['month']} by {ctx['tech']}. Ticket {ctx['wo']}.",
        f"Board heading for the account: {ctx['customer']}",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        f"Complaint chalked under the heading: {ctx['complaint']}",
        "",
        "Parts column, top to bottom, as chalked",
    ]
    body += part_lines(ctx, "Chalked part {name}. Count chalked beside that part: {n}.")
    body += [
        "",
        f"Model chalked on the right edge: {ctx['equipment']}",
        "",
        f"Labor column on {ctx['bay']}, top to bottom",
    ]
    body += labor_lines(
        ctx,
        "Chalked action {repair}. Time chalked under that action was {h} hours.",
    )
    body.append("Board photographed before it was wiped.")
    return "\n".join(body)


def render_warranty(ctx):
    body = [
        f"WARRANTY DRAFT PACKET, {ctx['shop']}",
        f"Prepared {ctx['day']} {ctx['month']} for the factory desk. Ticket {ctx['wo']}.",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        f"Owner complaint copied onto the draft: {ctx['complaint']}",
        "",
        "Sheet A. Parts fitted, in the order listed",
    ]
    body += part_lines(
        ctx,
        "Fitted part {name}, stock tag {tag}. How many left the cage for it, count of {n}. Shelf figure ${price}.",
    )
    body += ["", "Sheet B. Owner name", ctx["customer"], "", "Sheet C. Labor the bench performed, in order"]
    body += labor_lines(ctx, "Claim labor carries {h} hours for the written action {repair}.")
    body += [
        "",
        "Sheet D. Model the owner registered",
        ctx["equipment"],
        f"Tech {ctx['tech']} on {ctx['bay']}.",
    ]
    return "\n".join(body)


def render_storage(ctx):
    body = [
        f"WINTER STORAGE PULL, {ctx['shop']}",
        f"Pulled {ctx['day']} {ctx['month']}. Ticket {ctx['wo']}. {ctx['bay']}.",
        f"Model coming out of storage: {ctx['equipment']}",
        f"Owner on the storage contract: {ctx['customer']}",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        f"Note from the fall drop: {ctx['complaint']}",
        "",
        "Parts fitted during the wake-up, in order",
    ]
    body += part_lines(ctx, "Wake-up part {name}. Number fitted from the bin: {n}.")
    body += ["", "Wake-up labor, in the order it was done"]
    body += labor_lines(
        ctx,
        "Storage crew logged {h} hours against the line that reads {repair}.",
    )
    body.append(f"Released to the owner by {ctx['tech']}.")
    return "\n".join(body)


def render_rental(ctx):
    body = [
        f"RENTAL RETURN INSPECTION, {ctx['shop']}",
        f"Inspector {ctx['tech']}. {ctx['day']} {ctx['month']}. Ticket {ctx['wo']}. {ctx['bay']}.",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        f"Condition note: {ctx['complaint']}",
        "",
        "Repairs finished before the next rental, in order",
    ]
    body += labor_lines(ctx, "Before the next rental the clock read {h} hours for {repair}.")
    body += ["", "Parts taken off the rental shelf, in order"]
    body += part_lines(
        ctx,
        "Rental shelf item {name}. Taken off the shelf, count of {n}. Shelf money tag ${price}.",
    )
    body += ["", f"Returned by {ctx['customer']}", f"Machine on the trailer: {ctx['equipment']}"]
    return "\n".join(body)


def render_school(ctx):
    body = [
        f"DISTRICT GROUNDS BATCH, {ctx['shop']}",
        f"Week page {ctx['day']} {ctx['month']}. Ticket {ctx['wo']}. {ctx['bay']}.",
        f"Crew account on this page: {ctx['customer']}",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        f"Driver note: {ctx['complaint']}",
        "",
        "Labor rows for this one machine, top to bottom",
    ]
    body += labor_lines(ctx, "District time cell {h} hours sits on the row for {repair}.")
    body += ["", "Stock rows for this one machine, top to bottom"]
    body += part_lines(ctx, "Stock row names {name}. Issued to the crew, count of {n}.")
    body += ["", f"Machine named on the page header: {ctx['equipment']}", f"Page signed by {ctx['tech']}."]
    return "\n".join(body)


def render_phone(ctx):
    body = [
        f"SERVICE WRITER PHONE LOG, {ctx['shop']}",
        f"{ctx['day']} {ctx['month']}. Writer {ctx['tech']}. {ctx['bay']}. Ticket {ctx['wo']}.",
        f"Caller described the unit as {ctx['equipment']}.",
        f"Engine hour meter on arrival read {ctx['meter']}.",
        f"They said the trouble was: {ctx['complaint']}",
        "",
        "Parts they confirmed were already off the cage, in the order named",
    ]
    body += part_lines(ctx, "Named on the call: {name}. How many they confirmed, count of {n}.")
    body += [
        "",
        f"Account they asked to bill: {ctx['customer']}",
        "",
        "What the bench said was finished, in order",
    ]
    body += labor_lines(ctx, "On the call {tech} gave {h} hours as the time for {repair}.")
    body.append("Log left on the desk for the morning post.")
    return "\n".join(body)


RENDERS = [
    render_counter,
    render_mail,
    render_fleet,
    render_dealer,
    render_board,
    render_warranty,
    render_storage,
    render_rental,
    render_school,
    render_phone,
]


def make_row(bag, index, layout_base):
    n_log, n_parts = SHAPES[index % len(SHAPES)]
    customer = CUSTOMERS[(bag.nat() + index) % len(CUSTOMERS)]
    equipment = EQUIPMENT[(bag.nat() + index) % len(EQUIPMENT)]
    shop = SHOPS[bag.nat() % len(SHOPS)]
    tech = TECHS[bag.nat() % len(TECHS)]
    complaint = COMPLAINTS[(bag.nat() + index) % len(COMPLAINTS)]
    bay = BAYS[bag.nat() % len(BAYS)]
    month = MONTHS[bag.nat() % len(MONTHS)]
    day = DAYS[bag.nat() % len(DAYS)]
    meter = METERS[bag.nat() % len(METERS)]
    wo = 4800 + (bag.nat() % 4000)
    repairs = bag.take(REPAIRS, n_log)
    hour_vals = [as_hours(value) for value in bag.take(HOURS, n_log)]
    hour_vals[0] = 0.25 if index % 2 == 0 else 2
    if n_log >= 2 and index % 2 == 1:
        hour_vals[1] = 0.75
    names = bag.take(PARTS, n_parts)
    qtys = bag.take(QTYS, n_parts)
    if index % 4 == 0:
        qtys[-1] = 12
    elif index % 4 == 1:
        qtys[0] = 1
    log = [{"repair": repair, "hours": hours} for repair, hours in zip(repairs, hour_vals)]
    parts = [{"name": name, "quantity": qty} for name, qty in zip(names, qtys)]
    ctx = {
        "customer": customer,
        "equipment": equipment,
        "shop": shop,
        "tech": tech,
        "complaint": complaint,
        "bay": bay,
        "month": month,
        "day": day,
        "meter": meter,
        "wo": wo,
        "log": log,
        "parts": parts,
    }
    text = RENDERS[(layout_base + index) % len(RENDERS)](ctx)
    facts = {"customer": customer, "equipment": equipment, "log": log, "parts": parts}
    return {
        "id": f"v-t1338-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    bag = Bag(args.seed)
    layout_base = bag.nat()
    for index in range(args.per_task):
        print(json.dumps(make_row(bag, index, layout_base)))


if __name__ == "__main__":
    main()
