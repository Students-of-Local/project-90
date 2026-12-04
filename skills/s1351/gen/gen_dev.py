import argparse
import hashlib
import json
import sys

CUSTOMERS = [
    "Maya Ortiz", "Daniel Okafor", "Priya Raman", "Tomas Lindqvist", "Grace Whitfield",
    "Kenji Mori", "Amara Diallo", "Lucas Brandt", "Hana Sato", "Eli Calloway",
]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]
UNITS = [
    "rooftop unit, 4 ton", "split system condenser, 3 ton", "furnace, 80k BTU gas",
    "air handler, 2.5 ton", "heat pump, 5 ton", "mini-split head unit, 1 ton",
]
SERVICE = {
    "repair": ["repair request", "unit not working", "broken compressor report"],
    "maintenance": ["maintenance visit", "seasonal tune-up", "annual inspection"],
    "installation": ["install new unit", "full replacement", "new unit install"],
}
URGENCY = {
    "emergency": ["no heat today", "no cooling today", "emergency call"],
    "standard": ["whenever convenient", "next available slot", "routine booking"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def build(seed, n):
    name = pick(CUSTOMERS, seed, n, "name")
    stype = pick(list(SERVICE), seed, n, "svc")
    urg = pick(list(URGENCY), seed, n, "urg")
    unit = pick(UNITS, seed, n, "unit")
    day = pick(DAYS, seed, n, "day")
    hour = 8 + h(seed, n, "hour") % 10
    house = h(seed, n, "house") % 5
    order = h(seed, n, "order") % 4
    svc_phrase = pick(SERVICE[stype], seed, n, "svcp")
    urg_phrase = pick(URGENCY[urg], seed, n, "urgp")
    facts = {
        "customer": {"name": name},
        "request": {"service_type": stype, "urgency": urg, "unit_description": unit},
        "availability": {"technician_day": day, "technician_slot_hour": hour},
        "parts": {"house_stock_count": house, "order_needed_count": order},
    }
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (
            f"Service ticket. Customer: {name}. Request: {svc_phrase} on {unit}, {urg_phrase}. "
            f"Technician first free {day} at {hour}:00. Parts lines on hand in house stock: {house}. "
            f"Parts lines to order from stock: {order}."
        )
    elif style == 1:
        text = (
            f"Dispatch register row | {name} | {svc_phrase} | {unit} | {urg_phrase} | "
            f"tech free {day.capitalize()} {hour:02d}:00 | house on hand {house} | to order {order}"
        )
    else:
        text = (
            f"Packet: the call log notes {name} asked for a {svc_phrase} ({unit}). "
            f"Status: {urg_phrase}. Availability: {day} starting hour {hour}. "
            f"House requisition lines available: {house}; stock order lines needed: {order}."
        )
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        text, facts = build(args.seed, i)
        if text in seen:
            continue
        seen.add(text)
        row = {
            "id": f"d-s{args.seed}-t1351-{i:02d}",
            "sample_no": 1351,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
