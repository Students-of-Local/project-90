import argparse
import hashlib
import json

SHIP_IDS = ["SH-4471", "CN-902", "AB-17", "TX-30055", "LX-8", "QR-2219", "MK-640", "ZD-71"]
VALUES = [1000, 2500.5, 12000, 480, 75250.75, 3300, 999.99, 150000, 42, 8800.25]
DUTY = [0, 2.5, 5, 7.5, 10, 12, 0.5, 15]
TARIFF = [0, 5, 10, 15, 25, 7.5, 3, 20]
WORDINGS = [
    "Shipment {sid} declares a value of {v} USD, duty rate {d}% and tariff rate {t}%.",
    "Entry {sid}: declared value {v} dollars. Ad valorem duty {d} percent; additional tariff {t} percent.",
    "Please compute duties for {sid}. Customs value is {v} USD, the duty rate is {d}%, and the tariff rate is {t}%.",
    "Broker note -- shipment {sid}, value {v} USD, duty {d}%, tariff {t}% applies.",
    "{sid} | declared value: {v} USD | duty rate: {d}% | tariff rate: {t}%",
]


def pick(seed, n, tag, mod):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h, 16) % mod


def fmt_num(x):
    if float(x).is_integer():
        return str(int(x))
    return ("%.2f" % x).rstrip("0").rstrip(".") if "." in ("%.2f" % x) else str(x)


def make_row(seed, sample_no, i):
    sid = SHIP_IDS[pick(seed, i, "sid", len(SHIP_IDS))] + f"-{seed}{i:02d}"
    v = VALUES[pick(seed, i, "v", len(VALUES))]
    d = DUTY[pick(seed, i, "d", len(DUTY))]
    t = TARIFF[pick(seed, i, "t", len(TARIFF))]
    w = WORDINGS[pick(seed, i, "w", len(WORDINGS))]
    text = w.format(sid=sid, v=fmt_num(v) + ("" if pick(seed, i, "c", 2) else ""), d=fmt_num(d), t=fmt_num(t))
    facts = {
        "shipment_id": sid,
        "declared_value": float(v),
        "duty_rate_percent": float(d),
        "tariff_rate_percent": float(t),
    }
    return {
        "id": f"d-s{seed}-t773-{i:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for i in range(a.per_task):
        row = make_row(a.seed, 167, i)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
