import argparse
import hashlib
import json
import sys
from decimal import Decimal

SAMPLE_NO = 350

SITES = [
    "Cedar Ridge Clinic",
    "Westmill Bakery",
    "Ironwood Credit Union",
    "Maple Court Library",
    "Brightpath Dental",
    "Northfork Grain Co",
    "Larkspur Veterinary",
    "Stonebridge Transit",
    "Willow Glen Schools",
    "Redoak Furniture",
    "Pinetop Pharmacy",
    "Clearwater Inns",
    "Summit Civic Hall",
    "Fairview Imaging",
    "Quarry Lane Metals",
    "Aspen Trail Outfitters",
    "Lowell Paper Mill",
    "Dunbar Cold Storage",
    "Yellowbird Farms",
    "Cinder Lane Theater",
]

MONTHS = [
    ("2023-03", 744),
    ("2023-04", 720),
    ("2023-06", 720),
    ("2023-08", 744),
    ("2023-09", 720),
    ("2023-11", 720),
    ("2024-02", 696),
    ("2024-05", 744),
    ("2024-06", 720),
    ("2024-08", 744),
    ("2024-10", 744),
    ("2024-12", 744),
    ("2025-02", 672),
    ("2025-04", 720),
    ("2025-07", 744),
    ("2025-09", 720),
    ("2025-11", 720),
    ("2026-03", 744),
    ("2026-05", 744),
    ("2026-08", 744),
    ("2026-10", 744),
    ("2027-04", 720),
    ("2027-06", 720),
    ("2028-02", 696),
    ("2028-07", 744),
    ("2028-09", 720),
]

MONTH_NAME = {
    "02": "February",
    "03": "March",
    "04": "April",
    "05": "May",
    "06": "June",
    "07": "July",
    "08": "August",
    "09": "September",
    "10": "October",
    "11": "November",
    "12": "December",
}

CARRIERS = ["Fieldline", "Northspan", "Copperlane", "Brightmile", "Westloop", "Stonepath", "Grayharbor", "Millspan"]
ROOMS = ["MDF closet B", "IDF rack C", "basement cage", "clinic core", "warehouse mezzanine", "admin wing", "dock loft", "east vault"]
PLACES = ["Millford", "Oakdale", "Redcliff", "Harrow", "Pembrook", "Larkton", "Westfield", "Pine Hollow"]
MARKS = ["alder", "birch", "cedar", "dune", "elm", "fern", "glen", "hazel", "iris", "juniper", "kelp", "lark", "moss", "newt", "oak", "pine", "quill", "reed", "sage", "thorn"]
CAPS = [100, 200, 500, 1000, 2000, 5000, 10000]
NOISE_PCTS = ["1.7", "2.4", "3.3", "4.8", "6.2", "8.1", "1.25", "3.75"]
MODES = [
    "zero_down",
    "exact",
    "just_under",
    "over_cap",
    "many_tickets",
    "big_fleet",
    "short_month",
    "full_pipe",
    "idle_pipe",
    "clear_miss",
]


def pick(seed, n, label):
    digest = hashlib.sha256(f"{seed}-{n}-{label}".encode()).hexdigest()
    return int(digest[:12], 16)


def dec_of(value):
    if isinstance(value, int) and not isinstance(value, bool):
        return Decimal(value)
    return Decimal(str(value))


def frozen(value):
    return json.loads(json.dumps(value))


def spell(value):
    dumped = json.dumps(value)
    if "." in dumped:
        dumped = dumped.rstrip("0").rstrip(".")
        if dumped in ("", "-"):
            dumped = "0"
    return dumped


def availability(devices, hours, down):
    return round((1 - down / (devices * hours)) * 100, 2)


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal("1")))


def tune(devices, hours, pred, guess, banned):
    total_tenths = devices * hours * 10
    start = int(round(guess * 10))
    if start < 0:
        start = 0
    if start > total_tenths:
        start = total_tenths
    for delta in range(total_tenths + 1):
        options = (start,) if delta == 0 else (start - delta, start + delta)
        for tenths in options:
            if tenths < 0 or tenths > total_tenths:
                continue
            down = frozen(float(Decimal(tenths) / Decimal(10)))
            if dec_of(down) in banned:
                continue
            avail = availability(devices, hours, down)
            if pred(avail):
                return down, avail
    return None


def choose_month(seed, n, mode, devices):
    if mode == "short_month":
        pool = [item for item in MONTHS if item[1] == 696]
    elif mode == "idle_pipe":
        pool = [item for item in MONTHS if item[1] == 720]
    else:
        pool = [item for item in MONTHS if item[1] != 696]
    start = pick(seed, n, "month") % len(pool)
    for offset in range(len(pool)):
        month, hours = pool[(start + offset) % len(pool)]
        mon = int(month[5:7])
        year = int(month[0:4])
        if devices != mon and devices != year:
            return month, hours
    return pool[start]


def choose_incidents(seed, n, mode, devices, mon, year, hours):
    banned = {devices, hours, mon, year, 95, 99, 100}
    if mode == "idle_pipe":
        return 0
    if mode == "many_tickets":
        value = devices + 4 + pick(seed, n, "inc") % 9
    elif mode == "full_pipe":
        value = 1
    elif mode == "clear_miss":
        value = 12 + pick(seed, n, "inc") % 6
    else:
        value = 3 + pick(seed, n, "inc") % 8
    while value in banned:
        value += 1
    if mode == "many_tickets" and value <= devices:
        value = devices + 4
        while value in banned:
            value += 1
    return value


def choose_cap(seed, n, banned):
    start = pick(seed, n, "cap") % len(CAPS)
    for offset in range(len(CAPS)):
        candidate = CAPS[(start + offset) % len(CAPS)]
        if dec_of(candidate) not in banned:
            return frozen(float(candidate))
    return frozen(10000.0)


def choose_peak(seed, n, mode, cap, banned):
    cap_i = int(round(cap))
    if mode == "full_pipe":
        return frozen(float(cap_i))
    if mode == "over_cap":
        options = list(range(115, 145))
    elif mode == "idle_pipe":
        options = [4, 3, 5, 2, 6, 1, 7, 8, 9]
    else:
        options = list(range(40, 81))
    start = pick(seed, n, "peak") % len(options)
    options = options[start:] + options[:start]
    for pct in options:
        peak = frozen(float(Decimal(cap_i) * Decimal(pct) / Decimal(100)))
        if dec_of(peak) in banned or peak <= 0:
            continue
        if mode == "over_cap" and not peak > cap:
            continue
        if mode == "idle_pipe" and not peak < cap * 0.1:
            continue
        if mode not in ("over_cap", "idle_pipe") and not peak < cap:
            continue
        return peak
    if mode == "over_cap":
        return frozen(float(cap_i + 50))
    if mode == "idle_pipe":
        return frozen(1.0)
    return frozen(float(max(1, cap_i // 2)))


def stabilize(facts, mode):
    devices = facts["devices_total"]
    hours = facts["hours_in_month"]
    total = devices * hours
    mon = int(facts["month"][5:7])
    year = int(facts["month"][0:4])
    banned = {
        dec_of(devices), dec_of(hours), dec_of(facts["incidents"]),
        dec_of(mon), dec_of(year), dec_of(95), dec_of(99), dec_of(100), dec_of(0),
        Decimal("99.5"), Decimal("99.9"), Decimal("99.95"),
    }

    def put(down, target):
        facts["devices_down_hours"] = down
        facts["uptime_target"] = target
        return json.loads(json.dumps(facts))

    if mode == "zero_down":
        return put(frozen(0.0), frozen(float(Decimal("99.9"))))
    if mode == "big_fleet":
        return put(frozen(float(Decimal("0.4"))), frozen(float(Decimal("99.5"))))
    if mode == "exact":
        found = tune(devices, hours, lambda avail: cents(avail) == 9950, total * 0.005, banned)
        if found is None:
            down = frozen(float(Decimal(int(round(total * 0.005 * 10))) / Decimal(10)))
            avail = availability(devices, hours, down)
        else:
            down, avail = found
        return put(down, avail)
    if mode == "just_under":
        found = tune(devices, hours, lambda avail: cents(avail) == 9989, total * 0.0011, banned)
        if found is None:
            down = frozen(1.0)
            avail = availability(devices, hours, down)
            target = frozen(float(Decimal(cents(avail) + 1) / Decimal(100)))
            return put(down, target)
        down, avail = found
        return put(down, frozen(float(Decimal("99.9"))))
    if mode == "short_month":
        found = tune(devices, hours, lambda avail: cents(avail) <= 9700, total * 0.035, banned)
        down = found[0] if found else frozen(float(Decimal(int(round(total * 0.035 * 10))) / Decimal(10)))
        return put(down, frozen(float(Decimal("99"))))
    if mode == "clear_miss":
        found = tune(devices, hours, lambda avail: cents(avail) <= 9600, total * 0.05, banned)
        down = found[0] if found else frozen(float(Decimal(int(round(total * 0.05 * 10))) / Decimal(10)))
        return put(down, frozen(float(Decimal("99.95"))))
    if mode == "many_tickets":
        found = tune(devices, hours, lambda avail: 9600 <= cents(avail) <= 9800, total * 0.025, banned)
        down = found[0] if found else frozen(1.0)
        return put(down, frozen(float(Decimal("95"))))
    if mode == "over_cap":
        found = tune(devices, hours, lambda avail: 9992 <= cents(avail) <= 9996, total * 0.0005, banned)
        down = found[0] if found else frozen(0.5)
        return put(down, frozen(float(Decimal("99.9"))))
    if mode == "full_pipe":
        found = tune(devices, hours, lambda avail: 9950 <= cents(avail) <= 9985, total * 0.002, banned)
        down = found[0] if found else frozen(1.0)
        return put(down, frozen(float(Decimal("99"))))
    found = tune(devices, hours, lambda avail: 9997 <= cents(avail) <= 9999, total * 0.0002, banned)
    down = found[0] if found else frozen(0.5)
    return put(down, frozen(float(Decimal("99.95"))))


def fresh_blip(seed, n, used):
    blip = 3 + pick(seed, n, "blip") % 6
    while dec_of(blip) in used:
        blip += 1
    return blip


def fresh_noise(seed, n, used):
    noise = 5400 + pick(seed, n, "noise") % 2000
    while dec_of(noise) in used:
        noise += 23
    return noise


def fresh_pct(seed, n, used):
    start = pick(seed, n, "npct") % len(NOISE_PCTS)
    for offset in range(len(NOISE_PCTS)):
        text = NOISE_PCTS[(start + offset) % len(NOISE_PCTS)]
        if Decimal(text) not in used:
            return text
    return "1.7"


def render(kind, p):
    site, month, month_name = p["site"], p["month"], p["month_name"]
    dev, down, hours, inc = p["dev"], p["down"], p["hours"], p["inc"]
    target, peak, cap = p["target"], p["peak"], p["cap"]
    blip, noise, noise_pct = p["blip"], p["noise"], p["noise_pct"]
    carrier, room, place, mark = p["carrier"], p["room"], p["place"], p["mark"]
    if kind == 0:
        return (
            f"Facilities handoff, binder {mark}, {place}\n"
            f"Build the monthly network report from the poller export, the desk queue, the calendar, and the carrier letter.\n"
            f"Customer on the folder is {site}.\n"
            f"Folder stamp {month} ({month_name}).\n"
            f"The poller export for {room} lists {dev} network devices.\n"
            f"Per-device unreachable time, summed across that monitored fleet, comes to {down} hours.\n"
            f"One firewall failover on a Tuesday night lasted {blip} hours.\n"
            f"The operations calendar for {month_name} counts {hours} hours.\n"
            f"The service desk export contains {inc} entries for this stamp.\n"
            f"The availability target written into the service agreement names {target}.\n"
            f"On the production circuit the busiest five-minute sample reached {peak} Mbps.\n"
            f"The {carrier} order shows {cap} Mbps committed.\n"
            f"A retired lab quote still in the binder reads {noise} Mbps and {noise_pct}."
        )
    if kind == 1:
        return (
            f"Night-shift close log, {place} plant, sleeve {mark}\n"
            f"Run the monthly network report before the shift lead leaves.\n"
            f"Recorder high-water on the live {carrier} link hit {peak} Mbps during the busiest five minutes.\n"
            f"Welcome letter lists {cap} Mbps as the installed commitment.\n"
            f"An unused spare-circuit estimate still quotes {noise} Mbps and {noise_pct}.\n"
            f"Signed clause for monthly availability states {target} as the promise.\n"
            f"Network trouble queue lists {inc} entries.\n"
            f"Wall clock used by dispatch from the first midnight through the last holds {hours} hours.\n"
            f"Unreachable time rolled across every monitored node reads {down} hours.\n"
            f"A loading-dock radio blackout occupied {blip} hours.\n"
            f"Controller inventory for {room} shows {dev} managed nodes.\n"
            f"Close the books for {month_name}. Stamp {month}.\n"
            f"The customer named on the sleeve is {site}."
        )
    if kind == 2:
        return (
            f"Wiring-vendor maintenance packet, job sleeve {mark}, {place}\n"
            f"Prepare the monthly network report for the customer from this packet.\n"
            f"Vendor sheet month field {month}.\n"
            f"Traffic crest on the production graph hit {peak} Mbps.\n"
            f"Circuit ordered from {carrier} at {cap} Mbps.\n"
            f"Draft speed figure from an old slideshow, never built: {noise} Mbps and {noise_pct}.\n"
            f"This packet belongs to {site}.\n"
            f"Asset sheet in {room} counts {dev} routers, switches, and firewalls under monitoring.\n"
            f"Incident slips clipped to the back count {inc} entries.\n"
            f"Combined unreachable time across those devices equals {down} hours.\n"
            f"A generator-test window took {blip} hours on one firewall only.\n"
            f"Customer agreement requires {target} availability.\n"
            f"Billing calendar for {month_name} credits {hours} hours."
        )
    if kind == 3:
        return (
            f"Appendix, technology packet for the {place} board, file {mark}\n"
            f"Staff still owe the monthly network report. These sheets are the source pile.\n"
            f"Operations clock for the close holds {hours} hours.\n"
            f"Priority tickets opened in the window count {inc} entries.\n"
            f"Outage register footer shows {down} hours of fleet downtime.\n"
            f"One core-switch reboot stayed offline {blip} hours.\n"
            f"Monitored population in {room} covers {dev} endpoints.\n"
            f"Schedule A prints {target} beside the availability promise.\n"
            f"Board packet period {month} ({month_name}).\n"
            f"Five-minute high on the {carrier} circuit hit {peak} Mbps.\n"
            f"Provider portal shows the installed rate at {cap} Mbps.\n"
            f"Unfunded upgrade sketch in the same sleeve lists {noise} Mbps and {noise_pct}.\n"
            f"Agency named on the cover sheet: {site}."
        )
    if kind == 4:
        return (
            f"Clinic network change record, {place}, folder {mark}\n"
            f"Change management asked for the monthly network report once these exports were clipped in.\n"
            f"Record owner: {site}.\n"
            f"Handoff sheet lists {cap} Mbps as the installed {carrier} rate.\n"
            f"Graph export on that production link shows {peak} Mbps at the busiest five minutes.\n"
            f"Bench note from a lab trial mentions {noise} Mbps and {noise_pct}.\n"
            f"Change record period {month}.\n"
            f"The uptime promise on the order form is shown as {target}.\n"
            f"Ping scope for {room} includes {dev} monitored gear.\n"
            f"Fleet downtime accumulator finished at {down} hours.\n"
            f"Nurse-call switch work consumed {blip} hours on a single closet switch.\n"
            f"Service desk filed {inc} entries during {month_name}.\n"
            f"Scheduler basis for this close runs {hours} hours."
        )
    if kind == 5:
        return (
            f"Warehouse wireless survey close, {place} dock, tube {mark}\n"
            f"The monthly network report is the deliverable. Survey pages below are the inputs.\n"
            f"Downtime accumulator for the monitored wireless and wired gear finished at {down} hours.\n"
            f"A scan-gun bridge on one aisle held {blip} hours.\n"
            f"Trouble tickets tied to the network count {inc} entries.\n"
            f"Closet survey in {room} found {dev} active network devices.\n"
            f"There are {hours} hours on the wall calendar for {month_name}.\n"
            f"Sampler high point on the {carrier} handoff reads {peak} Mbps.\n"
            f"Purchased commitment for the dock circuit reads {cap} Mbps.\n"
            f"Spare radio quote, declined last spring, still says {noise} Mbps and {noise_pct}.\n"
            f"MSA availability figure is written {target}.\n"
            f"Survey window {month}. Customer is {site}."
        )
    if kind == 6:
        return (
            f"City hall network month folder, {place}, clip {mark}\n"
            f"Clerks asked the network desk to run the monthly network report from this clip.\n"
            f"City folder labeled {month}.\n"
            f"Department on the label: {site}.\n"
            f"Availability promise in the exhibit is written {target}.\n"
            f"Time base written on the folder covers {hours} hours, for {month_name}.\n"
            f"Production monitoring in {room} owns {dev} monitored devices.\n"
            f"On-call log contains {inc} entries for network trouble.\n"
            f"NOC workbook cell for summed unreachable time carries {down} hours.\n"
            f"Council-chamber access point spent {blip} hours dark during a move.\n"
            f"Letter of authority for the {carrier} link lists {cap} Mbps.\n"
            f"Busy-hour capture on the live circuit records {peak} Mbps.\n"
            f"Leftover proposal from a vendor day lists {noise} Mbps and {noise_pct}."
        )
    if kind == 7:
        return (
            f"From: remote operations\n"
            f"Subject: monthly network report sources, sleeve {mark}, {place}\n"
            f"Please run the monthly network report from the backup header and the attached exports.\n"
            f"Backup header month {month} ({month_name}).\n"
            f"Installed commitment on the {carrier} portal reads {cap} Mbps.\n"
            f"Highest five-minute average observed on the production path was {peak} Mbps.\n"
            f"Unreachable hours summed over every monitored device equal {down} hours.\n"
            f"After-hours patch on one firewall held {blip} hours.\n"
            f"The CMDB extract for {room} names {dev} in-service network devices.\n"
            f"Ticket system shows {inc} entries tagged network.\n"
            f"Vendor contract calls for {target} availability.\n"
            f"Calendar span for the backup covers {hours} hours.\n"
            f"Leftover proposal attached behind the export quotes {noise} Mbps and {noise_pct}.\n"
            f"Account name on the backup header: {site}."
        )
    if kind == 8:
        return (
            f"Firewall poll transcript, {place}, reel {mark}\n"
            f"Transcribe this reel into the monthly network report.\n"
            f"Customer spoken at the start of the reel: {site}.\n"
            f"Transcript clock month {month}, {month_name}.\n"
            f"Poller scope around {room} covers {dev} monitored devices.\n"
            f"Operator read the availability target off the contract as {target}.\n"
            f"Summed down time on the availability worksheet reads {down} hours.\n"
            f"A failover drill consumed {blip} hours on the standby unit.\n"
            f"Desk tally on the recording shows {inc} entries.\n"
            f"Observed crest the operator called out hit {peak} Mbps.\n"
            f"Ordered pipe size confirmed on the call reads {cap} Mbps with {carrier}.\n"
            f"Bench test note read aloud, then set aside, said {noise} Mbps and {noise_pct}.\n"
            f"Hours the operator counted on the calendar: {hours}."
        )
    return (
        f"Consortium circuit review, {place} chapter, folio {mark}\n"
        f"The monthly network report goes to the chapter after this review.\n"
        f"Highest five-minute average on the shared {carrier} link was {peak} Mbps.\n"
        f"Downtime total on the chapter worksheet reads {down} hours.\n"
        f"Portal field for the purchased rate shows {cap} Mbps.\n"
        f"Sister-chapter draft mentions {noise} Mbps and {noise_pct}.\n"
        f"Bridge record lists {inc} entries for network trouble.\n"
        f"The purchased availability level reads {target}.\n"
        f"Field count of managed gear in {room} reaches {dev} monitored devices.\n"
        f"A catalog terminal blackout consumed {blip} hours.\n"
        f"From the first midnight through the last, the span covers {hours} hours.\n"
        f"Review period {month} ({month_name}).\n"
        f"Chapter customer: {site}."
    )


def build(seed, n):
    mode = MODES[n % len(MODES)]
    if mode == "many_tickets":
        devices = 8 + pick(seed, n, "dev") % 5
    elif mode == "big_fleet":
        devices = 240 + pick(seed, n, "dev") % 150
    else:
        devices = 18 + pick(seed, n, "dev") % 50
    while devices in (95, 99, 100):
        devices += 1
    month, hours = choose_month(seed, n, mode, devices)
    mon = int(month[5:7])
    year = int(month[0:4])
    incidents = choose_incidents(seed, n, mode, devices, mon, year, hours)
    facts = {
        "site": SITES[pick(seed, n, "site") % len(SITES)],
        "month": month,
        "devices_total": int(devices),
        "devices_down_hours": frozen(1.0),
        "uptime_target": frozen(float(Decimal("99.5"))),
        "incidents": int(incidents),
        "hours_in_month": int(hours),
        "bandwidth_peak_mbps": frozen(1.0),
        "bandwidth_capacity_mbps": frozen(1000.0),
    }
    facts = stabilize(facts, mode)
    banned = {
        dec_of(facts["devices_total"]),
        dec_of(facts["devices_down_hours"]),
        dec_of(facts["uptime_target"]),
        dec_of(facts["incidents"]),
        dec_of(facts["hours_in_month"]),
        dec_of(mon),
        dec_of(year),
    }
    cap = choose_cap(seed, n, banned)
    facts["bandwidth_capacity_mbps"] = cap
    peak_banned = set(banned)
    peak_banned.add(dec_of(cap))
    if mode == "full_pipe":
        peak_banned.discard(dec_of(cap))
    facts["bandwidth_peak_mbps"] = choose_peak(seed, n, mode, cap, peak_banned)
    facts = json.loads(json.dumps(facts))
    used = {
        dec_of(facts["devices_total"]),
        dec_of(facts["devices_down_hours"]),
        dec_of(facts["uptime_target"]),
        dec_of(facts["incidents"]),
        dec_of(facts["hours_in_month"]),
        dec_of(facts["bandwidth_peak_mbps"]),
        dec_of(facts["bandwidth_capacity_mbps"]),
        dec_of(mon),
        dec_of(year),
    }
    blip = fresh_blip(seed, n, used)
    used.add(dec_of(blip))
    noise = fresh_noise(seed, n, used)
    used.add(dec_of(noise))
    noise_pct = fresh_pct(seed, n, used)
    percent_phrase = spell(facts["uptime_target"]) + ("%" if n % 2 == 0 else " percent")
    view = {
        "site": facts["site"],
        "month": facts["month"],
        "month_name": MONTH_NAME[facts["month"][5:7]],
        "dev": spell(facts["devices_total"]),
        "down": spell(facts["devices_down_hours"]),
        "hours": spell(facts["hours_in_month"]),
        "inc": spell(facts["incidents"]),
        "target": percent_phrase,
        "peak": spell(facts["bandwidth_peak_mbps"]),
        "cap": spell(facts["bandwidth_capacity_mbps"]),
        "blip": str(blip),
        "noise": str(noise),
        "noise_pct": noise_pct + "%",
        "carrier": CARRIERS[pick(seed, n, "carrier") % len(CARRIERS)],
        "room": ROOMS[pick(seed, n, "room") % len(ROOMS)],
        "place": PLACES[pick(seed, n, "place") % len(PLACES)],
        "mark": MARKS[n % len(MARKS)],
    }
    return {
        "id": f"v-t350-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": render(n % 10, view),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n)) + "\n")


if __name__ == "__main__":
    main()
