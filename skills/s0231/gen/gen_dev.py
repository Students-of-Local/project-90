import argparse
import hashlib
import json
import sys

SAMPLE_NO = 231
PARCEL_PREFIX = ["P", "PR", "PCL"]
NAMES = ["Harbor View", "Cedar Ridge", "Maple Court", "Elm Terrace", "Oak Hollow", "Pine Meadow", "River Bend", "Stone Gate"]
OWNERS = ["Alder Holdings", "Briar Trust", "Cobalt Properties", "Dunmore Family", "Eastfield LLC", "Fernwood Partners"]
PHRASES_MATCH = ["matches the certification", "agrees with the legal description", "consistent with the certification"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_num(x, commas):
    if commas and x >= 1000:
        return f"{x:,}"
    return str(x)


def build(seed, n):
    k = h(seed, n)
    parcel = f"{PARCEL_PREFIX[k % 3]}-{(k // 3) % 9000 + 1000}"
    block = chr(ord("A") + (k // 7) % 6)
    lot = str((k // 11) % 40 + 1)
    rec_acres = round(0.2 + ((k // 13) % 300) / 100.0, 2)
    variant = (k // 17) % 6
    # variant 0,1: all match; 2: lot mismatch; 3: block mismatch; 4: acreage mismatch; 5: owner-like (lot+acres mismatch)
    cert_lot = lot
    cert_block = block
    cert_acres = rec_acres
    if variant == 2:
        cert_lot = str(int(lot) % 40 + 1)
        if cert_lot == lot:
            cert_lot = str(int(lot) % 40 + 2)
    elif variant == 3:
        cert_block = chr(ord("A") + ((ord(block) - 65 + 1) % 6))
    elif variant == 4:
        cert_acres = round(rec_acres + 0.25 + ((k // 19) % 5) * 0.1, 2)
    elif variant == 5:
        cert_lot = str(int(lot) % 40 + 3)
        cert_acres = round(rec_acres + 0.5, 2)
    facts = {
        "parcel_id": parcel,
        "record_lot": lot,
        "cert_lot": cert_lot,
        "record_block": block,
        "cert_block": cert_block,
        "record_acres": rec_acres,
        "cert_acres": cert_acres,
    }
    commas = (k // 23) % 2 == 0
    name = NAMES[(k // 29) % len(NAMES)]
    owner = OWNERS[(k // 31) % len(OWNERS)]
    style = (k // 37) % 3
    ra = fmt_num(rec_acres, False)
    ca = fmt_num(cert_acres, False)
    if style == 0:
        text = (
            f"Property record for parcel {parcel} ({name}), owner {owner}. "
            f"Record shows Lot {lot}, Block {block}, acreage {ra} acres.\n"
            f"Certification on file: Lot {cert_lot}, Block {cert_block}, acreage {ca} acres."
        )
    elif style == 1:
        text = (
            f"Legal description check. Subdivision: {name}. Parcel {parcel}; owner {owner}.\n"
            f"Property record column reads lot {lot}, block {block}, {ra} ac.\n"
            f"Certification column reads lot {cert_lot}, block {cert_block}, {ca} ac."
        )
    else:
        text = (
            f"Deed excerpt for {owner}: parcel {parcel}, {name}.\n"
            f"Record: lot {lot} / block {block} / {ra} acres.\n"
            f"Cert: lot {cert_lot} / block {cert_block} / {ca} acres."
        )
    if commas and rec_acres >= 1000:
        pass
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
