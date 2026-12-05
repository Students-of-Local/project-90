"""Blind validation rows for recording roast, bake, and dry production data."""

import argparse
import hashlib
import json

SAMPLE_NO = 1363

CUES = {
    "roasted": ("roast", "roasting"),
    "baked": ("bake", "baking"),
    "dried": ("dry", "drying", "dehydrate"),
}

PRODUCTS = {
    "roasted": (
        "Harbor Blend Coffee",
        "South Wharf Cocoa",
        "Copper Kettle Pecans",
        "Lantern Chickpeas",
        "Peaberry",
        "High Mesa Peaberry Coffee",
    ),
    "baked": (
        "Mill Road Crackers",
        "Orchard Rye Biscuits",
        "Pine Street Oat Cakes",
        "Stone Ground Rye Biscuits",
        "Blue Pier Corn Cakes",
        "Rusks",
    ),
    "dried": (
        "Mulberries",
        "Valley Apple Slices",
        "Lowland Chili",
        "Upland Pear Halves",
        "Cedar Mint Leaves",
        "Late Harvest Date Pieces",
    ),
}

MACHINES = {
    "roasted": ("RB-C", "RB-K", "Drum-P", "Drum-W"),
    "baked": ("OV-F", "OV-H", "Tunnel-R", "Tunnel-L"),
    "dried": ("DR-A", "DR-E", "Belt-G", "Belt-J"),
}

# weight whole pounds-free kilograms, unit count, minutes, celsius, inclusive.
BANDS = {
    "roasted": (15, 80, 12, 90, 10, 22, 188, 230),
    "baked": (8, 60, 12, 140, 12, 45, 160, 205),
    "dried": (6, 110, 12, 96, 45, 240, 48, 92),
}

FALLBACK = {
    "roasted": ((36 * 4 + 1) / 4, 47, 11, (208 * 4) / 4),
    "baked": ((27 * 4 + 3) / 4, 43, 16, (190 * 4) / 4),
    "dried": ((33 * 4 + 1) / 4, 46, 57, (80 * 4) / 4),
}

COLORS = (
    "amber", "birch", "cinder", "flint", "garnet",
    "hazel", "ivory", "jasper", "linen", "marble",
)
PLACES = (
    "annex", "cellar", "loft", "nook", "porch",
    "quay", "span", "vault", "wing", "yard",
)
EXTRA = (
    "alpha", "bravo", "cobalt", "delta", "echo",
    "foxtrot", "golf", "hotel", "india", "juliet",
)

TEMPLATES = (
    """Pier Shed kettle hall, morning packet of production data for the production record.

The tender closed asset {machine} on the floor with the product {product} and logged the cycle as {cue} for the book. Enter this cycle in the production record before the cage asks for the pallet. The screen was clear and the drop sounded normal. No other item shared the asset.

The scale slip shows a net weight of {weight} kilograms after the screen. The sack station reports the amount processed as {units} units. Processing time from charge to drop was {minutes} minutes. The controller held the set temperature at {temp} degrees Celsius.

Filing tag {mark} is on the packet. The packet is complete for this cycle.""",
    """Handover note for the night clerk on the tunnel line.

Asset {machine} finished the load of the product {product} for the night clerk. The crew marked the pass as {cue} on the sheet, and this note is what the night clerk records in the production record. The belt sounded steady and the discharge was clean. Nothing from the earlier pass is mixed in.

The discharge counter shows the amount processed as {units} units. Set temperature on the zone dial was {temp} degrees Celsius. The processing time from the start bell to the stop bell was {minutes} minutes. Net weight on the cooling rack scale was {weight} kilograms.

Filing tag {mark} stays with this note. The next cart is a separate job and is not written here.""",
    """Filled traveler card pulled from the line clipboard for the production record.

The product named on the face of the card is {product} from the line. It ran on asset {machine} during the cycle. The operator called the run {cue} on the card. The clerk records from this card rather than from memory. The load left the line in good order and the card was not reused.

Set temperature for the cycle was {temp} degrees Celsius. Processing time printed on the clock line was {minutes} minutes. The in-floor scale shows a net weight of {weight} kilograms. The amount processed, counted at the end of the line, was {units} units.

Filing tag {mark} is written on the back of the card. No other card was filled for this cycle.""",
    """Message from the line lead to the production clerk.

Please record the production data into the production record tonight. The load was the product {product} from the hall, listed as {cue} on the line sheet, and it came off asset {machine} after the all-clear. I walked the line after the all-clear. The instruments were still on the last cycle when I copied them.

The dial showed a set temperature of {temp} degrees Celsius. Net weight on the pallet ticket was {weight} kilograms. Processing time on the cycle timer was {minutes} minutes. The amount processed and wrapped was {units} units.

Filing tag {mark} is the only copy. I will not send another note.""",
    """Cage receipt written at the packaging window for the production record.

The window accepted one load from asset {machine} at the dock. The stencil names the product {product} in full. Net weight copied from the pallet ticket is {weight} kilograms. The wrap sheet lists the amount processed as {units} units. The hanger tag reads {cue} for the clerk, and the clerk should record that word with the load. The window did not split the load.

The hanger tag also gives the processing time as {minutes} minutes and the held temperature as {temp} degrees Celsius.

Filing tag {mark} stays in the window book. The tag stayed on the load.""",
    """Daybook entry made after the scraper work, for the production record.

The scraper was changed only after the cycle ended, so the figures belong to the finished run. The clipboard shows {cue} for that run. The product on that run was {product} from the line, off asset {machine} before the tools came out. The tool work itself has no separate count. Copy the finished cycle into the production record and leave the scraper note beside it.

Processing time on the clipboard was {minutes} minutes. The amount processed before the tools came out was {units} units. Set temperature during the cycle was {temp} degrees Celsius. Net weight written on the same sheet was {weight} kilograms.

Filing tag {mark} closes the daybook line. The entry stops there.""",
    """Quality notebook page left on the clerk desk for the production record.

I watched one cycle on asset {machine} at the desk. The sack stencil names the product {product} in full. This page is the source the clerk records. It was an ordinary end-of-run look, not a hold, and I did not open another page.

The dial showed a set temperature of {temp} degrees Celsius. The notebook names it {cue} for the clerk. The scale ticket shows a net weight of {weight} kilograms. The counter shows the amount processed as {units} units. Processing time on the timer was {minutes} minutes.

Filing tag {mark} is at the top of the page. No other cycle is on this page.""",
    """Radio transcript typed by the shift clerk for the production record.

The clerk typed the call so the cycle can be recorded before the shift change. The product named in the call was {product} from the hall. The tender gave the processing time first, as {minutes} minutes on the clock. Net weight was given next, as {weight} kilograms on the scale. The set temperature was given next, as {temp} degrees Celsius on the dial. The amount processed was given last, as {units} units on the counter. The call then named the asset and the cycle word.

Asset named in the call was {machine} on the floor. The caller said {cue} before the sign-off.

Filing tag {mark} ends the transcript. No further calls concerned this cycle.""",
    """Note to the superintendent from the hall, for the production record.

These are the production data for the book. The amount processed on the discharge tally was {units} units. Net weight on the line sheet was {weight} kilograms. Both figures were read after the cycle, not estimated. The rest of the shift is on other pages.

The asset was {machine} on the sheet. The product was {product} from the hall. Processing time on the cycle clock was {minutes} minutes. The heat setpoint, which is the set temperature, was {temp} degrees Celsius. The sheet classed it {cue} for the book.

Filing tag {mark} is the superintendent copy. Other assets are not included in this note.""",
    """Terminal export cover for the floor register, filed as production data.

The row below is the raw line from the floor terminal for one cycle. The codebook above the row tells the clerk what each column means, so the line is not copied blind. Column item is the product name. Column asset is the machine. Column cycle is the word the crew used for the run. Column net is the weight in kilograms. Column count is the amount processed, in units. Column span is the processing time in minutes. Column heat is the set temperature in degrees Celsius. The terminal sat at the end of the hall and the tender sent the row when the cycle ended. No column was left blank and no earlier row was merged. The clerk files the cover with the row in the production record.

Register row. item {product} | asset {machine} | cycle {cue} | net {weight} kilograms | count {units} units | span {minutes} minutes | heat {temp} degrees Celsius |

Filing tag {mark} ties the cover to the row. The cover and the row belong together.""",
)


def digest_bytes(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def base_int(seed, n):
    return int.from_bytes(digest_bytes(seed, n), "big")


def slot(base, attempt, salt, span):
    y = base ^ ((attempt + 1) * 0x9E3779B97F4A7C15)
    y = (y + (salt + 1) * 0xBF58476D1CE4E5B9) & ((1 << 256) - 1)
    y ^= y >> 30
    y = (y * (salt + 3 + attempt)) & ((1 << 256) - 1)
    return y % span


def forms_ok(forms):
    seen = set()
    for form in forms:
        if not form or form in seen:
            return False
        seen.add(form)
        if form.count(".") > 1:
            return False
        for ch in form:
            if not (ch.isdigit() or ch == "."):
                return False
        if form.startswith("."):
            return False
    for i, left in enumerate(forms):
        for j, right in enumerate(forms):
            if i != j and left in right:
                return False
    return True


def choose_numbers(base, ptype, index):
    w_lo, w_hi, u_lo, u_hi, m_lo, m_hi, t_lo, t_hi = BANDS[ptype]
    w_span = w_hi - w_lo + 1
    u_span = u_hi - u_lo + 1
    m_span = m_hi - m_lo + 1
    t_span = t_hi - t_lo + 1
    for attempt in range(4000):
        w_whole = w_lo + slot(base, attempt, 1, w_span)
        units = u_lo + slot(base, attempt, 2, u_span)
        minutes = m_lo + slot(base, attempt, 3, m_span)
        t_whole = t_lo + slot(base, attempt, 4, t_span)
        w_q = slot(base, attempt, 5, 4)
        t_q = slot(base, attempt, 6, 4)
        if attempt < 600:
            mode = index % 6
            if mode == 0:
                w_whole = w_lo
                units = u_lo
                w_q = 2
            elif mode == 1:
                w_q = 1 + (attempt % 3)
            elif mode == 2:
                t_q = 1 + (attempt % 3)
            elif mode == 3:
                minutes = m_hi
            elif mode == 4:
                w_whole = w_hi
                w_q = 0
            else:
                t_whole = t_lo
                t_q = 0
        weight = (w_whole * 4 + w_q) / 4
        temp = (t_whole * 4 + t_q) / 4
        forms = [
            json.dumps(weight),
            json.dumps(units),
            json.dumps(minutes),
            json.dumps(temp),
        ]
        if forms_ok(forms):
            return weight, int(units), int(minutes), temp
    weight, units, minutes, temp = FALLBACK[ptype]
    return weight, int(units), int(minutes), temp


def filing_tag(index):
    return "{0} {1} {2}".format(
        COLORS[index % 10],
        PLACES[(index // 10) % 10],
        EXTRA[(index // 100) % 10],
    )


def row_id(index):
    body = "t1363-{0:02d}".format(index)
    if len(body) > 40:
        body = "t{0:x}".format(index)
        if len(body) > 40:
            body = body[:40]
    return "v-" + body


def build_rows(seed, per_task):
    types = ("roasted", "baked", "dried")
    offset = base_int(seed, 0) % 3
    seen = {"roasted": 0, "baked": 0, "dried": 0}
    rows = []
    count = per_task if per_task > 0 else 0
    for index in range(count):
        ptype = types[(offset + index) % 3]
        cue = CUES[ptype][seen[ptype] % len(CUES[ptype])]
        seen[ptype] += 1
        base = base_int(seed, index)
        product = PRODUCTS[ptype][(base >> 8) % len(PRODUCTS[ptype])]
        machine = MACHINES[ptype][(base >> 20) % len(MACHINES[ptype])]
        weight, units, minutes, temp = choose_numbers(base, ptype, index)
        text = TEMPLATES[index % len(TEMPLATES)].format(
            machine=machine,
            product=product,
            cue=cue,
            weight=json.dumps(weight),
            units=json.dumps(units),
            minutes=json.dumps(minutes),
            temp=json.dumps(temp),
            mark=filing_tag(index),
        ).strip()
        facts = {
            "machine_id": machine,
            "product_type": ptype,
            "product_name": product,
            "weight_kg": weight,
            "amount_processed_units": units,
            "processing_minutes": minutes,
            "temperature_c": temp,
        }
        rows.append(
            {
                "id": row_id(index),
                "sample_no": SAMPLE_NO,
                "input": text,
                "facts": facts,
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
