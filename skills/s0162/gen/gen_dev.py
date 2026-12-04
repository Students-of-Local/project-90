import argparse
import hashlib
import json
import sys

FAMILY = "s0162"
PER_TASK_DEFAULT = 10

IMPORTERS = ["Harbor Supply Co", "Quillon Foods Inc", "Pinecrest Steel Works", "Alder Hardware LLC", "Brightwater Trading Ltd", "Meridian Parts Corp", "Cobalt Produce Co", "Northgate Fabrication Inc"]
EXPORTERS = ["Lianxing Fasteners Ltd", "Valle Verde Exports", "Dorsal Metals GmbH", "Sunrise Agro SA", "Kestrel Components Pte", "Ardent Machinery Co", "Tamarind Foods Ltd", "Orion Steelworks AB"]
CARRIERS = {"sea": ["Nordsea Lines", "Blue Anchor Shipping"], "air": ["Skyline Air Cargo", "Meridian Air Freight"], "truck": ["Redline Freight", "Granite Road Transport"]}
MODE_CUES = {"sea": ["ocean freight", "vessel", "container ship", "sea"], "air": ["air freight", "flight", "airline", "air"], "truck": ["truck", "road freight", "trailer", "border crossing by road"]}
GOODS_CUES = {"general": ["general merchandise", "hardware", "consumer goods", "machinery parts"], "food_product": ["food product", "edible", "fresh produce", "processed food"], "steel_product": ["steel product", "steel bars", "steel coil", "steel pipe"]}
PREF_CUES = {"claimed": ["preferential tariff claimed", "FTA claim: yes", "free trade agreement rate requested"], "not_claimed": ["no preference claimed", "FTA claim: no", "general tariff rate only"]}
DOC_CUES = {"commercial_invoice": ["commercial invoice", "customs invoice"], "packing_list": ["packing list", "packing slip"], "bill_of_lading": ["ocean bill of lading", "bill of lading"], "air_waybill": ["air waybill", "AWB"], "truck_manifest": ["truck manifest", "cargo control document", "CCD"], "certificate_of_origin": ["certificate of origin", "origin certificate"], "health_certificate": ["health certificate", "phytosanitary certificate"], "mill_certificate": ["mill test certificate", "mill cert"], "pro_forma_invoice": ["pro forma invoice", "proforma invoice"], "other_document": ["insurance certificate", "delivery order", "inspection note"]}
COND_CUES = {"complete": ["checked OK", "verified", "reviewed - no issues"], "defective": ["unsigned", "missing page", "incomplete", "illegible", "no value shown", "not stamped"]}
DEFECT_OK = {"commercial_invoice", "packing_list", "truck_manifest", "certificate_of_origin", "health_certificate", "mill_certificate", "bill_of_lading", "air_waybill"}

LAYOUTS = ["register", "prose", "packet"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def cue(table, value, seed, n, salt):
    opts = table[value]
    return opts[h(seed, n, salt) % len(opts)]


def make_docs(seed, n, mode):
    count = 2 + h(seed, n, "cnt") % 5
    base_ref = 1000 + h(seed, n, "ref") % 8000
    main = {"sea": "bill_of_lading", "air": "air_waybill", "truck": "truck_manifest"}[mode]
    pool = ["commercial_invoice", "packing_list", main, "certificate_of_origin", "health_certificate", "mill_certificate", "pro_forma_invoice", "other_document"]
    docs = []
    for i in range(count):
        dt = pick(pool, seed, n, f"d{i}")
        cond = "defective" if (h(seed, n, f"c{i}") % 3 == 0 and dt in DEFECT_OK) else "complete"
        docs.append({"doc_type": dt, "reference": f"{dt[:2].upper()}-{base_ref + i * 37}", "condition": cond})
    if h(seed, n, "dup") % 4 == 0 and docs:
        d0 = docs[0]
        docs.append({"doc_type": "commercial_invoice", "reference": d0["reference"] + "-R", "condition": "complete"})
    return docs


def render_doc(d, seed, n, i):
    label = cue(DOC_CUES, d["doc_type"], seed, n, f"lab{i}")
    rem = cue(COND_CUES, d["condition"], seed, n, f"rem{i}")
    return f"{label} {d['reference']} ({rem})"


def num(x, seed, n, salt):
    return f"{x:,}" if h(seed, n, salt) % 2 else str(x)


def build(seed, n):
    mode = pick(["sea", "air", "truck"], seed, n, "mode")
    goods = pick(["general", "food_product", "steel_product"], seed, n, "goods")
    pref = pick(["claimed", "not_claimed"], seed, n, "pref")
    importer = pick(IMPORTERS, seed, n, "imp")
    exporter = pick(EXPORTERS, seed, n, "exp")
    carrier = pick(CARRIERS[mode], seed, n, "car")
    ref = f"SH-{20000 + h(seed, n, 'shref') % 30000}"
    docs = make_docs(seed, n, mode)
    facts = {"importer": importer, "shipment_ref": ref, "exporter": exporter, "carrier": carrier, "mode": mode, "goods_category": goods, "preference_claim": pref, "received_documents": docs}
    layout = LAYOUTS[h(seed, n, "lay") % 3]
    mode_word = cue(MODE_CUES, mode, seed, n, "mw")
    goods_word = cue(GOODS_CUES, goods, seed, n, "gw")
    pref_word = cue(PREF_CUES, pref, seed, n, "pw")
    rendered = [render_doc(d, seed, n, i) for i, d in enumerate(docs)]
    if layout == "register":
        lines = [f"FILE {ref} | Importer: {importer} | Exporter: {exporter} | Carrier: {carrier}",
                 f"Mode: {mode_word} | Goods: {goods_word} | Preference: {pref_word}",
                 "Documents received:"]
        lines += [f"  {i+1}. {r}" for i, r in enumerate(rendered)]
        text = "\n".join(lines)
    elif layout == "prose":
        text = (f"Shipment {ref} for importer {importer} is coming from {exporter} by {mode_word} with carrier {carrier}. "
                f"The goods are {goods_word} and the entry is {pref_word}. "
                f"So far the file holds: " + "; ".join(rendered) + ".")
    else:
        text = (f"PACKET {ref}\nNote 1: importer {importer}, supplier {exporter}.\n"
                f"Note 2: transport {mode_word}, carrier {carrier}, goods {goods_word}, preference {pref_word}.\n"
                f"Note 3 (log): " + " / ".join(rendered))
    return text, facts


def generate(seed, per_task):
    rows = []
    for n in range(per_task):
        text, facts = build(seed, n)
        rows.append({"id": f"d-s{seed}-t162-{n:02d}", "sample_no": 162, "input": text, "facts": facts})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, default=PER_TASK_DEFAULT)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
