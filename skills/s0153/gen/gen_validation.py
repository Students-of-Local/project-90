import argparse
import hashlib
import json
import sys

SAMPLE_NO = 153

PROJECTS = (
    "Maple Harbor outbound",
    "Cedar Ridge replenishment",
    "North Basin export cell",
    "Red Maple inbound lane",
    "Quarry Street crossdock",
    "Blue Heron spare parts",
    "Milltown returns lane",
    "East Wharf grocery cell",
    "Pine Street store delivery",
    "Silver Brook vendor lane",
    "Oak Ferry consolidation",
    "Little River store replenishment",
    "Granite Bend transfer",
    "West Orchard cold chain",
    "Cinder Wharf lane 4",
    "Fairview pharmacy drops",
)

DESCRIPTIONS = (
    "Skid steer",
    "Gate labor",
    "Pallet wrap",
    "Yard lighting",
    "Trailer spotting",
    "Cold storage",
    "Gate clerk",
    "Stretch film",
    "Shuttle driver",
    "Crane standby",
    "Pallet jack",
    "Night security",
    "Label stock",
    "Ramp crew",
    "Battery swap",
    "Seal tags",
    "Yard tractor",
    "Inventory count",
    "Dunnage bags",
    "Crossdock fee",
    "Apron sweeping",
    "Reefer plug",
    "Sort labor",
    "Cage rental",
    "Banding wire",
    "Lot rental",
    "Guard shack",
    "Scale tickets",
    "Van loading",
    "Bin rental",
    "Tow motor",
    "Shift premium",
    "Kitting bench",
    "Lane marking",
    "Spill kits",
    "Door seals",
    "Pallet repair",
    "Scan labor",
    "Bulk bags",
    "Case picking",
)

ITEM_COUNTS = (2, 3, 2, 4, 1, 3, 2, 3, 2, 4)
ESC_CENTS = (300, 250, 400, 175, 500, 0, 1150, 325, 600, 200)
PERIODS = (3, 5, 4, 8, 1, 6, 10, 2, 12, 7)
MONTHS = (
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
EXTRA_A = ("Amber", "Birch", "Cinder", "Delta", "Elm", "Fulton", "Garnet", "Hazel")
EXTRA_B = (
    "staging",
    "handling",
    "storage",
    "drayage",
    "sorting",
    "packing",
    "weighing",
    "labeling",
)
EXTRA_C = ("alpha", "bravo", "cedar", "delta", "echo", "foxtrot", "golf", "hotel")
ACTIONS = (
    "develop cost estimates",
    "maintain cost estimates",
    "develop forecasts",
    "maintain forecasts",
    "develop cost models",
    "maintain cost models",
)


def token_u32(seed, n):
    raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(raw[:4], "big")


def shuffled(seed, tag, options):
    pool = list(options)
    i = len(pool) - 1
    while i > 0:
        j = token_u32(seed, f"{tag}-swap-{i}") % (i + 1)
        pool[i], pool[j] = pool[j], pool[i]
        i -= 1
    return pool


def token_and_value(cents):
    neg = cents < 0
    mag = abs(int(cents))
    whole, frac = divmod(mag, 100)
    if frac == 0:
        body = str(whole)
    elif frac % 10 == 0:
        body = "%d.%d" % (whole, frac // 10)
    else:
        body = "%d.%02d" % (whole, frac)
    token = "-" + body if neg else body
    value = mag / 100.0
    if neg:
        value = -value
    return token, value


def cost_words(cents):
    token, value = token_and_value(cents)
    if value < 0:
        return token
    return "$" + token


def pct_phrase(cents, kind):
    token, _value = token_and_value(cents)
    if kind % 2 == 0:
        return token + "%"
    return token + " percent"


def horizon_phrase(periods):
    if periods == 1:
        return "1 year (1 forecast period)"
    return f"{periods} years ({periods} forecast periods)"


def alpha_tag(k):
    n = k + 8
    parts = []
    while n > 0:
        parts.append(EXTRA_C[n % 8])
        n //= 8
    return " ".join(parts)


def extra_desc(k, _order):
    return EXTRA_A[k % 8] + " " + EXTRA_B[(k // 8) % 8] + " " + alpha_tag(k)


def extra_project(k, order):
    return order[k % len(order)] + " " + alpha_tag(k)


def unique_names(seed, tag, pool, n, extra_fn):
    order = shuffled(seed, tag, pool)
    names = []
    seen = set()
    k = 0
    while len(names) < n:
        name = order[k] if k < len(order) else extra_fn(k, order)
        k += 1
        if name and name == name.strip() and name not in seen:
            seen.add(name)
            names.append(name)
        if k > n + len(order) + 1000:
            raise RuntimeError("name pool exhausted")
    return names


def item_block(kind, item):
    d = item["description"]
    q = str(item["quantity"])
    c = item["cost_words"]
    if kind == 0:
        return f"Item: {d}\nQty: {q}\nPrice each: {c}"
    if kind == 1:
        return f"Unit cost {c} | Qty {q} | Item {d}"
    if kind == 2:
        return f"{d} | units {q} | rate {c}"
    if kind == 3:
        return f"Keep {d}; count {q}; cost each {c}"
    if kind == 4:
        return f"Element {d}\nDriver quantity {q}\nCost per unit {c}"
    if kind == 5:
        return f"Model line for {d} carries quantity {q} at unit cost {c}"
    if kind == 6:
        return f"WO item {d} -- order {q} -- rate {c}"
    if kind == 7:
        tag = "Credit" if item["unit_cost"] < 0 else "Charge"
        return f"{tag} line {d}: qty {q}, amount each {c}"
    if kind == 8:
        return f"{d} | {q} | {c}"
    if kind == 9:
        return f"{d}, qty {q}, rate {c}"
    raise RuntimeError("unknown kind")


def join_items(kind, items):
    blocks = [item_block(kind, it) for it in items]
    if kind in (0, 4):
        return "\n\n".join(blocks)
    return "\n".join(blocks)


def document(kind, project, items, esc_cents, periods):
    body = join_items(kind, items)
    pct = pct_phrase(esc_cents, kind)
    span = horizon_phrase(periods)
    month = MONTHS[kind]
    if kind == 0:
        parts = [
            "Logistics desk - vendor quote packet",
            "From: Morgan Hale, cost engineer",
            "Site: Millworks dock",
            f"Prepared in {month}.",
            "Use this packet to develop cost estimates.",
            f"Lane: {project}.",
            "Quoted charges follow. Northline Handling sent these rates for the new build.",
            body,
            f"Annual escalation {pct}.",
            f"Price the estimate over {span}.",
            "Transcribe only these quotes into the new estimate.",
        ]
    elif kind == 1:
        parts = [
            "Logistics desk - estimate maintenance worksheet",
            "From: Casey Brooks, estimate owner",
            "Site: Red Barn campus",
            f"Prepared in {month}.",
            "Use this worksheet to maintain cost estimates.",
            f"Keep {span} on the maintained estimate.",
            f"The escalation to hold on the maintained estimate is {pct}.",
            "Rate register. This register lists every line in the estimate.",
            body,
            f"Lane name on the worksheet footer: {project}.",
        ]
    elif kind == 2:
        parts = [
            "Logistics desk - forecast development sheet",
            "From: Riley Chen, forecast planner",
            "Site: Northline yard",
            f"Prepared in {month}.",
            "Use this sheet to develop forecasts.",
            f"Apply escalation of {pct} each year.",
            f"The forecast covers {span}.",
            "Source lines for the forecast follow.",
            body,
            f"Forecast name: {project}.",
            "Planning will take the developed forecast into the staffing huddle.",
        ]
    elif kind == 3:
        parts = [
            "Logistics desk - rolling forecast maintenance",
            "From: Avery Singh, forecast desk",
            "Site: Fairwind warehouse",
            f"Prepared in {month}.",
            "Use this note to maintain forecasts.",
            "The prior publication is withdrawn. The lines below are the full forecast.",
            body,
            f"The forecast name stays {project}.",
            f"Retain {span} in the maintained forecast.",
            f"Escalation on this maintenance pass is {pct}.",
        ]
    elif kind == 4:
        parts = [
            "Logistics desk - cost model development spec",
            "From: Jordan Hale, model builder",
            "Site: Stonepier gate",
            f"Prepared in {month}.",
            "Use this spec to develop cost models.",
            f"Develop the model for {project}.",
            f"The model steps forward across {span}.",
            f"Feed the model an escalation of {pct}.",
            "Cost elements",
            body,
            "The model is new, so there is no baseline version to copy.",
        ]
    elif kind == 5:
        parts = [
            "Logistics desk - cost model maintenance log",
            "From: Parker Diaz, model owner",
            "Site: Lowbridge terminal",
            f"Prepared in {month}.",
            "Use this log to maintain cost models.",
            f"The model under maintenance is {project}.",
            "Idle crews stay in the model at the quantity shown, including zero when a crew is parked.",
            f"Escalation held in the model is {pct}.",
            body,
            f"The maintained model still runs for {span}.",
        ]
    elif kind == 6:
        parts = [
            "Logistics desk - work order estimate packet",
            "From: Quinn Alvarez, cost engineer",
            "Site: Eastfield dock",
            f"Prepared in {month}.",
            "Packet marker: NL-MH",
            "Use this packet to develop cost estimates.",
            "The open work orders below were priced from the commercial rate sheet.",
            body,
            f"The estimate title is {project}.",
            f"Price the estimate for {span}.",
            f"Escalation clause in the packet: {pct}.",
        ]
    elif kind == 7:
        parts = [
            "Logistics desk - estimate redline",
            "From: Skyler Brooks, estimate desk",
            "Site: Copperleaf yard",
            f"Prepared in {month}.",
            "Use this redline to maintain cost estimates.",
            "A minus sign immediately before the digits marks a credit. This redline restates every line in the estimate.",
            f"Escalation remains {pct}.",
            f"Redline set for {project}.",
            body,
            f"The maintained estimate spans {span}.",
        ]
    elif kind == 8:
        parts = [
            "Logistics desk - appropriation and purchasing register",
            "From: Reese Patel, forecast planner",
            "Site: Sandhill warehouse",
            f"Prepared in {month}.",
            "Use this register to develop forecasts.",
            f"Horizon on the appropriation: {span}.",
            f"The forecast is for {project}.",
            "Purchasing register",
            "Element | units | unit cost",
            body,
            f"The appropriation carries escalation of {pct}.",
            "Build the forecast from this register and the appropriation note.",
        ]
    elif kind == 9:
        parts = [
            "Logistics desk - cost model data file",
            "From: Drew Okonkwo, model owner",
            "Site: Brightwater terminal",
            f"Prepared in {month}.",
            "Use this file to maintain cost models.",
            "Codebook: each data row names the cost element, then qty as the quantity, then rate as the unit cost.",
            "The escalation figure is the annual percent. The run length is how long the model runs.",
            "Data rows",
            body,
            f"Annual escalation stored for the run: {pct}.",
            f"Run length: {span}.",
            f"Model name in the file header: {project}.",
        ]
    else:
        raise RuntimeError("unknown kind")
    return "\n".join(parts)


def escalation_cents(seed, i):
    kind = i % 10
    base = ESC_CENTS[kind]
    if base == 0:
        return 0
    bump = (token_u32(seed, f"esc-{i}") % 4) * 25
    return base + bump


def line_items_for(seed, i, descs):
    kind = i % 10
    count = len(descs)
    items = []
    k = 0
    while k < count:
        quarters = token_u32(seed, f"qtr-{i}-{k}") % 4
        dollars = 20 + token_u32(seed, f"dol-{i}-{k}") % 1500
        cents = dollars * 100 + quarters * 25
        if kind == 7 and k == 0:
            cents = -cents
        q = 1 + token_u32(seed, f"qty-{i}-{k}") % 36
        if kind == 4:
            q = 1
        if kind == 8 and k == 0:
            q = 1500 + token_u32(seed, f"bulk-{i}") % 400
        if kind == 5 and k == count - 1:
            q = 0
        _token, value = token_and_value(cents)
        items.append(
            {
                "description": descs[k],
                "quantity": int(q),
                "unit_cost": value,
                "cost_words": cost_words(cents),
            }
        )
        k += 1
    return items


def build_rows(seed, n):
    counts = [ITEM_COUNTS[i % 10] for i in range(n)]
    projects = unique_names(seed, "proj", PROJECTS, n, extra_project)
    desc_pool = unique_names(seed, "desc", DESCRIPTIONS, sum(counts), extra_desc)
    cursor = 0
    rows = []
    i = 0
    while i < n:
        kind = i % 10
        chunk = desc_pool[cursor : cursor + counts[i]]
        cursor += counts[i]
        items = line_items_for(seed, i, chunk)
        esc_cents = escalation_cents(seed, i)
        _esc_token, esc_value = token_and_value(esc_cents)
        periods = PERIODS[kind]
        text = document(kind, projects[i], items, esc_cents, periods)
        facts_items = []
        for it in items:
            facts_items.append(
                {
                    "description": it["description"],
                    "quantity": it["quantity"],
                    "unit_cost": it["unit_cost"],
                }
            )
        rows.append(
            {
                "id": f"v-s0153-{i:02d}",
                "sample_no": SAMPLE_NO,
                "input": text,
                "facts": {
                    "project": projects[i],
                    "line_items": facts_items,
                    "escalation_percent": esc_value,
                    "periods": int(periods),
                },
            }
        )
        i += 1
    return rows


def glued_before(text, i):
    if i == 0:
        return False
    ch = text[i - 1]
    return ch.isdigit() or ch == "." or ch == "-"


def glued_after(text, i):
    if i >= len(text):
        return False
    ch = text[i]
    if ch.isdigit():
        return True
    if ch == "." and i + 1 < len(text) and text[i + 1].isdigit():
        return True
    return False


def has_number_token(text, token):
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        after_i = i + len(token)
        if not glued_before(text, i) and not glued_after(text, after_i):
            return True
        start = i + 1


def has_phrase(text, phrase):
    if not phrase or phrase.strip() != phrase:
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ""
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else ""
        if (i == 0 or not before.isalnum()) and (after_i == len(text) or not after.isalnum()):
            return True
        start = i + 1


def cents_of(value):
    sign = -1 if value < 0 else 1
    return sign * int(round(abs(float(value)) * 100))


def wording_key(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append("0")
                in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                out.append(" ")
                in_space = True
        else:
            in_digits = False
            in_space = False
            out.append(ch)
    return "".join(out).strip()


def fold_input(text):
    return " ".join(text.lower().split())


def fail(msg):
    sys.stderr.write(msg + "\n")
    raise SystemExit(1)


def validate(rows):
    ids = set()
    folded = set()
    wordings = []
    n = len(rows)
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            fail("row keys")
        ident = row["id"]
        if ident in ids or not ident.startswith("v-"):
            fail("id")
        rest = ident[2:]
        if not (1 <= len(rest) <= 40):
            fail("id length")
        for ch in rest:
            if not (ch.isalnum() or ch == "-"):
                fail("id shape")
        ids.add(ident)
        if row["sample_no"] != SAMPLE_NO or isinstance(row["sample_no"], bool):
            fail("sample")
        text = row["input"]
        if not isinstance(text, str) or text.strip() == "":
            fail("input")
        key = fold_input(text)
        if key in folded:
            fail("duplicate input")
        folded.add(key)
        wordings.append(wording_key(text))
        facts = row["facts"]
        if set(facts) != {"project", "line_items", "escalation_percent", "periods"}:
            fail("facts keys")
        project = facts["project"]
        if not isinstance(project, str) or project.strip() == "" or project != project.strip():
            fail("project")
        if not has_phrase(text, project):
            fail("project missing")
        items = facts["line_items"]
        if not isinstance(items, list) or not items:
            fail("items")
        for it in items:
            if set(it) != {"description", "quantity", "unit_cost"}:
                fail("item keys")
            desc = it["description"]
            qty = it["quantity"]
            cost = it["unit_cost"]
            if not isinstance(desc, str) or desc.strip() == "" or desc != desc.strip():
                fail("desc")
            if not isinstance(qty, int) or isinstance(qty, bool):
                fail("qty type")
            if not isinstance(cost, float) or isinstance(cost, bool):
                fail("cost type")
            if not has_phrase(text, desc):
                fail("desc missing")
            if not has_number_token(text, str(qty)):
                fail("qty missing")
            cost_token, _cost_value = token_and_value(cents_of(cost))
            if not has_number_token(text, cost_token):
                fail("cost missing")
        periods = facts["periods"]
        esc = facts["escalation_percent"]
        if not isinstance(periods, int) or isinstance(periods, bool):
            fail("periods type")
        if not isinstance(esc, float) or isinstance(esc, bool):
            fail("esc type")
        if not has_number_token(text, str(periods)):
            fail("periods missing")
        esc_token, _esc_value = token_and_value(cents_of(esc))
        if not (
            has_number_token(text, esc_token + "%")
            or has_number_token(text, esc_token + " percent")
        ):
            fail("esc missing")
    if n >= 2:
        counts = {}
        for wording in wordings:
            counts[wording] = counts.get(wording, 0) + 1
        if max(counts.values()) > n / 2:
            fail("wording variety")
    if n >= 10:
        blob = "\n".join(row["input"] for row in rows)
        for needle in ACTIONS:
            if needle not in blob:
                fail("coverage")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.stderr.write("per-task must be >= 0\n")
        raise SystemExit(2)
    rows = build_rows(args.seed, args.per_task)
    validate(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
