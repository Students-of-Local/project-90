import argparse
import hashlib
import json
import sys

STATUSES = ["billable", "warranty", "disputed"]
CUES = {
    "billable": ["billable", "customer pays"],
    "warranty": ["warranty", "under warranty"],
    "disputed": ["disputed", "under dispute"],
}
CUSTOMERS = [
    "Harbor Supply Co", "Beacon Dental Group", "Larkspur Accounting",
    "Meadowbrook Clinic", "Stonegate Logistics", "Riverbend Library",
    "Copperfield Bakery", "Ashford Realty", "Pinecrest Hotel",
    "Marlowe and Finch", "Dunmore Freight", "Silverline Studio",
    "Fairview Motors", "Glenhaven School", "Orchard Lane Cafe",
]
PARTS = [
    "Toner drum", "Fuser assembly", "Roller kit", "Drive belt",
    "Power supply board", "Scanner glass", "Feed pawl", "Ozone filter",
    "Transfer roller", "Main capacitor", "Cutter blade", "Solenoid coil",
]
SHOPS = [
    "Northgate Office Machine Service", "Keystone Equipment Repair",
    "Blue Harbor Service Center", "Trident Office Systems",
    "Cedarline Machine Works", "Halcyon Technical Services",
]
LABOR_RATES = [65.0, 72.5, 78.75, 85.0, 90.0, 95.0, 105.0, 110.0, 120.0]
LABOR_MINUTES = [30, 45, 60, 75, 90, 105, 120, 150, 180, 240]
UNIT_PRICES = [8.5, 12.0, 18.75, 22.5, 42.5, 55.0, 63.25, 78.0, 124.5]
EXPENSES = [4.5, 7.25, 12.0, 15.5, 19.99, 23.0, 34.75, 48.0]
TAX_RATES = [5.0, 6.5, 7.0, 7.5, 8.0, 8.25, 9.0, 10.0]
SERIALS = ["A7", "K2", "9F", "3Q", "Z8", "M4"]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def ni(self, mod):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % mod

    def pick(self, seq):
        return seq[self.ni(len(seq))]


def money(x):
    return "${:,.2f}".format(x)


def pct(x):
    if float(x) == int(x):
        return "{}%".format(int(x))
    return "{}%".format(x)


def phrase(status, rng):
    return rng.pick(CUES[status])


def build_facts(rng, n):
    record_id = "RO-{}".format(40000 + n * 1000 + rng.ni(1000))
    customer = rng.pick(CUSTOMERS)
    status = STATUSES[n % 3]
    labor_rate = rng.pick(LABOR_RATES)
    labor_minutes = rng.pick(LABOR_MINUTES)
    parts = []
    used = set()
    for _ in range(1 + rng.ni(3)):
        name = rng.pick(PARTS)
        while name in used:
            name = rng.pick(PARTS)
        used.add(name)
        parts.append({
            "name": name,
            "unit_price": rng.pick(UNIT_PRICES),
            "quantity": 1 + rng.ni(4),
        })
    expenses = [rng.pick(EXPENSES) for _ in range(1 + rng.ni(3))]
    return {
        "record_id": record_id,
        "customer": customer,
        "status_cue": status,
        "labor_rate": labor_rate,
        "labor_minutes": labor_minutes,
        "parts": parts,
        "expenses": expenses,
        "tax_rate_percent": rng.pick(TAX_RATES),
    }


def tpl_invoice(f, rng):
    out = "{}\nSERVICE INVOICE\n\n".format(rng.pick(SHOPS))
    out += "Invoice number: {}\n".format(f["record_id"])
    out += "Billed to: {}\n".format(f["customer"])
    out += "Account status: {}\n\n".format(phrase(f["status_cue"], rng))
    out += "Complaint: unit will not feed paper.\n"
    out += "Time booked on the clock: {} minutes.\n".format(f["labor_minutes"])
    out += "Shop labor rate: {} per hour.\n\n".format(money(f["labor_rate"]))
    out += "Replacement parts fitted:\n"
    for p in f["parts"]:
        out += "  {}, quantity {}, {} each\n".format(p["name"], p["quantity"], money(p["unit_price"]))
    out += "\nField expenses: {}\n".format(", ".join(money(e) for e in f["expenses"]))
    out += "Applicable sales tax: {}\n\n".format(pct(f["tax_rate_percent"]))
    out += "Please remit payment on receipt."
    return out


def tpl_shop(f, rng):
    out = "{} - SERVICE RECORD\n\n".format(rng.pick(SHOPS))
    out += "RO number: {}\n".format(f["record_id"])
    out += "Client: {}\n".format(f["customer"])
    out += "Billing code: {}\n".format(phrase(f["status_cue"], rng))
    out += "Asset: desktop laser printer, serial {}\n\n".format(rng.pick(SERIALS))
    out += "Clock time (labor): {} min\n".format(f["labor_minutes"])
    out += "Hourly rate: {}\n\n".format(money(f["labor_rate"]))
    out += "Parts drawn from stock:\n"
    for p in f["parts"]:
        out += "  {} x{} at {}\n".format(p["name"], p["quantity"], money(p["unit_price"]))
    out += "\nOther charges: {}\n".format(", ".join(money(e) for e in f["expenses"]))
    out += "Tax: {}".format(pct(f["tax_rate_percent"]))
    return out


def tpl_timecard(f, rng):
    out = "{}\nTECHNICIAN TIME CARD\n\n".format(rng.pick(SHOPS))
    out += "Ticket: {}\n".format(f["record_id"])
    out += "Customer account: {}\n".format(f["customer"])
    out += "Ticket type: {}\n\n".format(phrase(f["status_cue"], rng))
    out += "Total on-task time logged: {} minutes.\n".format(f["labor_minutes"])
    out += "Payroll labor rate {}/hr.\n\n".format(money(f["labor_rate"]))
    out += "Materials issued to ticket:\n"
    for p in f["parts"]:
        out += "  {}, qty {}, {} per unit\n".format(p["name"], p["quantity"], money(p["unit_price"]))
    out += "\nReimbursable expenses: {}\n".format(", ".join(money(e) for e in f["expenses"]))
    out += "Sales tax rate {}.".format(pct(f["tax_rate_percent"]))
    return out


def tpl_expense(f, rng):
    out = "{}\nFIELD EXPENSE REPORT\n\n".format(rng.pick(SHOPS))
    out += "Report ref: {}\n".format(f["record_id"])
    out += "Prepared for: {}\n".format(f["customer"])
    out += "Claim category: {}\n\n".format(phrase(f["status_cue"], rng))
    out += "Labor logged: {} minutes at {} each hour.\n".format(f["labor_minutes"], money(f["labor_rate"]))
    out += "Parts purchased:\n"
    for p in f["parts"]:
        out += "  {} ({}) {} apiece\n".format(p["name"], p["quantity"], money(p["unit_price"]))
    out += "\nReceipts attached: {}\n".format(", ".join(money(e) for e in f["expenses"]))
    out += "Tax applied at {}.".format(pct(f["tax_rate_percent"]))
    return out


TEMPLATES = [tpl_invoice, tpl_shop, tpl_timecard, tpl_expense]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    n_rows = args.per_task
    sample_no = 1319
    for n in range(n_rows):
        rng = Rng(seed, n)
        facts = build_facts(rng, n)
        tpl = TEMPLATES[n % len(TEMPLATES)]
        text = tpl(facts, rng)
        row = {
            "id": "v-t{}-{:02d}".format(sample_no, n),
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
