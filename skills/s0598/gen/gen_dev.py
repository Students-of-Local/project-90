import argparse
import hashlib
import json
import sys

OWNERS = ["Harbor Supply Co", "Mercer Land Trust", "Oakline Farms LLC", "Summit Ridge Partners", "Delta Yard Inc", "Briar Holdings", "North Bend Trust", "Verdant Acres LP"]
COMPANY_ORDER = ["Ash", "Bell", "Cedar", "Dune", "Elm", "Fern"]
EXCEPTIONS = [
    "Easement for utilities recorded in Book 12 Page 40",
    "Mortgage to First Ridge Bank recorded in Book 88 Page 201",
    "Right of way for county road recorded in Book 9 Page 15",
    "Mechanics lien claim filed by Pine Works Inc",
    "Covenants restrictions and conditions recorded in Book 33 Page 7",
    "Lis pendens filed in Case 22-CV-0456",
]
REQUIREMENTS = [
    "Payoff letter from First Ridge Bank",
    "Release of mechanics lien from Pine Works Inc",
    "Recorded deed from prior owner",
    "Affidavit of no unrecorded liens",
    "Survey certification for parcel boundaries",
]
STATUS_CUES = {"clear": ["no open", "all requirements satisfied"], "open_items": ["open", "outstanding", "pending"]}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def money(v, commas):
    return f"{v:,}" if commas else str(v)


def build(seed, n):
    commitment = f"TC-{2020 + h(seed, n, 'y') % 6}-{1000 + h(seed, n, 'c') % 8999:04d}"
    parcel = f"APN {100 + h(seed, n, 'p1') % 899}-{10 + h(seed, n, 'p2') % 89}-{100 + h(seed, n, 'p3') % 899}"
    owner = pick(OWNERS, seed, n, "o")
    price = 150000 + (h(seed, n, "price") % 900) * 250
    n_exc = h(seed, n, "ne") % 3
    n_req = h(seed, n, "nr") % 3
    exc = [EXCEPTIONS[(h(seed, n, "e") + i) % len(EXCEPTIONS)] for i in range(n_exc)]
    req = [REQUIREMENTS[(h(seed, n, "r") + i) % len(REQUIREMENTS)] for i in range(n_req)]
    status = "clear" if not req else "open_items"
    return {
        "commitment_no": commitment,
        "parcel_id": parcel,
        "vested_owner": owner,
        "purchase_price": price,
        "exceptions": exc,
        "requirements": req,
        "status": status,
    }


def render(f, seed, n):
    commas = h(seed, n, "comma") % 2 == 0
    price_txt = ("$" + money(f["purchase_price"], commas)) if h(seed, n, "dollar") % 2 else money(f["purchase_price"], commas)
    style = h(seed, n, "style") % 3
    lines = []
    if h(seed, n, "lead") % 2:
        lines.append(f"{f['vested_owner']} is the vested owner of record.")
    lines.append(f"Title commitment {f['commitment_no']} covers {f['parcel_id']}.")
    if h(seed, n, "lead") % 2 == 0:
        lines.append(f"Record owner is {f['vested_owner']}.")
    lines.append(f"Agreed purchase price is {price_txt} for this transaction.")
    if f["exceptions"]:
        lines.append("Recorded exceptions:")
        lines += [f"- {e}" for e in f["exceptions"]]
    else:
        lines.append("No recorded exceptions were found in the search.")
    if f["requirements"]:
        lines.append("Open requirements:")
        lines += [f"- {r}" for r in f["requirements"]]
    else:
        lines.append("No open requirements; all requirements satisfied.")
    if f["status"] == "open_items":
        cue = pick(STATUS_CUES["open_items"], seed, n, "cue")
        lines.append(f"Commitment status: {cue}.")
    else:
        cue = pick(STATUS_CUES["clear"], seed, n, "cue")
        lines.append(f"Commitment status: {cue}.")
    if style == 1:
        lines.insert(0, "Title search summary")
    elif style == 2:
        lines.append("Search completed by the title examiner.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t598-{n:02d}",
            "sample_no": 598,
            "input": render(facts, a.seed, n),
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
