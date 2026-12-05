import argparse
import hashlib
import json


GIVEN = (
    "Lena", "Marcus", "Priya", "Owen", "Sofia", "Helen", "Jonah", "Ruth",
    "Diego", "Naomi", "Caleb", "Iris", "Farah", "Thomas", "Greta", "Andre",
    "Willa", "Samir", "June", "Hugo", "Clara", "Malik", "Edith", "Felix",
    "Amina", "Peter", "Rosa", "Victor", "Leah", "Simon", "Dana", "Cole",
)
FAMILY = (
    "Cho", "Hale", "Nandakumar", "Briggs", "Marchetti", "Okonkwo", "Feldman", "Calder",
    "Alvarez", "Brooks", "Nguyen", "Pell", "Qureshi", "Lindholm", "Baptiste", "Crowe",
    "Haddad", "Benedetti", "Voss", "Stewart", "Romero", "Navarro", "Diallo", "Lang",
    "Klein", "Shaw", "Ortega", "Peck", "Ibarra", "Brennan", "Adler", "Trent",
)
MIDDLE = ("North", "South", "East", "West", "Upper", "Lower", "Inner", "Outer")

# Each slot is one document and one clinical edge. The seed only picks inside the slot.
PROFILES = (
    {
        "sph": (-64, -24),
        "cyl": (-16, -2),
        "axes": (5, 15, 35, 55, 70, 85, 110, 125, 155, 175),
        "pairs": ((48, 0), (52, 0), (56, 0), (50, 0), (54, 0)),
    },
    {
        "sph": (16, 40),
        "cyl": (1, 10),
        "axes": (70, 80, 90, 100, 110),
        "pairs": ((0, 48), (0, 52), (0, 56), (0, 60), (0, 50)),
    },
    {
        "sph": (-20, -2),
        "cyl": (0, 0),
        "axes": (180,),
        "pairs": ((48, 52), (48, 56), (44, 48), (50, 54), (40, 44)),
    },
    {
        "sph": (1, 12),
        "cyl": (-24, -12),
        "axes": (80, 85, 90, 95, 100),
        "pairs": ((60, 44), (64, 40), (56, 36), (72, 48), (60, 40)),
    },
    {
        "sph": (0, 0),
        "cyl": (-12, -2),
        "axes": (40, 45, 50, 130, 135, 140),
        "pairs": ((50, 0), (48, 0), (52, 0), (56, 0), (44, 0)),
    },
    {
        "sph": (-12, -1),
        "cyl": (1, 6),
        "axes": (165, 170, 175, 180),
        "pairs": ((40, 56), (44, 60), (36, 54), (32, 48), (40, 64)),
    },
    {
        "sph": (-60, -28),
        "cyl": (0, 0),
        "axes": (0,),
        "pairs": ((72, 32), (64, 32), (60, 36), (72, 40), (64, 36)),
    },
    {
        "sph": (8, 24),
        "cyl": (-8, -1),
        "axes": (1, 2, 3, 178, 179),
        "pairs": ((72, 48), (64, 48), (60, 48), (72, 52), (64, 44)),
    },
    {
        "sph": (-24, -4),
        "cyl": (-10, -2),
        "axes": (120, 125, 130, 135, 140, 145, 150),
        "pairs": ((44, 60), (40, 64), (32, 56), (36, 60), (44, 72)),
    },
    {
        "sph": (20, 48),
        "cyl": (0, 0),
        "axes": (90,),
        "pairs": ((48, 64), (48, 60), (52, 72), (44, 56), (50, 64)),
    },
)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def __call__(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest, "big")


def shuffled(items, draw):
    bag = list(items)
    i = len(bag) - 1
    while i > 0:
        j = draw() % (i + 1)
        bag[i], bag[j] = bag[j], bag[i]
        i -= 1
    return bag


def pick_span(draw, lo, hi):
    return lo + (draw() % (hi - lo + 1))


def pick_item(draw, items):
    return items[draw() % len(items)]


def quarters(k):
    return k / 4.0


def diopter_token(k):
    body = json.dumps(quarters(k))
    if k > 0:
        return "+" + body
    return body


def mm_token(k):
    return json.dumps(quarters(k))


def person_name(i, given, family):
    first = given[i % len(given)]
    last = family[i % len(family)]
    cycle = i // len(given)
    if cycle == 0:
        return first + " " + last
    return first + " " + MIDDLE[(cycle - 1) % len(MIDDLE)] + " " + last


def cue_for(eye, spelled):
    if eye == "OD":
        return "right eye" if spelled else "OD"
    return "left eye" if spelled else "OS"


def lines(*rows):
    nl = chr(10)
    return nl.join(rows) + nl


def doc_contact_order(p):
    return lines(
        "HARBOR OPTICAL",
        "Pier Street, North Bend",
        "Soft-lens ticket. Hold the diagnostic set.",
        "The fitter needs a corneal-plane result and must not order the phoropter powers as written.",
        f"Patient {p['name']}",
        "Refraction strip",
        f"{p['cue']} {p['sph']} {p['cyl']} x {p['axis']}",
        f"Phoropter vertex {p['src']} mm",
        f"Cornea vertex {p['dst']} mm",
        "Calculate the correction for this refractive error, write it on the ticket, and only then send the set to the trial cabinet.",
    )


def doc_cornea_to_frame(p):
    return lines(
        "RIVER CLINIC",
        "Mill Road, Cedar Falls",
        "Note from the contact desk to the spectacle desk.",
        f"{p['name']} is leaving corneal lenses and has asked for glasses.",
        f"The {p['cue']} was measured on the cornea.",
        f"Corneal vertex {p['src']} mm. Frame vertex {p['dst']} mm.",
        f"Corneal finding {p['sph']} {p['cyl']} x {p['axis']}",
        "Do not glaze the corneal finding.",
        "Calculate the correction for the refractive error at the frame and return that prescription.",
    )


def doc_spherical_ticket(p):
    return lines(
        "LANE FOUR DISPENSARY",
        "Oak Court, Red Hollow",
        "Spherical distance job. No slab-off and no tint.",
        "The cylinder entry is zero because the refraction is spherical. The axis is stored so the lab sheet stays complete.",
        f"Patient {p['name']}",
        f"Laterality {p['cue']}",
        f"Sphere {p['sph']} diopters",
        f"Cylinder {p['cyl']} diopters",
        f"Axis {p['axis']} degrees",
        f"Refraction taken at {p['src']} mm",
        f"Frame to be glazed at {p['dst']} mm",
        "Calculate the refractive correction for that frame before surfacing.",
    )


def doc_high_cyl_sheet(p):
    return lines(
        "EAST BENCH",
        "Trial Alley, Westford",
        "Trial-frame worksheet. High cylinder. The ordered frame sits closer than the trial frame used on this eye.",
        f"Name {p['name']}",
        f"Tested on the {p['cue']}",
        f"Axis {p['axis']} degrees",
        f"Cylinder {p['cyl']} diopters",
        f"Sphere {p['sph']} diopters",
        f"Trial-frame vertex {p['src']} mm",
        f"Ordered-frame vertex {p['dst']} mm",
        "Calculate a vertex correction for the refractive error and transfer it to the order pad.",
    )


def doc_plano_contact(p):
    return lines(
        "CORAL LENS STUDIO",
        "Bay Lane, Gray Harbor",
        "Plano sphere with astigmatism. The lens will sit on the cornea, so the lane finding has to be moved in.",
        f"Record {p['name']}",
        f"Eye {p['cue']}",
        f"Wear vertex {p['dst']} mm",
        f"Lane vertex {p['src']} mm",
        f"Finding {p['sph']} {p['cyl']} x {p['axis']}",
        "Calculate the corneal correction for the refractive error and file it on the lens order.",
    )


def doc_register(p):
    return lines(
        "WEST OPTICAL",
        "Market Row, Cold Spring",
        "Dispensing register. Plus-cylinder notation, copied as the lane wrote it. Do not transpose this page.",
        "Columns are patient, eye, sphere, cylinder, axis, measured vertex mm, and ordered vertex mm.",
        f"{p['name']} | {p['cue']} | {p['sph']} | {p['cyl']} | {p['axis']} | {p['src']} | {p['dst']}",
        "Calculate the ordered correction for the refractive error before this row is signed out.",
    )


def doc_delivery_log(p):
    return lines(
        "DELIVERY CAGE LOG",
        "Loading Court, Stone Ferry",
        "Status held. Not released. Vertex compensation is still missing, so the parcel cannot leave.",
        f"Carrier {p['name']}",
        f"Side {p['cue']}",
        f"Logged sphere {p['sph']}",
        f"Logged cylinder {p['cyl']}",
        f"Logged axis {p['axis']} degrees",
        f"Logged from {p['src']} mm",
        f"Logged to {p['dst']} mm",
        "Calculate the correction for the refractive error before this log line is released.",
    )


def doc_frame_swap(p):
    return lines(
        "FRAME SWAP MEMO",
        "Hill Road, Little Bend",
        f"Surfacing room, please take {p['name']}.",
        "The trial frame sat farther out than the frame that will be worn. Keep the axis and recompute the powers.",
        f"Findings are for the {p['cue']}.",
        f"Old stop {p['src']} mm. New stop {p['dst']} mm.",
        f"Powers {p['sph']} {p['cyl']} x {p['axis']}",
        "Calculate the correction for the refractive error at the new stop.",
    )


def doc_schedule(p):
    return lines(
        "SCHEDULE BOARD",
        "Shop Floor, High Prairie",
        "The measurement column is the lane. The wear column is the frame that leaves the shop. Dispense only the compensated powers.",
        f"Eye {p['cue']}",
        f"Name {p['name']}",
        f"Sphere cell {p['sph']}",
        f"Cylinder cell {p['cyl']}",
        f"Axis cell {p['axis']}",
        f"Measurement {p['src']} mm",
        f"Wear {p['dst']} mm",
        "Calculate the correction for the refractive error shown on this schedule.",
    )


def doc_encounter(p):
    return lines(
        "AFTERNOON CLINIC",
        "Chapel Street, White Oaks",
        "Encounter print for a distance correction. No near addition is written on this visit.",
        f"Account {p['name']}",
        f"This print applies to the {p['cue']}.",
        f"Lenses will be worn at {p['dst']} mm. The refraction was taken at {p['src']} mm.",
        f"Axis {p['axis']} degrees, cylinder {p['cyl']}, sphere {p['sph']}.",
        "Calculate the correction for the refractive error on this encounter before it is signed.",
    )


DOCS = (
    doc_contact_order,
    doc_cornea_to_frame,
    doc_spherical_ticket,
    doc_high_cyl_sheet,
    doc_plano_contact,
    doc_register,
    doc_delivery_log,
    doc_frame_swap,
    doc_schedule,
    doc_encounter,
)


def build_row(draw, i, given, family, eye):
    profile = PROFILES[i % len(PROFILES)]
    spelled = (i % 2 == 1)
    sph_k = pick_span(draw, profile["sph"][0], profile["sph"][1])
    cyl_k = pick_span(draw, profile["cyl"][0], profile["cyl"][1])
    axis = pick_item(draw, profile["axes"])
    src_k, dst_k = pick_item(draw, profile["pairs"])
    parts = {
        "name": person_name(i, given, family),
        "cue": cue_for(eye, spelled),
        "sph": diopter_token(sph_k),
        "cyl": diopter_token(cyl_k),
        "axis": str(axis),
        "src": mm_token(src_k),
        "dst": mm_token(dst_k),
    }
    facts = {
        "patient": parts["name"],
        "eye": eye,
        "refraction": {
            "sphere": quarters(sph_k),
            "cylinder": quarters(cyl_k),
            "axis": axis,
        },
        "vertex": {
            "from_mm": quarters(src_k),
            "to_mm": quarters(dst_k),
        },
    }
    text = DOCS[i % len(DOCS)](parts)
    return {
        "id": f"v-t823-{i:02d}",
        "sample_no": 823,
        "input": text,
        "facts": facts,
    }


def generate(seed, count):
    draw = Draw(seed)
    given = shuffled(GIVEN, draw)
    family = shuffled(FAMILY, draw)
    eyes = ["OD" if draw() % 2 == 0 else "OS" for _ in range(count)]
    if count >= 2 and len(set(eyes)) < 2:
        eyes[-1] = "OS" if eyes[0] == "OD" else "OD"
    return [build_row(draw, i, given, family, eyes[i]) for i in range(count)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        print(json.dumps(row, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
